-- Each tracked person's career accepted money, in cents, with the notes the dataset carries.
with tracked as (
    select person_key, full_name, roster_position
    from {{ source('store', 'people') }}
    where roster_position is not null
),
on_file as (
    select candidate_id from {{ ref('candidates_on_file') }}
),
ids as (
    select person_key,
        string_agg(candidate_id, ';' order by position) as fec_candidate_ids,
        bool_or(candidate_id in (select candidate_id from on_file)) as any_on_file
    from {{ source('store', 'person_candidate_ids') }}
    where person_key in (select person_key from tracked)
    group by person_key
),
shared as (
    select mine.person_key, list_sort(list_distinct(list(theirs.person_key))) as others
    from {{ source('store', 'person_candidate_ids') }} as mine
    join {{ source('store', 'person_candidate_ids') }} as theirs
        on theirs.candidate_id = mine.candidate_id and theirs.person_key != mine.person_key
    where mine.person_key in (select person_key from tracked)
        and theirs.person_key in (select person_key from tracked)
    group by mine.person_key
),
career as (
    select person_key,
        sum(individual) as individual,
        sum(aipac_pac_direct) as aipac_pac_direct,
        sum(aipac_earmark_transmitted) as aipac_earmark_transmitted,
        sum(corporate_pac) as corporate_pac,
        sum(corporate_earmark_transmitted) as corporate_earmark_transmitted
    from {{ ref('accepted_money_per_cycle') }}
    group by person_key
),
money as (
    select tracked.person_key, tracked.full_name, tracked.roster_position,
        coalesce(ids.fec_candidate_ids, '') as fec_candidate_ids,
        ids.person_key is not null as has_ids,
        coalesce(ids.any_on_file, false) as any_on_file,
        shared.others,
        coalesce(career.individual, 0)::bigint as individual,
        coalesce(career.aipac_pac_direct, 0)::bigint as aipac_pac_direct,
        coalesce(career.aipac_earmark_transmitted, 0)::bigint as aipac_earmark_transmitted,
        coalesce(career.corporate_pac, 0)::bigint as corporate_pac,
        coalesce(career.corporate_earmark_transmitted, 0)::bigint as corporate_earmark_transmitted
    from tracked
    left join ids using (person_key)
    left join shared using (person_key)
    left join career using (person_key)
)
select person_key, full_name, fec_candidate_ids,
    individual as individual_contribution_total_career,
    aipac_pac_direct as aipac_pac_direct_career,
    aipac_earmark_transmitted as aipac_earmark_transmitted_career,
    corporate_pac as corporate_pac_career,
    corporate_earmark_transmitted as corporate_earmark_transmitted_career,
    concat_ws(' | ',
        case
            when not has_ids then 'no FEC candidate IDs in roster'
            when not any_on_file then 'no FEC activity found'
            when individual = 0 and aipac_pac_direct = 0 and corporate_pac = 0
                then 'FEC activity found; all totals zero'
        end,
        case when others is not null
            then 'duplicate roster entry: FEC ID shared with ' || array_to_string(others, ', ') end,
        case when aipac_pac_direct < 0
            then 'net-negative AIPAC total (voids exceed direct contributions)' end
    ) as data_notes
from money
order by roster_position
