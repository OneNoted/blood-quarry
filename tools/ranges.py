import csv
import io
import random
import sqlite3
import subprocess
import tempfile
from pathlib import Path


def run(*args):
    data = subprocess.check_output(["transfusion", "run", "--", *args], timeout=30)
    return list(csv.reader(io.StringIO(data.decode())))


def verify(db, path, queries):
    expected = []
    for query in queries:
        result = db.execute(query)
        expected.append([c[0] for c in result.description])
        expected.extend(["" if v is None else str(v) for v in row] for row in result)
    actual = run("read", path, ";".join(queries))
    if actual != expected:
        first = next((i for i, pair in enumerate(zip(actual, expected)) if pair[0] != pair[1]), min(len(actual), len(expected)))
        raise AssertionError((first, actual[first:first + 3], expected[first:first + 3]))


def main():
    rng = random.Random(127)
    rows = [(i, None if i % 23 == 0 else rng.randint(-50, 50)) for i in range(1024)]
    rng.shuffle(rows)
    db = sqlite3.connect(":memory:")
    schema = "create table readings(id integer primary key, value integer)"
    db.execute(schema)
    db.executemany("insert into readings values(?,?)", rows)
    queries = []
    for _ in range(12):
        lo = rng.randint(-60, 60)
        hi = lo + rng.randint(-5, 15)
        for condition in [
            f"value between {lo} and {hi}",
            f"{lo}<value and value<={hi}",
            f"value in ({lo},{hi},{lo},null)",
        ]:
            queries.append(f"select id,value from readings where {condition} order by id")
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "readings.qdb"
        source = Path(root) / "readings.csv"
        with source.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", "value"])
            writer.writerows(rows)
        run("db", path, schema)
        run("import", path, "readings", source)
        verify(db, path, queries)
        run("db", path, "create index by_value on readings(value) using btree")
        verify(db, path, queries)
        plan = dict(run("read", path, "explain analyze select id from readings where id between 401 and 404"))
        if int(plan["leaf visits"]) >= int(plan["leaf pages"]) or int(plan["row visits"]) != 4:
            raise AssertionError(plan)
        update = "update readings set value=value-3 where id<500;delete from readings where id%17=0"
        db.executescript(update)
        run("db", path, update)
        verify(db, path, queries)
        print(f"Matched {len(queries)} predicates in scan, indexed and mutated states")
        print(f"Visited {plan['leaf visits']}/{plan['leaf pages']} leaves and {plan['row visits']}/{plan['input rows']} rows")


if __name__ == "__main__":
    main()
