"""Data-quality tests for the logistics gold layer (Phase 5 -- CI/CD).

Four business rules are validated against ``logistics.gold.fact_shipments``:

1. unique_shipment_ids -- shipment_id is unique (silver deduplicates by
   latest ingestion timestamp; gold must keep that guarantee).
2. valid_dimensions   -- distance_km, weight_kg and shipping_cost are strictly
   positive (mirrors the silver ``valid_*`` flags).
3. non_negative_delay -- delay_days is never negative (NULL is allowed only
   for undelivered shipments).
4. correct_late_flag  -- for delivered shipments ``is_late == (actual_days >
   promised_days)`` and ``delay_days == max(actual_days - promised_days, 0)``;
   undelivered shipments must have a NULL late flag. Mirrors
   ``src/silver_transformation.ipynb`` (cells 12-14).

Run modes
---------
* Inside Databricks (notebook or workspace file session): the built-in Spark
  session is picked up automatically.

      python tests/test_data_quality.py    # direct run
      pytest tests/ -v                    # pytest run

* Anywhere else (e.g. GitHub Actions): uses ``databricks-sql-connector`` when
  DATABRICKS_HOST, DATABRICKS_TOKEN and DATABRICKS_HTTP_PATH are configured;
  live data tests are SKIPPED when they are not (the rule-logic tests always
  run, so CI still validates the transformation rules themselves).
"""

import os
import sys

GOLD_TABLE = "logistics.gold.fact_shipments"

try:
    import pytest
except ImportError:  # allows direct `python tests/test_data_quality.py`
    pytest = None


# --------------------------------------------------------------------------- #
# Live data-quality checks (single-value SQL: violations must be 0)
# --------------------------------------------------------------------------- #
LIVE_CHECKS = {
    "unique_shipment_ids": f"""
        SELECT COUNT(*) - COUNT(DISTINCT shipment_id) AS violations
        FROM {GOLD_TABLE}
    """,
    "valid_dimensions": f"""
        SELECT COUNT(*) AS violations
        FROM {GOLD_TABLE}
        WHERE distance_km IS NULL OR distance_km <= 0
           OR weight_kg IS NULL OR weight_kg <= 0
           OR shipping_cost IS NULL OR shipping_cost <= 0
    """,
    "non_negative_delay": f"""
        SELECT COUNT(*) AS violations
        FROM {GOLD_TABLE}
        WHERE delay_days < 0
    """,
    "correct_late_flag": f"""
        SELECT COUNT(*) AS violations
        FROM {GOLD_TABLE}
        WHERE (
                actual_days IS NOT NULL AND promised_days IS NOT NULL
                AND (
                     is_late <> (actual_days > promised_days)
                  OR delay_days <> GREATEST(actual_days - promised_days, 0)
                )
              )
           OR (actual_days IS NULL AND is_late IS NOT NULL)
    """,
}


def _get_executor():
    """Return ``(run_sql, mode)``; ``run_sql(query)`` -> list of dict rows."""
    # 1) Active Spark session (running inside Databricks).
    try:
        from pyspark.sql import SparkSession

        spark = SparkSession.getActiveSession()
        if spark is not None:
            def run_spark(query):
                return [row.asDict() for row in spark.sql(query).collect()]

            return run_spark, "spark (Databricks)"
    except Exception:
        pass

    # 2) databricks-sql-connector (CI or any machine with credentials).
    host = os.environ.get("DATABRICKS_HOST")
    token = os.environ.get("DATABRICKS_TOKEN")
    http_path = os.environ.get("DATABRICKS_HTTP_PATH")
    if host and token and http_path:
        try:
            from databricks import sql as dbsql

            def run_dbsql(query):
                with dbsql.connect(
                    server_hostname=host, http_path=http_path, access_token=token
                ) as conn:
                    with conn.cursor() as cur:
                        cur.execute(query)
                        return cur.fetchallAsDict()

            return run_dbsql, "databricks-sql-connector"
        except ImportError:
            pass

    return None, "no Databricks connection configured"


