-- cancelled orders still count as orders, they just don't add revenue
select
    order_date,
    count(*) as orders,
    sum(is_cancelled) as cancelled_orders,
    round(sum(case when is_cancelled = 0 then order_revenue else 0 end), 2) as revenue
from {{ ref('fct_orders') }}
group by order_date
