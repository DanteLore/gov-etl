-- lake.parent_view_responses: one row per school x Parent View period x question x answer option, from
-- incoming.ofsted_parent_view_values (school-level data, January 2018 on; schools with 10 or more submissions only).
-- pct is the percentage of the school's submissions in the period giving that answer, 0-100 (the 2018-2025 xlsx
-- publish fractions; they are scaled here). A value published as [w] (no responses to the question), or a question
-- whose every answer was published as 0 (the 2018-2025 files show no responses, or suppressed SEND answers, as
-- zeros), or a malformed cell, is null with value_flag set: never zero. Answer options published as [z] (not an
-- option for the question) are left out. Questions are kept as published within their question set; question_id is
-- <question_set>_<question number>. question_text is the text on the question's first answer column (one 2026 column
-- is labelled with the next question's text).
insert into lake.parent_view_responses
with v as (
    select *,
           try_cast(value as double) as num,
           sum(coalesce(try_cast(value as double), 0)) over (partition by period, urn, question_number) as question_total,
           count_if(try_cast(value as double) is not null) over (partition by period, urn, question_number) as question_numbers,
           first_value(question_text) over (partition by period, urn, question_number order by answer_order) as first_text
    from incoming.ofsted_parent_view_values
    where value <> '[z]'
),
f as (
    select v.*,
           case when value = '[w]' then 'no_responses'
                when value = '' then 'blank'
                when num is null then 'malformed'
                when question_total = 0 and question_numbers > 0 then 'all_zero'
           end as value_flag
    from v
)
select
    f.period,
    f.period_start,
    f.period_end,
    date_diff('day', f.period_start, f.period_end) as period_days,
    case when date_diff('day', f.period_start, f.period_end) between 358 and 372 then 'rolling_365_days'
         else 'since_question_change' end as period_basis,
    f.published_on,
    f.question_set,
    concat(f.question_set, '_', lower(f.question_number)) as question_id,
    f.question_number,
    f.first_text as question_text,
    f.answer_option,
    f.answer_order,
    case when f.value_flag is null then if(f.value_scale = 'fraction', f.num * 100, f.num) end as pct,
    f.value as value_published,
    f.value_flag,
    f.urn,
    g.laestab,
    l.lineage_id,
    f.school_name,
    f.local_authority,
    f.ofsted_region,
    f.ofsted_phase,
    cast(f.submissions as integer) as submissions,
    if(f.value_scale = 'fraction', try_cast(f.response_rate as double) * 100, try_cast(f.response_rate as double)) as response_rate_pct,
    cast(f.submissions as integer) < 10 as below_response_threshold,
    f.source_file
from f
left join lake.gias_establishments g on g.urn = f.urn
left join lake.gias_school_lineage l on l.urn = f.urn
