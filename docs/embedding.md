# Embedding Quarry in Blood

The `quarry` folder is a package without file, network or process access. Add it with `blood pkg add github:OneNoted/blood-quarry --rev COMMIT --path quarry --name quarry`, then run `blood pkg lock`. The [database tests](../quarry/database_tests.blood) use it from another namespace.

```blood
namespace shipping

fn cheapest(limit: i64) -> str fails { quarry.Error } {
    let db = quarry.Database.new()
    let _ = db.run("create table rates(lane text primary key, price decimal)", [])?
    let _ = db.import_csv("rates", "lane,price\nWest,8\nEast,4.90")?
    db.run("select lane, price from rates where price <= ? order by price limit 1", [.Integer(limit)])?[0].to_json()?
}
```

`cheapest(7)` returns `[{"lane":"East","price":4.90}]` and a line break.

## State and failures

A script that fails leaves the database unchanged. All functions fail with `quarry.Error`. `error.message()` describes it. For syntax errors, unknown columns and ambiguous columns, `error.at()` is the byte offset in the SQL and `error.explain(sql)` shows the line with a caret. The caller stores the bytes and decides who may write.

- `db.run(sql, parameters)` runs a script and returns one `ResultSet` for each statement that answers something.
- `quarry.Script.parse(sql)` keeps a parsed script for reuse. `script.parameters` counts its question marks, `script.tables()` names the tables it needs and `script.is_read_only()` tells whether it can change anything. Columns are looked up on each run, so a script follows schema changes.
- `db.execute(script, parameters)` runs a parsed script. `db.answer(script, parameters)` does the same for a script that only reads, on a database it cannot change.
- `db.import_csv(table, text)` creates a table if needed. `db.append(table, rows)` maps the column names of a `ResultSet` to an existing table. Both return the number of new rows.
- `db.to_bytes()` returns a file with checksums. `quarry.Database.from_bytes(bytes)` checks it and rebuilds the indexes. `db.to_sql()` returns SQL that rebuilds the database.

## Values and results

A `quarry.Value` is `.Null`, `.Integer(i64)`, `.Decimal(decimal.Decimal)` or `.Text(str)`. The `decimal` package comes with Blood: `blood pkg add decimal` lets you build and read such values yourself. `value.text()` is the value as it is printed. `ResultSet.columns` holds names in output order and `ResultSet.rows` holds one list of values per row.

`to_csv()`, `to_json()`, `to_json_lines()` and `to_text()` print a result, each with a final line break. Both JSON forms fail if two columns have the same name.
