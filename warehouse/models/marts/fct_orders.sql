select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.status,
    o.material_id,
    m.material_description,
    o.quantity,
    m.unit_price,
    round(o.quantity * m.unit_price, 2) as order_revenue,
    case when o.status = 'cancelled' then 1 else 0 end as is_cancelled
from {{ ref('stg_shop_orders') }} o
left join {{ ref('stg_sap_materials') }} m on o.material_id = m.material_id
