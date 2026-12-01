-- Accepted money per roster candidate ID and cycle, with AIPAC corrected for the API cycles:
-- every row there takes its claim or zero, and a claim with no row adds one. `filed` keeps a
-- row whose money was filed even when a correction leaves it at zero.
with roster_ids as (
    select distinct ids.candidate_id
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    where people.roster_position is not null
),
counted as (
    select *,
        individual_filed != 0 or aipac_pac_direct != 0 or aipac_earmark_transmitted != 0
            or corporate_pac != 0 or corporate_earmark_transmitted != 0 as filed
    from {{ ref('accepted_money') }}
    where candidate_id in (select candidate_id from roster_ids)
),
claims as (
    select candidate_id, cycle, any_value(aipac_cents) as aipac_cents
    from {{ ref('accepted_aipac_claims') }}
    group by candidate_id, cycle
)
select candidate_id, cycle,
    coalesce(counted.individual, 0) as individual,
    case
        when cycle in ({{ var('api_cycles') | join(', ') }}) then coalesce(claims.aipac_cents, 0)
        else counted.aipac_pac_direct
    end as aipac_pac_direct,
    coalesce(counted.aipac_earmark_transmitted, 0) as aipac_earmark_transmitted,
    coalesce(counted.corporate_pac, 0) as corporate_pac,
    coalesce(counted.corporate_earmark_transmitted, 0) as corporate_earmark_transmitted,
    coalesce(counted.filed, false) or claims.candidate_id is not null as filed
from counted
full outer join claims using (candidate_id, cycle)
