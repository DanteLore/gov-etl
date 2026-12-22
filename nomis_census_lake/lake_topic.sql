-- Template for the Census 2021 topic tables (occupation, industry, travel method, travel distance, car availability):
-- one row per area, the counts as published, plus the area's local authority, region and town from lake.census_areas.
-- nomis_census_lake_load.py fills in the table, the code, name and level columns, and the counts.
insert into lake.{table}
select t.{code} as area_code, t.{name} as area_name, a.la_code, a.la_name, a.region_name,
       a.town_code, a.town_name, a.town_share,
       {columns},
       {level} as geography_level
from incoming.{table} t
left join lake.census_areas a on a.geography_level = {level} and a.area_code = t.{code}
