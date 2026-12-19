-- Trino 476 (trinodb/trino:476. Свойство join_distribution_type по документации Trino, вывод появится только после прогона. Происхождение: проверено прогоном на стенде 2026-12-19.
-- Шаг 3. Один и тот же запрос, два способа распределить join.
-- Число узлов не меняется, меняется только то, какие строки и куда едут по сети.

-- BROADCAST: build-сторона (customer) целиком копируется на каждый воркер,
-- orders не перемещается. В плане ожидаем Distribution: REPLICATED.
SET SESSION join_distribution_type = 'BROADCAST';

EXPLAIN (TYPE DISTRIBUTED)
SELECT
    c.mktsegment,
    count(*)          AS orders_cnt,
    sum(o.totalprice) AS revenue
FROM tpch.sf1.orders AS o
JOIN tpch.sf1.customer AS c
  ON o.custkey = c.custkey
GROUP BY c.mktsegment;

-- PARTITIONED: обе таблицы перераспределяются по хешу custkey,
-- строки с одинаковым ключом сходятся на одном воркере.
-- В плане ожидаем Distribution: PARTITIONED и фрагмент [HASH] с двумя RemoteSource на входе join.
SET SESSION join_distribution_type = 'PARTITIONED';

EXPLAIN (TYPE DISTRIBUTED)
SELECT
    c.mktsegment,
    count(*)          AS orders_cnt,
    sum(o.totalprice) AS revenue
FROM tpch.sf1.orders AS o
JOIN tpch.sf1.customer AS c
  ON o.custkey = c.custkey
GROUP BY c.mktsegment;

-- Возвращаем значение по умолчанию
RESET SESSION join_distribution_type;
