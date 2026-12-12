-- dbt-core 1.11.2; витрина независимой ветки
select method, count(*) as cnt
from {{ ref('stg_payments') }}
group by 1
