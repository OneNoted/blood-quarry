WITH totals AS (
    SELECT region,
           sum(units) AS sold,
           count(DISTINCT id) FILTER (WHERE units IS NOT NULL) AS measured
    FROM orders
    GROUP BY region
),
ranked AS (
    SELECT region, sold, measured,
           dense_rank() OVER (ORDER BY sold DESC) AS place,
           lag(sold) OVER (ORDER BY sold DESC, region) AS previous
    FROM totals
)
SELECT place, region, sold, measured, previous - sold AS gap
FROM ranked
WHERE place BETWEEN 1 AND 3
ORDER BY place, region;
