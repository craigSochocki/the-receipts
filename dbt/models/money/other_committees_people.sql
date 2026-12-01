-- Each tracked person's career other-committee money by class, in cents, with its notes; null,
-- not zero, for a person with no FEC candidate ID. One named case carries a reconciliation note
-- where weball col 26 and pas2 disagree in a way the staged files cannot explain.
{% set classes = var('other_committee_classes') %}
{% set case = var('reconciliation_case') %}
{% set coverage = var('coverage_end') %}
with tracked as (
    select person_key, full_name, roster_position
    from {{ source('store', 'people') }}
    where roster_position is not null
),
ids as (
    select person_key, string_agg(candidate_id, ';' order by position) as fec_candidate_ids
    from {{ source('store', 'person_candidate_ids') }}
    group by person_key
),
shared as (
    select mine.person_key, list_sort(list_distinct(list(theirs.person_key))) as others
    from {{ source('store', 'person_candidate_ids') }} as mine
    join {{ source('store', 'person_candidate_ids') }} as theirs
        on theirs.candidate_id = mine.candidate_id and theirs.person_key != mine.person_key
    where mine.person_key in (select person_key from tracked)
        and theirs.person_key in (select person_key from tracked)
    group by mine.person_key
),
career as (
    select ids.person_key,
        {% for class in classes %}
        sum(money.{{ class }}) as {{ class }},
        sum(money.earmark_{{ class }}) as earmark_{{ class }},
        {% endfor %}
        sum(money.winred_included) as winred,
        bool_or({% for class in classes %}money.{{ class }} != 0 or {% endfor %}
            money.aipac != 0 or money.corporate != 0) as any_money
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ ref('other_committees_candidate_cycles') }} as money using (candidate_id)
    group by ids.person_key
),
reconciliation as (
    select
        {% for class in classes %}coalesce(pas2.{{ class }}, 0) as {{ class }}, {% endfor %}
        {% for class in classes %}coalesce(pas2.{{ class }}, 0){{ ' + ' if not loop.last }}{% endfor %}
            as pas2_total,
        weball.other_committee_contributions_cents as weball
    from (select 1) as one
    left join {{ ref('other_committees_candidate_cycles') }} as pas2
        on pas2.candidate_id = '{{ case.candidate_id }}' and pas2.cycle = {{ case.cycle }}
    left join {{ source('store', 'candidate_summaries') }} as weball
        on weball.candidate_id = '{{ case.candidate_id }}' and weball.cycle = {{ case.cycle }}
),
reconciliation_note as (
    select case when weball - pas2_total != 0 then
        '{{ case.cycle }} PENDING RECONCILIATION: other-committee money in {{ case.cycle }} is $'
        || format('{:,.2f}', pas2_total::double / 100) || ' by pas2 ('
        || array_to_string(list_filter([
            {% for class in classes %}
            case when {{ class }} != 0 then
                '{{ class | replace("_committees", "") | replace("_pacs", "") | replace("_", "-") }} $'
                || format('{:,.2f}', {{ class }}::double / 100) end{{ ',' if not loop.last }}
            {% endfor %}
        ], lambda part: part is not null), '; ')
        || ') but weball col 26 (OTHER_POL_CMTE_CONTRIB) reports $'
        || format('{:,.2f}', weball::double / 100) || ' — $'
        || format('{:,.2f}', (weball - pas2_total)::double / 100)
        || ' residual, not reproducible from the staged bulk files (pas2 judged complete through '
        || strftime(date '{{ coverage.committee_money_pas2 }}', '%b') || ' '
        || day(date '{{ coverage.committee_money_pas2 }}') || ', weball through '
        || strftime(date '{{ coverage.weball }}', '%b') || ' ' || day(date '{{ coverage.weball }}')
        || '). Do not adjust either figure.'
    else '' end as note
    from reconciliation
)
select tracked.person_key, tracked.full_name,
    coalesce(ids.fec_candidate_ids, '') as fec_candidate_ids,
    {% for class in classes %}
    case when ids.person_key is not null then coalesce(career.{{ class }}, 0) end::bigint
        as {{ class }}_career,
    {% endfor %}
    case when ids.person_key is not null then
        {% for class in classes %}coalesce(career.{{ class }}, 0){{ ' + ' if not loop.last }}{% endfor %}
    end::bigint as other_committees_total_career,
    {% for class in classes %}
    case when ids.person_key is not null then coalesce(career.earmark_{{ class }}, 0) end::bigint
        as {{ class }}_earmark_transmitted_career,
    {% endfor %}
    coalesce(array_to_string(list_filter([
        case
            when ids.person_key is null then 'no FEC candidate IDs in roster'
            when not coalesce(career.any_money, false) then 'no FEC activity found'
            when {% for class in classes %}career.{{ class }} = 0{{ ' and ' if not loop.last }}{% endfor %}
                then 'FEC activity found; all other-committee totals zero'
        end,
        case when shared.others is not null
            then 'duplicate roster entry: FEC ID shared with ' || array_to_string(shared.others, ', ') end,
        case when coalesce(career.winred, 0) != 0
            then 'other_unclassified includes WinRed conduit net ' || {{ plain_dollars('career.winred') }}
                || ' (see diagnostics)' end
    ], lambda note: note is not null), ' | '), '') as data_notes,
    case when contains(coalesce(ids.fec_candidate_ids, ''), '{{ case.candidate_id }}')
        then reconciliation_note.note else '' end as reconciliation_note
from tracked
left join ids using (person_key)
left join shared using (person_key)
left join career using (person_key)
cross join reconciliation_note
order by tracked.roster_position
