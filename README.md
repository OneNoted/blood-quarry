# Quarry

Query CSV files with a small relational database written in Blood.

## Build

Install [Blood](https://github.com/anomalyco/blood) and put it on your PATH. [mise](https://mise.jdx.dev/) runs the tasks below.

```sh
mise run build
build/quarry --help
mise run test
```

Run `build/quarry normalize examples/orders.csv` to validate quoting and convert record separators to LF. Errors name the line.

## Query files

```sh
build/quarry 'select product, sum(price * units) as total
  from sales
  group by product
  order by total desc' examples/sales.csv
```

```csv
product,total
Mug,36
Coffee,25.80
Tea,16.40
```

A file is the table with its name. Other table names take the remaining files in order. Quote unusual names with double quotes. Column matching ignores ASCII case. A table needs a header with distinct nonempty names and a consistent field count.

An empty unquoted field is NULL. Whole numbers that fit 64 bits and decimals such as `19.90` are numbers. Everything that would not print the same again stays text: leading zeros, `1e-05`, `1,234.50`, more than 28 digits, and every quoted field. To store an empty string, use `""`. `quarry profile FILE` counts how the values were read.

A mistake is shown in its place:

```sh
build/quarry 'select product, sum(prise) from sales group by product' examples/sales.csv
```

```text
quarry: line 1: no such column: prise
  select product, sum(prise) from sales group by product
                      ^
  the columns are product, region, price, units
```

## Numbers

Decimals are exact and have up to 28 digits. They keep the places they are written with, so 0.1 + 0.2 is 0.3 and 19.90 + 5.10 is 25.00. Whole and decimal numbers compare by value: 1, 1.0 and 1.00 are equal, in conditions, groups, joins and indexes.

- Two whole numbers divide to a whole number: 5 / 2 is 2. With a decimal on either side the result is a decimal: 5 / 2.0 is 2.5. In a column that has decimals, whole numbers count as decimals too.
- A division that never ends keeps 16 digits. AVG always gives a decimal. ROUND(x, places) rounds halves away from zero and shows that many places.
- Whole numbers and decimals fail on overflow instead of losing digits before the point.

## Find regions without a manager

`o` and `r` below match no file name, so they take the files in order. A left join keeps every order and fills missing region data with NULL.

```sh
build/quarry 'select o.id, o.region
  from o left join r on o.region = r.region
  where r.manager is null' examples/orders.csv examples/regions.csv
```

```csv
id,region
4,"South, coastal"
```

## Rank managers by units sold

```sh
build/quarry 'select r.manager, count(*) as orders, sum(o.units) as units
  from o join r on o.region = r.region
  group by r.manager
  having sum(o.units) > 0
  order by units desc, manager
  limit 10' examples/orders.csv examples/regions.csv
```

```csv
manager,orders,units
Mia,2,10
Sam,1,8
```

## Query rules

- SELECT accepts DISTINCT, stars, qualified stars, expressions and aliases, and works without FROM. Unnamed computed results use expr1, expr2 and so on. Use distinct aliases if feeding output back into Quarry.
- JOIN, INNER JOIN and LEFT JOIN accept one equality between columns from opposite sides. Use qualified names for ambiguous columns. Nulls never match. A repeated key produces a row for every matching pair.
- WHERE and HAVING use three-valued AND, OR, NOT and comparisons. A nonzero number is true. NULL and zero fail a filter. Test missing values with IS NULL or IS NOT NULL.
- Division and remainder by zero return NULL. Text in arithmetic is an error. Text functions and LIKE read a number as it is printed. Strings use single quotes with doubled apostrophes.
- Expressions include CASE, BETWEEN, IN, LIKE, COALESCE, NULLIF, ABS, ROUND, LOWER, UPPER, TRIM and LENGTH.
- GROUP BY takes columns, expressions, aliases and positions. COUNT(*) counts rows. COUNT(expression), SUM, AVG, MIN and MAX skip nulls. Every selected column outside an aggregate must be grouped.
- ORDER BY takes the same, also for columns that are not selected. After DISTINCT and UNION it takes selected columns only. Ascending order puts nulls first, then numbers, then text. Descending order reverses this. Ties keep input order.
- An alias also works in WHERE, GROUP BY, HAVING and ORDER BY. A column of the same name goes first, except where ORDER BY names it alone.

## Store tables

```sh
build/quarry db stock.qdb < examples/warehouse.sql
build/quarry db stock.qdb "select * from stock"
build/quarry "create table t(n integer); insert into t values(3); select * from t"
```

Columns can be declared `integer`, `decimal`, `text` or `any`. Start with a fresh path for the warehouse example. Read the [0.2.0 release notes](docs/releases/v0.2.0.md) for transaction boundaries and schema constraints.

## Import and inspect CSV data

```sh
build/quarry import sales.qdb orders examples/orders.csv
build/quarry db sales.qdb "create index by_region on orders(region); show indexes"
build/quarry db sales.qdb "explain select id from orders where region='West'"
```

Use a fresh path. Imports append to existing tables. The [0.3.0 release notes](docs/releases/v0.3.0.md) cover index selection, snapshot compatibility and saved report tables.

## Rank regional totals

```sh
build/quarry import board.qdb orders examples/orders.csv
build/quarry db board.qdb < examples/leaderboard.sql
```

The [leaderboard](examples/leaderboard.sql) compares regional totals with LAG and DENSE_RANK. See the [0.4.0 release notes](docs/releases/v0.4.0.md) for partitions, WITH queries and set operators.

## Storage and recovery

Files from before decimals open as they are, and texts such as `'1.5'` in them stay text. The first change saves the file in the new format, which older versions of Quarry refuse to open.

`db PATH SQL` takes no lock when the SQL only reads. `integrity PATH` validates the entire database. Keep the empty `.lock` file beside the database. See [0.5.0 storage and upgrade notes](docs/releases/v0.5.0.md) before writing an older snapshot.

## Inspect query execution

Use `EXPLAIN ANALYZE SELECT ...` to see actual row visits. Primary keys and secondary indexes declared with `USING BTREE` support ordered ranges. The [0.6.0 release notes](docs/releases/v0.6.0.md) explain the counters and in-memory indexing costs.

## Enforce relationships and migrate tables

[Dispatch](examples/dispatch.sql) demonstrates foreign keys, defaults, checks and a transactional schema change. Read the [0.7.0 release notes](docs/releases/v0.7.0.md) for reference timing and ALTER TABLE restrictions.

## Embed or pipe data

Use the [Blood API](docs/embedding.md) to bind typed parameters and run prepared queries. The [0.8.0 notes](docs/releases/v0.8.0.md) cover standard input and JSON output.

## Scope

CSV mode holds inputs, joins and sorted results in memory. Start with small extracts, especially if both sides of a join contain repeated keys. Errors go to stderr with exit status 1 for I/O and 2 for invalid data or queries.

`mise run oracle` compares the CLI with Python's SQLite on the shared SQL subset, among it 1,500 random queries over decimals. The generated inputs include missing cells, multiline fields, Unicode, duplicate keys and mixed signs.
