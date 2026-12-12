-- dbt-core 1.11.2; промежуточная модель, её правим в демо
select
    o.order_id,
    o.customer_id,
    c.name as customer_name,
    o.amount as amount
from {{ ref('stg_orders') }} o
join {{ ref('stg_customers') }} c using (customer_id)
