-- Each tracked person's career money from the listed pro-Israel PACs, in cents; null, not
-- zero, for a person with no FEC candidate ID.
select people.person_key,
    {% for column in ['pro_israel_pac', 'pro_israel_ie_support', 'pro_israel_opp_credit'] %}
    case when exists (
        select 1 from {{ source('store', 'person_candidate_ids') }} as ids
        where ids.person_key = people.person_key
    ) then coalesce(sum(cycles.{{ column }}), 0) end::bigint as {{ column }}_career
        {{- ',' if not loop.last }}
    {% endfor %}
from {{ source('store', 'people') }} as people
left join {{ ref('pro_israel_per_cycle') }} as cycles using (person_key)
where people.roster_position is not null
group by people.person_key, people.roster_position
order by people.roster_position
