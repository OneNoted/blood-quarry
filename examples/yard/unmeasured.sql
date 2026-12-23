select o.id, o.month, o.stone, o.buyer, b.city
from orders o
join buyers b on o.buyer = b.name
where o.area is null
order by o.id
