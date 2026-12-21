import csv
import io
import random
import sqlite3
import subprocess
import tempfile
from pathlib import Path


def check(db, sql, *files):
    cursor = db.execute(sql)
    expected = [[col[0] for col in cursor.description]]
    expected.extend(["" if v is None else str(v) for v in row] for row in cursor)
    data = subprocess.check_output(["transfusion", "run", "--", sql, *files], timeout=30)
    actual = list(csv.reader(io.StringIO(data.decode(), newline="")))
    if actual != expected:
        raise AssertionError((sql, expected, actual))


def fixture(db, path, name, columns, rows):
    db.execute(f"create table {name} ({','.join(columns)})")
    markers = ",".join("?" for _ in columns)
    db.executemany(f"insert into {name} values ({markers})", rows)
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    rng = random.Random(231)
    names = [None, "Å", 'a"b', "c,d", "y\nx", "lower", "two words"]
    rows = [(i, rng.choice(names), rng.choice([None, -8, 0, 3, 22])) for i in range(45)]
    db = sqlite3.connect(":memory:")
    with tempfile.TemporaryDirectory() as dirname:
        path = Path(dirname) / "items.csv"
        fixture(db, path, "items", ["id", "name", "n"], rows)
        queries = [
            "select * from items",
            "select id,name from items where n >= 0 or n is null order by name desc,id",
            "select id,n*3-1 as x from items order by x desc,1 limit 8",
            "select id, n/3 as d, n%3 as r from items where not n = 0",
            "select n is null as missing,n=3 or null as flag from items",
        ]
        for sql in queries:
            check(db, sql, path)
        print(f"Matched SQLite for {len(queries)} queries")


if __name__ == "__main__":
    main()
