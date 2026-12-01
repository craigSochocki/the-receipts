-- Each tracked person's money from the listed pro-Israel PACs per cycle, in cents: direct
-- contributions (the corrected figure in the API cycles), supporting outside spending, and
-- opposition credited by the UDP race rule. Cycles with nothing are left out.
{% set listed = var('pro_israel_committees') %}
with tracked as (
    select person_key from {{ source('store', 'people') }} where roster_position is not null
),
direct as (
    select ids.person_key, money.cycle, sum(money.amount_cents) as cents
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ ref('counted_committee_money') }} as money using (candidate_id)
    where money.committee_id in ('{{ listed | join("', '") }}')
    group by all
),
support as (
    select ids.person_key, spending.cycle, sum(spending.cents) as cents
    from {{ source('store', 'person_candidate_ids') }} as ids
    join {{ source('gold', 'resolved_spending') }} as spending using (candidate_id)
    where spending.spender_id in ('{{ listed | join("', '") }}') and spending.direction = 'S'
    group by all
),
credit as (
    select person_key, cycle, sum(credit) as cents
    from {{ ref('spending_credits') }}
    where spender_id in ('{{ listed | join("', '") }}') and person_key is not null
    group by all
),
filed as (
    select tracked.person_key, cycles.cycle,
        coalesce(direct.cents, 0) as pro_israel_pac,
        coalesce(support.cents, 0) as pro_israel_ie_support,
        coalesce(credit.cents, 0) as pro_israel_opp_credit
    from tracked
    join (
        select person_key, cycle from direct
        union select person_key, cycle from support
        union select person_key, cycle from credit
    ) as cycles using (person_key)
    left join direct using (person_key, cycle)
    left join support using (person_key, cycle)
    left join credit using (person_key, cycle)
),
corrected as (
    select tracked.person_key, api.cycle, coalesce(money.pro_israel_cents, 0) as cents
    from tracked
    cross join (select unnest([{{ var('api_cycles') | join(', ') }}]) as cycle) as api
    left join {{ source('gold', 'corrected_money') }} as money
        on money.person_key = tracked.person_key and money.cycle = api.cycle
),
cycles as (
    select coalesce(filed.person_key, corrected.person_key) as person_key,
        coalesce(filed.cycle, corrected.cycle) as cycle,
        coalesce(corrected.cents, filed.pro_israel_pac) as pro_israel_pac,
        coalesce(filed.pro_israel_ie_support, 0) as pro_israel_ie_support,
        coalesce(filed.pro_israel_opp_credit, 0) as pro_israel_opp_credit
    from filed
    full join corrected using (person_key, cycle)
    where filed.person_key is not null or corrected.cents != 0
)
select person_key,
    row_number() over (partition by person_key order by cycle) - 1 as entry,
    cycle, pro_israel_pac::bigint as pro_israel_pac,
    pro_israel_ie_support::bigint as pro_israel_ie_support,
    pro_israel_opp_credit::bigint as pro_israel_opp_credit
from cycles
where pro_israel_pac != 0 or pro_israel_ie_support != 0 or pro_israel_opp_credit != 0
