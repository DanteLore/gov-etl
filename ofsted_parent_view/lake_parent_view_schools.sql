-- lake.parent_view_schools: one row per school x Parent View period, from lake.parent_view_responses: submissions,
-- response rate, and three headline percentages picked by question text within each question set:
--   pct_recommend: "Yes" to "Would you recommend this school to another parent?" (pv2014 Q12, pv2025 Q10) or
--                  "I would recommend this school to another parent." (pv2019 Q14);
--   pct_happy:     Strongly agree + Agree to "My child is happy at this school" (Q1 in every set);
--   pct_safe:      Strongly agree + Agree to "My child feels safe at this school" (Q2 in every set).
-- Null where the answers are flagged (no responses / all zero). The pv2025 set adds "Neither agree nor disagree",
-- so pct_happy and pct_safe are not like-for-like across sets.
insert into lake.parent_view_schools
with r as (
    select *,
           case when lower(question_text) like '%recommend this school to another parent%' then 'recommend'
                when lower(question_text) like 'my child is happy at this school%' then 'happy'
                when lower(question_text) like 'my child feels safe at this school%' then 'safe'
           end as headline
    from lake.parent_view_responses
)
select
    period,
    max(period_start) as period_start,
    max(period_end) as period_end,
    max(period_basis) as period_basis,
    max(published_on) as published_on,
    max(question_set) as question_set,
    urn,
    max(laestab) as laestab,
    max(lineage_id) as lineage_id,
    max(school_name) as school_name,
    max(local_authority) as local_authority,
    max(ofsted_region) as ofsted_region,
    max(ofsted_phase) as ofsted_phase,
    max(submissions) as submissions,
    max(response_rate_pct) as response_rate_pct,
    bool_or(below_response_threshold) as below_response_threshold,
    if(count_if(headline = 'recommend' and value_flag is not null) = 0,
       sum(if(headline = 'recommend' and answer_option = 'Yes', pct))) as pct_recommend,
    if(count_if(headline = 'happy' and value_flag is not null) = 0,
       sum(if(headline = 'happy' and answer_option in ('Strongly agree', 'Agree'), pct))) as pct_happy,
    if(count_if(headline = 'safe' and value_flag is not null) = 0,
       sum(if(headline = 'safe' and answer_option in ('Strongly agree', 'Agree'), pct))) as pct_safe,
    max(if(headline = 'recommend', question_id)) as recommend_question_id,
    max(if(headline = 'happy', question_id)) as happy_question_id,
    max(if(headline = 'safe', question_id)) as safe_question_id,
    count_if(value_flag is not null) as flagged_answer_values,
    max(source_file) as source_file
from r
group by period, urn
