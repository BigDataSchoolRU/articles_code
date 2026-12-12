-- dbt-core 1.11.2; витрина выручки по клиентам
select customer_id, customer_name, sum(amount) as revenue, count(*) as orders_cnt
from {{ ref('int_orders_enriched') }}
group by 1, 2
