import csv
import json
import math
import random
import sqlite3
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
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

TEXT_QUERIES = [f"select '[' || substr('Åbc d', {start}, {length}) || ']' as x" for start in range(-7, 8) for length in range(-3, 4)]
TEXT_QUERIES += [f"select '[' || substr('Åbc d', {start}) || ']' as x" for start in range(-7, 8)]
TEXT_QUERIES += [
    f"select '[' || replace({text}, {old}, {new}) || ']' as x"
    for text in ["'1,234,567'", "'aaa'", "''", "null", "1212"]
    for old in ["','", "'aa'", "''", "12", "null"]
    for new in ["''", "'x'", "0"]
]
TEXT_QUERIES += [f"select cast({value} as integer) as x" for value in ["'12'", "' -7 '", "2.9", "-2.9", "null", "'3.7'"]]
TEXT_QUERIES += ["select 'a' || 1 || 'b' as x", "select length(-1 || 2) * 3 as x", "select 'x' || 1 = 'x1' as x", "select 'a' || null as x"]

REFUSED = [
    "insert into tickets(id,owner) values(20,99)",
    "delete from teams where id=2",
    "update tickets set priority=0 where id=10",
    "insert into tickets(id,priority) values(14,null)",
]


NUMBERS = ["price", "price", "units", "cost", "0.5", "2.25", "3", "-1.125", ".25", "4.", "1e1", "0"]
AGGREGATES = ["sum", "avg", "min", "max", "count", "sum(distinct", "count(distinct", "avg(distinct"]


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


class Queries:
    def __init__(self, rng):
        self.rng = rng

    def number(self, depth=2):
        rng = self.rng
        if depth == 0 or rng.random() < 0.3:
            return rng.choice(NUMBERS)
        a, b = self.number(depth - 1), self.number(depth - 1)
        return rng.choice([
            f"({a} + {b})", f"({a} - {b})", f"({a} * {b})", f"({a} / {rng.choice(['2', '4.0', '-8', '0', '0.0', '0.5'])})",
            f"(- {a})", f"abs({a})", f"round({a})", f"coalesce({a}, {b})", f"nullif({a}, {b})", f"length(name)",
            f"cast({a} as integer)", f"length(substr(name, {rng.randint(-3, 3)}, {rng.randint(0, 2)}))",
            f"cast(units || {rng.choice(['0', '5'])} as integer)", "length(replace(name, 'a', units))",
            f"case when {self.condition(0)} then {a} else {b} end", f"case units when 1 then {a} when {b} then 0.5 end",
        ])

    def key(self, depth):
        return next(e for e in iter(lambda: self.number(depth), None) if not e.strip("(-) ").isdigit())

    def condition(self, depth=1):
        rng = self.rng
        if depth and rng.random() < 0.4:
            return f"({self.condition(depth - 1)} {rng.choice(['and', 'or', 'and not'])} {self.condition(depth - 1)})"
        a, b, c = (self.number(depth) for _ in range(3))
        return rng.choice([
            f"{a} {rng.choice(['=', '<>', '<', '<=', '>', '>='])} {b}", f"{a} {rng.choice(['', 'not '])}between {b} and {c}",
            f"{a} {rng.choice(['', 'not '])}in ({b}, {c}, null)", f"{a} in ({b}, {c}, 5, 5.5)", f"{a} is null", a,
            f"price {rng.choice(['=', '<', '>='])} {rng.choice(['0.5', '5', '5.0', '-2.25', '12.125'])}", "upper(name) like '%A%'",
        ])

    def aggregate(self):
        function = self.rng.choice(AGGREGATES)
        call = f"{function} {self.number(1)})" if "(" in function else f"{function}({self.number(1)})"
        return call + self.rng.choice(["", "", f" filter(where {self.condition(0)})"])

    def query(self):
        rng = self.rng
        where = rng.choice(["", f" where {self.condition()}"])
        kind = rng.randrange(8)
        a, b, c = self.key(2), self.key(2), self.key(1)
        down = rng.choice(["", " desc", " desc nulls first", " nulls last"])
        if kind == 0:
            return f"select id, {a} as a, {b} / 3 as b, round({c}, {rng.randrange(4)}) as c from sales{where} order by id"
        if kind == 1:
            return f"select id, {a} as a from sales{where} order by {rng.choice(['a', b, '-a', '2'])}{down}, id limit 12 offset {rng.randrange(3)}"
        if kind == 2:
            key, group = rng.choice([(c, "k"), (c, c), (c, "1"), ("name", "name"), ("lower(name)", "lower(name)")])
            having = rng.choice(["", " having n > 1", f" having {self.aggregate()} > 0.5"])
            order = rng.choice(["k", "1", "k desc"])
            return f"select {key} as k, count(*) as n, {self.aggregate()} as x, {self.aggregate()} / 2 as y from sales{where} group by {group}{having} order by {order}"
        if kind == 3:
            return f"select {self.aggregate()} as x, {self.aggregate()} as y, avg({a}) as z from sales{where}"
        if kind == 4:
            over = f"over(partition by {rng.choice(['name', c, 'units'])} order by {b}{down}, id)"
            return f"select id, row_number() {over} as r, lag({a}, 1, 0.5) {over} as l, rank() over(order by {c}{down}) as k from sales{where} order by id"
        if kind == 5:
            return f"select distinct {c} as x, name from sales{where} order by {rng.choice(['x, name', '2, 1', 'name desc, x', f'{c}, name'])}"
        if kind == 6:
            return f"select {c} as x from sales{where} {rng.choice(['union', 'union all', 'intersect', 'except'])} select cost from sales order by {rng.choice(['x', '1 desc'])}"
        return f"select a.id as i, b.id as j, a.price - b.cost as d from sales as a {rng.choice(['join', 'left join'])} sales as b on a.price = b.cost order by i, j"


