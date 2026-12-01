-- Counted outside spending per candidate and cycle, roster or not, in cents. The candidate's
-- name, office, state and district come from its largest row (the first, on a tie); a roster
-- candidate ID belongs to the first person in roster order who lists it.
with owners as (
    select ids.candidate_id, min_by(ids.person_key, people.roster_position) as person_key
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    where people.roster_position is not null
    group by ids.candidate_id
),
spending as (
    select candidate_id, cycle,
        first(candidate_name order by abs(cents) desc, position) as candidate_name,
        first(office order by abs(cents) desc, position) as office,
        first(state order by abs(cents) desc, position) as state,
        first(district order by abs(cents) desc, position) as district,
        coalesce(sum(cents) filter (direction = 'S'), 0) as all_ie_support,
        coalesce(sum(cents) filter (direction = 'O'), 0) as all_ie_oppose,
        sum(cents) as all_ie_total,
        coalesce(sum(cents) filter (direction = ''), 0) as no_direction_amount,
        count(*) as rows
    from {{ ref('all_ie_rows') }}
    group by candidate_id, cycle
)
select spending.candidate_id, spending.candidate_name, spending.office, spending.state,
    spending.district, spending.cycle,
    spending.all_ie_support::bigint as all_ie_support,
    spending.all_ie_oppose::bigint as all_ie_oppose,
    spending.all_ie_total::bigint as all_ie_total,
    spending.no_direction_amount::bigint as no_direction_amount,
    spending.rows, owners.person_key is not null as is_roster, owners.person_key
from spending
left join owners using (candidate_id)
order by spending.cycle, spending.all_ie_total desc, spending.candidate_id
