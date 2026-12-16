-- Пин: Apache Hive из образа apache/hive:4.0.1, клиент Beeline. Происхождение: сценарий составлен по документации HiveQL (DDL, EXPLAIN, SHOW PARTITIONS, DESCRIBE FORMATTED); вывод даёт только реальный прогон.

-- Какой движок выполнения активен в этом образе
SET hive.execution.engine;

CREATE DATABASE IF NOT EXISTS demo;
USE demo;

-- Партиции: каждая страна это отдельный каталог в хранилище; формат ORC
CREATE TABLE sales (
  id INT,
  product STRING,
  amount DOUBLE
)
PARTITIONED BY (country STRING)
STORED AS ORC;

-- Статическая загрузка в две партиции
INSERT INTO sales PARTITION (country='ru') VALUES (1,'book',10.5),(2,'pen',2.0),(3,'lamp',30.0);
INSERT INTO sales PARTITION (country='de') VALUES (4,'book',11.0),(5,'desk',150.0);

-- Фильтр по партиции: Hive читает только каталог country=ru
SELECT id, product, amount FROM sales WHERE country='ru' ORDER BY id;

-- Агрегат по всем партициям
SELECT country, COUNT(*) AS cnt, SUM(amount) AS total FROM sales GROUP BY country ORDER BY country;

-- Метаданные из Metastore: список партиций
SHOW PARTITIONS sales;

-- План запроса: в нём видно, что при фильтре по партиции сканируется только нужная
EXPLAIN SELECT product, SUM(amount) FROM sales WHERE country='ru' GROUP BY product;

-- EXPLAIN DEPENDENCY показывает, какие таблицы и партиции затронуты
EXPLAIN DEPENDENCY SELECT product FROM sales WHERE country='ru';

-- Схема, формат, расположение данных, свойства таблицы
DESCRIBE FORMATTED sales;
