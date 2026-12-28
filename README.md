# LedgerLens
 
[Explore the interactive dashboard](https://codewithadi21.github.io/ledgerlens/) · [Read the tests](test_pipeline.py)

**A reproducible payment reconciliation system and interactive dashboard.** Built by Adi Shree Rastogi.

A marketplace receives repeated charges, late versions and invalid snapshots. What should a daily report include when a refund arrives before the original payment? This project uses versioned snapshots, transactional updates and an independent SQL rebuild to find out.

## Run locally
Python 3.12 with SQLite 3.25+ and no third-party packages. From the repository root run

```sh
python -m unittest discover -v
python build.py
python verify.py
python -m http.server 8000 --directory build --bind 127.0.0.1
```

Open http://127.0.0.1:8000 or open build/index.html directly. Select a region and a day, export 30 daily totals, then inspect P000200. The browser filters precomputed output. Python and SQLite run at build time. The example uses generated data only.

## Reproducible results

| Default fixture, seed 42 | Result |
| --- | ---: |
| Deliveries / distinct payments | 126,500 / 100,000 |
| Duplicate paid events | 10,000 |
| Full refunds | 12,500 |
| Invalid deliveries | 4,000 |
| Naive paid sum | $13,994,252.87 |
| Current net | $11,126,618.58 |
| Difference in this simulation | $2,867,634.29 |

The difference is simulated reporting error, not savings. Retries are injected copies of paid rows in delta batches. Counts use that fixture convention. The reconciliation algorithm itself uses payment keys and versions. build/results.json contains the aggregate report and a four-event sample. For another workload, run `python build.py 20000` (minimum 200). verify.py intentionally expects the default fixture.

## Architecture

```mermaid
flowchart TD
 A[Seeded event batches] --> B[Raw history]
 B --> C[Quarantine]
 B --> D[Latest valid version]
 D --> E[Recompute affected groups]
 B --> F[SQL full rebuild]
 F --> G[Compare results]
 E --> G
 G --> H[Static dashboard and JSON]
```

- **Contract.** Each bounded list contains six-field tuples (payment ID, positive revision, day 1–30, region, nonnegative integer USD cents, paid or refunded). Use the three regions in pipeline.py. A refund represents the entire original amount. A row is a complete snapshot, so a higher version supersedes any lower version. Unsupported tuple shapes fail the batch.
- **Storage.** Use `connect('ledger.db')` for persistence or `connect()` for the in-memory demo. Each call to ingest starts its own write transaction. Batch ID plus content digest identifies an exact replay. Different content under the same batch ID or ambiguous payloads under the same valid payment version abort the whole batch. Invalid field values remain in quarantine. Batch and zero-based row number preserve lineage.
- **Incremental path.** The indexed current table has one row per payment. Both prior and new groups are marked for a correction. Only those day/region aggregates are rebuilt, including deletion of empty prior groups. Money stays in integer cents. Raw deliveries remain append-only through the API.
- **Audit.** A separate ROW_NUMBER query recomputes the latest state from raw history. The build compares all daily groups, the fixture generator's expected amounts and replay stability. CI checks pinned totals. Tests cover arrival permutations and an injected database failure.
- **Limitations.** SQLite serializes writers. The fixture and full audit use local resources. No live payment processor, distributed throughput claim, partial refunds, fees or FX. One 30-day reporting window is modeled. A larger deployment could use Pub/Sub, partitioned BigQuery history and staged MERGE jobs. That cloud design is a proposed extension.

## GitHub delivery

Pushes and pull requests run tests, the demo build and regression checks. Deployment is disabled by default. GitHub Actions publishes only the verified build directory when manually dispatched on main with publish selected. The ZIP also works independently of GitHub. Never add customer records or tokens to this repository.
