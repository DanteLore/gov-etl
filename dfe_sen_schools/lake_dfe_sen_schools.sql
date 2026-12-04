-- lake.dfe_sen_schools: one row per school (URN) and January census, 2011-2026, from
-- incoming.dfe_sen_schools_values (one release per census year). Counts are typed; a count published as a code
-- (x suppressed, . not applicable, .. not available, NULL) is null here, never zero, with the code in
-- suppression_codes. Primary-need counts are kept per published category in maps (keys as published, e.g. asd,
-- semh, besd); see the catalogue for which pupils each map covers in which years.
insert into lake.dfe_sen_schools
with agg as (
    select release, census_year, urn, max(laestab) as laestab, max(source_file) as source_file,
           map_agg(field, value) as m
    from incoming.dfe_sen_schools_values
    group by 1, 2, 3
),
f as (
    select a.*,
           map_filter(m, (k, v) -> (k in ('total_pupils', 'sen_support', 'school_action', 'school_action_plus',
                                          'sen_without_statement', 'statement_or_ehc_plan', 'sen_unit_pupils',
                                          'resourced_provision_pupils') or k like '%primary_need_%')
                                   and not regexp_like(v, '^[0-9]+(\.[0-9]+)?$|^[0-9]{1,3}(,[0-9]{3})+$')) as suppression_codes
    from agg a
),
n as (
    select f.*,
           try_cast(replace(element_at(m, 'total_pupils'), ',', '') as integer) as total_pupils,
           try_cast(replace(element_at(m, 'sen_support'), ',', '') as integer) as sen_support,
           try_cast(replace(element_at(m, 'school_action'), ',', '') as integer) as school_action,
           try_cast(replace(element_at(m, 'school_action_plus'), ',', '') as integer) as school_action_plus,
           try_cast(replace(element_at(m, 'sen_without_statement'), ',', '') as integer) as sen_without_statement,
           try_cast(replace(element_at(m, 'statement_or_ehc_plan'), ',', '') as integer) as statement_or_ehc_plan
    from f
)
select
    census_year,
    concat(cast(census_year - 1 as varchar), '/', substr(cast(census_year as varchar), 3, 2)) as academic_year,
    urn,
    laestab,
    element_at(m, 'school_name') as school_name,
    element_at(m, 'old_la_code') as old_la_code,
    element_at(m, 'new_la_code') as new_la_code,
    element_at(m, 'la_name') as la_name,
    element_at(m, 'region_name') as region_name,
    element_at(m, 'phase_type_grouping') as phase_type_grouping,
    coalesce(element_at(m, 'type_of_establishment'), element_at(m, 'school_type')) as type_of_establishment,
    total_pupils,
    sen_support,
    school_action,
    school_action_plus,
    sen_without_statement,
    statement_or_ehc_plan,
    coalesce(sen_support, school_action + school_action_plus, sen_without_statement) + statement_or_ehc_plan as sen_total,
    round(100.0 * sen_support / nullif(total_pupils, 0), 2) as pct_sen_support,
    round(100.0 * statement_or_ehc_plan / nullif(total_pupils, 0), 2) as pct_statement_or_ehc_plan,
    transform_values(transform_keys(map_filter(m, (k, v) -> k like 'primary_need_%' and regexp_like(v, '^[0-9]+$')),
                                    (k, v) -> substr(k, 14)), (k, v) -> cast(v as integer)) as primary_need,
    transform_values(transform_keys(map_filter(m, (k, v) -> k like 'ehc_primary_need_%' and regexp_like(v, '^[0-9]+$')),
                                    (k, v) -> substr(k, 18)), (k, v) -> cast(v as integer)) as ehc_primary_need,
    transform_values(transform_keys(map_filter(m, (k, v) -> k like 'sen_support_primary_need_%' and regexp_like(v, '^[0-9]+$')),
                                    (k, v) -> substr(k, 26)), (k, v) -> cast(v as integer)) as sen_support_primary_need,
    transform_keys(map_filter(m, (k, v) -> k like 'provision_%' and v not in ('NULL', '.', '..', 'x')),
                   (k, v) -> substr(k, 11)) as provision,
    nullif(nullif(element_at(m, 'sen_unit'), 'NULL'), '.') as sen_unit,
    nullif(nullif(element_at(m, 'resourced_provision'), 'NULL'), '.') as resourced_provision,
    try_cast(element_at(m, 'sen_unit_pupils') as integer) as sen_unit_pupils,
    try_cast(element_at(m, 'resourced_provision_pupils') as integer) as resourced_provision_pupils,
    suppression_codes,
    l.lineage_id,
    release,
    source_file
from n
left join lake.gias_school_lineage l using (urn)
