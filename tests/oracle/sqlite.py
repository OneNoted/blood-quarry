import csv
import random
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

QUARRY = Path(sys.argv[1]).resolve()
EXAMPLES = Path(__file__).parents[2] / "examples"
NAMES = [None, "Å", 'a"b', "c,d", "y\nx", "lower", "two words"]

ITEM_QUERIES = [
    "select * from items",
    "select id,case when n between -1 and 10 then 1 when n in (-8,22) then 2 end as bucket from items",
    "select count(distinct name) filter(where n>0) as active from items",
    "select id,rank() over(partition by name order by n desc) as r from items order by id",
    "select id,row_number() over(order by n,id) as num,dense_rank() over(order by n) as d from items order by id",
    "select id,lag(n,2,-1) over(partition by name order by id) as prev,lead(n) over(order by id) as next from items order by id",
    "select distinct n,name from items order by n,name",
    "select count(*) as rows,count(n) as known,sum(n) as total from items",
    "select min(n) as lo,max(n) as hi from items where 0",
    "select name,sum(n) as units from items group by name having count(*)>1 order by name",
    "select n,name,count(*) as c from items group by n,name order by c desc,n,name",
    "select id,name from items where n >= 0 or n is null order by name desc,id",
    "select id,n*3-1 as x from items order by x desc,1 limit 8",
    "select id, n/3 as d, n%3 as r from items where not n = 0",
    "select n is null as missing,n=3 or null as flag from items",
    "with totals as (select name,sum(n) as total from items group by name) "
    "select name,rank() over(order by total desc) as r from totals order by name",
    "select p.id,q.name from items as p join items as q on p.id=q.id order by p.id",
]

PAIR_QUERIES = [
    "select id,label from items join labels on items.n=labels.n order by id,label",
    "select id,label from items left join labels on items.n=labels.n order by id,label",
    "select id from items left join labels on labels.n=items.n where label is null order by id",
    "select label,count(*) as c from items left join labels on items.n=labels.n group by label order by label",
    "select n from items except select n from labels order by n",
    "select n from items intersect select n from labels order by n",
    "select n from labels union all select n from items order by n limit 15 offset 2",
    "select n from labels union select n from items order by n",
]

REFUSED = [
    "insert into tickets(id,owner) values(20,99)",
    "delete from teams where id=2",
    "update tickets set priority=0 where id=10",
    "insert into tickets(id,priority) values(14,null)",
]


def quarry(*args, sql=None):
    return subprocess.run([QUARRY, *args], input=sql, capture_output=True, text=True, timeout=30)


def answer(*args, sql=None):
    result = quarry(*args, sql=sql)
    if result.returncode != 0:
        raise AssertionError((args, result.stderr))
    return result.stdout


def expected(db, query):
    cursor = db.execute(query)
    rows = [[column[0] for column in cursor.description], *cursor]
    return "".join(",".join("" if cell is None else quoted(str(cell)) for cell in row) + "\n" for row in rows)


def compare(db, queries, run):
    wanted = [expected(db, query) for query in queries]
    if run(";".join(queries)) != "".join(wanted):
        for query, want in zip(queries, wanted):
            if run(query) != want:
                raise AssertionError((query, want, run(query)))
    return len(queries)


def quoted(text):
    return '"' + text.replace('"', '""') + '"' if any(c in text for c in ',"\n\r') else text


def write_table(db, path, columns, rows):
    db.execute(f"create table {path.stem} ({','.join(columns)})")
    db.executemany(f"insert into {path.stem} values ({','.join('?' for _ in columns)})", rows)
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows([columns, *rows])
    return path


def check_files(root, rng):
    db = sqlite3.connect(":memory:")
    rows = [(i, rng.choice(NAMES), rng.choice([None, -8, 0, 3, 22])) for i in range(45)]
    items = write_table(db, root / "items.csv", ["id", "name", "n"], rows)
    labels = write_table(db, root / "labels.csv", ["n", "label"], [(3, "a"), (3, "b"), (None, "c"), (22, "d")])
    count = sum(compare(db, [query], lambda sql: answer(sql, items)) for query in ITEM_QUERIES)
    count += sum(compare(db, [query], lambda sql: answer(sql, items, labels)) for query in PAIR_QUERIES)
    stored = root / "items.qdb"
    for path in [items, labels]:
        answer("import", stored, path.stem, path)
    ddl = "create index by_number on items(n); create index by_label on labels(n);"
    db.executescript(ddl)
    answer("db", stored, ddl)
    ordered = [query for query in ITEM_QUERIES + PAIR_QUERIES if "order by" in query]
    return count + compare(db, ordered, lambda sql: answer("db", stored, sql))


def check_ranges(root, rng):
    db = sqlite3.connect(":memory:")
    stored = root / "readings.qdb"
    schema = "create table readings(id integer primary key, value integer)"
    rows = [(i, None if i % 23 == 0 else rng.randint(-50, 50)) for i in range(1024)]
    rng.shuffle(rows)
    values = ",".join(f"({i},{'null' if value is None else value})" for i, value in rows)
    queries = []
    for _ in range(12):
        low = rng.randint(-60, 60)
        high = low + rng.randint(-5, 15)
        for condition in [f"value between {low} and {high}", f"{low}<value and value<={high}", f"value in ({low},{high},{low},null)"]:
            queries.append(f"select id,value from readings where {condition} order by id")
    count = 0
    for change in [
        f"{schema}; insert into readings values {values};",
        "create index by_value on readings(value)",
        "update readings set value=value-3 where id<500; delete from readings where id%17=0;",
    ]:
        db.executescript(change)
        answer("db", stored, sql=change + (" using btree" if change.startswith("create index") else ""))
        count += compare(db, queries, lambda sql: answer("db", stored, sql))
    return count


def check_scripts(root):
    count = 0
    for name, query in [
        ("warehouse", "select sku,region,units from stock order by sku"),
        ("dispatch", "select id,owner,priority,status from tickets order by id"),
    ]:
        db = sqlite3.connect(":memory:")
        db.execute("pragma foreign_keys=on")
        script = (EXAMPLES / f"{name}.sql").read_text()
        db.executescript(script.replace("REFERENCES teams(id)", "REFERENCES teams(id) DEFERRABLE INITIALLY DEFERRED"))
        stored = root / f"{name}.qdb"
        answer("db", stored, sql=script)
        count += compare(db, [query], lambda sql: answer("db", stored, sql))
    before = stored.read_bytes()
    for sql in REFUSED:
        try:
            db.executescript(sql)
        except sqlite3.IntegrityError:
            db.rollback()
        else:
            raise AssertionError(("SQLite accepts", sql))
        if quarry("db", stored, sql).returncode != 2 or stored.read_bytes() != before:
            raise AssertionError(("Quarry accepts", sql))
    return count + len(REFUSED)


def main():
    rng = random.Random(231)
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        count = check_files(root, rng) + check_ranges(root, rng) + check_scripts(root)
    print(f"Quarry and SQLite {sqlite3.sqlite_version} agree on {count} statements")


if __name__ == "__main__":
    main()
