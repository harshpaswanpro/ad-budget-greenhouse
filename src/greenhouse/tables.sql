-- An order belongs to the last click before it. A few orders list two such rows, so each order is kept once.
create or replace table orders as
select cid, arg_max(campaign, t) as campaign, max(day) as day, max(t) as t, arg_max(uid, t) as uid, arg_max(cpo, t) as cpo
from ads where credited = 1 and click = 1 and click_pos = click_nb - 1
group by cid;

create or replace table daily as
with seen as (select campaign, day, count(*) as views, sum(click) as clicks, sum(cost) as cost from ads group by all),
sold as (select campaign, day, count(*) as orders, sum(cpo) as worth from orders group by all)
select seen.*, coalesce(orders, 0) as orders, coalesce(worth, 0) as worth from seen left join sold using (campaign, day);

-- How many times had this person already been shown this campaign?
create or replace table repeats as
with numbered as (select uid, campaign, t, click, cost, row_number() over (partition by uid, campaign order by t, click desc, cost) as nth from ads),
first_match as (select uid, campaign, t, min(nth) as nth from numbered where click = 1 group by all),
sold as (select nth, count(*) as orders, sum(cpo) as worth from orders join first_match using (uid, campaign, t) group by all),
seen as (select nth, count(*) as views, sum(click) as clicks, sum(cost) as cost from numbered group by all)
select seen.*, coalesce(orders, 0) as orders, coalesce(worth, 0) as worth from seen left join sold using (nth);
