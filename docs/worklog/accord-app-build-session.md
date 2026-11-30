# Accord — Session Recap: SLED migration + Phase 4 app build

**Dates:** 2026-11-18 → 2026-11-29 · **Env:** `dbx_shared_demo` (Azure) · **Branch:** `plan/accord-3way-match` (all work below **uncommitted**)

---

## What got done

1. **Migrated the whole build off the retiring FEVM workspace → SLED `dbx_shared_demo`** via redeploy + regenerate (not a data copy). Found & fixed 3 reproducibility gaps (pipeline glob, `match_config` seed, train `mkdirs`) + the Default-Storage catalog quirk. All 3 hard gates re-homed and verified.
2. **Built Phase 4 — the Invoice Reconciliation Workbench app.** First as Streamlit, then **rebuilt as React (Vite+TS) + FastAPI (Python)** at Mehak's request. Backend reuses the verified `accord/` package. 6 pages: Summary, Reconciliation (bulk approve/reject), Exceptions, Line detail (live serving + root cause), Ask Accord (Genie), Audit trail.
3. **Enhancements:** Summary percentage stats per disposition; a **global "Ask Accord" chat drawer** on every page (Genie-backed); granted the app SP CAN_RUN on the Genie space so in-app Q&A works.
4. **Voice-over demo script** written (`docs/presentation/demo-voiceover-script.md`) + a formatted **Google Doc** in a new **FEBar** Drive folder, synced to current live numbers, private.

## Key coordinates

| Thing | Value |
|---|---|
| App URL | https://accord-ap-workbench-3438839487639471.11.azure.databricksapps.com |
| Workspace | https://adb-3438839487639471.11.azuredatabricks.net |
| Catalog | `accord_febar_catalog` (schemas: bronze/silver/gold/ml/app) |
| Warehouse | `a94a22f8652d85c1` |
| Serving endpoint | `accord-holdrecommender` (scale-to-zero on → first call is a cold start) |
| Genie space | `01f1e38f038a1c7495f2fd6c5fe49ca9` |
| Audit table | `accord_febar_catalog.app.decisions_audit` (append-only; overlay = latest decision else match) |
| App SP | `712c45e1-5e43-45db-86b1-5d7aad4365fe` (granted UC reads + audit RW + Genie CAN_RUN) |
| Google Doc | https://docs.google.com/document/d/1XVFL3hE6d8qmP4--r8wFCcDiof7V2XghL7IuOf-IZHM/edit |

## Current data state (audit overlay)

Baseline match = 8,800 AUTO_APPROVED / 3,518 HOLD. After Mehak's click-through: **500 analyst-APPROVED + 1 REJECTED**, so effective = 8,800 touchless + 500 approved + 3,017 hold (~$22.3M at risk) + 1 rejected. The script reflects this current state.

## Redeploy recipe

```
cd app/src/frontend && npm run build          # needs `npm install --legacy-peer-deps` once
cd /Users/mehak.juneja/febar_work/FEBar_2026
databricks bundle deploy -t sled --profile dbx_shared_demo
databricks bundle run accord_ap_workbench -t sled --profile dbx_shared_demo
```
Gotchas that cost time: bind `$DATABRICKS_APP_PORT` (never 8080); app.yaml command must be `sh -c`; Apps doesn't run `npm build` (ship static).

## Open items

- [ ] **Tile fix (optional):** split the Summary "Auto-approved (touchless)" tile so it shows only true touchless (8,800 / 71%, $0) + a separate "Approved by analyst" (500) — currently conflated (shows 9,300 / 75.5% / $8.5M at risk, which is misleading on camera).
- [ ] **Commit** the app + migration fixes + `VALIDATION_PLAN.md` + voice-over script (Databricks identity, Isaac co-author). Not pushed yet. Resolve the stray gmail-authored commit (commit-authorship gate) before pushing. `/review` recommended first.
- [ ] **Mehak verifies Phases 0–4** (click-through + roleplay) → flips tracker 🔨 → ✅.
- [ ] Optional Exceeds: AI Gateway / X1 for LLM-generated root cause; TTS audio of the voice-over.
