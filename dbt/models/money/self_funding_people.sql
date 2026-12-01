-- Each tracked person's self-funding and topline, in cents: flows summed over every career
-- cycle, stocks (cash on hand, debts owed by) from the latest cycle with a weball row, and the
-- current cycle alone; null, not zero, for a person with no FEC candidate ID.
{% set flows = ['candidate_contributions', 'candidate_loans', 'loan_repayments',
    'total_receipts', 'total_disbursements', 'transfers_from_auth', 'transfers_to_auth'] %}
{% set stocks = ['cash_on_hand', 'debts_owed_by'] %}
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
rows as (
    select ids.person_key, finances.*
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ ref('self_funding_candidate_cycles') }} as finances using (candidate_id)
    where finances.cycle in ({{ var('career_cycles') | join(', ') }})
),
latest as (
    select person_key, max(cycle) as cycle from rows group by person_key
),
career as (
    select person_key,
        {% for field in flows %}sum({{ field }}) as {{ field }},{% endfor %}
        count(*) as row_count
    from rows group by person_key
),
career_stocks as (
    select person_key,
        {% for field in stocks %}sum(rows.{{ field }}) as {{ field }}{{ ',' if not loop.last }}{% endfor %}
    from rows join latest using (person_key, cycle)
    group by person_key
),
current as (
    select person_key,
        {% for field in flows + stocks %}sum({{ field }}) as {{ field }}{{ ',' if not loop.last }}{% endfor %}
    from rows where cycle = {{ var('current_cycle') }}
    group by person_key
),
differing as (
    select person_key, string_agg(
        'dedup partial ' || cycle || ': weball col '
            || case field
                {%- for field, column in var('weball_columns').items() %}
                when '{{ field }}' then {{ column }}
                {%- endfor %}
            end
            || ' differs between kept ' || kept_id || ' ($' || {{ plain_dollars('kept_cents') }}
            || ') and dropped ' || candidate_id || ' ($' || {{ plain_dollars('dropped_cents') }}
            || '); both copies counted for that column (recorded dedup covers TTL_INDIV_CONTRIB only)',
        ' | ' order by position) as notes
    from {{ source('store', 'summary_differences') }}
    group by person_key
)
select tracked.person_key, tracked.full_name,
    coalesce(ids.fec_candidate_ids, '') as fec_candidate_ids,
{% set fields = ['candidate_contributions', 'candidate_loans', 'loan_repayments', 'debts_owed_by',
    'debts_owed_to', 'total_receipts', 'total_disbursements', 'cash_on_hand',
    'transfers_from_auth', 'transfers_to_auth'] %}
    {% for span, source in [('career', 'career'), ('cycle', none), ('2026', 'current')] %}
    {% if source is none %}
    coalesce(latest.cycle::varchar, '') as cash_on_hand_cycle,
    coalesce(latest.cycle::varchar, '') as debts_owed_by_cycle,
    {% else %}
    {% for field in fields %}
    {% if field == 'debts_owed_to' %}null
    {%- elif field in stocks %}{{ 'career_stocks' if span == 'career' else source }}.{{ field }}
    {%- else %}case when ids.person_key is not null then coalesce({{ source }}.{{ field }}, 0) end
    {%- endif %}::bigint as {{ field }}_{{ span }},
    {% endfor %}
    case when ids.person_key is not null
        then coalesce({{ source }}.candidate_contributions, 0) + coalesce({{ source }}.candidate_loans, 0)
    end::bigint as self_funding_{{ span }},
    {% endif %}
    {% endfor %}
    coalesce(array_to_string(list_filter([
        case
            when ids.person_key is null
                then 'no FEC candidate IDs in roster — self-funding unknown (null, not zero)'
            when career.person_key is null then 'no weball rows found'
        end,
        case when shared.others is not null
            then 'duplicate roster entry: FEC ID shared with ' || array_to_string(shared.others, ', ') end,
        differing.notes
    ], lambda note: note is not null), ' | '), '') as data_notes
from tracked
left join ids using (person_key)
left join shared using (person_key)
left join career using (person_key)
left join career_stocks using (person_key)
left join latest using (person_key)
left join current using (person_key)
left join differing using (person_key)
order by tracked.roster_position
