-- UDP's opposition credited to no one: races where it spent opposing but backed no candidate,
-- or more than one, so the beneficiary is ambiguous. Each opposed name and its amount, in cents.
with uncredited as (
    select * from {{ ref('spending_races') }}
    where spender_id = '{{ var("udp_id") }}' and oppose_total > 0 and len(backed) != 1
),
opposed as (
    select cycle, office, office_state as state, office_district as district, election_type,
        candidate_name as opposed_name, sum(cents) as amount, min(row_order) as first_row
    from {{ source('gold', 'resolved_spending') }}
    where spender_id = '{{ var("udp_id") }}' and direction = 'O'
    group by all
)
select uncredited.cycle, uncredited.office, uncredited.state, uncredited.district,
    uncredited.election_type, len(uncredited.backed) as backed_count, uncredited.backed,
    uncredited.oppose_total,
    row_number() over (
        partition by uncredited.cycle, uncredited.office, uncredited.state,
            uncredited.district, uncredited.election_type
        order by opposed.first_row
    ) - 1 as position,
    opposed.opposed_name, opposed.amount::bigint as amount
from uncredited
join opposed using (cycle, office, state, district, election_type)
order by uncredited.cycle, uncredited.office, uncredited.state, uncredited.district,
    uncredited.election_type, position
