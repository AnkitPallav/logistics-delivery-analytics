# Solution Design — Logistics & Delivery Performance Analytics

## 1. Business scenario
A logistics company wants to understand why deliveries are late and where shipping
costs are high. This project ingests the raw shipment / warehouse / carrier CSVs,
cleans and validates them, builds a star schema and KPI views, and serves an
AI/BI dashboard ("Logistics KPI & Performance Insights") plus automated
data-quality tests in CI.

## 2. Architecture (Medallion = staging + analytics layering)
```
data/*.csv  -->  bronze (raw, staging)  -->  silver (clean, staging)  -->  gold (analytics, curated)
                 logistics.bronze            logistics.silver             logistics.gold
                 append-only, as-is          deduped, typed, validated    star schema + KPI views
```
* **Staging layer:** `bronze` (raw copies, originals in `data/` never modified) and
  `silver` (cleaned single source of truth for all downstream logic).
* **Analytics layer:** `gold` star schema (`fact_shipments`, `dim_carrier`,
  `dim_warehouse`) and curated KPI views feeding the dashboard.

## 3. Source-to-target mapping

### 3.1 Files -> bronze (raw, as-is)
| Source file | Target table | Notes |
| --- | --- | --- |
| `data/shipments.csv` | `logistics.bronze.shipments` | append-only; `_source_file`, `_ingestion_timestamp`, `_ingestion_date` audit columns |
| `data/carriers.csv`  | `logistics.bronze.carriers`  | as-is |
| `data/warehouses.csv`| `logistics.bronze.warehouses`| as-is |

### 3.2 bronze.shipments -> silver.shipments_clean (clean + derive)
| Source column | Target column | Transformation |
| --- | --- | --- |
| shipment_id | shipment_id | deduplicated on latest `_ingestion_timestamp` (key) |
| order_date | order_date | cast to DATE |
| delivery_date | delivery_date | cast to DATE; NULL kept = still in transit (rows are NOT deleted) |
| order_date / delivery_date | order_date_key / delivery_date_key | `yyyyMMdd` int keys for the gold fact (NULL when not delivered) |
| warehouse_id | warehouse_id | passthrough (FK -> dim_warehouse) |
| carrier | carrier | passthrough (FK -> dim_carrier) |
| destination_city | destination_city | passthrough |
| status | status | passthrough |
| distance_km | distance_km | cast to DOUBLE; `valid_distance = distance_km > 0` |
| weight_kg | weight_kg | cast to DOUBLE; `valid_weight = weight_kg > 0` |
| shipping_cost | shipping_cost | cast to DOUBLE; `valid_shipping_cost = shipping_cost > 0` |
| promised_days, actual_days | promised_days, actual_days | cast to INT |
| actual_days - promised_days | delivery_variance_days | derived (NULL when not delivered) |
| variance > 0 | **is_late** | derived; NULL when not delivered |
| max(variance, 0) | **delay_days** | derived; NULL when not delivered, never negative |
| shipping_cost / distance_km | **cost_per_km** | derived |
| _source_file | source_file | passthrough audit |
| _ingestion_timestamp / _ingestion_date | ingestion_timestamp / ingestion_date | passthrough audit |

### 3.3 silver -> gold (star schema + views)
| Target | Source | Notes |
| --- | --- | --- |
| `gold.fact_shipments` | `silver.shipments_clean` | one row per shipment, date keys + measures |
| `gold.dim_carrier` | `bronze.carriers` | carrier, service_type, base_cost, contact_sla_hours |
| `gold.dim_warehouse` | `bronze.warehouses` | warehouse_id, warehouse_name, region, manager |
| `gold.vw_kpi_summary` | fact | 1 row, portfolio KPIs |
| `gold.vw_carrier_performance` | fact + dim_carrier | 1 row per carrier x service_type |
| `gold.vw_warehouse_performance` | fact + dim_warehouse | 1 row per warehouse |
| `gold.vw_destination_performance` | fact | 1 row per destination_city |
| `gold.vw_monthly_trends` | fact | 1 row per order month |

## 4. Grain and keys (curated layer)
| Table / view | Grain | Primary key / dimensions |
| --- | --- | --- |
| `fact_shipments` | one row per shipment | `shipment_id`; FKs `warehouse_id`, `carrier`, `order_date_key`, `delivery_date_key` |
| `dim_carrier` | one row per carrier | `carrier` |
| `dim_warehouse` | one row per warehouse | `warehouse_id` |
| `vw_kpi_summary` | whole portfolio | single row |
| `vw_carrier_performance` | carrier x service_type | (`carrier`, `service_type`) |
| `vw_warehouse_performance` | warehouse | `warehouse_id` |
| `vw_destination_performance` | destination city | `destination_city` |
| `vw_monthly_trends` | order year-month | (`order_year`, `order_month`) |

## 5. Business rules
* **Late delivery:** `is_late = (actual_days > promised_days)`; `delay_days = greatest(actual_days - promised_days, 0)`; both NULL while a shipment is in transit (`delivery_date` IS NULL).
* **KPIs (11 in `vw_kpi_summary`):** total / delivered / late / on-time shipments, on-time delivery %, average delay days, total shipping cost, total distance km, overall cost per km, returned shipments, return rate %.

## 6. KPI formulas (SQL)
* on_time_delivery_pct = 100 * on-time delivered / delivered
* average_delay_days = avg(delay_days) over late shipments
* cost_per_km = sum(shipping_cost) / sum(distance_km)
* return_rate_pct = 100 * returned / total
