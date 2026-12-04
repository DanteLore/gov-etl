-- lake.dfe_school_planning_areas: each school's primary and secondary planning areas in each SCAP year, from
-- lake.dfe_school_capacity (as reported in the latest release's school file), with the planning area names from the
-- forecasts of the same survey or, if that survey has no planning-area forecasts (2009/10-2011/12, 2019/20) or the
-- code isn't in them, the nearest later survey that has the code. Planning areas are the LA's own, and can be
-- redrawn between years.
insert into lake.dfe_school_planning_areas
with names as (
    select area_code, forecast_made_survey_year as survey_year, max(area_name) as area_name
    from lake.dfe_school_capacity_forecasts
    where area_type = 'planning_area'
    group by 1, 2
),
codes as (
    select distinct scap_year_end, code
    from lake.dfe_school_capacity
    cross join unnest(array[primary_planning_area_code, secondary_planning_area_code]) as t(code)
    where code is not null
),
named as (
    select c.scap_year_end, c.code, min_by(n.area_name, n.survey_year) as area_name,
           min(n.survey_year) as name_from_survey_year
    from codes c
    join names n on n.area_code = c.code and n.survey_year >= c.scap_year_end
    group by 1, 2
)
select
    s.scap_year, s.scap_year_end, s.urn, s.laestab, s.school_name, s.old_la_code, s.la_name, s.education_phase,
    s.school_phase,
    s.primary_planning_area_code,
    p.area_name as primary_planning_area_name,
    p.name_from_survey_year as primary_name_from_survey_year,
    s.secondary_planning_area_code,
    sc.area_name as secondary_planning_area_name,
    sc.name_from_survey_year as secondary_name_from_survey_year
from lake.dfe_school_capacity s
left join named p on p.scap_year_end = s.scap_year_end and p.code = s.primary_planning_area_code
left join named sc on sc.scap_year_end = s.scap_year_end and sc.code = s.secondary_planning_area_code
