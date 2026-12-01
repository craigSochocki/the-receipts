-- UDP's opposition credit per race it backed one candidate in, in cents (spending_credits).
select cycle, office, state, district, election_type, credited_to, backed_name, credit
from {{ ref('spending_credits') }}
where spender_id = '{{ var("udp_id") }}'
order by cycle, office, state, district, election_type
