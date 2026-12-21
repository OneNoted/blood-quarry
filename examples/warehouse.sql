CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    region TEXT NOT NULL,
    units INTEGER NOT NULL
);
INSERT INTO stock VALUES
    ('R1','West',10),
    ('R2','West',8),
    ('R3','East',2);
BEGIN;
UPDATE stock SET units = units - 3 WHERE sku = 'R1';
UPDATE stock SET units = units + 3 WHERE sku = 'R3';
COMMIT;
SELECT region, sum(units) AS total FROM stock GROUP BY region ORDER BY total DESC;
