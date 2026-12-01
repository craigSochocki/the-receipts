-- Each nonzero corrected AIPAC figure, claimed on its kept candidate ID and cycle.
select corrected.person_key, corrected.cycle, kept.kept_id as candidate_id,
    corrected.aipac_cents
from {{ source('gold', 'corrected_money') }} as corrected
join {{ ref('accepted_kept_ids') }} as kept using (person_key, cycle)
where corrected.cycle in ({{ var('api_cycles') | join(', ') }})
    and coalesce(corrected.aipac_cents, 0) != 0
