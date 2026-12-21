BEGIN;
CREATE TABLE teams (
    id INTEGER PRIMARY KEY,
    label TEXT UNIQUE NOT NULL
);
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    owner INTEGER REFERENCES teams(id),
    priority INTEGER DEFAULT 2 NOT NULL CHECK (priority BETWEEN 1 AND 3)
);
INSERT INTO tickets(id,owner) VALUES (10,1),(11,2),(12,NULL);
INSERT INTO teams VALUES (1,'North'),(2,'South');
ALTER TABLE tickets ADD COLUMN status TEXT DEFAULT 'open' NOT NULL;
UPDATE tickets SET status='done' WHERE id=10;
COMMIT;
