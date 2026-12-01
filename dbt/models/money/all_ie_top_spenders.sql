-- The ten largest outside spenders (support + oppose) per IE cycle, over spending that
-- targeted a roster candidate ID and over all candidates. A committee keeps the name on its
-- last row; ties keep the order committees first appear in the files.
with roster_ids as (
    select distinct ids.candidate_id
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    where people.roster_position is not null
),
scoped as (
    select 'all' as scope, * from {{ ref('all_ie_rows') }}
    union all
    select 'roster', * from {{ ref('all_ie_rows') }}
    where candidate_id in (select candidate_id from roster_ids)
),
committees as (
    select scope, cycle, spender_id as committee_id,
        last(spender_name order by position) as committee_name,
        coalesce(sum(cents) filter (direction = 'S'), 0) as support,
        coalesce(sum(cents) filter (direction = 'O'), 0) as oppose,
        min(position) as first_row
    from scoped
    group by scope, cycle, spender_id
)
select scope, cycle,
    row_number() over (
        partition by scope, cycle order by support + oppose desc, first_row
    ) as rank,
    committee_id, committee_name, support::bigint as support, oppose::bigint as oppose,
    (support + oppose)::bigint as total
from committees
qualify rank <= 10
order by scope, cycle, rank
