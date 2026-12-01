-- A nonzero corrected transfer pair needs a weball row to sit on and a kept ID, and two people
-- sharing an ID may both claim it only if they agree.
with claims as (
    select * from {{ ref('self_funding_transfer_claims') }}
    where from_cents != 0 or to_cents != 0
)
select person_key, cycle, 'no kept ID' as problem from claims where kept_id is null
union all
select kept_id, cycle, 'conflicting claims' from claims
group by kept_id, cycle having count(distinct (from_cents, to_cents)) > 1
union all
select person_key, cycle, 'no weball row' from claims where not has_weball_row
