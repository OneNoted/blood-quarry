# Tables in a file

`quarry db` runs SQL on one database file and creates it with the first change. The commands below run in the folder of this repository.

```
$ quarry import yard.qdb orders examples/yard/orders.csv
imported
106
$ quarry db yard.qdb "update orders set area = 14 where id = 1084; select * from orders where id = 1084"
id,month,buyer,stone,area
1084,2026-05,Canal Kitchens,Pietra Serena,14
```

A script saves all of its changes or none. If the last statement fails, the file stays as it was. `--read-only` refuses a script that would change something. Without SQL on the command line, `quarry db` reads the script from standard input:

```
$ quarry db stock.qdb < examples/warehouse.sql
region,total
West,15
East,5
```

## Import

`import` makes a table with the columns of the CSV file, or appends to the table if it exists. Then it matches columns by name, in any order and any case. A column that the file lacks gets its default, or null. An unknown column, a wrong type or a repeated key cancels the whole import.

`create table totals as select ...` keeps the answer of a query as a table, and `insert into totals select ...` adds to it.

## Types and rules

```sql
create table tickets (
    id integer primary key,
    owner integer references teams(id),
    priority integer default 2 not null check (priority between 1 and 3)
)
```

- A column is `integer`, `decimal`, `text` or `any`. `any` is the default, and what `import` uses.
- Rules are `primary key`, `unique`, `not null`, `default`, `check` and `references`, one of each per column.
- A check that comes out null passes. Add `not null` if the column needs a value.
- References are checked after each statement, or at `commit` inside a transaction. So related rows can go in in any order. A row that others refer to cannot be deleted.

[dispatch.sql](../examples/dispatch.sql) uses all of them.

## Transactions

`begin`, `commit` and `rollback` work inside a script, and `savepoint a`, `rollback to a` and `release a` inside a transaction. A script that fails later still saves nothing, also after a `commit`.

## Changing a table

`alter table` can `rename to`, `rename column a to b`, `add column`, `drop column`, and `alter column` with `set default`, `drop default`, `set not null` and `drop not null`. Adding a column with a default fills it in the rows there are. A column with an index or the last column cannot be dropped.

## Indexes

Primary and unique keys have an index. `create index by_buyer on orders(buyer)` adds one that finds equal values, and `using btree` one that finds ranges as well. `explain` shows the plan, and `explain analyze` runs the query and counts:

```
$ quarry db yard.qdb "create index by_area on orders(area) using btree"
$ quarry -f table db yard.qdb "explain analyze select id from orders where area between 100 and 130"
operator          detail
────────────────  ──────────────
range             orders by_area
filter            where
project           1 columns
input rows        106
branch visits     1
leaf visits       1
leaf pages        7
range candidates  6
row visits        6
matched rows      6
projected rows    6
output rows       6
```

Quarry uses at most one index per table, and only if its condition comes first in the `where`. Indexes are built again each time the file is opened, so they help when one script asks many questions.

## Looking inside

`show tables`, `describe orders`, `show indexes`, `show references` and `show create table orders` are statements like any other.

## Copies and checks

| Command | |
|---|---|
| `quarry dump yard.qdb` | prints SQL that rebuilds the database |
| `quarry backup yard.qdb copy.qdb` | checks the file and copies it, never over an existing one |
| `quarry integrity yard.qdb` | checks every page, row and index. `--pages` lists the checksums |
| `quarry upgrade yard.qdb` | adds checksums to a file from before 0.5 and keeps the old one as `yard.qdb.legacy` |

The checksums cover every 4 KiB. They find damage and cannot repair it, and they do not show who wrote the file.

## Several programs at once

A program that writes locks the empty file `yard.qdb.lock` and the next one waits. Leave that file where it is. If `yard.qdb` is a link, the database it points to is locked and changed. Reading takes no lock and always sees a complete file, because a change writes a new file, syncs it and puts it in the place of the old one. Every change therefore writes the whole database.

A program that is killed while it writes leaves the database as it was, and next to it a hidden file such as `.yard.qdb.blood-tmp-1234-5678`. Nothing needs that file.

Power cuts and network file systems have not been tested.

## Older files

Files from every earlier version open. The first change saves them in the current format, which earlier versions refuse. Texts such as `'19.99'` that were stored before Quarry had decimals stay text. Import the CSV file again to get numbers.
