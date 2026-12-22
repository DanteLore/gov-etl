-- lake.census_areas: one row per Census 2021 area (output area, LSOA, MSOA, 2022 ward, 2022 local authority) in
-- England and Wales, with its local authority, region and town. The lake.nomis_census_* tables take theirs from here.
--
-- Local authority: incoming.ons_census_area_lookup_2011_2021 (output area level, the only complete one); an LSOA or
-- MSOA is always in one local authority. A ward's comes from ONS's output area to ward lookup.
-- Town: the 2024 built-up area. Exact (as ONS assigns it) for output areas. For larger areas it is the built-up area
-- where most residents aged 16+ live, with town_share the share who live there; no town if more live outside any
-- built-up area than in the largest one. Local authorities have no town.
insert into lake.census_areas
with oa_la as (
    select distinct code_2021 as oa, lad22_code as la_code, lad22_name as la_name
    from incoming.ons_census_area_lookup_2011_2021 where geography_level = 'oa'
),
residents as (
    select home_code as oa, sum("count") as residents_16_plus
    from incoming.nomis_census_commute_flows where geography_level = 'oa' group by 1
),
oas as (
    select l.*, a.la_code, a.la_name, coalesce(nullif(l.rgn22nm, ''), 'Wales') as region_name, r.residents_16_plus
    from incoming.ons_output_area_lookup_2021 l
    left join oa_la a on a.oa = l.oa21cd
    left join residents r on r.oa = l.oa21cd
),
members as (
    select 'oa' as geography_level, oa21cd as area_code, oa21cd as area_name, la_code, la_name, region_name,
           lsoa21cd as lsoa_code, msoa21cd as msoa_code, bua24cd, bua24nm, residents_16_plus from oas
    union all
    select 'lsoa', lsoa21cd, lsoa21nm, la_code, la_name, region_name, lsoa21cd, msoa21cd, bua24cd, bua24nm, residents_16_plus from oas
    union all
    select 'msoa', msoa21cd, msoa21nm, la_code, la_name, region_name, null, msoa21cd, bua24cd, bua24nm, residents_16_plus from oas
    union all
    select 'ward', wd22cd, wd22nm, lad22cd, lad22nm, region_name, null, null, bua24cd, bua24nm, residents_16_plus from oas
    union all
    select 'ltla', la_code, la_name, la_code, la_name, region_name, null, null, null, null, residents_16_plus from oas
),
by_town as (
    select geography_level, area_code, bua24cd, max(bua24nm) as bua24nm, sum(residents_16_plus) as residents
    from members group by 1, 2, 3
),
main_town as (
    select * from (
        select t.*, row_number() over (partition by geography_level, area_code order by residents desc, bua24cd) as rn
        from by_town t
    ) where rn = 1
),
areas as (
    select geography_level, area_code, max(area_name) as area_name, max(la_code) as la_code, max(la_name) as la_name,
           max(region_name) as region_name, max(lsoa_code) as lsoa_code, max(msoa_code) as msoa_code,
           count(*) as output_areas, sum(residents_16_plus) as residents_16_plus
    from members group by 1, 2
)
select a.area_code, a.area_name, a.la_code, a.la_name, a.region_name, t.bua24cd as town_code, t.bua24nm as town_name,
       if(t.bua24cd is not null, round(cast(t.residents as double) / a.residents_16_plus, 3)) as town_share,
       a.lsoa_code, a.msoa_code, cast(a.output_areas as integer) as output_areas,
       cast(a.residents_16_plus as integer) as residents_16_plus, a.geography_level
from areas a
join main_town t on t.geography_level = a.geography_level and t.area_code = a.area_code
