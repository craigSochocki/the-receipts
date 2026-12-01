-- UDP support per tracked person, cycle and candidate ID, in cents. Spending against a person
-- is never added here; rows whose blank candidate ID was resolved by name carry an attribution.
with support as (
    select candidate_id, cycle,
        sum(cents) as cents,
        sum(cents) filter (resolved_via in ('name_index', 'roster')) as attributed
    from {{ source('gold', 'resolved_spending') }}
    where spender_id = '{{ var("udp_id") }}' and direction = 'S' and candidate_id != ''
    group by candidate_id, cycle
)
select ids.person_key,
    row_number() over (partition by ids.person_key order by support.cycle, support.candidate_id)
        - 1 as entry,
    support.cycle, support.candidate_id,
    support.cents::bigint as udp_ie_support,
    case when coalesce(support.attributed, 0) != 0
        then 'name_state_district_office_match; cand_id blank in FEC file' end as attribution,
    coalesce(support.attributed, 0)::bigint as attributed_cents
from {{ source('store', 'person_candidate_ids') }} as ids
join {{ source('store', 'people') }} as people using (person_key)
join support using (candidate_id)
where people.roster_position is not null and support.cents != 0
