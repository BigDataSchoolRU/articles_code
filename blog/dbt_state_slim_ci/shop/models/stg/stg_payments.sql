-- dbt-core 1.11.2; независимая ветка: платежи
select id as payment_id, order_id, method
from {{ ref('raw_payments') }}
