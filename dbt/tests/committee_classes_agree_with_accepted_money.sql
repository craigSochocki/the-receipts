-- The class breakdown the other-committee models read and the accepted money must agree on
-- corporate and AIPAC money, earmarks included, for every candidate ID and cycle.
with by_class as (
    select candidate_id, cycle,
        coalesce(sum(amount_cents) filter (committee_class = 'aipac'), 0) as aipac_pac_direct,
        coalesce(sum(earmark_cents) filter (committee_class = 'aipac'), 0) as aipac_earmark_transmitted,
        coalesce(sum(amount_cents) filter (committee_class = 'corporate'), 0) as corporate_pac,
        coalesce(sum(earmark_cents) filter (committee_class = 'corporate'), 0)
            as corporate_earmark_transmitted
    from {{ ref('committee_money_by_class') }}
    group by candidate_id, cycle
),
accepted as (
    select candidate_id, cycle, aipac_pac_direct, aipac_earmark_transmitted, corporate_pac,
        corporate_earmark_transmitted
    from {{ ref('accepted_money') }}
)
select coalesce(by_class.candidate_id, accepted.candidate_id) as candidate_id,
    coalesce(by_class.cycle, accepted.cycle) as cycle
from by_class
full join accepted using (candidate_id, cycle)
where coalesce(by_class.aipac_pac_direct, 0) != coalesce(accepted.aipac_pac_direct, 0)
    or coalesce(by_class.aipac_earmark_transmitted, 0) != coalesce(accepted.aipac_earmark_transmitted, 0)
    or coalesce(by_class.corporate_pac, 0) != coalesce(accepted.corporate_pac, 0)
    or coalesce(by_class.corporate_earmark_transmitted, 0)
        != coalesce(accepted.corporate_earmark_transmitted, 0)
