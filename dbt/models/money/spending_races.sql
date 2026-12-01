-- Each spender's outside spending race by race (cycle, office, state, district, election
-- phase) in gold.resolved_spending: the candidates it backed and what it spent opposing.
select spender_id, cycle, office, office_state as state, office_district as district,
    election_type,
    coalesce(list_sort(list_distinct(
        list(candidate_id) filter (direction = 'S' and candidate_id != '')
    )), []) as backed,
    coalesce(sum(cents) filter (direction = 'O'), 0) as oppose_total
from {{ source('gold', 'resolved_spending') }}
group by spender_id, cycle, office, office_state, office_district, election_type
