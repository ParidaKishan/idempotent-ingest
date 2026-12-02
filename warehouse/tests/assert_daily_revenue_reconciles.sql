-- report revenue should add up to fct revenue (non cancelled only)
select *
from (
    select
        (select round(sum(revenue), 2) from {{ ref('rpt_daily_revenue') }}) as rpt,
        (select round(sum(order_revenue), 2) from {{ ref('fct_orders') }} where is_cancelled = 0) as fct
) t
where abs(rpt - fct) > 0.01
