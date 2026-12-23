# Quarry

[![CI](https://github.com/OneNoted/blood-quarry/actions/workflows/ci.yml/badge.svg)](https://github.com/OneNoted/blood-quarry/actions/workflows/ci.yml)

Quarry runs SQL on CSV files, in your browser or in a terminal, and can keep tables in one small database file.

[**Try it on your own files**](https://onenoted.github.io/blood-quarry/) · [Guides](docs) · [Downloads](https://github.com/OneNoted/blood-quarry/releases/latest)

[![Quarry in the browser: three CSV files on the left, a SQL query that joins two of them in the middle, and its eleven rows on the right](docs/quarry.webp)](https://onenoted.github.io/blood-quarry/)

## What you can do with it

- **Query files without a server.** [Open the page](https://onenoted.github.io/blood-quarry/), drop in a CSV file and type. The rows follow as you write, and your files are not uploaded.
- **Join them.** Each file is a table: `quarry 'select ... from orders o join stones s on o.stone = s.name' orders.csv stones.csv`. There are groups, `with`, window functions and `union` too. See [the SQL](docs/sql.md).
- **Add up money.** Decimals are exact: `quarry 'select 0.1 + 0.2 as sum'` prints 0.3, and 19.90 keeps its zero.
- **Read other people's exports.** Commas, semicolons or tabs separate the cells, blank lines are skipped, and `cast(replace(price, '$', '') as decimal)` turns `$5` into a number. See [Files in, rows out](docs/files.md).
- **Keep the tables.** `quarry import yard.qdb orders orders.csv` puts them in a database file with keys, checks, indexes and transactions. See [Tables in a file](docs/databases.md).
- **Build it in.** The engine is a WebAssembly file for [your own page](docs/embedding.md) and a Blood package.

## Install

**In the browser:** open <https://onenoted.github.io/blood-quarry/>.

**As a program:** download it from the [latest release](https://github.com/OneNoted/blood-quarry/releases/latest) for Linux (`quarry-linux-x86_64.tar.gz`, `quarry-linux-arm64.tar.gz`) or macOS (`quarry-macos-arm64.tar.gz`), and unpack it. It is a single file.

**From source:** install [Blood](https://blood-lang.org), which needs Clang 16 or newer.

```sh
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"
git clone https://github.com/OneNoted/blood-quarry
cd blood-quarry
blood pkg update
mkdir -p build
blood build -o build/quarry
```

## A first session

The [example files](examples/yard) belong to a made-up stone yard.

```sh
export PATH="$PWD/build:$PATH"
cd examples/yard
```

Which stones sell the most, and for how much?

```
$ quarry 'select s.name, sum(o.area) as sold, sum(o.area * s.price) as revenue
    from orders o join stones s on o.stone = s.name
    group by s.name order by revenue desc limit 3' orders.csv stones.csv
name          sold   revenue
────────────  ────  ────────
Giallo Siena   402  59496.00
Carrara        584  52268.00
Blue Pearl     358  48294.20
```

A mistake is shown in its place:

```
$ quarry 'select stone, sum(aera) from orders group by stone' orders.csv
quarry: line 1: no such column: aera
  select stone, sum(aera) from orders group by stone
                    ^
  the columns are id, month, buyer, stone, area
```

On a terminal you get a table, in a pipe CSV, and with `-f` JSON:

```
$ cat orders.csv | quarry -f jsonl 'select id, stone from t where area is null' -
{"id":1084,"stone":"Pietra Serena"}
{"id":1092,"stone":"Bianco Sardo"}
{"id":1104,"stone":"Blue Pearl"}
```

Longer queries live in files. [best_buyers.sql](examples/yard/best_buyers.sql) ranks the buyers for each kind of stone:

```
$ quarry "$(cat best_buyers.sql)" orders.csv stones.csv
kind       buyer                     total
─────────  ─────────────────────  ────────
marble     Villa Ortensia         31206.00
larvikite  Hill, Moor and Co      18346.40
granite    Library on the Square  15384.40
slate      Hill, Moor and Co       8474.40
limestone  Hill, Moor and Co       7707.00
sandstone  Bathhouse Lund          4258.80
```

## How it works

| Folder | What is in it |
|---|---|
| [quarry](quarry) | The engine: `sql` parses, `query` plans and runs, `table` holds rows and indexes, `store` and `format` read and write bytes |
| [cli](cli) | The program. Its commands are types, so `cli` writes the parser and the help |
| [wasm](wasm) | One exported function for the browser, and 40 lines of JavaScript that call it |
| [site](site) | The page |

If you came to read [Blood](https://blood-lang.org), start with [bind.blood](quarry/query/bind.blood). The parser makes an `Expr`, which holds names. Binding turns it into a `Scalar`, which holds column numbers, and only a `Scalar` can be calculated, so a wrong name never gets as far as a row. A function that touches files, the clock or the network has to say so in its signature, and the compiler checks that. The engine has no such function. The program keeps that part to itself, and its tests use files in memory.

`mise run test` runs the tests. `mise run oracle` needs Python and compares 1,903 statements with SQLite, 1,500 of them random. `mise run site` builds the page into `build/site`.

## Limits

- No subqueries and no date functions. A join compares one column with one column.
- Window functions rank rows and look at neighbours. There are no running sums.
- Prices such as `$5` and `1,234.50` are text until the query converts them.
- Everything is held in memory, and every change writes the whole database file.
- Blood is pre-alpha, and Quarry is as young. Keep a copy of data you care about.

## More

- [Changelog](CHANGELOG.md)
- [Folio](https://github.com/OneNoted/blood-folio) calculates linked spreadsheets, for when a formula says it better than a query.
- [Lantern](https://github.com/OneNoted/blood-lantern) searches folders of text, for data that has no columns.
- [All projects of this collection](https://github.com/OneNoted/blood-transfusions-boogaloo)
