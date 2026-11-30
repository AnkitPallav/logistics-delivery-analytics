# Execution Evidence

## 1. Automated tests - local run (Databricks, 2026-11-30)
```
Executor mode: spark (Databricks)

PASS  test_late_flag_rule
PASS  test_delay_never_negative
PASS  test_unique_id_detection
PASS  test_dimension_validation
PASS  test_unique_shipment_ids
PASS  test_valid_dimensions
PASS  test_non_negative_delay
PASS  test_correct_late_flag

8 passed, 0 failed
```
The last four tests ran live against `logistics.gold.fact_shipments`.

## 2. GitHub Actions CI
* Workflow: `.github/workflows/ci.yml` ("Data Quality Tests") - installs
  `requirements.txt` and runs `pytest tests/ -v` on every push/PR to `main`.
* Run #1 (commit `639b82f`): **completed / success**
  https://github.com/AnkitPallav/logistics-delivery-analytics/actions/runs/46342879153
* Without repo secrets (`DATABRICKS_HOST`, `DATABRICKS_TOKEN`,
  `DATABRICKS_HTTP_PATH`) CI runs the rule-logic tests and skips the live
  table checks; with the secrets set it validates the live gold table too.

## 3. Dashboard
* Live: https://dbc-f985255d-4443.cloud.databricks.com/dashboardsv3/01f1ec3266f51788b6893ea89b930911/published?o=7474657292528040
* Exported source: `dashboards/logistics_kpi_performance_insights.lvdash.json`
* Contains: 6 KPI cards, monthly trend charts, carrier / warehouse /
  destination-city comparisons and 3 recommendations.

## 4. Analytical SQL results (from `sql/analytics_queries.ipynb`)
* Portfolio: 1,100 shipments, 1,030 delivered, 59.32% on-time, avg 2-day delay,
  $850,328.52 total cost, 3.27% return rate.
* Most delayed destination: Vijayawada (53.96% late, avg 2-day delay).
* Most expensive carrier per km: Carrier363 ($33.56/km).
