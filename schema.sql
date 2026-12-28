PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY, digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS raw(
 batch TEXT REFERENCES batches(id), seq INTEGER, payment TEXT, revision INTEGER,
 day INTEGER, region TEXT, cents, state TEXT, error TEXT,
 PRIMARY KEY(batch,seq)
);
CREATE INDEX IF NOT EXISTS history ON raw(payment,revision) WHERE error IS NULL;
CREATE VIEW IF NOT EXISTS quarantine AS SELECT * FROM raw WHERE error IS NOT NULL;
CREATE TABLE IF NOT EXISTS current_payments(
 payment TEXT PRIMARY KEY, revision INTEGER, day INTEGER, region TEXT,
 cents INTEGER CHECK(cents>=0), state TEXT, batch TEXT, seq INTEGER,
 FOREIGN KEY(batch,seq) REFERENCES raw(batch,seq)
);
CREATE INDEX IF NOT EXISTS partition_idx ON current_payments(day,region);
CREATE TABLE IF NOT EXISTS daily(
 day INTEGER, region TEXT, payments INTEGER, net INTEGER,
 PRIMARY KEY(day,region)
);
CREATE TEMP TABLE IF NOT EXISTS affected(day INTEGER,region TEXT,PRIMARY KEY(day,region));
