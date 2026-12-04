-- lake.ons_population_estimates_syoa: ONS mid-year (30 June) population estimates, one row per area x mid-year x
-- sex x single year of age (0-89, and 90 for 90 and over), England and Wales, mid-2011 onwards, from
-- incoming.ons_population_estimates_syoa. Partitioned by area_type: lsoa and msoa (2021 boundaries, every year),
-- lad (local authority districts as of April 2023, the published LA estimates from Nomis; UK).
--
-- Each mid-year comes from the latest edition that has it (by publication date), so mid-2022 is the December 2026
-- revision, not the back series. Area names and the LAD an LSOA/MSOA sits in come from the latest edition the
-- area appears in (LAD 2025 codes; lad_2023_code for joining to the LA rows).
--
-- reception_entry_year: the September a single-year-of-age group mostly enters Reception. A child aged `age` on
-- 30 June of mid_year was born between 1 July (mid_year - age - 1) and 30 June (mid_year - age). Children start
-- Reception in the September after they turn 4 (the school year runs from 1 September, so the Reception class
-- entering in September S was born 1 September (S - 5) to 31 August (S - 4)). The ten months 1 September
-- (mid_year - age - 1) to 30 June (mid_year - age) enter in September mid_year - age + 4; the other two (July and
-- August births) entered a year earlier. So reception_entry_year = mid_year - age + 4, covering 10/12 of the age
-- group. Null for 90 and over.
insert into lake.ons_population_estimates_syoa
with picked as (
    select area_type, mid_year, max_by(edition, published || edition) as edition
    from incoming.ons_population_estimates_syoa
    group by 1, 2
),
areas as (
    select area_type, area_code,
           max_by(area_name, published || edition) as area_name,
           max_by(lad_code, published || edition) as lad_code,
           max_by(lad_name, published || edition) as lad_name,
           max_by(lad_vintage, published || edition) as lad_vintage,
           max_by(lad_2023_code, published || edition) filter (where lad_2023_code is not null) as lad_2023_code
    from incoming.ons_population_estimates_syoa
    group by 1, 2
),
estimates as (
    select i.*
    from incoming.ons_population_estimates_syoa i
    join picked p on p.area_type = i.area_type and p.mid_year = i.mid_year and p.edition = i.edition
)
select
    e.area_code,
    a.area_name,
    if(e.area_type = 'lad', 2023, 2021) as boundary_vintage,
    a.lad_code,
    a.lad_name,
    cast(a.lad_vintage as integer) as lad_vintage,
    a.lad_2023_code,
    e.mid_year,
    date(concat(cast(e.mid_year as varchar), '-06-30')) as mid_year_date,
    s.sex,
    g.age,
    g.age = 90 as is_age_90_and_over,
    element_at(if(s.sex = 'female', array[f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29, f30, f31, f32, f33, f34, f35, f36, f37, f38, f39, f40, f41, f42, f43, f44, f45, f46, f47, f48, f49, f50, f51, f52, f53, f54, f55, f56, f57, f58, f59, f60, f61, f62, f63, f64, f65, f66, f67, f68, f69, f70, f71, f72, f73, f74, f75, f76, f77, f78, f79, f80, f81, f82, f83, f84, f85, f86, f87, f88, f89, f90],
                  array[m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14, m15, m16, m17, m18, m19, m20, m21, m22, m23, m24, m25, m26, m27, m28, m29, m30, m31, m32, m33, m34, m35, m36, m37, m38, m39, m40, m41, m42, m43, m44, m45, m46, m47, m48, m49, m50, m51, m52, m53, m54, m55, m56, m57, m58, m59, m60, m61, m62, m63, m64, m65, m66, m67, m68, m69, m70, m71, m72, m73, m74, m75, m76, m77, m78, m79, m80, m81, m82, m83, m84, m85, m86, m87, m88, m89, m90]), g.age + 1) as population,
    if(g.age < 90, e.mid_year - g.age + 4) as reception_entry_year,
    e.edition,
    date(e.published) as published,
    e.source,
    e.area_type
from estimates e
join areas a on a.area_type = e.area_type and a.area_code = e.area_code
cross join unnest(array['female', 'male']) as s(sex)
cross join unnest(sequence(0, 90)) as g(age)
