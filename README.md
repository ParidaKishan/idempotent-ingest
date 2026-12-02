# idempotent-ingest

Loads CSV exports (SAP-style materials + online shop orders) into DuckDB without ever double counting, then dbt turns them into reporting tables.

Sources resend files, re-export the same rows in a different order, or send an older export after a newer one. A plain INSERT counts those twice. So:

- every file is SHA-256 hashed and logged in `load_audit`; a hash we've already seen gets skipped (even if the file was renamed)
- orders are keyed on `(order_id, updated_at)`, so the same rows in a different file still don't duplicate
- materials only get overwritten by a newer `updated_at`

dbt keeps the latest version of each order (`row_number()`), builds `fct_orders` and `rpt_daily_revenue`, and has reconciliation tests that compare the output back to the raw source.

## run

```
pip install -r requirements.txt
python scripts/generate_data.py
python -m ingest.load
python -m ingest.load     # second run: everything says skipped
dbt build --project-dir warehouse --profiles-dir warehouse
python -m unittest discover tests
```

Sample data: 70 orders over 2 days, 10 of them change on day 2, plus a resent file. You should end up with 80 raw versions and 70 orders in `fct_orders`.

## notes
- tests use sqlite so they run without duckdb installed
- on Snowflake the upsert would be a `MERGE` instead of `ON CONFLICT`

## paper

wrote up the method and results as a short paper: [docs/paper.pdf](docs/paper.pdf)
