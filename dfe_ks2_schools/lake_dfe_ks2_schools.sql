-- lake.dfe_ks2_schools: one row per school (URN) and KS2 year (the summer of the tests: 2025 = academic year
-- 2024/25), from incoming.dfe_ks2_schools_values (EES "Key stage 2 attainment" school-level data sets).
-- Each school-year is taken from its own year's release where there is one (data_basis 'own_year_release'), else
-- from the newest later release that carries it as a comparison year ('later_release_comparison': 2023, for schools
-- in the 2024 or 2025 tables; those rows have no school information, so no eligible pupils). A comparison row is
-- dropped when the same school-year is already there under the converter academy's other URN (urn_ac) from a
-- preferred source, so a school isn't counted twice in a year. Schools whose every value for the year was z (no
-- KS2 results) have no row. Named measures are
-- typed; a value published as a code (c suppressed, u low reliability, x, SUPP, low ...) is null, never zero, with
-- the code in suppression_codes. Values published as z (not applicable) were left out at load, so they are null with
-- no code: e.g. progress scores in 2024 and 2025, which have no KS1 baseline. The information file's columns were
-- renamed in the 2025-26 release (telig became published_eligible_pupil_number ...): both names are read. Every published performance value for
-- the school-year is also in performance_measures, keyed "<breakdown topic> | <breakdown> | <subject> | <field>".
insert into lake.dfe_ks2_schools
with v as (
    select *, cast(substr(time_period, 1, 4) as integer) + 1 as ks2_year,
           cast(substr(release, 1, 4) as integer) + 1 as release_year
    from incoming.dfe_ks2_schools_values
),
ranked as (
    select ks2_year, urn, release,
           if(release_year = ks2_year, 0, 100 - (release_year - 2000)) as priority
    from (select distinct ks2_year, urn, release, release_year from v where breakdown_topic <> 'School information')
),
best as (
    select ks2_year, urn, release, priority
    from (select *, row_number() over (partition by ks2_year, urn order by priority) as rn from ranked)
    where rn = 1
),
-- A converter academy's predecessor and academy URNs, from the school information files ("urn_ac"): a release can
-- list a school-year under one URN and a later release's comparison rows under the other
partners as (
    select distinct a, b from (
        select urn as a, value as b from v where breakdown_topic = 'School information' and field = 'urn_ac' and value <> '0'
        union all
        select value as a, urn as b from v where breakdown_topic = 'School information' and field = 'urn_ac' and value <> '0')
),
pick as (
    select x.ks2_year, x.urn, x.release, 1 as rn
    from best x
    where not exists (select 1 from partners p join best y on y.urn = p.b
                      where p.a = x.urn and y.ks2_year = x.ks2_year and y.priority < x.priority)
),
r as (
    select v.ks2_year, v.urn, v.release,
        max(v.release_year) as release_year,
        max(v.laestab) as laestab,
        max(v.school_name) as school_name,
        max(case when breakdown_topic <> 'School information' then source_file end) as source_file,
        max(case when breakdown_topic = 'School information' and field = 'la_name' then value end) as la_name,
        max(case when breakdown_topic = 'School information' and field = 'new_la_code' then value end) as new_la_code,
        max(case when breakdown_topic = 'School information' and field = 'nftype' then value end) as school_type,
        max(case when breakdown_topic = 'School information' and field = 'urn_ac' then value end) as converter_predecessor_urn,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading, writing and maths' and field = 'expected_standard_pupil_percent' then value end) as rwm_expected_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading, writing and maths' and field = 'higher_standard_pupil_percent' then value end) as rwm_higher_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading' and field = 'expected_standard_pupil_percent' then value end) as reading_expected_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading' and field = 'higher_standard_pupil_percent' then value end) as reading_higher_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Writing' and field = 'expected_standard_pupil_percent' then value end) as writing_expected_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Writing' and field = 'higher_standard_pupil_percent' then value end) as writing_higher_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Maths' and field = 'expected_standard_pupil_percent' then value end) as maths_expected_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Maths' and field = 'higher_standard_pupil_percent' then value end) as maths_higher_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Grammar, punctuation and spelling' and field = 'expected_standard_pupil_percent' then value end) as gps_expected_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Science' and field = 'expected_standard_pupil_percent' then value end) as science_expected_pct,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading' and field = 'average_scaled_score' then value end) as reading_avg_scaled_score,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Maths' and field = 'average_scaled_score' then value end) as maths_avg_scaled_score,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Grammar, punctuation and spelling' and field = 'average_scaled_score' then value end) as gps_avg_scaled_score,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading' and field = 'progress_measure_score' then value end) as reading_progress,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading' and field = 'progress_measure_lower_conf_interval' then value end) as reading_progress_lower_ci,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Reading' and field = 'progress_measure_upper_conf_interval' then value end) as reading_progress_upper_ci,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Writing' and field = 'progress_measure_score' then value end) as writing_progress,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Writing' and field = 'progress_measure_lower_conf_interval' then value end) as writing_progress_lower_ci,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Writing' and field = 'progress_measure_upper_conf_interval' then value end) as writing_progress_upper_ci,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Maths' and field = 'progress_measure_score' then value end) as maths_progress,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Maths' and field = 'progress_measure_lower_conf_interval' then value end) as maths_progress_lower_ci,
        max(case when breakdown_topic = 'All pupils' and breakdown = 'Total' and subject = 'Maths' and field = 'progress_measure_upper_conf_interval' then value end) as maths_progress_upper_ci,
        max(case when breakdown_topic = 'Disadvantaged status' and breakdown = 'Disadvantaged' and subject = 'Reading, writing and maths' and field = 'expected_standard_pupil_percent' then value end) as disadvantaged_rwm_expected_pct,
        max(case when breakdown_topic = 'Disadvantaged status' and breakdown = 'Disadvantaged' and subject = 'Reading, writing and maths' and field = 'higher_standard_pupil_percent' then value end) as disadvantaged_rwm_higher_pct,
        max(case when breakdown_topic = 'Disadvantaged status' and breakdown in ('Not known to be disadvantaged', 'Disadvantaged all other') and subject = 'Reading, writing and maths' and field = 'expected_standard_pupil_percent' then value end) as not_disadvantaged_rwm_expected_pct,
        max(case when breakdown_topic = 'Disadvantaged status' and breakdown in ('Not known to be disadvantaged', 'Disadvantaged all other') and subject = 'Reading, writing and maths' and field = 'higher_standard_pupil_percent' then value end) as not_disadvantaged_rwm_higher_pct,
        max(case when breakdown_topic like 'Average (%' and breakdown = '3 year average' and subject = 'Reading, writing and maths' and field = 'expected_standard_pupil_percent' then value end) as rwm_expected_pct_3yr_avg,
        max(case when breakdown_topic like 'Average (%' and breakdown = '3 year average' and subject = 'Reading, writing and maths' and field = 'higher_standard_pupil_percent' then value end) as rwm_higher_pct_3yr_avg,
        max(case when breakdown_topic = 'School information' and field in ('telig', 'published_eligible_pupil_number') then replace(value, '%', '') end) as eligible_pupils,
        max(case when breakdown_topic = 'School information' and field in ('tfsm6cla1a', 'count_key_stage_2_disadvantaged_pupils') then replace(value, '%', '') end) as disadvantaged_pupils,
        max(case when breakdown_topic = 'School information' and field in ('ptfsm6cla1a', 'percent_key_stage_2_disadvantaged_pupils') then replace(value, '%', '') end) as pct_disadvantaged,
        max(case when breakdown_topic = 'School information' and field in ('psenelek', 'percent_eligible_pupils_with_ehcp_or_sen_support') then replace(value, '%', '') end) as pct_sen,
        max(case when breakdown_topic = 'School information' and field in ('totpups', 'total_count_pupils') then replace(value, '%', '') end) as pupils_on_roll,
        map_agg(case when breakdown_topic <> 'School information'
                     then concat(breakdown_topic, ' | ', breakdown, ' | ', subject, ' | ', field) end, value)
            filter (where breakdown_topic <> 'School information') as performance_measures,
        map_agg(case when breakdown_topic = 'School information' then field end, value)
            filter (where breakdown_topic = 'School information') as school_information
    from v
    join pick p on p.ks2_year = v.ks2_year and p.urn = v.urn and p.release = v.release and p.rn = 1
    group by v.ks2_year, v.urn, v.release
)
select
    r.ks2_year,
    concat(cast(r.ks2_year - 1 as varchar), '/', substr(cast(r.ks2_year as varchar), 3, 2)) as academic_year,
    r.urn,
    r.laestab,
    r.school_name,
    r.la_name as la_name,
    r.new_la_code as new_la_code,
    r.school_type as school_type,
    nullif(r.converter_predecessor_urn, '0') as converter_predecessor_urn,
    if(r.release_year = r.ks2_year, 'own_year_release', 'later_release_comparison') as data_basis,
    try_cast(r.eligible_pupils as integer) as eligible_pupils,
    try_cast(r.disadvantaged_pupils as integer) as disadvantaged_pupils,
    try_cast(r.pct_disadvantaged as double) as pct_disadvantaged,
    try_cast(r.pct_sen as double) as pct_sen,
    try_cast(r.pupils_on_roll as integer) as pupils_on_roll,
    try_cast(r.rwm_expected_pct as double) as rwm_expected_pct,
    try_cast(r.rwm_higher_pct as double) as rwm_higher_pct,
    try_cast(r.reading_expected_pct as double) as reading_expected_pct,
    try_cast(r.reading_higher_pct as double) as reading_higher_pct,
    try_cast(r.writing_expected_pct as double) as writing_expected_pct,
    try_cast(r.writing_higher_pct as double) as writing_higher_pct,
    try_cast(r.maths_expected_pct as double) as maths_expected_pct,
    try_cast(r.maths_higher_pct as double) as maths_higher_pct,
    try_cast(r.gps_expected_pct as double) as gps_expected_pct,
    try_cast(r.science_expected_pct as double) as science_expected_pct,
    try_cast(r.reading_avg_scaled_score as double) as reading_avg_scaled_score,
    try_cast(r.maths_avg_scaled_score as double) as maths_avg_scaled_score,
    try_cast(r.gps_avg_scaled_score as double) as gps_avg_scaled_score,
    try_cast(r.reading_progress as double) as reading_progress,
    try_cast(r.reading_progress_lower_ci as double) as reading_progress_lower_ci,
    try_cast(r.reading_progress_upper_ci as double) as reading_progress_upper_ci,
    try_cast(r.writing_progress as double) as writing_progress,
    try_cast(r.writing_progress_lower_ci as double) as writing_progress_lower_ci,
    try_cast(r.writing_progress_upper_ci as double) as writing_progress_upper_ci,
    try_cast(r.maths_progress as double) as maths_progress,
    try_cast(r.maths_progress_lower_ci as double) as maths_progress_lower_ci,
    try_cast(r.maths_progress_upper_ci as double) as maths_progress_upper_ci,
    try_cast(r.disadvantaged_rwm_expected_pct as double) as disadvantaged_rwm_expected_pct,
    try_cast(r.disadvantaged_rwm_higher_pct as double) as disadvantaged_rwm_higher_pct,
    try_cast(r.not_disadvantaged_rwm_expected_pct as double) as not_disadvantaged_rwm_expected_pct,
    try_cast(r.not_disadvantaged_rwm_higher_pct as double) as not_disadvantaged_rwm_higher_pct,
    try_cast(r.rwm_expected_pct_3yr_avg as double) as rwm_expected_pct_3yr_avg,
    try_cast(r.rwm_higher_pct_3yr_avg as double) as rwm_higher_pct_3yr_avg,
    map_filter(map(array['rwm_expected_pct', 'rwm_higher_pct', 'reading_expected_pct', 'reading_higher_pct', 'writing_expected_pct', 'writing_higher_pct', 'maths_expected_pct', 'maths_higher_pct', 'gps_expected_pct', 'science_expected_pct', 'reading_avg_scaled_score', 'maths_avg_scaled_score', 'gps_avg_scaled_score', 'reading_progress', 'reading_progress_lower_ci', 'reading_progress_upper_ci', 'writing_progress', 'writing_progress_lower_ci', 'writing_progress_upper_ci', 'maths_progress', 'maths_progress_lower_ci', 'maths_progress_upper_ci', 'disadvantaged_rwm_expected_pct', 'disadvantaged_rwm_higher_pct', 'not_disadvantaged_rwm_expected_pct', 'not_disadvantaged_rwm_higher_pct', 'rwm_expected_pct_3yr_avg', 'rwm_higher_pct_3yr_avg', 'eligible_pupils', 'disadvantaged_pupils', 'pct_disadvantaged', 'pct_sen', 'pupils_on_roll'],
                   array[r.rwm_expected_pct, r.rwm_higher_pct, r.reading_expected_pct, r.reading_higher_pct, r.writing_expected_pct, r.writing_higher_pct, r.maths_expected_pct, r.maths_higher_pct, r.gps_expected_pct, r.science_expected_pct, r.reading_avg_scaled_score, r.maths_avg_scaled_score, r.gps_avg_scaled_score, r.reading_progress, r.reading_progress_lower_ci, r.reading_progress_upper_ci, r.writing_progress, r.writing_progress_lower_ci, r.writing_progress_upper_ci, r.maths_progress, r.maths_progress_lower_ci, r.maths_progress_upper_ci, r.disadvantaged_rwm_expected_pct, r.disadvantaged_rwm_higher_pct, r.not_disadvantaged_rwm_expected_pct, r.not_disadvantaged_rwm_higher_pct, r.rwm_expected_pct_3yr_avg, r.rwm_higher_pct_3yr_avg, r.eligible_pupils, r.disadvantaged_pupils, r.pct_disadvantaged, r.pct_sen, r.pupils_on_roll]),
               (k, v) -> v is not null and try_cast(v as double) is null) as suppression_codes,
    coalesce(r.performance_measures, map()) as performance_measures,
    coalesce(r.school_information, map()) as school_information,
    l.lineage_id,
    r.release,
    r.source_file
from r
left join lake.gias_school_lineage l on l.urn = r.urn
