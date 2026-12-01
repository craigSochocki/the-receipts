-- Each tracked person's weball rows, career cycle by cycle and ID by ID in roster order, in
-- cents; a row whose figures are all zero is left out. debts_owed_to is not in weball.
select ids.person_key,
    row_number() over (
        partition by ids.person_key order by finances.cycle, ids.position
    ) - 1 as entry,
    finances.cycle, finances.candidate_id,
    finances.candidate_contributions, finances.candidate_loans, finances.loan_repayments,
    finances.debts_owed_by, null::bigint as debts_owed_to,
    finances.total_receipts, finances.total_disbursements, finances.cash_on_hand,
    finances.transfers_from_auth, finances.transfers_to_auth,
    finances.coverage_end as coverage_end_date
from {{ source('store', 'person_candidate_ids') }} as ids
join {{ source('store', 'people') }} as people using (person_key)
join {{ ref('self_funding_candidate_cycles') }} as finances using (candidate_id)
where people.roster_position is not null
    and finances.cycle in ({{ var('career_cycles') | join(', ') }})
    and (finances.candidate_contributions != 0 or finances.candidate_loans != 0
        or finances.loan_repayments != 0 or finances.debts_owed_by != 0
        or finances.total_receipts != 0 or finances.total_disbursements != 0
        or finances.cash_on_hand != 0 or finances.transfers_from_auth != 0
        or finances.transfers_to_auth != 0)
