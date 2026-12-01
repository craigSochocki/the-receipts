-- The candidate ID that carries a person's corrected figures (AIPAC, transfers) in each cycle
-- (methodology §8 item 25): the §8 item 15 record's kept ID where one exists for the cycle,
-- else the person's first ID (roster order) whose office in the latest API-cycle committee
-- master matches their current chamber, else their last ID.
with offices as (
    select candidate_id,
        case office when 'House' then 'H' when 'Senate' then 'S' else office end as office
    from {{ source('store', 'candidacies') }}
    where cycle in ({{ var('api_cycles') | join(', ') }})
    qualify row_number() over (partition by candidate_id order by cycle desc) = 1
),
tracked as (
    select person_key,
        case coalesce(chamber_120, chamber_119) when 'House' then 'H' when 'Senate' then 'S' end
            as office
    from {{ source('store', 'people') }}
    where roster_position is not null
),
ids as (
    select ids.person_key, ids.candidate_id, ids.position,
        offices.office is not distinct from tracked.office as matches_chamber
    from {{ source('store', 'person_candidate_ids') }} as ids
    join tracked using (person_key)
    left join offices using (candidate_id)
),
by_chamber as (
    select person_key,
        min_by(candidate_id, position) filter (matches_chamber) as first_matching,
        max_by(candidate_id, position) as last_id
    from ids
    group by person_key
),
career_cycles as (
    select unnest([{{ var('career_cycles') | join(', ') }}]) as cycle
)
select tracked.person_key, career_cycles.cycle,
    coalesce(recorded.kept_id, by_chamber.first_matching, by_chamber.last_id) as kept_id
from tracked
cross join career_cycles
left join by_chamber using (person_key)
left join {{ source('store', 'double_counts') }} as recorded
    on recorded.person_key = tracked.person_key and recorded.cycle = career_cycles.cycle
