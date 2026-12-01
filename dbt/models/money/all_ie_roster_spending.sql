-- Counted outside spending per IE cycle that targeted a roster candidate ID, in cents:
-- support and oppose apart, the total (blank direction included), and the split by the
-- office on each row.
with roster_ids as (
    select distinct ids.candidate_id
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    where people.roster_position is not null
)
select cycle,
    coalesce(sum(cents) filter (direction = 'S'), 0)::bigint as support,
    coalesce(sum(cents) filter (direction = 'O'), 0)::bigint as oppose,
    sum(cents)::bigint as total,
    coalesce(sum(cents) filter (office = 'S'), 0)::bigint as senate,
    coalesce(sum(cents) filter (office = 'H'), 0)::bigint as house,
    coalesce(sum(cents) filter (office is distinct from 'S' and office is distinct from 'H'), 0)::bigint
        as other_or_blank_office
from {{ ref('all_ie_rows') }}
where candidate_id in (select candidate_id from roster_ids)
group by cycle
order by cycle
