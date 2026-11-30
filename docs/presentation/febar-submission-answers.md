# FE Bar — Build Submission Answers (Accord · Maison Lumière)

Paste-ready answers for the submission form. Synthetic data only; no real customer data; no secrets.

- **Customer name:** Maison Lumière
- **Industry / vertical:** Retail — prestige fragrance / CPG
- **Conversation ID (optional):** `08075a29-0a9d-47ef-b483-14d5b61e6c4b`
- **GitHub repo link:** https://github.com/mehakjuneja-db/-FEBar-MaisonLumi-re
- **Local repo folder to select for scoring:** `~/febar_work/FEBar_2026`
- **Signed name:** Mehak Juneja

---

## 1. What is the business challenge you are solving?

Maison Lumière, a prestige fragrance retailer, pays thousands of supplier invoice lines a month, and every one is supposed to clear a **three-way match** — the purchase order, the goods receipt, and the invoice all have to agree before Accounts Payable pays it. Done manually, that match is slow and labor-intensive, and it leaks money: duplicate invoices paid twice, quiet unit-price increases above the PO, billing for goods that were never received, and wrong remit-to details that open the door to payment fraud. On top of the dollar leakage there's audit exposure and a compliance burden. AP analysts spend their day clicking through thousands of clean, low-risk lines and have little time left for the genuinely risky exceptions. The business needs to raise the touchless-match rate, cut exception cycle time, and recover leaked dollars — all with a defensible, human-in-the-loop audit trail. The people who own these numbers: the **Controller** (accountable for days-payable-outstanding, early-pay-discount capture, and audit-readiness), the **AP operations lead / AP Director** (measured on cost-per-invoice and exception cycle time), and the **CFO** (cash control and leakage exposure).

## 2. How does your Databricks solution address this challenge?

"Accord" is an end-to-end build on Databricks that automates the match and puts an AI-assisted analyst workflow on top. The data journey:

- **Ingestion & pipeline — Lakeflow Spark Declarative Pipeline (serverless):** monthly PO / goods-receipt / invoice feeds land on a Unity Catalog volume and flow bronze (`read_files` ingest) → silver (conformed `po_line`, `gr_line`, `invoice_line`, `vendor_master`, and a **business-owned, live-tunable `match_config`** tolerance table) → gold `invoice_match_result`, which performs the 3-way match and emits disposition, reason_code, dollars-at-risk, and discrepancy features. Match accuracy vs. ground truth is ~99.8%.
- **Governance — Unity Catalog:** lineage is tracked bronze→silver→gold; tolerances are governed in `match_config`; the design masks vendor remit/bank fields; all data is synthetic.
- **ML — MLflow → Unity Catalog model → Model Serving:** a gradient-boosted Approve/Hold classifier trained on leakage-guarded discrepancy features, registered to UC with a `@champion` alias and served behind the real-time endpoint `accord-holdrecommender`. Batch scores (`ml.invoice_scored`) rank the exception queue by **dollars-at-risk × hold-probability**.
- **Genie:** a Genie space over the governed gold/silver/ml tables answers natural-language questions ("how many lines are on hold and what's the total at risk?") with auditable SQL.
- **App — Databricks App (React + FastAPI):** the AP **Invoice Reconciliation Workbench** — Summary (touchless rate, dispositions, dollars at risk), Reconciliation (filter + **bulk approve/reject**, ranked queue), Exceptions (grouped by reason & supplier), Line detail (PO/GR/invoice side-by-side with a **live serving recommendation** and plain-language root cause), **Ask Accord** (embedded Genie chat on every page), and an Audit trail. Analyst decisions write to an append-only Delta audit table; the effective disposition of each line is the latest decision overlaid on the match output. **Human-in-the-loop: the AI recommends and ranks; the analyst decides.**
- **Lakebase (operational serving layer):** analyst decisions in the governed Delta `app.decisions_audit` are **continuously synced into Lakebase Postgres** (`app.decisions_synced`, keyed by invoice+line with `decided_at` as the timeseries key → the latest decision per line). The app's **reconciliation queue and audit trail read this low-latency operational copy from Lakebase**, not only from Delta — the OLTP layer that completes the raw→pipeline→model→Genie→app→serving journey.
- **Delivery:** the whole build ships as a Databricks Asset Bundle (dev / sled / prod targets); the app authenticates as a service principal; no secrets in the repo.

