# B-tree

Код к статье [B-tree](https://bigdataschool.ru/wiki/b_tree/).

B-tree индекс PostgreSQL 18 изнутри и в планах запросов. Через `pageinspect` видно метастраницу,
корень, внутренние страницы и листья индекса на 1 млн строк, high key и двусвязный список листьев,
а также эффект дедупликации. Через `EXPLAIN (ANALYZE, BUFFERS)` видно, какие запросы индекс
ускоряет (точечный поиск, диапазон, сортировка, Index Only Scan, skip scan) и какие нет.

## Состав

| Файл | Что делает |
|---|---|
| `btree_structure.sql` | таблица `orders` на 1 млн строк, `bt_metap`, `bt_multi_page_stats`, `bt_page_stats`, `bt_page_items`, размер индекса с дедупликацией и без |
| `btree_explain.sql` | семь планов `EXPLAIN (ANALYZE, BUFFERS)`: точечный поиск, диапазон, `ORDER BY ... LIMIT`, Index Only Scan, Seq Scan без индекса, функция над колонкой, skip scan |
| `btree_demo.sh` | пересоздаёт базу `b_tree_demo` и прогоняет оба SQL-файла |
| `RUNBOOK.md` | пошаговый запуск и ожидаемый вывод |

## Окружение

PostgreSQL 18 с contrib-модулем `pageinspect` (входит в стандартную поставку), клиент `psql`,
`createdb` и `dropdb` в `PATH`, пользователь с правом создавать базы.

## Запуск

```bash
./btree_demo.sh            # база b_tree_demo
DB=my_db ./btree_demo.sh   # другое имя базы
```
