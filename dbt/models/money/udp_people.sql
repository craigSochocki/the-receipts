-- Each tracked person's career UDP support, in cents, with the note the dataset carries.
with tracked as (
    select person_key, full_name, roster_position
    from {{ source('store', 'people') }}
    where roster_position is not null
),
ids as (
    select person_key, string_agg(candidate_id, ';' order by position) as fec_candidate_ids,
        count(*) as id_count
    from {{ source('store', 'person_candidate_ids') }}
    group by person_key
),
opposed as (
    select ids.person_key, sum(spending.cents) as cents
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('gold', 'resolved_spending') }} as spending using (candidate_id)
    where spending.spender_id = '{{ var("udp_id") }}' and spending.direction = 'O'
    group by ids.person_key
),
entries as (
    select person_key,
        sum(udp_ie_support) as total,
        string_agg(cycle || ': $' || format('{:,.2f}', udp_ie_support::double / 100), '; '
            order by entry) as by_cycle,
        string_agg(
            case when attributed_cents != 0 then
                ' Includes $' || format('{:,.2f}', attributed_cents::double / 100) || ' of '
                || cycle || ' support identified by candidate name/state/district; the FEC'
                || ' file left cand_id blank for those rows.'
            end, '' order by entry) as attributed
    from {{ ref('udp_per_cycle') }}
    group by person_key
)
select tracked.person_key, tracked.full_name,
    coalesce(ids.fec_candidate_ids, '') as fec_candidate_ids,
    coalesce(entries.total, 0)::bigint as udp_ie_support_career,
    case
        when ids.person_key is null
            then 'No FEC candidate ID on file; not searchable in IE data.'
        else
            case when coalesce(entries.total, 0) != 0
                then 'UDP support by cycle ({{ var("current_cycle") }} partial) — '
                    || entries.by_cycle || '.'
                else 'No UDP support spending found in {{ var("ie_cycles") | join("/") }} IE files.'
            end
            || case when ids.id_count > 1 then ' Summed across ' || ids.id_count || ' candidate IDs.' else '' end
            || coalesce(entries.attributed, '')
            || case when coalesce(opposed.cents, 0) != 0
                then ' UDP also spent $' || format('{:,.2f}', opposed.cents::double / 100)
                    || ' opposing this person (excluded from support total).'
                else '' end
    end as data_notes
from tracked
left join ids using (person_key)
left join entries using (person_key)
left join opposed using (person_key)
order by tracked.roster_position
