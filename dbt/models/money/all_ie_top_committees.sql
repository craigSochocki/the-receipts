-- Each tracked person's five largest outside spenders (support + oppose) across their IDs and
-- cycles. A committee keeps the name it used where it spent the most on one candidate ID and
-- cycle (the first, on a tie; blank where it never spent more than zero); ties in the ranking
-- keep the order the committees first appear in the files.
with groups as (
    select candidate_id, cycle, spender_id, spender_name,
        coalesce(sum(cents) filter (direction = 'S'), 0) as support,
        coalesce(sum(cents) filter (direction = 'O'), 0) as oppose,
        count(*) as rows,
        min(position) as first_row,
        min(min(position)) over (partition by candidate_id, cycle) as first_row_of_candidate
    from {{ ref('all_ie_rows') }}
    group by candidate_id, cycle, spender_id, spender_name
),
combined as (
    select ids.person_key, groups.spender_id as committee_id,
        coalesce(first(groups.spender_name order by groups.support + groups.oppose desc,
            groups.first_row_of_candidate, groups.first_row)
            filter (groups.support + groups.oppose > 0), '') as committee_name,
        sum(groups.support) as support, sum(groups.oppose) as oppose, sum(groups.rows) as rows,
        min((groups.first_row_of_candidate, groups.first_row)) as first_seen
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    join groups using (candidate_id)
    where people.roster_position is not null
    group by ids.person_key, groups.spender_id
)
select person_key,
    row_number() over (
        partition by person_key order by support + oppose desc, first_seen
    ) - 1 as entry,
    committee_id, committee_name, support::bigint as support, oppose::bigint as oppose,
    (support + oppose)::bigint as total, rows
from combined
qualify entry < 5
