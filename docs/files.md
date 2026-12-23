# Files in, rows out

```sh
quarry 'select stone, sum(area) as sold from orders group by stone' orders.csv
```

`orders.csv` is the table `orders`. A name in the SQL that no file has takes the remaining files in order, so `from o join s` reads two files whatever they are called. Give exactly the files that the SQL reads. `-` stands for standard input:

```sh
cat orders.csv | quarry 'select count(*) as n from t' -
```

## How a file is read

- UTF-8 text, with or without a byte order mark. The first line names the columns. The names must differ.
- Commas, semicolons or tabs separate the cells. If the first line has no comma outside quotes, the first semicolon or tab in it decides.
- Every line needs as many cells as the first. An error names the line or the record.
- An empty cell is null. `""` is an empty text.
- A cell is a number if it would print the same again: `12`, `-0.5`, `19.90`. Leading zeros, `1e-05`, `1,234.50`, `$5`, more than 28 digits and everything in quotes stay text.
- In a file with semicolons, `12,50` is the number 12.50.

`quarry profile` counts what the cells of each column became. It is the first thing to run when a sum fails:

```
$ quarry -f table profile orders.csv
column  integers  decimals  text  nulls
──────  ────────  ────────  ────  ─────
id           106         0     0      0
month          0         0   106      0
buyer          0         0   106      0
stone          0         0   106      0
area         103         0     0      3
```

`quarry normalize FILE` checks the quotes and prints the file with LF line ends.

## Values from outside

A `?` in the SQL takes its value from `-p`, in order. The value is read like a cell, so `"5"` in double quotes is text. It cannot change the SQL.

```
$ quarry -p Penrhyn -p 100 'select id, area from orders where stone = ? and area > ?' orders.csv
id,area
1001,124
```

## What comes out

`-f` or `--format` chooses the form.

| Form | |
|---|---|
| `table` | aligned columns, the default on a terminal |
| `csv` | the default everywhere else |
| `json` | one array of objects |
| `jsonl` | one object per line |

Decimals keep their places in all of them. Both JSON forms need a different name for every column.

Errors go to standard error. The exit status is 1 for files that cannot be read or written, and 2 for a mistake in the SQL, the data or the arguments.

All input is held in memory. Adding up a file of 200,000 rows and 9 MB by group takes about 0.1 seconds on a desktop computer.
