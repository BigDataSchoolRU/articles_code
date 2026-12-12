-- dbt-core 1.11.2; staging клиентов
select id as customer_id, name
from {{ ref('raw_customers') }}
