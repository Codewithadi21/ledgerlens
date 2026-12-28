"""Incremental settlement snapshots. All monetary values are integer cents."""
import hashlib
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGIONS = ('Americas', 'EMEA', 'APAC')


def sql(name):
    return (ROOT / (name + '.sql')).read_text()


def connect(path=':memory:'):
    db = sqlite3.connect(path)
    db.executescript(sql('schema'))
    return db


def validate(row):
    key, version, day, region, cents, state = row
    if not isinstance(key, str) or not key.strip():
        return 'missing ID'
    if type(version) is not int or version < 1:
        return 'invalid version'
    if type(day) is not int or not 1 <= day <= 30:
        return 'invalid day'
    if region not in REGIONS:
        return 'invalid region'
    if type(cents) is not int or not 0 <= cents <= 10**9:
        return 'invalid amount'
    if state not in ('paid', 'refunded'):
        return 'invalid state'


def ingest(db, batch, rows):
    """Load one bounded list of six-field snapshots in a single transaction."""
    digest = hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest()
    with db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT digest FROM batches WHERE id=?', (batch,)).fetchone()
        if old:
            if old[0] != digest:
                raise ValueError('Batch ID reused with different input')
            return 0
        db.execute('INSERT INTO batches VALUES (?,?)', (batch, digest))
        db.executemany('INSERT INTO raw VALUES (?,?,?,?,?,?,?,?,?)',
                       ((batch, i, *r, validate(r)) for i, r in enumerate(rows)))
        conflict = db.execute('''SELECT r.payment FROM raw r JOIN raw h
          ON h.payment=r.payment AND h.revision=r.revision
          WHERE r.batch=? AND r.error IS NULL AND h.error IS NULL
          AND (h.day,h.region,h.cents,h.state) != (r.day,r.region,r.cents,r.state)
          LIMIT 1''', (batch,)).fetchone()
        if conflict:
            raise ValueError('Conflicting payload at the same version: ' + conflict[0])
        # executescript would commit the transaction early.
        for statement in sql('merge').split(';'):
            if statement.strip():
                db.execute(statement, {'batch': batch})
        return db.execute('SELECT count(*) FROM affected').fetchone()[0]


def snapshot(db):
    return db.execute('SELECT * FROM daily ORDER BY day,region').fetchall()


def audit(db):
    actual = snapshot(db)
    expected = db.execute(sql('audit')).fetchall()
    if actual != expected:
        raise RuntimeError('Full and incremental totals differ')
    return actual
