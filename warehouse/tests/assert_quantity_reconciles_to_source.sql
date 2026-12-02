-- total qty in fct vs latest version of each order in raw
-- if a file got loaded twice or a change got missed these won't match
with latest as (
    select order_id, quantity
    from (
        select order_id, quantity,
               row_number() over (partition by order_id order by updated_at desc) as rn
        from {{ source('raw', 'raw_shop_orders') }}
    ) v
    where rn = 1
)
select *
from (
    select
        (select sum(quantity) from latest) as src_qty,
        (select sum(quantity) from {{ ref('fct_orders') }}) as fct_qty
) t
where src_qty <> fct_qty
