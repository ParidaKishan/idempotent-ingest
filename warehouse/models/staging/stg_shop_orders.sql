-- one row per order = the latest version we got
-- (raw keeps every version, e.g. placed -> cancelled shows up twice there)
with versions as (
    select
        *,
        row_number() over (partition by order_id order by updated_at desc) as rn
    from {{ source('raw', 'raw_shop_orders') }}
)

select
    order_id,
    customer_id,
    material_id,
    quantity,
    status,
    order_date,
    updated_at as last_updated_at
from versions
where rn = 1
