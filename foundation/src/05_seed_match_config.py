# Databricks notebook source
# MAGIC %md
# MAGIC # F1b — Seed `silver.match_config` (governed tolerances)
# MAGIC
# MAGIC The gold 3-way match reads tolerances from `silver.match_config` (`config_key='default'`).
# MAGIC It's a **business-owned, live-tunable** table — deliberately *not* a pipeline dataset — so the
# MAGIC pipeline can't create it. It must exist before the gold flow runs. This seeds it reproducibly.
# MAGIC
# MAGIC **Spec D-1 defaults:** price 2% (`0.02`), qty exact (`0` units), small $/line immaterial auto-pass.
# MAGIC **Idempotent** — `CREATE TABLE IF NOT EXISTS` + `MERGE` the default row (won't clobber other keys
# MAGIC a demo adds live). Reads `catalog` / `schema_suffix` widgets like the other foundation notebooks.

# COMMAND ----------
dbutils.widgets.text("catalog", "accord_febar_catalog", "Catalog")
dbutils.widgets.text("schema_suffix", "", "Schema suffix")
CATALOG = dbutils.widgets.get("catalog")
SUFFIX = dbutils.widgets.get("schema_suffix")
SILVER = f"{CATALOG}.silver{SUFFIX}"

PRICE_TOL = 0.02      # 2% unit-price variance (matches generator PRICE_TOL, spec D-1)
QTY_TOL = 0.0         # exact quantity (spec D-1)
IMMATERIAL_AMT = 1.00 # $/line below which a price variance auto-passes (small immaterial floor)

print(f"Seeding {SILVER}.match_config  (price_tol={PRICE_TOL}, qty_tol={QTY_TOL}, immaterial_amt={IMMATERIAL_AMT})")

# COMMAND ----------
spark.sql(f"""
  CREATE TABLE IF NOT EXISTS {SILVER}.match_config (
    config_key      STRING   COMMENT 'Tolerance profile key; gold reads the "default" row.',
    price_tol       DOUBLE   COMMENT 'Max fractional unit-price variance before PRICE_VAR (0.02 = 2%).',
    qty_tol         DOUBLE   COMMENT 'Quantity tolerance in units (0 = exact).',
    immaterial_amt  DOUBLE   COMMENT 'Dollar-per-line floor below which a price variance auto-passes.',
    updated_at      TIMESTAMP COMMENT 'When this row was last seeded/edited.'
  )
  COMMENT 'Governed, live-tunable 3-way-match tolerances. Read by gold.invoice_match_result.'
""")

# COMMAND ----------
# MERGE the default row so re-runs are idempotent and don't wipe demo-added keys.
spark.sql(f"""
  MERGE INTO {SILVER}.match_config AS t
  USING (SELECT 'default' AS config_key,
                CAST({PRICE_TOL} AS DOUBLE) AS price_tol,
                CAST({QTY_TOL} AS DOUBLE) AS qty_tol,
                CAST({IMMATERIAL_AMT} AS DOUBLE) AS immaterial_amt,
                current_timestamp() AS updated_at) AS s
  ON t.config_key = s.config_key
  WHEN MATCHED THEN UPDATE SET
    t.price_tol = s.price_tol, t.qty_tol = s.qty_tol,
    t.immaterial_amt = s.immaterial_amt, t.updated_at = s.updated_at
  WHEN NOT MATCHED THEN INSERT *
""")

# COMMAND ----------
# MAGIC %md ## Verify
# COMMAND ----------
display(spark.sql(f"SELECT * FROM {SILVER}.match_config ORDER BY config_key"))
print("F1b complete — match_config seeded. The pipeline's gold flow can now resolve it.")
