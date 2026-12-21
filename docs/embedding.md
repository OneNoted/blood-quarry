# Embedding Quarry in Blood

The package exposes a `quarry` namespace. The [consumer tests](../src/api_tests.blood) use that namespace from a second namespace in the same package. To use the sources inside a single-package project, place Quarry's Blood modules in the source tree, keep the application entry point in your own namespace, and exclude the CLI, main and test files when unneeded. All database functions below are synchronous. The in-memory API needs no filesystem or process provider.

```blood
namespace shipping

fn cheapest() -> str fails { quarry.Invalid } {
    let db = quarry.Database {}
    let _ = quarry.script(mut db, "create table rates(lane text primary key, price integer)")?
    let _ = quarry.import_csv(mut db, "rates", "lane,price\nWest,8\nEast,5")?
    let stmt = quarry.prepare_select("select lane,price from rates where price<=? order by price limit 1")?
    let rows = quarry.run_select(db, stmt, [quarry.integer(7)])?
    quarry.json(rows, false)?
}
```

The example returns `[{"lane":"East","price":5}]`. Run `mise run test` for executable examples of each operation.

## State and failure boundaries

Treat `Database` and `Statement` as opaque handles. A failed script leaves the supplied database unchanged. All failures use `quarry.Invalid { why }`. CSV text, SQL and serialized snapshots are UTF-8 strings. The caller owns persistence and synchronization when using this in-memory interface.

- `script(mut db, sql)` executes a complete batch and returns its combined CSV or metadata output. `script_params(mut db, sql, values)` binds positional arguments across the batch.
- `query(db, sql)` and `query_params(db, sql, values)` return a single ResultSet. They accept WITH and compound queries. They reject trailing statements.
- `prepare_select(sql)` parses one simple SELECT. `run_select(db, statement, values)` resolves the current schema on each call. Reuse the statement with different values or different catalogs.
- `import_csv(mut db, source, data)` creates a table if needed. `append_rows(mut db, source, result)` maps typed result names to an existing schema. Both return the number of appended rows.
- `serialize(db)` returns a checked snapshot. `deserialize(bytes)` validates the snapshot and rebuilds indexes before returning a database.

## Values and serialization

`ResultSet.columns` holds names in output order. Each item in `ResultSet.rows` has a `cells` vector. The value's `kind` is `integer`, `text` or `null`. Read `number` or `text` according to the kind. Construct inputs with `quarry.integer(n)`, `quarry.string_value(s)` or `quarry.Value {}` for NULL.

`to_csv(result)` returns the header and records without a final record separator. Append a newline when writing a complete file, especially when the last record is a single null field. `json(result, false)` returns an array. Set the second argument to true for newline-delimited objects. Both JSON forms require unique keys.
