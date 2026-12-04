-- lake.dfe_school_capacity: one row per school and SCAP year (the May survey; academic year e.g. 2024/25 = May
-- 2025), every state-funded mainstream school in England, 2009/10 onwards, from the latest EES release's
-- school-level file (incoming.dfe_school_capacity_school), which carries the whole back series.
--
-- net_capacity is the school's net capacity assessment (school_places as published); primary/secondary capacity
-- split it for all-through and middle schools. A few LAESTABs have two rows in a year (split sites or a school
-- reported in two planning areas); rows_for_laestab says so. Codes in numeric columns become nulls and are kept in
-- suppression_codes ('x' not available, 'z' not applicable, 'c' confidential).
insert into lake.dfe_school_capacity
with src as (
    select *
    from incoming.dfe_school_capacity_school
    where release = (select max(release) from incoming.dfe_school_capacity_school where release like 'ees-%')
),
typed as (
    select
        s.*,
        cast(substr(time_period, 1, 4) as integer) + 1 as scap_year_end,
        map_filter(map(
            array['school_places', 'pupils_on_roll', 'primary_capacity', 'secondary_capacity', 'pupils_over_capacity',
                  'percent_pupils_over_capacity', 'unfilled_places', 'percent_unfilled_places'],
            array[if(not regexp_like(school_places, '^-?[0-9.]+$'), school_places),
                  if(not regexp_like(pupils_on_roll, '^-?[0-9.]+$'), pupils_on_roll),
                  if(not regexp_like(primary_capacity, '^-?[0-9.]+$'), primary_capacity),
                  if(not regexp_like(secondary_capacity, '^-?[0-9.]+$'), secondary_capacity),
                  if(not regexp_like(pupils_over_capacity, '^-?[0-9.]+$'), pupils_over_capacity),
                  if(not regexp_like(percent_pupils_over_capacity, '^-?[0-9.]+$'), percent_pupils_over_capacity),
                  if(not regexp_like(unfilled_places, '^-?[0-9.]+$'), unfilled_places),
                  if(not regexp_like(percent_unfilled_places, '^-?[0-9.]+$'), percent_unfilled_places)]),
            (k, v) -> v is not null) as suppression_codes
    from src s
)
select
    concat(substr(time_period, 1, 4), '/', substr(time_period, 5, 2)) as scap_year,
    scap_year_end,
    school_urn as urn,
    school_laestab as laestab,
    school_name,
    old_la_code,
    new_la_code,
    la_name,
    region_code,
    region_name,
    education_phase,
    school_phase,
    cast(try_cast(school_places as double) as integer) as net_capacity,
    cast(try_cast(primary_capacity as double) as integer) as primary_capacity,
    cast(try_cast(secondary_capacity as double) as integer) as secondary_capacity,
    cast(try_cast(pupils_on_roll as double) as integer) as pupils_on_roll,
    cast(try_cast(unfilled_places as double) as integer) as unfilled_places,
    try_cast(percent_unfilled_places as double) as percent_unfilled_places,
    cast(try_cast(pupils_over_capacity as double) as integer) as pupils_over_capacity,
    try_cast(percent_pupils_over_capacity as double) as percent_pupils_over_capacity,
    nullif(nullif(primary_planning_area_code, 'z'), '') as primary_planning_area_code,
    nullif(nullif(secondary_planning_area_code, 'z'), '') as secondary_planning_area_code,
    cast(count(*) over (partition by time_period, school_laestab) as integer) as rows_for_laestab,
    suppression_codes,
    release
from typed
