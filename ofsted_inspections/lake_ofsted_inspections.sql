-- lake.ofsted_inspections: one row per Ofsted inspection of a state-funded school (inspection number), from
-- incoming.ofsted_inspections_values: the 2005-2015 and 2015-2019 files and every monthly "all inspections - year to
-- date" file since 2019/20. An inspection in several files is taken from the latest one (published_by).
-- An inspection in none of those is taken from a "latest inspections" file (the school's latest full inspection):
-- the year-to-date files restart each autumn by inspection date, so a summer inspection whose report comes out in
-- November is only there. Its URN, LAESTAB and school name are those given for the time of the inspection.
--
-- Judgements are kept as published, per grading scheme, in `judgements` (published field name -> value): grades
-- 1-4 (1 outstanding, 2 good, 3 requires improvement / satisfactory, 4 inadequate), 9 = no judgement, 8 = does not
-- apply, report-card grades as words. No mapping between schemes. A value published as an Excel date in January
-- 1900 (e.g. 09/01/1900, which is 9 formatted as a date) is put back to the number. Only overall effectiveness gets
-- its own typed column, and only where Ofsted gave one (to August 2024).
--
-- latest_file_current_urns: from the latest "latest inspections" file, the open schools whose latest inspection
-- this is although it was of another URN (a predecessor). lineage_id comes from lake.gias_school_lineage.
insert into lake.ofsted_inspections
with rows_ as (
    select source, source_kind, published_by, source_file, source_row, urn, inspection_number,
           map_agg(field, regexp_replace(value, '^0?([0-9])/01/1900$', '$1')) as m
    from incoming.ofsted_inspections_values
    where source_kind <> 'latest' and inspection_number is not null
    group by 1, 2, 3, 4, 5, 6, 7
),
ytd_fields as (
    select distinct field from incoming.ofsted_inspections_values where source_kind = 'year_to_date'
),
latest_full as (  -- only the fields describing the latest full inspection, i.e. those the year-to-date files share
    select v.source, v.source_kind, v.published_by, v.source_file, v.source_row, v.urn, v.inspection_number,
           map_agg(v.field, regexp_replace(v.value, '^0?([0-9])/01/1900$', '$1')) filter (where f.field is not null) as m,
           max(if(v.field = 'URN at time of latest full inspection', nullif(v.value, 'NULL'))) as urn_then,
           max(if(v.field = 'LAESTAB at time of latest full inspection', nullif(v.value, 'NULL'))) as laestab_then,
           max(if(v.field = 'School name at time of latest full inspection', nullif(v.value, 'NULL'))) as name_then
    from incoming.ofsted_inspections_values v
    left join ytd_fields f on f.field = v.field
    where v.source_kind = 'latest' and v.inspection_number is not null
      and v.inspection_number not in (select inspection_number from rows_)
    group by 1, 2, 3, 4, 5, 6, 7
),
all_rows as (
    select * from rows_
    union all
    select source, source_kind, published_by, source_file, source_row, coalesce(urn_then, urn), inspection_number,
           map_concat(m, map_filter(map(array['LAESTAB', 'School name'], array[laestab_then, name_then]),
                                    (k, v) -> v is not null))
    from latest_full
),
picked as (
    select * from (
        select r.*, row_number() over (partition by inspection_number order by published_by desc, source desc) as rn
        from all_rows r
    ) where rn = 1
),
latest as (  -- open schools whose latest inspections were of another URN
    select source, urn as current_urn, inspection_number as full_number, map_agg(field, value) as m
    from incoming.ofsted_inspections_values
    where source = (select max(source) from incoming.ofsted_inspections_values where source_kind = 'latest')
    group by 1, 2, 3
),
latest_links as (
    select number, current_urn from (
        select full_number as number, current_urn, element_at(m, 'URN at time of latest full inspection') as urn_then from latest
        union all
        select element_at(m, 'Inspection number of latest OEIF graded inspection'), current_urn,
               element_at(m, 'URN at time of latest OEIF graded inspection') from latest
        union all
        select element_at(m, 'Latest ungraded inspection number'), current_urn,
               element_at(m, 'URN at time of ungraded inspection') from latest
    )
    where number is not null and number <> 'NULL' and urn_then is not null and urn_then <> 'NULL' and urn_then <> current_urn
),
latest_agg as (
    select number, array_sort(array_agg(distinct current_urn)) as current_urns from latest_links group by 1
),
typed as (
    select
        p.*,
        coalesce(try(date_parse(element_at(m, 'Inspection start date'), '%d/%m/%Y')),
                 try(date_parse(element_at(m, 'Inspection start date'), '%Y-%m-%d'))) as start_ts,
        coalesce(try(date_parse(element_at(m, 'Inspection end date'), '%d/%m/%Y')),
                 try(date_parse(element_at(m, 'Inspection end date'), '%Y-%m-%d'))) as end_ts,
        coalesce(try(date_parse(element_at(m, 'Publication date'), '%d/%m/%Y')),
                 try(date_parse(substr(element_at(m, 'First published date'), 1, 10), '%Y-%m-%d'))) as pub_ts,
        try(date_parse(substr(element_at(m, 'Latest published date'), 1, 10), '%Y-%m-%d')) as latest_pub_ts
    from picked p
),
schemed as (
    select
        t.*,
        case when contains(map_keys(m), 'Inclusion') or contains(map_keys(m), 'Safeguarding standards') then 'report_card_2025'
             when contains(map_keys(m), 'Quality of education') and start_ts >= timestamp '2024-09-01' then 'eif_2024_no_overall_grade'
             when contains(map_keys(m), 'Quality of education') then 'eif_2019'
             when contains(map_keys(m), 'Quality of teaching, learning and assessment') then 'cif_2015'
             when start_ts < timestamp '2009-09-01' then 's5_2005'
             when start_ts < timestamp '2012-01-01' then 's5_2009'
             else 's5_2012' end as grading_scheme
    from typed t
)
select
    s.inspection_number,
    s.urn,
    nullif(element_at(m, 'LAESTAB'), 'NULL') as laestab,
    element_at(m, 'School name') as school_name,
    element_at(m, 'Ofsted phase') as ofsted_phase,
    coalesce(element_at(m, 'Type of education'), element_at(m, 'Type of school')) as type_of_education,
    element_at(m, 'Local authority') as local_authority,
    coalesce(element_at(m, 'Postcode'), element_at(m, 'Post code')) as postcode,
    element_at(m, 'Inspection type') as inspection_type,
    element_at(m, 'Inspection type grouping') as inspection_type_grouping,
    element_at(m, 'Event type grouping') as event_type_grouping,
    cast(start_ts as date) as inspection_start_date,
    cast(end_ts as date) as inspection_end_date,
    cast(pub_ts as date) as publication_date,
    cast(latest_pub_ts as date) as latest_publication_date,
    concat(cast(year(start_ts) - if(month(start_ts) < 9, 1, 0) as varchar), '/',
           substr(cast(year(start_ts) - if(month(start_ts) < 9, 1, 0) + 1 as varchar), 3, 2)) as academic_year,
    grading_scheme,
    if(try_cast(element_at(m, 'Overall effectiveness') as integer) between 1 and 4,
       try_cast(element_at(m, 'Overall effectiveness') as integer)) as overall_effectiveness,
    nullif(element_at(m, 'Overall effectiveness'), 'NULL') as overall_effectiveness_published,
    nullif(nullif(coalesce(element_at(m, 'Category of concern'), element_at(m, 'Category')), ''), 'NULL') as category_of_concern,
    nullif(coalesce(element_at(m, 'Outcomes for section 8 inspections'),
                    element_at(m, 'Outcomes for ungraded and monitoring inspections'),
                    element_at(m, 'Outcomes for S8 inspections that did not convert'),
                    element_at(m, 'Outcomes for legacy monitoring inspections')), 'NULL') as ungraded_outcome,
    nullif(coalesce(element_at(m, 'Did the latest section 8 inspection of a good or non-exempt outstanding school convert to a full inspection?'),
                    element_at(m, 'Did the latest section 8 inspection of a good or outstanding school convert to a full inspection?'),
                    element_at(m, 'Did the latest ungraded inspection convert to a graded inspection?'),
                    element_at(m, 'Did the latest S8 inspection convert to a full inspection?')), 'NULL') as converted_to_graded,
    map_filter(m, (k, v) -> v <> 'NULL' and not regexp_like(k, '(?i)previous|^web link|^LAESTAB$|^school name$|^ofsted phase$|^type of (education|school)$|^school open|^admissions policy$|^sixth form$|religious|^faith grouping$|region$|^local authority$|constituency$|^post ?code$|multi-academy|sponsor|IDACI|^total number of pupils$|^statutory (lowest|highest) age$|^inspection (type|type grouping|start date|end date)$|^event type grouping$|^publication date$|warning notices|^academic year$|^phase of school$|^dataview phase$|^predecessor urn|^schools open/closed|^school (opening|closing) date$|^reason for (opening|closure)$|^(first|latest) published date$|^time between inspections')) as judgements,
    map_filter(m, (k, v) -> v <> 'NULL' and regexp_like(k, '(?i)^web link|^school open|^admissions policy$|^sixth form$|religious|^faith grouping$|region$|constituency$|multi-academy|sponsor|IDACI|^total number of pupils$|^statutory (lowest|highest) age$|warning notices|^phase of school$|^dataview phase$|^schools open/closed|^school (opening|closing) date$|^reason for (opening|closure)$')) as school_context,
    nullif(coalesce(element_at(m, 'Previous inspection number'), element_at(m, 'Previous full inspection number'),
                    element_at(m, 'Inspection number of the previous inspection')), 'NULL') as previous_inspection_number,
    nullif(coalesce(element_at(m, 'URN at time of previous inspection'), element_at(m, 'URN at time of previous full inspection')), 'NULL') as previous_inspection_urn,
    nullif(coalesce(element_at(m, 'Does the previous inspection relate to the school in its current form?'),
                    element_at(m, 'Does the previous full inspection relate to the URN of the current school?')), 'NULL') as previous_inspection_relates_to_current_school,
    map_filter(m, (k, v) -> v <> 'NULL' and regexp_like(k, '(?i)previous') and not regexp_like(k, '(?i)number|date|^urn at|^laestab at|^school name at|^school type at|^does the previous|^academic year of')) as previous_judgements,
    nullif(element_at(m, 'Predecessor URN of schools converting to academy'), '') as predecessor_urn_published,
    l.lineage_id,
    coalesce(a.current_urns, cast(array[] as array(varchar))) as latest_file_current_urns,
    s.source,
    s.source_file,
    s.published_by
from schemed s
left join latest_agg a on a.number = s.inspection_number
left join lake.gias_school_lineage l on l.urn = s.urn
