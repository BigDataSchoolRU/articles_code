-- Cassandra 5.0, cqlsh; схема демо: две оперативные таблицы для REST API
CREATE KEYSPACE IF NOT EXISTS transit
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- последняя позиция машины: ключ vehicle_id
CREATE TABLE IF NOT EXISTS transit.vehicle_last (
  vehicle_id text PRIMARY KEY,
  route_id text,
  event_time timestamp,
  lat double,
  lon double,
  speed double,
  segment_id text,
  confidence double
);

-- метрики участка по минутным окнам: партиция (маршрут, участок), окно в кластеризации
CREATE TABLE IF NOT EXISTS transit.segment_metrics (
  route_id text,
  segment_id text,
  window_start timestamp,
  n_positions bigint,
  speed_sum double,
  avg_speed double,
  PRIMARY KEY ((route_id, segment_id), window_start)
) WITH CLUSTERING ORDER BY (window_start ASC);
