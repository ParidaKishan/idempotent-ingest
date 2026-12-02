select
    material_id,
    description as material_description,
    unit_price,
    updated_at as last_updated_at
from {{ source('raw', 'raw_sap_materials') }}
