with spent as (
  select s.kind, o.buyer,
    sum(o.area * s.price) as total
  from orders o
  join stones s on o.stone = s.name
  group by s.kind, o.buyer
),
ranked as (
  select kind, buyer, total,
    rank() over (partition by kind
      order by total desc) as place
  from spent
)
select kind, buyer, total
from ranked
where place = 1
order by total desc
