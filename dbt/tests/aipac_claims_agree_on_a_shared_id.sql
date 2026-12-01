-- Two people sharing a candidate ID may both claim its corrected AIPAC figure only if they agree.
select candidate_id, cycle
from {{ ref('accepted_aipac_claims') }}
group by candidate_id, cycle
having count(distinct aipac_cents) > 1
