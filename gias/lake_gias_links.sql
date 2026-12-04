-- lake.gias_links: GIAS links between URNs from the latest snapshot in incoming.gias_links, one row per link as
-- published (each link usually appears twice, once from each side: "Successor" on the old URN, "Predecessor" on the
-- new one). link_direction says which side link_urn is on; link_kind groups the published link types.
insert into lake.gias_links
with src as (
    select * from incoming.gias_links where snapshot = (select max(snapshot) from incoming.gias_links)
)
select
    urn,
    link_urn,
    nullif(link_name, '') as link_name,
    link_type,
    case when link_type like 'Predecessor%' then 'predecessor'
         when link_type like 'Successor%' then 'successor'
         else 'other' end as link_direction,
    case when lower(link_type) like '%split%' then 'split'
         when lower(link_type) like '%merged%' or lower(link_type) like '%amalgamat%' then 'merger'
         when link_type in ('Predecessor', 'Successor') then 'plain'
         else 'other' end as link_kind,
    cast(try(date_parse(nullif(link_established_date, ''), '%d-%m-%Y')) as date) as link_established_date,
    snapshot
from src
