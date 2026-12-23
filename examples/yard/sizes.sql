select
  case when area < 10 then 'under 10 m2'
       when area < 40 then '10 to 40 m2'
       else '40 m2 and up' end as size,
  count(*) as orders,
  round(avg(area), 1) as average,
  max(area) as largest
from orders
where area is not null
group by size
order by average
