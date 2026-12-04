-- lake.ons_births: live births by mother's usual area of residence, England and Wales, one row per area x period
-- (x boundary vintage), from incoming.ons_births.
--
-- period_type 'mid_year': 1 July to 30 June (ONS user-requested data): LSOA 2011 boundaries 2000/01 to 2022/23,
--   LSOA 2021 boundaries 2021/22 onwards, MSOA 2021 boundaries 2001/02 to 2020/21, LA 1992/93 to 2020/21. These
--   exclude births where the mother's age wasn't recorded.
-- period_type 'calendar_year': January to December (Nomis NM_206_1), all births: LSOA and MSOA on 2011 boundaries
--   2013-2022, on 2021 boundaries 2023 onwards, LA (April 2023) 2013 onwards.
--
-- Bridged rows (is_bridged): LSOA 2021 figures for periods published only on 2011 LSOAs, summed from the 2011 LSOAs
-- for each 2021 LSOA whose 2011 LSOAs lie wholly within it (unchanged or merged in
-- incoming.ons_census_area_lookup_2011_2021: no split, no irregular change). Other 2021 LSOAs have no bridged row.
--
-- reception_entry_year: the September most of the period's births start Reception. Children start in the
-- September after they turn 4, so the Reception class entering in September S was born 1 September (S - 5) to
-- 31 August (S - 4). Mid-year period ending 30 June Y: births 1 September (Y - 1) to 30 June Y (10 of the 12 months)
-- enter in September Y + 4; July and August births a year earlier. Calendar year Y: births January to August Y
-- (8 of 12 months) enter in September Y + 4, September to December births a year later.
-- reception_entry_year_months says how many of the period's months that is.
--
-- la_code: as published where the source gives one (the ad hoc LSOA files: the LA codes current when published;
-- 1391's LAs: 2021 codes). Where it doesn't (MSOA files, Nomis small areas), 2021 LSOAs/MSOAs take the April 2023
-- LAD from incoming.ons_population_estimates_syoa and 2011 LSOAs/MSOAs the 2022 LAD from the 2011-2021 lookup.
insert into lake.ons_births
with counts as (
    select source, published, period_type, period_end_year, area_type, cast(boundary_vintage as integer) as boundary_vintage,
           area_code,
           max(area_name) as area_name,
           max_by(la_code, births) filter (where sex = 'all') as la_code,
           max_by(la_name, births) filter (where sex = 'all') as la_name,
           sum(births) filter (where sex = 'all') as births,
           sum(births) filter (where sex = 'male') as births_male,
           sum(births) filter (where sex = 'female') as births_female
    from incoming.ons_births
    where births is not null
    group by 1, 2, 3, 4, 5, 6, 7
),
lsoa_map as (
    select code_2011, code_2021, name_2021, change_indicator
    from incoming.ons_census_area_lookup_2011_2021
    where geography_level = 'lsoa'
),
exact_2021 as (
    select m.code_2021, max(m.name_2021) as name_2021, count(*) as parts
    from lsoa_map m
    join (select code_2011, count(distinct code_2021) as n_2021 from lsoa_map group by 1) s
      on s.code_2011 = m.code_2011
    group by 1
    having max(s.n_2021) = 1 and count_if(m.change_indicator = 'X') = 0
),
published_2021 as (
    select distinct period_type, period_end_year from counts where area_type = 'lsoa' and boundary_vintage = 2021
),
bridged as (
    select c.source, c.published, c.period_type, c.period_end_year, 'lsoa' as area_type, 2021 as boundary_vintage,
           e.code_2021 as area_code, max(e.name_2021) as area_name, cast(null as varchar) as la_code,
           cast(null as varchar) as la_name, sum(c.births) as births, sum(c.births_male) as births_male,
           sum(c.births_female) as births_female, count(*) as bridged_from_lsoas
    from counts c
    join lsoa_map m on m.code_2011 = c.area_code
    join exact_2021 e on e.code_2021 = m.code_2021
    left join published_2021 p on p.period_type = c.period_type and p.period_end_year = c.period_end_year
    where c.area_type = 'lsoa' and c.boundary_vintage = 2011 and p.period_type is null
    group by 1, 2, 3, 4, 7
    having count(*) = max(e.parts)
),
all_rows as (
    select *, false as is_bridged, cast(null as bigint) as bridged_from_lsoas_ from counts
    union all
    select source, published, period_type, period_end_year, area_type, boundary_vintage, area_code, area_name, la_code,
           la_name, births, births_male, births_female, true, bridged_from_lsoas from bridged
),
la_2021 as (  -- 2021 LSOAs and MSOAs: LAD (April 2023) from the population estimates
    select area_type, area_code, max_by(lad_2023_code, published) as lad_code, max_by(lad_name, published) as lad_name
    from incoming.ons_population_estimates_syoa
    where area_type in ('lsoa', 'msoa') and lad_2023_code is not null
    group by 1, 2
),
la_2011 as (  -- 2011 LSOAs and MSOAs: 2022 LAD from the lookup
    select geography_level as area_type, code_2011 as area_code, max(lad22_code) as lad_code, max(lad22_name) as lad_name
    from incoming.ons_census_area_lookup_2011_2021
    where geography_level in ('lsoa', 'msoa')
    group by 1, 2
)
select
    r.area_code,
    r.area_name,
    r.boundary_vintage,
    coalesce(r.la_code, if(r.area_type = 'lad', r.area_code), if(r.boundary_vintage = 2021, l21.lad_code, l11.lad_code)) as la_code,
    coalesce(r.la_name, if(r.area_type = 'lad', r.area_name), if(r.boundary_vintage = 2021, l21.lad_name, l11.lad_name)) as la_name,
    r.period_type,
    if(r.period_type = 'mid_year',
       concat('mid-year ', cast(r.period_end_year - 1 as varchar), '/', substr(cast(r.period_end_year as varchar), 3, 2),
              ' (1 July ', cast(r.period_end_year - 1 as varchar), ' to 30 June ', cast(r.period_end_year as varchar), ')'),
       concat('calendar year ', cast(r.period_end_year as varchar))) as period_label,
    if(r.period_type = 'mid_year', date(concat(cast(r.period_end_year - 1 as varchar), '-07-01')),
       date(concat(cast(r.period_end_year as varchar), '-01-01'))) as period_start,
    if(r.period_type = 'mid_year', date(concat(cast(r.period_end_year as varchar), '-06-30')),
       date(concat(cast(r.period_end_year as varchar), '-12-31'))) as period_end,
    r.period_end_year,
    cast(r.births as integer) as births,
    cast(r.births_male as integer) as births_male,
    cast(r.births_female as integer) as births_female,
    r.period_type = 'mid_year' as excludes_mother_age_unknown,
    r.period_end_year + 4 as reception_entry_year,
    if(r.period_type = 'mid_year', 10, 8) as reception_entry_year_months,
    r.is_bridged,
    cast(r.bridged_from_lsoas_ as integer) as bridged_from_lsoas,
    r.source,
    date(r.published) as published,
    r.area_type
from all_rows r
left join la_2021 l21 on l21.area_type = r.area_type and l21.area_code = r.area_code
left join la_2011 l11 on l11.area_type = r.area_type and l11.area_code = r.area_code
