-- Each tracked person's other-committee money, career cycle by cycle and ID by ID in roster
-- order, in cents; a row with no money and no earmarked money in any class is left out.
{% set classes = var('other_committee_classes') %}
select ids.person_key,
    row_number() over (partition by ids.person_key order by money.cycle, ids.position) - 1
        as entry,
    money.cycle, money.candidate_id,
    {% for class in classes %}money.{{ class }}, {% endfor %}
    money.winred_included,
    {% for class in classes %}
    nullif(money.earmark_{{ class }}, 0) as earmark_{{ class }}{{ ',' if not loop.last }}
    {% endfor %}
from {{ source('store', 'person_candidate_ids') }} as ids
join {{ source('store', 'people') }} as people using (person_key)
join {{ ref('other_committees_candidate_cycles') }} as money using (candidate_id)
where people.roster_position is not null
    and ({% for class in classes %}money.{{ class }} != 0 or money.earmark_{{ class }} != 0
        {{ 'or ' if not loop.last }}{% endfor %})
