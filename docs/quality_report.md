# Data Quality Report (Phase 2 / Phase 5)

Generated 2026-11-30 against the live Unity Catalog tables
(`logistics.bronze` -> `logistics.silver` -> `logistics.gold`).

## Row-count reconciliation (source -> staging -> curated)
| Check | Count | Result |
| --- | ---: | --- |
| `bronze.shipments` raw rows | 1,100 | source loaded fully |
| duplicate `shipment_id` in bronze | 0 | - |
| `silver.shipments_clean` rows | 1,100 | 1:1 with bronze after dedup |
| distinct `shipment_id` in silver | 1,100 | uniqueness guaranteed |
| `gold.fact_shipments` rows | 1,100 | no loss through star schema |
| `bronze.carriers` / `gold.dim_carrier` | 500 / 500 | reconciled |
| `bronze.warehouses` / `gold.dim_warehouse` | 600 / 600 | reconciled |

## Validation results (silver `valid_*` flags + gold tests)
| Rule | Violations |
| --- | ---: |
| distance_km > 0 | 0 |
| weight_kg > 0 | 0 |
| shipping_cost > 0 | 0 |
| delay_days >= 0 | 0 |
| is_late == (actual_days > promised_days) for delivered | 0 |
| undelivered shipments have NULL late flag | 0 |

## Missing-data handling
* 70 shipments (6.4%) have no `delivery_date` - still in transit.
* These rows are **kept** (not deleted); their `is_late` / `delay_days` /
  `delivery_date_key` are NULL and they are excluded from on-time %.

## Population snapshot
* 489 late shipments among 1,030 delivered (on-time 59.32%).
* Automated tests: `tests/test_data_quality.py` - 8/8 passed locally
  (see `docs/execution_evidence.md`).
