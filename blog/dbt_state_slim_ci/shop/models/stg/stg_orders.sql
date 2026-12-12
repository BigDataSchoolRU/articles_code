-- dbt-core 1.11.2; staging заказов
select id as order_id, customer_id, amount
from {{ ref('raw_orders') }}
