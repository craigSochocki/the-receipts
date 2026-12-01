-- Each tracked person's outside spending over the IE cycles and in the current cycle, in
-- cents; null, not zero, for a person with no FEC candidate ID.
{% set spans = [('career', var('ie_cycles')), (var('current_cycle'), [var('current_cycle')])] %}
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
spending as (
    select ids.person_key,
        {% for span, cycles in spans %}
        {% for column in ['support', 'oppose', 'total'] %}
        sum(all_ie_{{ column }}) filter (cycle in ({{ cycles | join(', ') }}))
            as {{ column }}_{{ span }}{{ ',' if not loop.last }}
        {% endfor %}{{ ',' if not loop.last }}
        {% endfor %}
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ ref('all_ie_per_candidate_cycle') }} as spending using (candidate_id)
    group by ids.person_key
)
select tracked.person_key, tracked.full_name,
    coalesce(ids.fec_candidate_ids, '') as fec_candidate_ids,
    {% for span, cycles in spans %}
    {% for column in ['support', 'oppose', 'total'] %}
    case when ids.person_key is not null then coalesce(spending.{{ column }}_{{ span }}, 0) end::bigint
        as all_ie_{{ column }}_{{ span }},
    {% endfor %}
    {% endfor %}
    case
        when ids.person_key is null then 'No FEC candidate ID on file; not searchable in IE data.'
        when coalesce(spending.total_career, 0) != 0 then ''
        else 'No all-IE spending found in {{ var("ie_cycles") | join("/") }} IE files.'
    end as data_notes
from tracked
left join ids using (person_key)
left join spending using (person_key)
order by tracked.roster_position
