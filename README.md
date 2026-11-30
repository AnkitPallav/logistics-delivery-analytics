# logistics-delivery-analytics

Logistics delivery analytics on Databricks, built on the **Medallion Architecture** (Bronze → Silver → Gold).

## Medallion Architecture

```
Bronze (raw)            Silver (clean)              Gold (business)
+----------------+     +------------------+     +----------------------------+
| bronze_ingestion| --> | silver_         | --> | gold_analytics             |
| raw shipment    |     | transformation  |     | gold_star_schema           |
| data as-is      |     | deduped, typed, |     | star schema + KPI views    |
| append-only     |     | validated        |     | for the AI/BI dashboard   |
+----------------+     +------------------+     +----------------------------+
```

* **Bronze** — raw logistics data ingested as-is (append-only, full history) → `src/bronze_ingestion.ipynb`
* **Silver** — cleaned, deduplicated, typed, and validated data → `src/silver_transformation.ipynb`
* **Gold** — business-level star schema and analytics views powering the dashboard → `src/gold_analytics.ipynb`, `src/gold_star_schema.ipynb`

Gold KPI views (`logistics.gold`): `vw_kpi_summary`, `vw_warehouse_performance`, `vw_monthly_trends`, `vw_carrier_performance`, `vw_destination_performance` — created in `sql/create_views.ipynb`.

## Live dashboard

[Logistics KPI & Performance Insights (published)](https://dbc-f985255d-4443.cloud.databricks.com/dashboardsv3/01f1ec3266f51788b6893ea89b930911/published?o=7474657292528040)

Dashboard source file: [`dashboards/logistics_kpi_performance_insights.lvdash.json`](dashboards/logistics_kpi_performance_insights.lvdash.json)

## Data-quality tests & CI (Phase 5)

[`tests/test_data_quality.py`](tests/test_data_quality.py) validates four business rules on `logistics.gold.fact_shipments`:

| # | Test | Rule |
| --- | --- | --- |
| 1 | `test_unique_shipment_ids` | `shipment_id` is unique (silver dedupes by latest ingestion timestamp) |
| 2 | `test_valid_dimensions` | `distance_km`, `weight_kg`, `shipping_cost` are strictly positive |
| 3 | `test_non_negative_delay` | `delay_days` is never negative |
| 4 | `test_correct_late_flag` | `is_late == (actual_days > promised_days)` and `delay_days == max(actual_days - promised_days, 0)` for delivered shipments; NULL flag for undelivered |

Rule-logic unit tests (pure Python) run everywhere; the four live table tests run when a Databricks connection is available.

### Run locally (Databricks)

```bash
python tests/test_data_quality.py   # direct run (uses the built-in Spark session)
pytest tests/ -v                    # or via pytest
```

### Run with GitHub Actions

`.github/workflows/ci.yml` runs the tests on every push/PR to `main`.

To run the **live** table checks from CI, add these repository secrets (Settings → Secrets and variables → Actions):

* `DATABRICKS_HOST` — workspace URL (e.g. `https://dbc-f985255d-4443.cloud.databricks.com`)
* `DATABRICKS_TOKEN` — a Databricks access token with SELECT on `logistics.gold.fact_shipments`
* `DATABRICKS_HTTP_PATH` — a SQL warehouse HTTP path (e.g. `/sql/1.0/warehouses/abc123…`)

Without the secrets, CI still passes: logic tests run and live tests are skipped.

## Documentation

* [Solution design & source-to-target mapping](docs/solution_design.md) - architecture, column mappings, table grain and keys
* [Data quality report](docs/quality_report.md) - row-count reconciliation and validation results
* [Execution evidence](docs/execution_evidence.md) - local test output, CI run, dashboard links

### Reproduce the solution

1. Upload the three CSVs and run `src/bronze_ingestion.ipynb` (raw -> `logistics.bronze`).
2. Run `src/silver_transformation.ipynb` (clean, dedupe, derive -> `logistics.silver`).
3. Run `src/setup_catalog.ipynb`, `src/gold_star_schema.ipynb`, `src/gold_analytics.ipynb` (star schema).
4. Run `sql/create_views.ipynb` (KPI views) and `sql/analytics_queries.ipynb` (analytical queries).
5. Import `dashboards/logistics_kpi_performance_insights.lvdash.json` or open the live dashboard.
6. `pip install -r requirements.txt` then `pytest tests/ -v` (local) - CI runs this on every push.
