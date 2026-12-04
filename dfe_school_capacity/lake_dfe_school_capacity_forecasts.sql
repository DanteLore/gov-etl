-- lake.dfe_school_capacity_forecasts: LA pupil forecasts from the SCAP survey, every vintage, one row per area
-- (planning area or LA) x phase x forecast vintage x year forecast x NC year group, from
-- incoming.dfe_school_capacity_forecasts.
--
-- Vintages: surveys of May 2013-2018 (gov.uk; planning areas, year groups R-13, no totals) and May 2019, 2021-2025
-- (EES; planning areas and LAs, with primary/secondary/overall totals). No survey in 2020. A vintage's first year is
-- the actual (pupils on roll that year); the rest are the LA's forecasts.
--
-- actual_pupils: the outturn for the year forecast, i.e. the 'actual' row for the same area code and year group in
-- the vintage made that year. Null when there is no such vintage (2019/20, future years) or the area code changed.
--
-- Not published: EES 'z' (beyond the forecast horizon or not applicable) and blank cells are left out. In the gov.uk
-- files, years beyond the horizon are filled with 0 for every area (left out: a year forecast whose national total is
-- 0), and year groups of the other phase are 0 or blank (left out: rows of a phase whose actual year is 0 for the
-- planning area). Other codes become a null with the code in suppression_code.
insert into lake.dfe_school_capacity_forecasts
with f as (
    select
        release, source_file, survey_year,
        if(geographic_level = 'Planning area', 'planning_area', 'la') as area_type,
        if(geographic_level = 'Planning area', planning_area_code, old_la_code) as area_code,
        if(geographic_level = 'Planning area', planning_area_name, la_name) as area_name,
        old_la_code, la_name,
        case when nc_year_group = 'Reception' then 'R'
             when regexp_like(nc_year_group, '^Year [0-9]+$') then cast(cast(regexp_extract(nc_year_group, '[0-9]+') as integer) as varchar)
             else nc_year_group end as nc_year_group,
        education_phase,
        time_period,
        concat(cast(survey_year - 1 as varchar), substr(cast(survey_year as varchar), 3, 2)) = time_period as is_actual,
        try_cast(pupils as double) as pupils,
        if(not regexp_like(pupils, '^-?[0-9.]+$') and pupils <> '', pupils) as code,
        try_cast(forecast_hdc_places as double) as hdc,
        try_cast(forecast_hif_places as double) as hif
    from incoming.dfe_school_capacity_forecasts
    where geographic_level in ('Planning area', 'Local authority')
),
phased as (
    select f.*,
           coalesce(education_phase, if(nc_year_group in ('R', '1', '2', '3', '4', '5', '6'), 'Primary', 'Secondary')) as phase
    from f
),
horizon as (  -- gov.uk: years forecast, by vintage and phase (zero nationally = not forecast)
    select survey_year, phase, time_period
    from phased where release like 'govuk-%'
    group by 1, 2, 3 having sum(pupils) > 0
),
area_phase as (  -- gov.uk: phases a planning area actually covers
    select survey_year, area_code, phase
    from phased where release like 'govuk-%' and is_actual
    group by 1, 2, 3 having sum(pupils) > 0
),
kept as (
    select p.*
    from phased p
    left join horizon h on h.survey_year = p.survey_year and h.phase = p.phase and h.time_period = p.time_period
    left join area_phase a on a.survey_year = p.survey_year and a.area_code = p.area_code and a.phase = p.phase
    where (p.pupils is not null or (p.code is not null and p.code <> 'z'))
      and (p.release like 'ees-%' or (h.survey_year is not null and a.survey_year is not null))
),
actuals as (
    select survey_year, area_type, area_code, phase, nc_year_group, area_name, pupils
    from kept where is_actual
)
select
    k.survey_year as forecast_made_survey_year,
    concat(cast(k.survey_year - 1 as varchar), '/', substr(cast(k.survey_year as varchar), 3, 2)) as forecast_made_academic_year,
    concat(substr(k.time_period, 1, 4), '/', substr(k.time_period, 5, 2)) as forecast_for_year,
    cast(substr(k.time_period, 1, 4) as integer) + 1 as forecast_for_year_end,
    cast(substr(k.time_period, 1, 4) as integer) + 1 - k.survey_year as years_ahead,
    k.is_actual,
    k.area_type,
    k.area_code,
    k.area_name,
    k.old_la_code,
    k.la_name,
    k.phase as education_phase,
    k.nc_year_group,
    case when k.nc_year_group = 'R' then 0 when regexp_like(k.nc_year_group, '^[0-9]+$') then cast(k.nc_year_group as integer)
         when k.nc_year_group = 'Primary total' then 50 when k.nc_year_group = 'Secondary total' then 51 else 52 end as nc_year_group_order,
    if(regexp_like(k.nc_year_group, '^([0-9]+|R)$'),
       cast(substr(k.time_period, 1, 4) as integer) - if(k.nc_year_group = 'R', 0, cast(k.nc_year_group as integer))) as cohort_reception_entry_year,
    cast(k.pupils as integer) as pupils,
    k.code as suppression_code,
    cast(k.hdc as integer) as forecast_hdc_places,
    cast(k.hif as integer) as forecast_hif_places,
    cast(a.pupils as integer) as actual_pupils,
    a.area_name as actual_area_name,
    k.release,
    k.source_file
from kept k
left join actuals a
  on a.survey_year = cast(substr(k.time_period, 1, 4) as integer) + 1
 and a.area_type = k.area_type and a.area_code = k.area_code and a.phase = k.phase and a.nc_year_group = k.nc_year_group
