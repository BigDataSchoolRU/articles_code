# Код к статьям блога BigDataSchool

Одна подпапка на статью. Внутри каждой лежат файлы кода и публичный RUNBOOK с пошаговым прогоном,
в части папок есть ещё README с составом.

| Папка | Статья |
|---|---|
| [airflow_clickhouse_provider](airflow_clickhouse_provider/) | [Провайдер ClickHouse для Airflow: загрузка без дублей](https://bigdataschool.ru/blog/news/airflow-clickhouse-provider/) |
| [duckdb_lake_catalog](duckdb_lake_catalog/) | [Каталог озера данных на DuckDB: views, DuckLake, Iceberg](https://bigdataschool.ru/blog/news/duckdb-lake-catalog/) |
| [iceberg_table_statistics](iceberg_table_statistics/) | [Статистика таблиц Iceberg: Puffin, NDV и планы Trino](https://bigdataschool.ru/blog/news/iceberg-table-statistics/) |
| [kafka_consumer_rebalance_protocol](kafka_consumer_rebalance_protocol/) | [Ребалансировка в Kafka 4: KIP-848 против classic](https://bigdataschool.ru/blog/news/kafka-consumer-rebalance-protocol/) |
| [duckdb_local_analytics](duckdb_local_analytics/) | [DuckDB для локальной аналитики: SQL по файлам без сервера БД](https://bigdataschool.ru/blog/news/duckdb-local-analytics/) |
| [iceberg_ctas_rtas_atomicity](iceberg_ctas_rtas_atomicity/) | [Атомарные CTAS и RTAS в Apache Iceberg: каталог, staging и откат на живом прогоне](https://bigdataschool.ru/blog/news/iceberg-ctas-rtas-atomicity/) |
| [pandas_polars_duckdb_spark](pandas_polars_duckdb_spark/) | [pandas, Polars, DuckDB и PySpark на слабой машине: как устроены движки и какой выбрать](https://bigdataschool.ru/blog/news/pandas-polars-duckdb-spark/) |
| [vortex_vs_parquet](vortex_vs_parquet/) | [Vortex vs Parquet: что новый колоночный формат даёт на живом прогоне и чего ему не хватает до Iceberg](https://bigdataschool.ru/blog/news/vortex-vs-parquet/) |
| [dbt_state_slim_ci](dbt_state_slim_ci/) | [dbt slim CI на state и defer: как пересобирать только изменённые модели](https://bigdataschool.ru/blog/news/dbt-state-slim-ci/) |
| [clickhouse_cost_optimization](clickhouse_cost_optimization/) | [Оптимизация стоимости ClickHouse: кодеки, tiered storage, TTL и лимиты вычислений на прогоне 26.8](https://bigdataschool.ru/blog/news/clickhouse-cost-optimization/) |
| [kafka_peak_capacity](kafka_peak_capacity/) | [Почему Kafka держит обычный трафик и падает на пике: запас под отказ брокера, шторм повторов и отставание после всплеска](https://bigdataschool.ru/blog/news/kafka-peak-capacity/) |
| [duckdb_polars_benchmark](duckdb_polars_benchmark/) | [Бенчмарк DuckDB и Polars: пять своих тестов, профилирование и поиск причины разрыва](https://bigdataschool.ru/blog/news/duckdb-polars-benchmark/) |
| [ai_agent_guardrails](ai_agent_guardrails/) | [Guardrails для AI-агента: пять ограничений ущерба на Pydantic и SQLite с прогоном pytest](https://bigdataschool.ru/blog/news/ai-agent-guardrails/) |
| [json_type_text_search](json_type_text_search/) | [Как искать по тексту внутри JSON в ClickHouse с типом JSON и text-индексом](https://bigdataschool.ru/blog/news/json-type-text-search/) |
| [coding_agent_harness](coding_agent_harness/) | [Coding agent harness с нуля: цикл, tools и контроль состояния](https://bigdataschool.ru/blog/news/coding-agent-harness/) |
| [serverless_ai_agent](serverless_ai_agent/) | [Serverless ИИ-агент на LangGraph: как вынести состояние из процесса и запустить агента как функцию](https://bigdataschool.ru/blog/news/serverless-ai-agent/) |
| [clickhouse_shuffle_random_rows](clickhouse_shuffle_random_rows/) | [SHUFFLE против ORDER BY rand(): как быстро выбрать случайные строки в ClickHouse](https://bigdataschool.ru/blog/news/clickhouse-shuffle-random-rows/) |
| [kafka_consumer_offsets_internals](kafka_consumer_offsets_internals/) | [Куда Kafka пишет прогресс консьюмера и как его сбросить](https://bigdataschool.ru/blog/news/kafka-consumer-offsets-internals/) |
| [dbt_airflow_cosmos](dbt_airflow_cosmos/) | [dbt-проект как DAG Airflow через Cosmos](https://bigdataschool.ru/blog/news/dbt-airflow-cosmos/) |
| [spark_job_execution_internals](spark_job_execution_internals/) | [Что происходит с заданием Spark после action. Планы, стадии, shuffle, AQE и задачи в журнале событий](https://bigdataschool.ru/blog/news/spark-job-execution-internals/) |
| [kafka_event_streaming_platform](kafka_event_streaming_platform/) | [От одного брокера к рабочей платформе событий на Kafka 4.x KRaft](https://bigdataschool.ru/blog/news/kafka-event-streaming-platform/) |
| [post_quantum_cryptography_basics](post_quantum_cryptography_basics/) | [Постквантовое шифрование простыми словами, ключи, протоколы и подписи](https://bigdataschool.ru/blog/news/post-quantum-cryptography-basics/) |
| [post_quantum_device_check](post_quantum_device_check/) | [Как проверить постквантовую защиту iPhone, Android, Mac, ПК и Wi-Fi](https://bigdataschool.ru/blog/news/post-quantum-device-check/) |
| [duckdb_vs_spark_sql_tpch](duckdb_vs_spark_sql_tpch/) | [DuckDB и Spark SQL на TPC-H SF 1: свой замер и места, где Spark ещё нужен](https://bigdataschool.ru/blog/news/duckdb-vs-spark-sql-tpch/) |
| [post_quantum_key_rotation](post_quantum_key_rotation/) | [Постквантовая криптография на практике, что менять в почте, кошельках, SSH и PGP уже сейчас](https://bigdataschool.ru/blog/news/post-quantum-key-rotation/) |
| [llm_eval_harness_python](llm_eval_harness_python/) | [Как собрать eval harness для LLM на Python и поймать регресс промпта](https://bigdataschool.ru/blog/news/llm-eval-harness-python/) |
| [kafka_producer_partitioning](kafka_producer_partitioning/) | [Как продюсер Kafka решает, в какую партицию писать запись](https://bigdataschool.ru/blog/news/kafka-producer-partitioning/) |
| [kafka_spark_cassandra_streaming](kafka_spark_cassandra_streaming/) | [Потоковая аналитика на Kafka, Spark и Cassandra: от пакетного разбора транспорта к настоящему стриму](https://bigdataschool.ru/blog/news/kafka-spark-cassandra-streaming/) |
| [agent_harness_silent_bugs](agent_harness_silent_bugs/) | [Ошибки обвязки ИИ-агента, которые не видны в логах, и как их ловить тестами с fake-моделью LangChain](https://bigdataschool.ru/blog/news/agent-harness-silent-bugs/) |
| [agent_tool_call_cache](agent_tool_call_cache/) | [Speculative decoding ускоряет токены, а кэш вызовов инструментов ИИ-агента убирает повторные вызовы](https://bigdataschool.ru/blog/news/agent-tool-call-cache/) |
