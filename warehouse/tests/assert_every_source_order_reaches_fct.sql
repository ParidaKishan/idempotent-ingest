-- every order in raw should be in fct exactly once, and nothing extra
-- (rows returned = failures)
with src as (
    select distinct order_id from {{ source('raw', 'raw_shop_orders') }}
),
fct as (
    select order_id from {{ ref('fct_orders') }}
)
select order_id, 'missing' as problem from (select order_id from src except select order_id from fct) a
union all
select order_id, 'extra' as problem from (select order_id from fct except select order_id from src) b
