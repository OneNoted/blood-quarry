with earned as (
  select o.month, count(*) as orders,
    sum(o.area * s.price) as revenue
  from orders o
  join stones s on o.stone = s.name
  group by o.month
)
select month, orders, revenue,
  revenue - lag(revenue)
    over (order by month) as change
from earned
order by month
