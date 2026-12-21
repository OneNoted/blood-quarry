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
