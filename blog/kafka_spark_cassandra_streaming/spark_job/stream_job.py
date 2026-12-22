# PySpark в apache/spark:4.2.1 через spark-submit --packages (spark-sql-kafka-0-10_2.13:4.2.1, spark-cassandra-connector_2.13:3.5.1); совместимость коннектора 3.5.1 со Spark 4.2.1 не подтверждена документацией, проверяется прогоном
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window

from geometry import (SIGMA, RADIUS, CONF_MIN, W_OFF, LAT0, LON0, M_PER_DEG, COS0, ROUTES, segments)

KAFKA = 'kafka:19092'
TOPIC = 'vehicle_positions'
KS = 'transit'
CKPT = '/tmp/ckpt_demo'
CASS = 'org.apache.spark.sql.cassandra'

spark = SparkSession.builder.appName('transit-stream').getOrCreate()
spark.sparkContext.setLogLevel('WARN')

STATS = {'after_dedup': 0, 'matched': 0, 'low_conf': 0, 'off_route': 0, 'batches': 0}


def log(msg):
    print('JOB ' + msg, flush=True)


# Геометрия маршрутов как статичная таблица: по одной строке на маршрут, участки лежат массивом
rows = [(r, segments(r)) for r in ROUTES]
routes_df = spark.createDataFrame(
    rows, 'route_id string, segs array<struct<seg_id:string,ax:double,ay:double,qx:double,qy:double>>')

# Проекция точки на отрезок и расстояние до него; всё на колоночных выражениях, без Python UDF
T = ('greatest(0.0D, least(1.0D, ((x-s.ax)*(s.qx-s.ax)+(y-s.ay)*(s.qy-s.ay))'
     '/(pow(s.qx-s.ax,2)+pow(s.qy-s.ay,2))))')
DIST = f'sqrt(pow(x-(s.ax+{T}*(s.qx-s.ax)),2)+pow(y-(s.ay+{T}*(s.qy-s.ay)),2))'
CAND = f'filter(transform(segs, s -> struct(s.seg_id AS seg_id, {DIST} AS d)), c -> c.d <= {RADIUS})'


def match(df):
    # Упрощённое сопоставление: кандидаты-отрезки в радиусе 75 м плюс состояние «вне маршрута».
    # Уверенность = вес лучшего кандидата / (сумма весов + вес вне маршрута). Это не HMM и не Витерби.
    m = (df.withColumn('x', (F.col('lon') - LON0) * M_PER_DEG * COS0)
           .withColumn('y', (F.col('lat') - LAT0) * M_PER_DEG)
           .join(F.broadcast(routes_df), 'route_id')
           .withColumn('cand', F.expr(CAND))
           .withColumn('n_cand', F.size('cand'))
           .withColumn('best_d', F.expr('array_min(transform(cand, c -> c.d))'))
           .withColumn('w_sum', F.expr(f'aggregate(cand, CAST(0 AS DOUBLE), (acc, c) -> acc + exp(-pow(c.d,2)/{2 * SIGMA ** 2}))'))
           .withColumn('segment_id', F.expr('try_element_at(filter(cand, c -> c.d = best_d), 1).seg_id')))
    m = m.withColumn('confidence', F.when(F.col('n_cand') > 0,
                     F.exp(-F.pow('best_d', 2) / (2 * SIGMA ** 2)) / (F.col('w_sum') + W_OFF)).otherwise(0.0))
    return m.withColumn('status', F.when(F.col('n_cand') == 0, 'off_route')
                        .when(F.col('confidence') < CONF_MIN, 'low_conf').otherwise('matched'))


def process(batch_df, batch_id):
    batch_df.persist()
    n = batch_df.count()
    m = match(batch_df).persist()
    cnt = {r['status']: r['count'] for r in m.groupBy('status').count().collect()}
    ok = m.where(F.col('status') == 'matched')

    # vehicle_last: последняя сопоставленная позиция каждой машины в микропакете
    w = Window.partitionBy('vehicle_id').orderBy(F.col('event_time').desc())
    last = (ok.withColumn('rn', F.row_number().over(w)).where('rn = 1')
              .select('vehicle_id', 'route_id', 'event_time', 'lat', 'lon', 'speed', 'segment_id', 'confidence'))
    nveh = last.count()
    last.write.format(CASS).options(keyspace=KS, table='vehicle_last').mode('append').save()

    # segment_metrics: агрегат по минутному окну; чтобы не затереть частичные окна прошлых пакетов, складываем с прочитанным
    agg = (ok.groupBy(F.window('event_time', '1 minute').alias('w'), 'route_id', 'segment_id')
             .agg(F.count('*').alias('n_new'), F.sum('speed').alias('s_new'))
             .select('route_id', 'segment_id', F.col('w.start').alias('window_start'), 'n_new', 's_new'))
    old = (spark.read.format(CASS).options(keyspace=KS, table='segment_metrics').load()
                .select('route_id', 'segment_id', 'window_start',
                        F.col('n_positions').alias('n_old'), F.col('speed_sum').alias('s_old')))
    keys = ['route_id', 'segment_id', 'window_start']
    merged = (agg.join(old, keys, 'left')
                 .select(*keys,
                         (F.col('n_new') + F.coalesce(F.col('n_old'), F.lit(0))).alias('n_positions'),
                         (F.col('s_new') + F.coalesce(F.col('s_old'), F.lit(0.0))).alias('speed_sum'))
                 .withColumn('avg_speed', F.col('speed_sum') / F.col('n_positions')))
    res = merged.collect()  # окон мало, фиксируем результат до записи, чтобы не читать и писать таблицу в одном плане
    if res:
        spark.createDataFrame(res, merged.schema).write.format(CASS).options(
            keyspace=KS, table='segment_metrics').mode('append').save()

    STATS['after_dedup'] += n
    STATS['matched'] += cnt.get('matched', 0)
    STATS['low_conf'] += cnt.get('low_conf', 0)
    STATS['off_route'] += cnt.get('off_route', 0)
    STATS['batches'] += 1
    log(f'batch={batch_id} rows_after_dedup={n} matched={cnt.get("matched", 0)} '
        f'low_conf={cnt.get("low_conf", 0)} off_route={cnt.get("off_route", 0)} '
        f'vehicle_last_rows={nveh} segment_windows={len(res)}')
    m.unpersist()
    batch_df.unpersist()


SCHEMA = 'vehicle_id string, route_id string, ts long, lat double, lon double, speed double'
raw = (spark.readStream.format('kafka')
       .option('kafka.bootstrap.servers', KAFKA).option('subscribe', TOPIC)
       .option('startingOffsets', 'earliest').option('maxOffsetsPerTrigger', 250).load())

# Дедупликация по (vehicle_id, event_time); watermark ограничивает размер состояния
parsed = (raw.select(F.from_json(F.col('value').cast('string'), SCHEMA).alias('m')).select('m.*')
          .withColumn('event_time', F.col('ts').cast('timestamp'))
          .withWatermark('event_time', '2 minutes')
          .dropDuplicates(['vehicle_id', 'event_time']))

# availableNow: вычитать всё накопленное микропакетами и остановиться; checkpoint хранит смещения и состояние дедупликации
q = (parsed.writeStream.foreachBatch(process).option('checkpointLocation', CKPT)
     .trigger(availableNow=True).start())
q.awaitTermination()

input_rows = sum(p['numInputRows'] for p in q.recentProgress)
log(f'TOTAL input={input_rows} after_dedup={STATS["after_dedup"]} matched={STATS["matched"]} '
    f'low_conf={STATS["low_conf"]} off_route={STATS["off_route"]} batches={STATS["batches"]}')
spark.stop()
