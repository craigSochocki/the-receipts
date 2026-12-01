-- Counted committee money per roster candidate ID and career cycle, by class, in cents: the
-- other-committee classes and their earmarked parts, WinRed conduit money inside them, and
-- the AIPAC and corporate amounts (which count as FEC activity but are not other committees).
{% set classes = var('other_committee_classes') %}
select candidate_id, cycle,
    {% for class in classes %}
    coalesce(sum(amount_cents) filter (committee_class = '{{ class }}'), 0) as {{ class }},
    coalesce(sum(earmark_cents) filter (committee_class = '{{ class }}'), 0) as earmark_{{ class }},
    {% endfor %}
    coalesce(sum(amount_cents) filter (
        kind = 'winred_conduit' and committee_class not in ('aipac', 'corporate')
    ), 0) as winred_included,
    coalesce(sum(amount_cents) filter (committee_class = 'aipac'), 0) as aipac,
    coalesce(sum(amount_cents) filter (committee_class = 'corporate'), 0) as corporate
from {{ ref('committee_money_by_class') }}
where cycle in ({{ var('career_cycles') | join(', ') }})
    and candidate_id in (
        select ids.candidate_id
        from {{ source('store', 'person_candidate_ids') }} as ids
        join {{ source('store', 'people') }} as people using (person_key)
        where people.roster_position is not null
    )
group by candidate_id, cycle
