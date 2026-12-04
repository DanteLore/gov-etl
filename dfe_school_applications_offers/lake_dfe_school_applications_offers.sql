-- lake.dfe_school_applications_offers: one row per school (LAESTAB), phase and admission year, from the latest
-- release only (each release carries the full back series and may revise earlier years).
--
-- Codes in numeric columns become nulls, never zeros, and the code goes in suppression_codes, keyed by column
-- name: DfE's 'c' (suppressed, 2014 only), 'x' (not available) and 'z' (not applicable), plus the file's own
-- missing markers 'n/a', 'null' and 'NULL' (e.g. a proportion with no first preference offers).
-- In text columns 'n/a' and 'null' become nulls.
insert into lake.dfe_school_applications_offers
with src as (
    select *
    from incoming.dfe_school_applications_offers
    where release = (select max(release) from incoming.dfe_school_applications_offers)
),
typed as (
    select
        src.*,
        try_cast(nullif(trim(no_of_preferences), '') as double) as no_of_preferences_num,
        try_cast(nullif(trim(no_of_preferences_99), '') as double) as no_of_preferences_99_num,
        try_cast(nullif(trim(times_put_as_any_preferred_school), '') as double) as times_put_as_any_preferred_school_num,
        try_cast(nullif(trim(times_put_as_1st_preference), '') as double) as times_put_as_1st_preference_num,
        try_cast(nullif(trim(times_put_as_2nd_preference), '') as double) as times_put_as_2nd_preference_num,
        try_cast(nullif(trim(times_put_as_3rd_preference), '') as double) as times_put_as_3rd_preference_num,
        try_cast(nullif(trim(total_number_places_offered), '') as double) as total_number_places_offered_num,
        try_cast(nullif(trim(number_preferred_offers), '') as double) as number_preferred_offers_num,
        try_cast(nullif(trim(number_1st_preference_offers), '') as double) as number_1st_preference_offers_num,
        try_cast(nullif(trim(number_2nd_preference_offers), '') as double) as number_2nd_preference_offers_num,
        try_cast(nullif(trim(number_3rd_preference_offers), '') as double) as number_3rd_preference_offers_num,
        try_cast(nullif(trim(all_applications_from_another_la), '') as double) as all_applications_from_another_la_num,
        try_cast(nullif(trim(offers_to_applicants_from_another_la), '') as double) as offers_to_applicants_from_another_la_num,
        try_cast(nullif(trim(proportion_1stprefs_v_1stprefoffers), '') as double) as proportion_1stprefs_v_1stprefoffers_num,
        try_cast(nullif(trim(proportion_1stprefs_v_totaloffers), '') as double) as proportion_1stprefs_v_totaloffers_num,
        try_cast(nullif(trim(fsm_eligible_percent), '') as double) as fsm_eligible_percent_num,
        if(try_cast(nullif(trim(no_of_preferences), '') as double) is null, nullif(trim(no_of_preferences), '')) as no_of_preferences_code,
        if(try_cast(nullif(trim(no_of_preferences_99), '') as double) is null, nullif(trim(no_of_preferences_99), '')) as no_of_preferences_99_code,
        if(try_cast(nullif(trim(times_put_as_any_preferred_school), '') as double) is null, nullif(trim(times_put_as_any_preferred_school), '')) as times_put_as_any_preferred_school_code,
        if(try_cast(nullif(trim(times_put_as_1st_preference), '') as double) is null, nullif(trim(times_put_as_1st_preference), '')) as times_put_as_1st_preference_code,
        if(try_cast(nullif(trim(times_put_as_2nd_preference), '') as double) is null, nullif(trim(times_put_as_2nd_preference), '')) as times_put_as_2nd_preference_code,
        if(try_cast(nullif(trim(times_put_as_3rd_preference), '') as double) is null, nullif(trim(times_put_as_3rd_preference), '')) as times_put_as_3rd_preference_code,
        if(try_cast(nullif(trim(total_number_places_offered), '') as double) is null, nullif(trim(total_number_places_offered), '')) as total_number_places_offered_code,
        if(try_cast(nullif(trim(number_preferred_offers), '') as double) is null, nullif(trim(number_preferred_offers), '')) as number_preferred_offers_code,
        if(try_cast(nullif(trim(number_1st_preference_offers), '') as double) is null, nullif(trim(number_1st_preference_offers), '')) as number_1st_preference_offers_code,
        if(try_cast(nullif(trim(number_2nd_preference_offers), '') as double) is null, nullif(trim(number_2nd_preference_offers), '')) as number_2nd_preference_offers_code,
        if(try_cast(nullif(trim(number_3rd_preference_offers), '') as double) is null, nullif(trim(number_3rd_preference_offers), '')) as number_3rd_preference_offers_code,
        if(try_cast(nullif(trim(all_applications_from_another_la), '') as double) is null, nullif(trim(all_applications_from_another_la), '')) as all_applications_from_another_la_code,
        if(try_cast(nullif(trim(offers_to_applicants_from_another_la), '') as double) is null, nullif(trim(offers_to_applicants_from_another_la), '')) as offers_to_applicants_from_another_la_code,
        if(try_cast(nullif(trim(proportion_1stprefs_v_1stprefoffers), '') as double) is null, nullif(trim(proportion_1stprefs_v_1stprefoffers), '')) as proportion_1stprefs_v_1stprefoffers_code,
        if(try_cast(nullif(trim(proportion_1stprefs_v_totaloffers), '') as double) is null, nullif(trim(proportion_1stprefs_v_totaloffers), '')) as proportion_1stprefs_v_totaloffers_code,
        if(try_cast(nullif(trim(fsm_eligible_percent), '') as double) is null, nullif(trim(fsm_eligible_percent), '')) as fsm_eligible_percent_code
    from src
)
select
    release,
    substr(time_period, 1, 4) || '/' || substr(time_period, 5, 2) as academic_year,
    cast(substr(time_period, 1, 4) as integer) as admission_year,
    cast(time_period as integer) as time_period,
    school_phase,
    if(lower(trim(entry_year)) in ('', 'n/a', 'null'), null, trim(entry_year)) as entry_year,
    if(lower(trim(school_urn)) in ('', 'n/a', 'null'), null, trim(school_urn)) as school_urn,
    school_laestab,
    school_name,
    old_la_code = '999' as is_pseudo_school,
    if(lower(trim(old_la_code)) in ('', 'n/a', 'null'), null, trim(old_la_code)) as old_la_code,
    if(lower(trim(new_la_code)) in ('', 'n/a', 'null'), null, trim(new_la_code)) as new_la_code,
    if(lower(trim(la_name)) in ('', 'n/a', 'null'), null, trim(la_name)) as la_name,
    if(lower(trim(region_code)) in ('', 'n/a', 'null'), null, trim(region_code)) as region_code,
    if(lower(trim(region_name)) in ('', 'n/a', 'null'), null, trim(region_name)) as region_name,
    country_code,
    if(lower(trim(parliamentaryconstituency_code)) in ('', 'n/a', 'null'), null, trim(parliamentaryconstituency_code)) as parliamentary_constituency_code,
    if(lower(trim(parliamentaryconstituency_name)) in ('', 'n/a', 'null'), null, trim(parliamentaryconstituency_name)) as parliamentary_constituency_name,
    if(lower(trim(establishment_type)) in ('', 'n/a', 'null'), null, trim(establishment_type)) as establishment_type,
    if(lower(trim(denomination)) in ('', 'n/a', 'null'), null, trim(denomination)) as denomination,
    if(lower(trim(admissions_policy)) in ('', 'n/a', 'null'), null, trim(admissions_policy)) as admissions_policy,
    if(lower(trim(urban_rural)) in ('', 'n/a', 'null'), null, trim(urban_rural)) as urban_rural,
    case trim(allthrough_school) when 'Yes' then true when 'No' then false end as is_allthrough_school,
    cast(no_of_preferences_num as integer) as no_of_preferences,
    cast(no_of_preferences_99_num as integer) as no_of_preferences_99,
    cast(times_put_as_any_preferred_school_num as integer) as times_put_as_any_preferred_school,
    cast(times_put_as_1st_preference_num as integer) as times_put_as_1st_preference,
    cast(times_put_as_2nd_preference_num as integer) as times_put_as_2nd_preference,
    cast(times_put_as_3rd_preference_num as integer) as times_put_as_3rd_preference,
    cast(total_number_places_offered_num as integer) as total_number_places_offered,
    cast(number_preferred_offers_num as integer) as number_preferred_offers,
    cast(number_1st_preference_offers_num as integer) as number_1st_preference_offers,
    cast(number_2nd_preference_offers_num as integer) as number_2nd_preference_offers,
    cast(number_3rd_preference_offers_num as integer) as number_3rd_preference_offers,
    cast(all_applications_from_another_la_num as integer) as all_applications_from_another_la,
    cast(offers_to_applicants_from_another_la_num as integer) as offers_to_applicants_from_another_la,
    cast(total_number_places_offered_num - number_preferred_offers_num as integer) as number_non_preferred_offers,
    proportion_1stprefs_v_1stprefoffers_num as proportion_1stprefs_v_1stprefoffers,
    proportion_1stprefs_v_totaloffers_num as proportion_1stprefs_v_totaloffers,
    fsm_eligible_percent_num as fsm_eligible_percent,
    map_filter(
        map(
            array['no_of_preferences', 'no_of_preferences_99', 'times_put_as_any_preferred_school', 'times_put_as_1st_preference', 'times_put_as_2nd_preference', 'times_put_as_3rd_preference', 'total_number_places_offered', 'number_preferred_offers', 'number_1st_preference_offers', 'number_2nd_preference_offers', 'number_3rd_preference_offers', 'all_applications_from_another_la', 'offers_to_applicants_from_another_la', 'proportion_1stprefs_v_1stprefoffers', 'proportion_1stprefs_v_totaloffers', 'fsm_eligible_percent'],
            array[no_of_preferences_code, no_of_preferences_99_code, times_put_as_any_preferred_school_code, times_put_as_1st_preference_code, times_put_as_2nd_preference_code, times_put_as_3rd_preference_code, total_number_places_offered_code, number_preferred_offers_code, number_1st_preference_offers_code, number_2nd_preference_offers_code, number_3rd_preference_offers_code, all_applications_from_another_la_code, offers_to_applicants_from_another_la_code, proportion_1stprefs_v_1stprefoffers_code, proportion_1stprefs_v_totaloffers_code, fsm_eligible_percent_code]
        ),
        (k, v) -> v is not null
    ) as suppression_codes
from typed
