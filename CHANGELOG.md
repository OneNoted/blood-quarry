# Changelog

## 0.9.0

Quarry builds with [Blood](https://blood-lang.org) itself, and it runs in a [web page](https://onenoted.github.io/blood-quarry/) as well as in a terminal.

New:

- The page opens CSV files from your computer, runs the SQL while you type and marks a mistake in its place. The files are not uploaded.
- Decimals such as `19.90` are exact numbers with up to 28 digits, with `avg` and `round`, and a `decimal` column type.
- Files with semicolons or tabs between the cells. With semicolons, `12,50` is a number.
- `cast`, `replace`, `substr` and `||`, so that `$1,200.50` can become a number.
- CSV files with blank lines, and with columns that have no name or the same name.
- `group by` and `order by` take expressions, aliases, positions and columns that are not selected. Windows take expressions. `select` works without `from`.
- A wrong column is shown in its place in the SQL, with the columns there are.
- A file is the table with its name.
- Results as an aligned table, which is the default on a terminal.
- `quarry.wasm` and `quarry.js` for your own pages.
- Programs for Linux and macOS.

Changed:

- `memory SQL` is `quarry SQL`, `file PATH SCRIPT` is `quarry db PATH < SCRIPT`, `read` is `quarry db --read-only`, and `json` and `jsonl` are `quarry db` with `--format`.
- `--params RECORD` is one `-p VALUE` for each question mark, and `pages PATH` is `integrity --pages PATH`.
- `1.5` in a CSV file is a number. It was text.
- `lower`, `upper`, `trim`, `length` and `like` read a number as it is printed. They refused it.
- The first change saves a database in a new format that earlier versions refuse. Files from earlier versions still open, and texts such as `'19.99'` in them stay text.
- New database files can be read by their owner only, a link to a database is followed, and a file that may not be written is left alone.
- `db` with SQL that only reads does not create a missing file.
- The Blood package has methods on `Database`, `Script` and `ResultSet` instead of free functions.

Gone:

- The script that killed writers in real processes to test recovery.

## Earlier versions

- 0.8.0: standard input, JSON, parameters, and use from a Blood program
- 0.7.0: foreign keys, checks, defaults and `alter table`
- 0.6.0: B-tree indexes, ranges and `explain analyze`
- 0.5.0: checksums, file locks, `backup`, `dump`, `integrity` and savepoints
- 0.4.0: window functions, `with`, `union`, `intersect`, `except`, `case`, `in` and `between`
- 0.3.0: `import`, indexes, `explain`, and tables made from queries
- 0.2.0: joins, `group by`, tables in a file and transactions
- 0.1.0: `select` over one CSV file
