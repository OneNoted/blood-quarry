import csv
import io
import random
import sqlite3
import subprocess
import tempfile
from pathlib import Path


def check(db, sql, *files, database=None):
    cursor = db.execute(sql)
    expected = [[col[0] for col in cursor.description]]
    expected.extend(["" if v is None else str(v) for v in row] for row in cursor)
    args = ["db", database, sql] if database else [sql, *files]
    data = subprocess.check_output(["transfusion", "run", "--", *args], timeout=30)
    actual = list(csv.reader(io.StringIO(data.decode(), newline="")))
    if len(cursor.description) == 1:
        actual = [row if row else [""] for row in actual]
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


def warehouse(directory):
    db = sqlite3.connect(":memory:")
    script = Path("examples/warehouse.sql")
    db.executescript(script.read_text())
    path = directory / "warehouse.qdb"
    cli = ["transfusion", "run", "--"]
    subprocess.check_output([*cli, "file", path, script], timeout=30)
    query = "select sku,region,units from stock order by sku"
    check(db, query, database=path)
    before = path.read_bytes()
    for sql in [
        "delete from stock; insert into stock values (null, 'North', 1)",
        "begin; update stock set units=0",
        "update stock set sku='R1'",
    ]:
        result = subprocess.run([*cli, "db", path, sql], capture_output=True, timeout=30)
        if result.returncode != 2 or not result.stderr or path.read_bytes() != before:
            raise AssertionError((sql, result))
    sql = "begin; delete from stock; rollback; update stock set units=units+1"
    db.executescript(sql)
    subprocess.check_output([*cli, "db", path, sql], timeout=30)
    check(db, query, database=path)
    print("Verified snapshot reopen, rollback, mutation and failure isolation")


def indexed(db, directory, queries):
    path = directory / "catalog.qdb"
    cli = ["transfusion", "run", "--"]
    for table in ["items", "labels"]:
        subprocess.check_output([*cli, "import", path, table, directory / f"{table}.csv"], timeout=30)
    query = "select id,name from items where n=3 order by id"
    check(db, query, database=path)
    ddl = "create index by_number on items(n); create index by_label on labels(n);"
    db.executescript(ddl)
    subprocess.check_output([*cli, "db", path, ddl], timeout=30)
    analytics = [
        "with totals as (select name,sum(n) as total from items group by name) "
        "select name,rank() over(order by total desc) as r from totals order by name",
        "select p.id,q.name from items as p join items as q on p.id=q.id order by p.id",
        "select n from items except select n from labels order by n",
        "select n from items intersect select n from labels order by n",
        "select n from labels union all select n from items order by n limit 15 offset 2",
        "select n from labels union select n from items order by n",
    ]
    for sql in [query, *queries, *analytics]:
        check(db, sql, database=path)
    transform = """
        create table report as select id,n from items where n=3;
        insert into report select id,n from items where n=22;
        alter table report rename column n to units;
        drop index by_number;
    """
    db.executescript(transform)
    subprocess.check_output([*cli, "db", path, transform], timeout=30)
    check(db, "select id,units from report order by id", database=path)
    print("Verified bulk imports, indexed queries and materialized reports")


def constraints(root):
    db = sqlite3.connect(":memory:")
    db.execute("pragma foreign_keys=on")
    path = root / "dispatch.qdb"
    setup = Path("examples/dispatch.sql")
    ddl = setup.read_text().replace("REFERENCES teams(id)", "REFERENCES teams(id) DEFERRABLE INITIALLY DEFERRED")
    db.executescript(ddl)
    cli = ["transfusion", "run", "--"]
    subprocess.check_output([*cli, "file", path, setup], timeout=30)
    query = "select id,owner,priority,status from tickets order by id"
    check(db, query, database=path)
    before = path.read_bytes()
    for sql in [
        "insert into tickets(id,owner) values(20,99)",
        "delete from teams where id=2",
        "update tickets set priority=0 where id=10",
        "insert into tickets(id,priority) values(14,null)",
    ]:
        try:
            db.executescript(sql)
        except sqlite3.IntegrityError:
            db.rollback()
        else:
            raise AssertionError(("SQLite accepted invalid data", sql))
        proc = subprocess.run([*cli, "db", path, sql], capture_output=True, timeout=30)
        if proc.returncode != 2 or not proc.stderr or path.read_bytes() != before:
            raise AssertionError((sql, proc))
    dump = root / "backup.sql"
    dump.write_bytes(subprocess.check_output([*cli, "dump", path], timeout=30))
    copy = root / "copy.qdb"
    subprocess.check_output([*cli, "file", copy, dump], timeout=30)
    if path.read_bytes() != copy.read_bytes():
        raise AssertionError("schema or values changed during replay")
    print("Verified foreign keys, defaults, checks and logical backup")


def main():
    rng = random.Random(231)
    names = [None, "Å", 'a"b', "c,d", "y\nx", "lower", "two words"]
    rows = [(i, rng.choice(names), rng.choice([None, -8, 0, 3, 22])) for i in range(45)]
    db = sqlite3.connect(":memory:")
    with tempfile.TemporaryDirectory() as dirname:
        warehouse(Path(dirname))
        constraints(Path(dirname))
        path = Path(dirname) / "items.csv"
        fixture(db, path, "items", ["id", "name", "n"], rows)
        queries = [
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
        ]
        for sql in queries:
            check(db, sql, path)
        labels = Path(dirname) / "labels.csv"
        fixture(db, labels, "labels", ["n", "label"], [(3, "a"), (3, "b"), (None, "c"), (22, "d")])
        joins = [
            "select id,label from items join labels on items.n=labels.n order by id,label",
            "select id,label from items left join labels on items.n=labels.n order by id,label",
            "select id from items left join labels on labels.n=items.n where label is null order by id",
            "select label,count(*) as c from items left join labels on items.n=labels.n group by label order by label",
        ]
        for sql in joins:
            check(db, sql, path, labels)
        indexed(db, Path(dirname), joins)
        print(f"Matched SQLite for {len(queries) + len(joins)} queries")


if __name__ == "__main__":
    main()
