# The SQL

Statements end with a semicolon, and the last one may leave it out. Names and keywords ignore the case of ASCII letters. `"Unusual names"` go in double quotes, `'text'` in single quotes, and `--` starts a comment.

The examples use the files in [examples/yard](../examples/yard), the same as the [live page](https://onenoted.github.io/blood-quarry/).

## Reading tables

```sql
select o.stone, count(*) as orders, sum(o.area * s.price) as revenue
from orders o
join stones s on o.stone = s.name
where s.country = 'Italy'
group by o.stone
having sum(o.area) > 150
order by revenue desc
limit 10 offset 0
```

- `select` takes `distinct`, `*`, `o.*`, expressions and aliases, and works without `from`. A result without an alias is called `expr1`, `expr2` and so on.
- `join` and `left join` match one column with one column of the other side. Empty cells never match. A key that repeats gives a row for every pair.
- An alias also works in `where`, `group by`, `having` and `order by`. If a column has the same name, the column goes first, except in an `order by` that names it alone.
- `group by` and `order by` take columns, expressions, aliases and positions such as `order by 2`. Every selected column outside an aggregate has to be grouped.
- Ascending order puts nulls first, then numbers, then text. `nulls first` and `nulls last` change that. Rows that tie keep the order of the file.
- After `distinct` or `union`, `order by` can only use what is selected.

## Steps with names

`with` gives a query a name, and later queries read it like a table. It cannot call itself.

```sql
with sizes as (select stone, sum(area) as area from orders group by stone)
select stone from sizes where area > 300
```

`union`, `union all`, `intersect` and `except` combine queries from left to right. The first query names the columns. For these, two nulls are equal.

## Looking at other rows

| Function | Result |
|---|---|
| `row_number()` | 1, 2, 3 |
| `rank()` | the place, with gaps after a tie |
| `dense_rank()` | the place, without gaps |
| `lag(x)`, `lead(x)` | `x` in the row before or after |
| `lag(x, 2, 0)` | `x` two rows before, or 0 if there is none |

```sql
select id, buyer, rank() over (partition by buyer order by area desc) as place from orders
```

Windows are worked out after `where` and need a query without `group by`. To rank totals, or to filter by a place, put the first step in `with`. [best_buyers.sql](../examples/yard/best_buyers.sql) does both. There is no `sum() over`.

## Functions

`count(*)` counts rows. `count(x)`, `sum`, `avg`, `min` and `max` skip nulls. They take `distinct` and a filter: `count(distinct buyer) filter (where area > 40)`.

`abs`, `round(x)`, `round(x, places)`, `lower`, `upper`, `trim`, `length`, `coalesce(a, b)` and `nullif(a, b)` work on single values. `case when ... then ... else ... end` and `case x when 1 then ... end` choose between them.

`a || b` joins two texts, `replace(text, old, new)` changes every `old`, and `substr(text, start, length)` cuts a piece out. The first character is 1, a negative start counts from the end, and without a length the piece goes to the end.

`cast(x as integer)`, `cast(x as decimal)` and `cast(x as text)` turn a value into another kind. A text that is not a number is an error that shows the text, and `integer` drops the places. This adds up prices such as `$1,200.50`:

```sql
select sum(cast(replace(replace(price, '$', ''), ',', '') as decimal)) as total from sales
```

Conditions have `=`, `<>`, `<`, `<=`, `>`, `>=`, `between`, `in (1, 2)`, `like`, `is null`, `is not null`, `and`, `or` and `not`. In `like`, `%` stands for any text and `_` for one character.

## Numbers

Decimals are exact and hold up to 28 digits. They keep the places they are written with: `19.90 + 5.10` is `25.00`. Values that are equal match, so `1`, `1.0` and `1.00` are one key in groups, joins and indexes.

- Two whole numbers divide to a whole number: `5 / 2` is 2, and `5 / 2.0` is 2.5. In a column that has decimals, whole numbers count as decimals too.
- A division that never ends keeps 16 digits. Division by zero gives null.
- `round` rounds halves away from zero: `round(2.345, 2)` is 2.35.
- A sum, a difference or a product with more than 28 digits is rounded to 28. A result that is too large is an error.
- Text in arithmetic is an error that shows the text.

## Null

An empty cell is null. A comparison with null is neither true nor false, so `where area = null` finds nothing. Write `where area is null`.

## Differences from SQLite

A test compares [1,903 statements](../tests/oracle/sqlite.py) with SQLite. These differ on purpose:

- Decimals are exact, where SQLite uses binary floating point. `5.5 % 2` is 1.5, not 1.0.
- `round(2.5)` prints 3, not 3.0.
- Overflow, text in arithmetic and columns that are neither grouped nor aggregated are errors.
- `'1.5' = 1.5` is false, whatever the type of the column.
- `cast` refuses a text that is not a number.

Quarry has no subqueries, no date functions, no joins on conditions other than one equality, and no recursive `with`.
