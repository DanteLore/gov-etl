-- lake.dfe_school_census_year_groups: one row per school (LAESTAB), January census and national curriculum year
-- group, 2012 onwards: headcount (full-time + part-time, girls + boys), from incoming.dfe_school_census_values.
--
-- year_group: E1, E2 (early years), N1, N2 (nursery), R (reception), 1-14, X (NC not followed). Early years and
-- nursery are published from January 2017 only.
-- A count is null when any of its published cells holds a code (the codes are in suppression_codes, keyed by
-- the published column); headcount_min / headcount_max bound it when every code is 'x' (1 or 2 pupils).
insert into lake.dfe_school_census_year_groups
with cells as (
    select
        cast(census_year as integer) as census_january_year, urn, laestab, column_key,
        regexp_extract(column_key, '^(part|full)_time_(female|male)_(early_1|early_2|nursery_1|nursery_2|reception|year_group_([0-9]+|not_followed))$', 1) as attendance,
        regexp_extract(column_key, '^(part|full)_time_(female|male)_(early_1|early_2|nursery_1|nursery_2|reception|year_group_([0-9]+|not_followed))$', 2) as sex,
        regexp_extract(column_key, '^(part|full)_time_(female|male)_(early_1|early_2|nursery_1|nursery_2|reception|year_group_([0-9]+|not_followed))$', 3) as year_group_key,
        trim(value) as value,
        try_cast(nullif(trim(value), '') as double) as num
    from incoming.dfe_school_census_values
    where regexp_like(column_key, '^(part|full)_time_(female|male)_(early_1|early_2|nursery_1|nursery_2|reception|year_group_([0-9]+|not_followed))$')
),
grouped as (
    select
        census_january_year, urn, laestab,
        case year_group_key
            when 'early_1' then 'E1' when 'early_2' then 'E2' when 'nursery_1' then 'N1' when 'nursery_2' then 'N2'
            when 'reception' then 'R' when 'year_group_not_followed' then 'X'
            else regexp_extract(year_group_key, '([0-9]+)$', 1)
        end as year_group,
        if(count_if(num is null) = 0, sum(num)) as headcount,
        if(count_if(num is null and attendance = 'full') = 0, sum(if(attendance = 'full', num))) as full_time,
        if(count_if(num is null and attendance = 'part') = 0, sum(if(attendance = 'part', num))) as part_time,
        if(count_if(num is null and sex = 'female') = 0, sum(if(sex = 'female', num))) as female,
        if(count_if(num is null and sex = 'male') = 0, sum(if(sex = 'male', num))) as male,
        if(count_if(num is null and value <> 'x') = 0, coalesce(sum(num), 0) + count_if(value = 'x')) as headcount_min,
        if(count_if(num is null and value <> 'x') = 0, coalesce(sum(num), 0) + 2 * count_if(value = 'x')) as headcount_max,
        count_if(num is null) as cells_suppressed,
        map_agg(column_key, if(value = '', 'blank', value)) filter (where num is null) as suppression_codes
    from cells
    group by 1, 2, 3, 4
)
select
    cast(census_january_year - 1 as varchar) || '/' || substr(cast(census_january_year as varchar), 3, 2) as academic_year,
    census_january_year,
    census_january_year - 1 as reception_entry_year,
    urn,
    laestab,
    year_group,
    case year_group when 'E1' then -4 when 'E2' then -3 when 'N1' then -2 when 'N2' then -1 when 'R' then 0
         when 'X' then 99 else cast(year_group as integer) end as year_group_order,
    case when year_group = 'R' then census_january_year - 1
         when regexp_like(year_group, '^[0-9]+$') then census_january_year - 1 - cast(year_group as integer)
    end as cohort_reception_entry_year,
    cast(headcount as integer) as headcount,
    cast(full_time as integer) as full_time_headcount,
    cast(part_time as integer) as part_time_headcount,
    cast(female as integer) as female_headcount,
    cast(male as integer) as male_headcount,
    cast(headcount_min as integer) as headcount_min,
    cast(headcount_max as integer) as headcount_max,
    cast(cells_suppressed as integer) as cells_suppressed,
    coalesce(suppression_codes, map()) as suppression_codes
from grouped
