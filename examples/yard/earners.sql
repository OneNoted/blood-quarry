select o.stone, s.country,
  sum(o.area) as sold,
  sum(o.area * s.price) as revenue
from orders o
join stones s on o.stone = s.name
group by o.stone, s.country
order by revenue desc