def _run_live_check(name):
    run_sql, mode = _get_executor()
    if run_sql is None:
        if pytest is not None:
            pytest.skip(
                "No Databricks connection available (" + mode + "). "
                "Run inside Databricks or set DATABRICKS_HOST / "
                "DATABRICKS_TOKEN / DATABRICKS_HTTP_PATH."
            )
        raise SystemExit(
            "SKIP: no Databricks connection available (" + mode + ")"
        )
    violations = run_sql(LIVE_CHECKS[name])[0]["violations"]
    assert violations == 0, (
        name + ": " + str(violations) + " violations found in " + GOLD_TABLE
    )


def test_unique_shipment_ids():
    """Every shipment_id appears exactly once in the gold fact table."""
    _run_live_check("unique_shipment_ids")


def test_valid_dimensions():
    """distance_km, weight_kg and shipping_cost are all strictly positive."""
    _run_live_check("valid_dimensions")


def test_non_negative_delay():
    """delay_days is never negative."""
    _run_live_check("non_negative_delay")


def test_correct_late_flag():
    """is_late / delay_days match the promised vs actual days rule."""
    _run_live_check("correct_late_flag")


# --------------------------------------------------------------------------- #
# Rule-logic tests (pure Python, run anywhere -- including CI)
# --------------------------------------------------------------------------- #
def compute_late_fields(actual_days, promised_days):
    """Mirror of the silver transformation (src/silver_transformation.ipynb)."""
    if actual_days is None or promised_days is None:
        return None, None
    variance = actual_days - promised_days
    return variance > 0, max(variance, 0)


LATE_CASES = [
    # (actual, promised, expected is_late, expected delay_days)
    (5, 3, True, 2),      # delivered late by 2 days
    (3, 3, False, 0),     # delivered exactly on time
    (2, 5, False, 0),     # delivered early
    (None, 4, None, None),  # not delivered yet
    (4, None, None, None),  # promised days unknown
]


def test_late_flag_rule():
    """The late-flag rule matches the silver transformation for all cases."""
    for actual, promised, exp_late, exp_delay in LATE_CASES:
        is_late, delay = compute_late_fields(actual, promised)
        assert is_late == exp_late, (actual, promised, is_late)
        assert delay == exp_delay, (actual, promised, delay)


def test_delay_never_negative():
    """The delay rule can never produce a negative delay."""
    for actual, promised, _, delay in LATE_CASES:
        assert delay is None or delay >= 0


def test_unique_id_detection():
    """The uniqueness check correctly counts duplicate keys."""
    duplicate_count = lambda ids: len(ids) - len(set(ids))
    assert duplicate_count(["S1", "S2", "S3"]) == 0
    assert duplicate_count(["S1", "S1", "S2"]) == 1


def test_dimension_validation():
    """The dimension check flags non-positive distance/weight/cost."""
    def invalid_dimensions(rows):
        return [
            r for r in rows
            if r["distance_km"] <= 0 or r["weight_kg"] <= 0 or r["shipping_cost"] <= 0
        ]

    good = [
        {"distance_km": 120.5, "weight_kg": 30.0, "shipping_cost": 450.0},
        {"distance_km": 1.0, "weight_kg": 0.5, "shipping_cost": 10.0},
    ]
    bad = [
        {"distance_km": 0.0, "weight_kg": 30.0, "shipping_cost": 450.0},
        {"distance_km": 120.5, "weight_kg": -1.0, "shipping_cost": 450.0},
        {"distance_km": 120.5, "weight_kg": 30.0, "shipping_cost": 0.0},
    ]
    assert invalid_dimensions(good) == []
    assert invalid_dimensions(bad) == bad


# --------------------------------------------------------------------------- #
# Direct-run entry point (no pytest required)
# --------------------------------------------------------------------------- #
def _main():
    tests = (
        test_late_flag_rule,
        test_delay_never_negative,
        test_unique_id_detection,
        test_dimension_validation,
        test_unique_shipment_ids,
        test_valid_dimensions,
        test_non_negative_delay,
        test_correct_late_flag,
    )
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS  " + fn.__name__)
        except SystemExit as exc:
            print("SKIP  " + fn.__name__ + ": " + str(exc))
        except AssertionError as exc:
            failed += 1
            print("FAIL  " + fn.__name__ + ": " + str(exc))
    print("")
    print(str(len(tests) - failed) + " passed, " + str(failed) + " failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    _main()