-- Opposition credit, race by race, for every spender in gold.resolved_spending (methodology:
-- the UDP race rule). A race is a cycle, office, state, district and election phase. Where the
-- spender backed exactly one candidate in a race and spent more than zero opposing, the
-- opposition is credited to that candidate, less anything spent against them (by ID, or by
-- name on a row with no ID). A backed ID belongs to the first person in roster order who
-- lists it; otherwise the credit is marked as off the roster.
with races as (
    select spender_id, cycle, office, office_state as state, office_district as district,
        election_type,
        list_distinct(list(candidate_id) filter (direction = 'S' and candidate_id != ''))
            as backed,
        coalesce(sum(cents) filter (direction = 'O'), 0) as oppose_total
    from {{ source('gold', 'resolved_spending') }}
    group by spender_id, cycle, office, office_state, office_district, election_type
),
credited as (
    select *, backed[1] as backed_id from races where oppose_total > 0 and len(backed) = 1
),
backed_names as (
    select credited.spender_id, credited.cycle, credited.office, credited.state,
        credited.district, credited.election_type,
        last(spending.candidate_name order by spending.row_order) as backed_name
    from credited
    join {{ source('gold', 'resolved_spending') }} as spending
        on spending.spender_id = credited.spender_id and spending.cycle = credited.cycle
        and spending.office = credited.office and spending.office_state = credited.state
        and spending.office_district = credited.district
        and spending.election_type = credited.election_type
        and spending.direction = 'S' and spending.candidate_id = credited.backed_id
    group by all
),
against_backed as (
    select credited.spender_id, credited.cycle, credited.office, credited.state,
        credited.district, credited.election_type, sum(spending.cents) as cents
    from credited
    join backed_names using (spender_id, cycle, office, state, district, election_type)
    join {{ source('gold', 'resolved_spending') }} as spending
        on spending.spender_id = credited.spender_id and spending.cycle = credited.cycle
        and spending.office = credited.office and spending.office_state = credited.state
        and spending.office_district = credited.district
        and spending.election_type = credited.election_type
        and spending.direction = 'O'
        and (spending.candidate_id = credited.backed_id or (spending.candidate_id = ''
            and upper(spending.candidate_name) = upper(backed_names.backed_name)))
    group by all
),
owners as (
    select ids.candidate_id, min_by(ids.person_key, people.roster_position) as person_key
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    where people.roster_position is not null
    group by ids.candidate_id
)
select credited.spender_id, credited.cycle, credited.office, credited.state, credited.district,
    credited.election_type, credited.backed_id, owners.person_key,
    coalesce(owners.person_key, '__nonroster__' || credited.backed_id) as credited_to,
    backed_names.backed_name,
    (credited.oppose_total - coalesce(against_backed.cents, 0))::bigint as credit
from credited
join backed_names using (spender_id, cycle, office, state, district, election_type)
left join against_backed using (spender_id, cycle, office, state, district, election_type)
left join owners on owners.candidate_id = credited.backed_id