def close(a, b):
    if isinstance(a, (int, float, Decimal)) and isinstance(b, (int, float, Decimal)):
        return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)
    return a == b


def check_decimals(root, rng):
    db = sqlite3.connect(":memory:")
    db.execute("create table sales(id integer, price real, cost real, units integer, name text)")
    path = root / "sales.csv"
    rows = [["1", "0.5", "5.0", "2", "Åsa"]]
    for i in range(2, 41):
        eighths = [rng.choice([None, rng.randint(-160, 160) / 8, float(rng.randint(-9, 9))]) for _ in range(2)]
        cells = [None if n is None else rng.choice([str(n), f"{n:.4f}", f"{n:g}"]) for n in eighths]
        rows.append([str(i), *cells, rng.choice([None, "0", "1", "2", "7"]), rng.choice(["Ada", "Bo", "a", "x y"])])
    db.executemany("insert into sales values(?,?,?,?,?)", rows)
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows([["id", "price", "cost", "units", "name"], *rows])
    stored = root / "sales.qdb"
    answer("import", stored, "sales", path)
    answer("db", stored, "create index by_price on sales(price) using btree; create index by_cost on sales(cost)")
    queries = Queries(rng)
    batch = [queries.query() for _ in range(1500)]
    batch += [f"select {rng.choice(NUMBERS[4:])} {op} {rng.choice(NUMBERS[4:])} as x" for op in "+-*/" for _ in range(10)]
    for start in range(0, len(batch), 50):
        part = batch[start : start + 50]
        lines = answer("-f", "json", "db", stored, sql=";".join(part)).splitlines()
        for query, line in zip(part, lines, strict=True):
            found = [list(row.values()) for row in json.loads(line, parse_float=Decimal)]
            wanted = [list(row) for row in db.execute(query)]
            if len(found) != len(wanted) or not all(close(a, b) for x, y in zip(found, wanted) for a, b in zip(x, y, strict=True)):
                raise AssertionError((query, wanted, found))
    return len(batch)


def check_money(root, rng):
    path = root / "money.csv"
    rows = [(Decimal(rng.randint(-99999, 99999)).scaleb(-2), rng.randint(1, 9)) for _ in range(500)]
    path.write_text("price,units\n" + "".join(f"{price},{units}\n" for price, units in rows))
    cent = Decimal("0.01")
    total = sum(price * units for price, units in rows)
    tax = sum((price * Decimal("0.19")).quantize(cent, ROUND_HALF_UP) for price, _ in rows)
    mean = (sum(price for price, _ in rows) / len(rows)).quantize(cent, ROUND_HALF_UP)
    found = answer("select sum(price * units), sum(round(price * 0.19, 2)), round(avg(price), 2) from money", path)
    if found.splitlines()[1] != f"{total},{tax},{mean}":
        raise AssertionError((found, total, tax, mean))
    return 1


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
        count += compare(sqlite3.connect(":memory:"), TEXT_QUERIES, answer)
        count += check_decimals(root, rng) + check_money(root, rng)
    print(f"Quarry and SQLite {sqlite3.sqlite_version} agree on {count} statements")


if __name__ == "__main__":
    main()
