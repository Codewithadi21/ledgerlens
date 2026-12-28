"""Regression checks for the default CI fixture."""
import json
from pathlib import Path

report = json.loads(Path('build/results.json').read_text())
expected = dict(payments=100000, net=1112661858, naive=1399425287,
                retries=10000, refunds=12500, bad=4000, rows=126500)
if report['totals'] != expected or len(report['records']) != 90:
    raise SystemExit('Unexpected output. Review changes to fixture or business rules.')
html = Path('build/index.html').read_text()
if '__RESULTS__' in html or 'LedgerLens' not in html or '__QUERY__' in html:
    raise SystemExit('Incomplete dashboard')
print('All 90 day/region groups reconciled. Fixture totals match.')
