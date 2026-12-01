-- Each tracked person's accepted money by cycle and candidate ID, in cents: the filed rows,
-- in cycle order and then roster order of the IDs.
select ids.person_key,
    row_number() over (partition by ids.person_key order by money.cycle, ids.position) - 1 as entry,
    money.cycle, money.candidate_id,
    money.individual::bigint as individual,
    money.aipac_pac_direct::bigint as aipac_pac_direct,
    money.aipac_earmark_transmitted::bigint as aipac_earmark_transmitted,
    money.corporate_pac::bigint as corporate_pac,
    money.corporate_earmark_transmitted::bigint as corporate_earmark_transmitted
from {{ source('store', 'person_candidate_ids') }} as ids
join {{ source('store', 'people') }} as people using (person_key)
join {{ ref('accepted_candidate_cycles') }} as money using (candidate_id)
where people.roster_position is not null
    and money.filed
    and money.cycle in ({{ var('career_cycles') | join(', ') }})
