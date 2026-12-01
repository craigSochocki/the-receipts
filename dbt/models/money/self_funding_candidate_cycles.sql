-- weball per roster candidate ID and cycle (each double-counted summary counted once), with the
-- corrected transfers: a nonzero claim on the ID wins; otherwise the person's target ID (the kept
-- ID where it filed, else the first ID that did) carries the corrected pair and the others zero.
with roster_ids as (
    select distinct ids.candidate_id
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('store', 'people') }} as people using (person_key)
    where people.roster_position is not null
),
weball as (
    select candidate_id, cycle, coverage_end,
        total_receipts_cents as total_receipts,
        transfers_from_authorized_cents as transfers_from_auth,
        total_disbursements_cents as total_disbursements,
        transfers_to_authorized_cents as transfers_to_auth,
        cash_end_cents as cash_on_hand,
        candidate_contributions_cents as candidate_contributions,
        candidate_loans_cents as candidate_loans,
        candidate_loan_repayments_cents + other_loan_repayments_cents as loan_repayments,
        debts_owed_by_cents as debts_owed_by
    from {{ source('store', 'counted_summaries') }}
    where candidate_id in (select candidate_id from roster_ids)
),
corrected as (
    select * from {{ ref('self_funding_transfer_claims') }} where from_cents is not null
),
claims as (
    select kept_id as candidate_id, cycle, any_value(from_cents) as from_cents,
        any_value(to_cents) as to_cents
    from corrected
    where from_cents != 0 or to_cents != 0
    group by kept_id, cycle
),
present as (
    select corrected.person_key, corrected.roster_position, corrected.cycle,
        corrected.from_cents, corrected.to_cents, corrected.kept_id,
        ids.candidate_id, ids.position
    from corrected
    join {{ source('store', 'person_candidate_ids') }} as ids using (person_key)
    join weball on weball.candidate_id = ids.candidate_id and weball.cycle = corrected.cycle
),
targets as (
    select person_key, cycle,
        coalesce(max(candidate_id) filter (candidate_id = kept_id), min_by(candidate_id, position))
            as target_id
    from present
    group by person_key, cycle
),
substituted as (
    select present.candidate_id, present.cycle,
        case
            when claims.candidate_id is not null then claims.from_cents
            when present.candidate_id = targets.target_id then present.from_cents
            else 0
        end as transfers_from_auth,
        case
            when claims.candidate_id is not null then claims.to_cents
            when present.candidate_id = targets.target_id then present.to_cents
            else 0
        end as transfers_to_auth
    from present
    join targets using (person_key, cycle)
    left join claims using (candidate_id, cycle)
    qualify row_number() over (
        partition by present.candidate_id, present.cycle order by present.roster_position desc
    ) = 1
)
select weball.candidate_id, weball.cycle, weball.coverage_end,
    weball.total_receipts,
    coalesce(substituted.transfers_from_auth, weball.transfers_from_auth) as transfers_from_auth,
    weball.total_disbursements,
    coalesce(substituted.transfers_to_auth, weball.transfers_to_auth) as transfers_to_auth,
    weball.cash_on_hand, weball.candidate_contributions, weball.candidate_loans,
    weball.loan_repayments, weball.debts_owed_by
from weball
left join substituted using (candidate_id, cycle)
