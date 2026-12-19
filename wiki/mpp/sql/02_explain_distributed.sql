-- Trino 476 (trinodb/trino:476. Запросы по документации EXPLAIN и коннектора tpch, вывод появится только после прогона. Происхождение: проверено прогоном на стенде 2026-12-19.
-- Шаг 2. Распределённый план join + group by на встроенных данных tpch.sf1 (загрузка не нужна).

-- Какой режим распределения join сейчас стоит в сессии (по умолчанию AUTOMATIC: выбирает оптимизатор по статистике)
SHOW SESSION LIKE 'join_distribution_type';

-- EXPLAIN (TYPE DISTRIBUTED) режет план на фрагменты (Fragment N [SINGLE|HASH|SOURCE]).
-- На что смотреть в выводе:
--   * Fragment с [SOURCE] читает таблицы на воркерах параллельно по сплитам;
--   * RemoteSource / Output partitioning это точки сетевого обмена между фрагментами;
--   * строка Distribution у InnerJoin: REPLICATED (broadcast) или PARTITIONED (redistribute по хешу ключа);
--   * Fragment 0 [SINGLE] собирает итог (gather).
EXPLAIN (TYPE DISTRIBUTED)
SELECT
    c.mktsegment,
    count(*)          AS orders_cnt,
    sum(o.totalprice) AS revenue
FROM tpch.sf1.orders AS o
JOIN tpch.sf1.customer AS c
  ON o.custkey = c.custkey
GROUP BY c.mktsegment;

-- Тот же запрос всерьёз: проверяем, что план исполняется на двух воркерах и даёт результат
SELECT
    c.mktsegment,
    count(*)          AS orders_cnt,
    sum(o.totalprice) AS revenue
FROM tpch.sf1.orders AS o
JOIN tpch.sf1.customer AS c
  ON o.custkey = c.custkey
GROUP BY c.mktsegment
ORDER BY c.mktsegment;
