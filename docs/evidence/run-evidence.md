# Accord — Run Evidence (text outputs of every gate)

> Readable proof the build ran, captured as **text** (query results, endpoint responses, job/pipeline
> states, sync status) against the live SLED workspace. Numbers here back the figures in the deck and
> submission answers. Catalog `accord_febar_catalog`, profile `dbx_shared_demo`, captured 2026-11-30.

## Gate 1 — Lakeflow pipeline (self-built, raw→gold 3-way match)

- **Foundation job** `[accord] Foundation build (F1-F3)` (job 956286622390561) latest run → `result_state: SUCCESS`
- **Medallion pipeline** `[accord] 3-way match pipeline` (`a480b0d6-cddf-49a1-9895-898e3a5872ec`) → `state: IDLE` (completed, ready)
- **Match quality vs ground truth** (`gold.invoice_match_result` joined to `landing.line_truth`):

```
SELECT round(100*avg(CASE WHEN g.disposition = CASE WHEN t.true_disposition='HOLD' THEN 'HOLD' ELSE 'AUTO_APPROVED' END THEN 1 ELSE 0 END),2) AS disposition_accuracy_pct, count(*) AS lines
→ disposition_accuracy_pct = 99.81 | lines = 12318
```

- **Disposition distribution** (raw match output):

```
disposition     | n     | amt_at_risk
AUTO_APPROVED    8800     $0
HOLD             3518     $30,900,460
```

## Gate 2 — ML model behind a serving endpoint

- **ML train job** `[accord] ML train hold recommender (M1+M2)` (job 67345959372426) latest run → `result_state: SUCCESS`
- **Batch scores** (`ml.invoice_scored`): `scored_rows = 12318`, `avg hold_probability = 0.2847`
- **Live serving endpoint response** — `accord-holdrecommender`, a 23%-price-variance line:

```
request:  {"dataframe_records":[{"price_var_pct":0.232,"qty_var":0,"qty_ordered_var":0,
           "receipt_lag_days":8,"days_since_po":10,"dup_count":1,"has_gr":1,"has_po":1,
           "invoice_amount":12931.0,"remit_match":1,"uom_match":1,"vendor_exc_rate":0.19}]}
response: {"predictions": [1]}          # 1 = HOLD — correct for a 23% overbill
```

## Gate 3 — Genie over governed tables

- Genie space `01f1e38f038a1c7495f2fd6c5fe49ca9` over `gold.invoice_match_result` + `silver.vendor_master` + `ml.invoice_scored`.
- **Benchmark question** "How many price-variance holds are there?" → ground-truth SQL result:

```
SELECT count(*) FROM gold.invoice_match_result WHERE reason_code='PRICE_VAR' AND disposition='HOLD'
→ price_variance_holds = 1008
```

## Gate 4 — Lakebase operational serving layer (OLTP)

- **Continuous synced table** `accord_febar_catalog.app.decisions_synced` (source `app.decisions_audit`,
  PK `invoice_id,inv_line_no`, timeseries key `decided_at` → latest decision per line):

```
detailed_state: SYNCED_TABLE_ONLINE_CONTINUOUS_UPDATE
rows in Postgres app.decisions_synced: 501
```

- **App reads the operational copy from Lakebase** (`/api/config` on the deployed app):

```
decision_store: lakebase
lakebase: {"enabled": true, "online": true, "rows": 501}
```

- **Reconciliation queue served from Lakebase** (`/api/reconciliation`), decided lines excluded via the Lakebase operational store:

```
source: lakebase | open lines: 3017 | $ at risk: 22,310,608
(3518 HOLD − 501 analyst-decided = 3017 open)
```

## End-to-end journey (all layers present)

```
synthetic feeds → Lakeflow SDP (bronze→silver→gold, 99.81% match) → Unity Catalog governance
   → MLflow/UC model + Model Serving (predicts HOLD) + batch scores
   → Genie (governed Q&A)
   → Databricks App (React+FastAPI)
   → Lakebase (continuous synced decisions; app queue + audit read the low-latency copy)
```
