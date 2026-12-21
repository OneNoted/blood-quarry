# Quarry

Query CSV files with a small relational database written in Blood.

## Build

Run `sh tools/bootstrap.sh` to build the pinned [Transfusion](https://github.com/AfkaraLP/transfusion) interpreter. You need Git, Cargo and Rust with the 2024 edition on Linux.

```sh
.tools/blood check
.tools/blood test
.tools/blood run -- --help
```

Run `.tools/blood run -- normalize examples/orders.csv` to validate quoting and convert record separators to LF. Errors report zero-based byte offsets.

## Query files

```sh
.tools/blood run -- profile examples/orders.csv
.tools/blood run -- 'select region, units as total from orders limit 2' examples/orders.csv
```

The FROM name labels the file. Quote unusual names with double quotes. Column matching ignores ASCII case. A table needs a header with distinct nonempty names and a consistent field count.

An empty unquoted field is NULL. Canonical decimal integers in the range ±9223372036854775807 are numbers. Leading zeros, decimals and quoted fields stay text. To store an empty string, use `""`. Use the profile command to see how values were interpreted.
