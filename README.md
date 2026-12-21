# Quarry

Query CSV files with a small relational database written in Blood.

## Build

Install [mise](https://mise.jdx.dev/) and Git on Linux. Mise installs Rust, Python and a pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter.

```sh
mise install
mise run test
mise run oracle
mise run run -- --help
```

Run `mise run run -- normalize examples/orders.csv` to validate quoting and convert record separators to LF. Errors report zero-based byte offsets.

## Query files

```sh
mise run run -- profile examples/orders.csv
mise run run -- 'select region, units as total from orders limit 2' examples/orders.csv
```

The FROM name labels the file. Quote unusual names with double quotes. Column matching ignores ASCII case. A table needs a header with distinct nonempty names and a consistent field count.

An empty unquoted field is NULL. Canonical decimal integers in the range ±9223372036854775807 are numbers. Leading zeros, decimals and quoted fields stay text. To store an empty string, use `""`. Use the profile command to see how values were interpreted.

## Find regions without a manager

Files are positional. Supply one CSV for each source in FROM and JOIN order. The first file below is called `o`, the second `r`. A left join keeps every order and fills missing region data with NULL.

```sh
mise run run -- 'select o.id, o.region
  from o left join r on o.region = r.region
  where r.manager is null' examples/orders.csv examples/regions.csv
```

```csv
id,region
4,"South, coastal"
```

## Rank managers by units sold

```sh
mise run run -- 'select r.manager, count(*) as orders, sum(o.units) as units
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

- SELECT accepts DISTINCT, stars, qualified stars, expressions and explicit AS aliases. Unnamed computed results use expr1, expr2 and so on. Use distinct aliases if feeding output back into Quarry.
- JOIN, INNER JOIN and LEFT JOIN accept one equality between columns from opposite sides. Use qualified names for ambiguous columns. Nulls never match. A repeated key produces a row for every matching pair.
- WHERE and HAVING use three-valued AND, OR, NOT and comparisons. A nonzero integer is true. NULL and zero fail a filter. Test missing values with IS NULL or IS NOT NULL.
- Arithmetic uses checked integers. Division truncates toward zero. Division and remainder by zero return NULL. Text in arithmetic is an error. Strings use single quotes with doubled apostrophes.
- GROUP BY accepts one or more columns. COUNT(*) counts rows. COUNT(expression), SUM, MIN and MAX skip nulls. SUM needs integers. Every selected column outside an aggregate must be grouped.
- ORDER BY takes output names or positions starting at one. Ascending order puts nulls first, then integers, then text. Descending order reverses this. Ties keep input order.

## Store tables

```sh
mise run run -- file stock.qdb examples/warehouse.sql
mise run run -- db stock.qdb "select * from stock"
mise run run -- memory "create table t(n integer); insert into t values(3); select * from t"
```

Start with a fresh path for the warehouse example. Read the [0.2.0 release notes](docs/releases/v0.2.0.md) for transaction boundaries and schema constraints.

## Import and inspect CSV data

```sh
mise run run -- import sales.qdb orders examples/orders.csv
mise run run -- db sales.qdb "create index by_region on orders(region); show indexes"
mise run run -- db sales.qdb "explain select id from orders where region='West'"
```

Use a fresh path. Imports append to existing tables. The [0.3.0 release notes](docs/releases/v0.3.0.md) cover index selection, snapshot compatibility and saved report tables.

## Rank regional totals

```sh
mise run run -- import board.qdb orders examples/orders.csv
mise run run -- file board.qdb examples/leaderboard.sql
```

The [leaderboard](examples/leaderboard.sql) compares regional totals with LAG and DENSE_RANK. See the [0.4.0 release notes](docs/releases/v0.4.0.md) for partitions, WITH queries and set operators.

## Storage and recovery

Use `read PATH SQL` for lock-free reports and `integrity PATH` to validate the entire database. Keep the empty `.lock` file beside the database. See [0.5.0 storage and upgrade notes](docs/releases/v0.5.0.md) before writing an older snapshot. Run `mise run recovery` on Linux for real-process interruption and checksum checks.

## Inspect query execution

Use `EXPLAIN ANALYZE SELECT ...` to see actual row visits. Primary keys and secondary indexes declared with `USING BTREE` support ordered ranges. Run `mise run ranges` to check pruning and SQLite agreement. The [0.6.0 release notes](docs/releases/v0.6.0.md) explain the counters and in-memory indexing costs.

## Enforce relationships and migrate tables

[Dispatch](examples/dispatch.sql) demonstrates foreign keys, defaults, checks and a transactional schema change. Read the [0.7.0 release notes](docs/releases/v0.7.0.md) for reference timing and ALTER TABLE restrictions.

## Embed or pipe data

Use the [Blood API](docs/embedding.md) to bind typed parameters and run prepared queries. The [0.8.0 notes](docs/releases/v0.8.0.md) cover standard input and JSON output. Run `mise run pipeline` for the process checks.

## Scope

CSV mode runs one read-only query at a time. It holds inputs, joins and sorted results in memory. Start with small extracts, especially if both sides of a join contain repeated keys. Errors go to stderr with exit status 1 for I/O and 2 for invalid data or queries.

`mise run oracle` compares the CLI with Python's SQLite on the shared SQL subset. The generated inputs include missing cells, multiline fields, Unicode, duplicate keys and mixed signs.
