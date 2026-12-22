-- lake.nomis_census_commute_flows: Census 2021 home to workplace flows (ODWP01EW), one row per home area, workplace
-- area and place-of-work category, at output area, MSOA and local authority level, with the name, local authority
-- and town of both ends (lake.census_areas) and flags for living and working in the same area, town or authority.
--
-- People working at or from home, or with no fixed place, are published as a flow to their own area, so the flags are
-- true for them too: add works_at_workplace to leave them out.
insert into lake.nomis_census_commute_flows
select f.home_code, f.home_name, h.la_code as home_la_code, h.la_name as home_la_name,
       h.town_code as home_town_code, h.town_name as home_town_name,
       f.workplace_code, f.workplace_name, w.la_code as workplace_la_code, w.la_name as workplace_la_name,
       w.town_code as workplace_town_code, w.town_name as workplace_town_name,
       case when f.place_of_work_code = -8 then null
            when f.workplace_code = '999999999' then 'Outside the UK'
            when f.workplace_code = '888888888' then 'Offshore'
            when substr(f.workplace_code, 1, 1) = 'E' then 'England'
            when substr(f.workplace_code, 1, 1) = 'W' then 'Wales'
            when substr(f.workplace_code, 1, 1) = 'S' then 'Scotland'
            when substr(f.workplace_code, 1, 1) = 'N' then 'Northern Ireland' end as workplace_country,
       case f.place_of_work_code when -8 then 'not_in_employment' when 1 then 'home_or_no_fixed_place'
            when 2 then 'offshore_or_abroad' when 3 then 'workplace' end as place_of_work,
       f.place_of_work_code <> -8 as in_employment,
       f.place_of_work_code = 3 as works_at_workplace,
       f.home_code = f.workplace_code as same_area,
       if(f.geography_level <> 'ltla', coalesce(h.town_code = w.town_code, false)) as same_town,
       coalesce(h.la_code = w.la_code, false) as same_local_authority,
       f."count" as people,
       f.geography_level
from incoming.nomis_census_commute_flows f
left join lake.census_areas h on h.geography_level = f.geography_level and h.area_code = f.home_code
left join lake.census_areas w on w.geography_level = f.geography_level and w.area_code = f.workplace_code
