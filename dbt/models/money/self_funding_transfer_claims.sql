-- Each person's corrected transfers per cycle (methodology §8 item 25), and the claim each
-- nonzero pair makes on the person's kept candidate ID. In an API cycle a person with no
-- corrected row corrects to zero; any other cycle without a row is left as filed.
with transfer_cycles as (
    select distinct cycle from {{ source('gold', 'corrected_money') }}
    where transfers_from_cents is not null
),
tracked as (
    select person_key, roster_position
    from {{ source('store', 'people') }}
    where roster_position is not null
)
select tracked.person_key, tracked.roster_position, transfer_cycles.cycle,
    case
        when corrected.transfers_from_cents is not null then corrected.transfers_from_cents
        when transfer_cycles.cycle in ({{ var('api_cycles') | join(', ') }}) then 0
    end as from_cents,
    case
        when corrected.transfers_from_cents is not null then coalesce(corrected.transfers_to_cents, 0)
        when transfer_cycles.cycle in ({{ var('api_cycles') | join(', ') }}) then 0
    end as to_cents,
    kept.kept_id,
    exists (
        select 1
        from {{ source('store', 'person_candidate_ids') }} as ids
        join {{ source('store', 'counted_summaries') }} as weball using (candidate_id)
        where ids.person_key = tracked.person_key and weball.cycle = transfer_cycles.cycle
    ) as has_weball_row
from tracked
cross join transfer_cycles
left join {{ source('gold', 'corrected_money') }} as corrected
    on corrected.person_key = tracked.person_key and corrected.cycle = transfer_cycles.cycle
left join {{ ref('kept_ids') }} as kept
    on kept.person_key = tracked.person_key and kept.cycle = transfer_cycles.cycle
