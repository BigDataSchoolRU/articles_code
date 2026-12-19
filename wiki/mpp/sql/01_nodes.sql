-- Trino 476 (trinodb/trino:476. Запрос по документации system connector, вывод появится только после прогона. Происхождение: проверено прогоном на стенде 2026-12-19.
-- Шаг 1. Состав кластера: один координатор и два воркера.
-- Каждый узел это отдельный процесс со своими CPU и памятью; общая у них только сеть.
SELECT
    node_id,
    http_uri,
    node_version,   -- фактическая версия Trino на стенде
    coordinator,    -- true только у координатора
    state           -- ожидаем active у всех трёх
FROM system.runtime.nodes
ORDER BY coordinator DESC, node_id;
