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
