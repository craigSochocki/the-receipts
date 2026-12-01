-- Who UDP spent against in each credited race, by the name on the filing, in cents; position
-- is the order each name first appears in the files.
with opposed as (
    select spending.cycle, spending.office, spending.office_state as state,
        spending.office_district as district, spending.election_type,
        spending.candidate_name as opposed_name,
        sum(spending.cents) as amount, min(spending.row_order) as first_row
    from {{ source('gold', 'resolved_spending') }} as spending
    where spending.spender_id = '{{ var("udp_id") }}' and spending.direction = 'O'
    group by all
)
select credits.cycle, credits.office, credits.state, credits.district, credits.election_type,
    credits.credited_to,
    row_number() over (
        partition by credits.cycle, credits.office, credits.state, credits.district,
            credits.election_type
        order by opposed.first_row
    ) - 1 as position,
    opposed.opposed_name, opposed.amount::bigint as amount
from {{ ref('opposition_credits') }} as credits
join opposed using (cycle, office, state, district, election_type)
order by credits.cycle, credits.office, credits.state, credits.district, credits.election_type,
    position