Architecture: `synthetic feeds → Lakeflow SDP (medallion) → gold match (contract) → MLflow/UC model → Model Serving + batch scores → Genie + Databricks App`, all governed by Unity Catalog.

## 3. What AI tools did you use, and what was your workflow? What decisions and trade-offs did you make?

I built with **Claude (Claude Code)** as a pair-builder, owning the design decisions myself and verifying every step against an expected result before advancing (build → run → assert → commit). Key decisions and trade-offs:

- **Governed tolerances (D-1):** kept the match tolerances (2% price, exact quantity, small-dollar immaterial floor) in a governed `silver.match_config` table rather than hardcoding them, so the business can tune them live.
- **Model family (D-2):** gradient-boosted trees over logistic regression — strong tabular performance plus straightforward SHAP explainability for the "why."
- **Threshold (D-3):** tuned toward **Hold recall**, because a false approve pays bad money — the cost is asymmetric.
- **Leakage guard:** excluded rule outputs and the `line_truth` label from the model's features and verified behavior on off-diagonal edge cases. (The high AUC reflects fully separable *synthetic* labels, not leakage; on real data the framing is calibrated confidence + generalization.)
- **Batch + real-time serving:** batch scores power the ranked queue and dashboard; the real-time endpoint serves the per-line recommendation on the analyst's click.
- **App framework (D-4):** started in Streamlit (fastest path to a working "Meets"), then rebuilt as **React + FastAPI** for a richer, demo-grade UI while keeping the Python data layer so I fully own and can defend the code.
- **State store (D-7):** use **both layers, each for its strength** — the governed **Delta** `decisions_audit` is the append-only source of truth (UC lineage, Genie, analytics), and a **Lakebase (Postgres) continuous synced table** serves the app's queue and audit trail as the **low-latency operational copy**. Analytics live in the lakehouse; operational app state is served from Lakebase. (The earlier Delta-only choice was the gap the first review flagged; adding the Lakebase serving layer closes it.)
- **Portability:** because the build is a DAB + a synthetic generator, migrating it across clouds (AWS → Azure demo env) was a redeploy + regenerate — no data copy — which also proves the build stands up from one `bundle deploy`.
- **Root cause:** plain-language root cause is rules-based today; LLM-generated narrative via AI Gateway is a named extension.

## 4. What are the business outcomes and impact?

- **~71% of invoice lines auto-approve touchless** — no human touch — so analysts stop clicking through clean items.
- The remaining exceptions are **ranked by real dollar exposure** (dollars-at-risk × hold-probability), surfacing the biggest, most-likely-bad items first; across the synthetic book Accord identifies and prioritizes **~$30.9M of exception exposure** (duplicates, price variance, un-received goods, remit mismatches).
- **Bulk approve/reject** clears the easy backlog in one action; analysts focus their judgment on the true exceptions.
- **Every hold is explained in plain language, and every decision is captured in a governed, append-only audit trail** — the compliance story.
- **Who owns the numbers:** touchless rate & cost-per-invoice → **AP Director**; dollars recovered & leakage exposure → **Controller / CFO**; DPO & early-pay-discount capture → **Controller**.
- **Proposed POC:** 6 weeks on the customer's own data, measuring **touchless-match rate, exception cycle time, and dollars recovered** from duplicates and overbilling.

---

## Submission mechanics / notes

- **"This is my AI Customer Challenge build (NorthPeak/Meridian/…)" checkbox:** Accord is your **own net-new synthetic build**, not one of the listed Customer Challenge builds — so **leave this checkbox unchecked** unless FE Bar guidance says otherwise.
- **Required layers (all present in the repo):** self-built Lakeflow pipeline ✓, trained ML model behind a serving endpoint ✓, Genie over governed tables ✓, **Lakebase operational serving layer ✓** (continuous synced decisions table the app reads). See `docs/evidence/run-evidence.md` for text outputs of each.
- **Attestation:** you sign it yourself — it's your own work, synthetic data, no unauthorized help, not from go/solution-builder.
- **Scoring source:** the form scores from the **local repo folder** you select, not the GitHub URL — so make sure you point it at `~/febar_work/FEBar_2026`.
