-- Every counted independent expenditure (registered spender, identified candidate, not a
-- superseded report), in file order within each cycle.
select row_number() over (order by cycle, file_order) as position,
    spender_id, spender_name, candidate_id, candidate_name, cycle,
    case when direction in ('S', 'O') then direction else '' end as direction,
    amount_cents as cents, office, office_state as state, office_district as district
from {{ source('store', 'outside_spending') }}
where excluded_because is null
