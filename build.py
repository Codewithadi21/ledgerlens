"""Generate a deterministic fixture, validate the pipeline, export a static demo."""
import json
import random
import sys
from collections import Counter
from pathlib import Path
from pipeline import ROOT, REGIONS, connect, ingest, audit, snapshot, sql


def fixture(n=100_000):
    rng = random.Random(42)
    initial, changes, truth = [], [], Counter()
    for i in range(1, n+1):
        day, region = rng.randint(1, 30), rng.choice(REGIONS)
        amount = rng.randint(500, 25000)
        row = (f'P{i:06}', 1, day, region, amount, 'paid')
        initial.append(row)
        if i % 10 == 0:
            changes.append(row)
        if i % 8 == 0:
            changes.append((row[0], 2, day, region, amount, 'refunded'))
        else:
            truth[day, region] += amount
        if i % 25 == 0:
            changes.append((*row[:4], 'N/A', 'paid'))
    rng.shuffle(changes)
    return initial, changes, truth


def build(n=100_000, out=ROOT/'build'):
    if n < 200:
        raise ValueError('Use at least 200 payments to include the example trace')
    db = connect()
    initial, changes, truth = fixture(n)
    for batch in (initial, changes):
        for start in range(0, len(batch), 10000):
            ingest(db, ('base' if batch is initial else 'delta')+str(start),
                   batch[start:start+10000])
    daily = audit(db)
    values = {(d, r): v for d, r, _, v in daily}
    if (any(values.get(k) != v for k, v in truth.items())
            or sum(x[2] for x in daily) != n
            or sum(values.values()) != sum(truth.values())):
        raise RuntimeError('Generator ground truth mismatch')
    for start in range(0,len(changes),10000):
        if ingest(db,'delta'+str(start),changes[start:start+10000]):
            raise RuntimeError('Replay changed partitions')
    if snapshot(db)!=daily:
        raise RuntimeError('Replay changed results')
    records = []
    stats = db.execute("""
        SELECT day, region,
          sum(CASE WHEN error IS NULL AND state='paid' THEN cents ELSE 0 END),
          sum(error IS NULL AND state='paid' AND batch LIKE 'delta%'),
          sum(error IS NULL AND state='refunded'),sum(error IS NOT NULL),count(*)
        FROM raw GROUP BY day,region
    """)
    by_key = {(day, region): metrics for day, region, *metrics in stats}
    for d,r,c,v in daily:
        gross, retries, refunds, bad, deliveries = by_key[d, r]
        records.append(dict(day=d,region=r,payments=c,net=v,naive=gross,
                            retries=retries,refunds=refunds,bad=bad,rows=deliveries))
    trace = db.execute('''SELECT batch,seq,revision,day,region,cents,state,error
      FROM raw WHERE payment='P000200' ORDER BY rowid''').fetchall()
    data = dict(records=records,trace=trace)
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    page = (ROOT/'dashboard.html').read_text().replace('__RESULTS__',json.dumps(data)).replace('__QUERY__',sql('audit'))
    (out/'index.html').write_text(page)
    totals = {k:sum(r[k] for r in records) for k in records[0] if k not in ('day','region')}
    (out/'results.json').write_text(json.dumps(dict(totals=totals,**data),indent=2))
    db.close()
    print(totals,trace)
    return totals


if __name__ == '__main__':
    build(int(sys.argv[1]) if len(sys.argv)>1 else 100_000)
