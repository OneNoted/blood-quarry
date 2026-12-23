select s.name, s.kind, s.country, s.price
from stones s
left join orders o on o.stone = s.name
where o.id is null
