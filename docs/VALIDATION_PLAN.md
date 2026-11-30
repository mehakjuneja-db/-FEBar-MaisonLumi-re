# Accord — Validation Plan

> **Purpose:** turn every `🔨 built & Claude-tested` object in `BUILD_TRACKER.md` into `✅ verified
> by Mehak`, **capture the evidence** that proves it, close the four non-code hard gates (integrated
> journey, customer-safe, attestation/authorship, cert), and leave a submission-ready evidence pack.
>
> **The rule (from `[[test-as-you-go]]`):** an object is only `✅` when **it ran and you checked the
> output against an explicit expectation** — a row count, an endpoint response, a Genie number, an
> audit row. Claude testing it doesn't count; *you* running it does.
>
> **The mindset (from the Brickster chat):** the build is the easy part — **the evidence is the
> work.** Every step below ends in an artifact you capture, because that's what you submit and defend.
>
> **Deadline:** 2026-11-30. **Today:** 2026-11-02 → ~4 weeks. Profile: `--profile accord`.
> Catalog: `accord_febar_catalog`.

---

## 0 · Pre-flight (5 min, do once per session)

```bash
# Confirm you're pointed at the right workspace
databricks auth profiles | grep -i accord
databricks current-user me --profile accord

# Confirm the catalog + schemas are there
databricks schemas list accord_febar_catalog --profile accord
# expect: landing, bronze, silver, gold, ml  (+ feeds volume under landing)

# WARM THE ENDPOINT NOW — it scales to zero, first call 404/503s while it wakes (~1-5 min)
databricks serving-endpoints get accord-holdrecommender --profile accord \
  | jq '{ready: .state.ready, config_update: .state.config_update}'
# re-poll until ready == "READY" AND config_update == "NOT_UPDATING" before Gate 3
```

---

## PART A — Hard-gate validation (binary: all must be ✅ to pass)

Each gate: **Claim → Command → Expected → Evidence to capture → Status.** Capture the terminal output
(or a screenshot of the UI) into `docs/evidence/` as you go.

### Gate 1 — Self-built Lakeflow pipeline (SDP: raw → bronze → silver → gold)

**Claim:** one serverless Declarative Pipeline you wrote ingests feeds and lands governed
bronze→silver→gold, and it actually runs green.

```bash
# Find the pipeline and confirm it's SDP + serverless + your code
databricks pipelines list --profile accord | jq '.[] | select(.name|test("accord"))'
databricks pipelines get <PIPELINE_ID> --profile accord \
  | jq '{name, serverless:.spec.serverless, libraries:.spec.libraries}'

# Trigger a fresh run and watch it finish green (proves it runs, not just that tables exist)
databricks pipelines start-update <PIPELINE_ID> --profile accord
databricks pipelines get-update <PIPELINE_ID> <UPDATE_ID> --profile accord \
  | jq '.update.state'   # expect COMPLETED

# Row counts match the feeds (the explicit expectation)
databricks experimental aitools tools query \
  "SELECT 'bronze_po' t, count(*) n FROM accord_febar_catalog.bronze.po_line
   UNION ALL SELECT 'bronze_gr', count(*) FROM accord_febar_catalog.bronze.gr_line
   UNION ALL SELECT 'bronze_invoice', count(*) FROM accord_febar_catalog.bronze.invoice_line" \
  --profile accord
```

- **Expected:** pipeline is serverless SDP; last update `COMPLETED`; bronze PO/GR/Invoice =
  **11716 / 11205 / 12318**; silver conforms to the same counts + 25 vendors.
- **Evidence:** pipeline DAG screenshot (shows raw→bronze→silver→gold), update=COMPLETED, row-count
  query output, and the UC **lineage** view for `gold.invoice_match_result`.

### Gate 1b — Gold 3-way match is correct

```bash
databricks experimental aitools tools query \
  "SELECT disposition, count(*) n, round(100.0*count(*)/sum(count(*)) over(),1) pct
   FROM accord_febar_catalog.gold.invoice_match_result GROUP BY disposition ORDER BY n DESC" \
  --profile accord
```

- **Expected:** auto-approve vs hold ≈ **8805 / 3513** (~72% touchless); disposition accuracy vs
  `line_truth` ≈ **99.78%**. (Accuracy query is in `pipeline/src/gold_invoice_match_result.sql` logic
  / BUILD_TRACKER P3.)
- **Evidence:** the disposition table + the accuracy-vs-truth query output.

### Gate 2 — Real ML model behind a serving endpoint

```bash
# Model is registered in UC with the alias
databricks experimental aitools tools query \
  "SELECT * FROM system.information_schema.models
   WHERE catalog_name='accord_febar_catalog' AND schema_name='ml'" --profile accord

# Endpoint is READY, then query it with a real feature row
databricks serving-endpoints get accord-holdrecommender --profile accord \
  | jq '{ready:.state.ready, cfg:.state.config_update, entity:.config.served_entities[0].entity_name}'

databricks serving-endpoints query accord-holdrecommender --profile accord \
  --json '{"dataframe_records":[{ <one feature row from ml.features_labeled> }]}'
```

- **Expected:** model `accord_febar_catalog.ml.accord_holdrecommender` v1 `@champion`; endpoint
  `READY` / `NOT_UPDATING`; query returns a hold prediction (0/1 + probability).
- **Evidence:** endpoint `get` showing READY + the UC model path, and one request/response pair.
- **Mindset check:** be ready to say *rules give the exception code, the model gives hold-likelihood,
  tuned so a false approve hurts more than a false hold* — that's the "AI mindset" the rubric wants.

### Gate 3 — Genie agent over governed tables

- Open Genie space **`01f1bb76d5751e2b8`** ("Accord — AP 3-Way Match"). Ask the benchmark questions
  live and check the numbers:
  - *"How many invoice lines are on hold for price variance?"* → expect the curated benchmark number.
  - *"What's the auto-approve vs hold split?"* → **8805 / 3513**.
- **Expected:** every answer is SQL-backed over the **governed gold/silver tables** and returns the
  right number.
- **Evidence:** screenshots of 3–5 Q&A turns showing the question, the generated SQL, and the correct
  answer.

### Gate 4 — One integrated end-to-end journey ⬜ *(blocked on Phase 4 app — Part C)*

**Claim:** a single journey runs feeds → pipeline → gold → model → Genie → **app** → audit write-back.
Validate this **after** the app (A1–A6) exists: open the app, clear a held line, confirm the serving
call renders a recommendation, and confirm an **audit row is written** and visible in Genie.

- **Evidence:** a short screen recording of the full journey + the audit row query.

### Gate 5 — Customer-safe (synthetic data, no secrets)

```bash
# Prove data is synthetic: the generator is in the repo, no real customer data anywhere
ls foundation/src/10_generate_documents.py   # the synthetic source of truth

# Secret scan the whole repo (use the FE Bar scanner if you have it; gitleaks otherwise)
gitleaks detect --source . --redact -v        # expect: no leaks found
# fallback if gitleaks absent:
git grep -nEi '(password|secret|token|api[_-]?key|BEGIN .*PRIVATE KEY)' -- . ':!docs' || echo "clean"
```

- **Expected:** zero secrets; all data traces to the synthetic generator; no PII, no customer names.
- **Evidence:** scan output (clean) + one line in the attestation noting "100% synthetic, generated by
  `foundation/src/10_generate_documents.py`."

### Gate 6 — Own work / attestation / commit authorship  ⚠️ **ACTION REQUIRED**

```bash
git log --format='%an <%ae>' | sort | uniq -c
```

- **Finding:** 11 commits are `Mehak Juneja <mehak.juneja@databricks.com>` ✅, but **1 commit is
  `<mehakjuneja5@gmail.com>`** — a personal address. The automated commit-authorship check expects a
  single, consistent *you*. **Fix before submitting** so it doesn't read as a second author.
  - **Option A (cleanest):** set `.mailmap` or rewrite that one commit's author to your Databricks
    identity (`git rebase` / `git filter-repo --mailmap`), then force-push the branch.
    *Confirm with me before any history rewrite — it needs a force-push.*
  - **Option B:** leave it and explicitly note in the attestation that both identities are you.
    Riskier because the auto-check may still flag it.
- **Also:** write the attestation (you built it, synthetic data, Solution Builder **not** used, AI
  tools used only as assistants). **Evidence:** clean one-author `git log`, signed attestation.

### Gate 7 — Certification current (DE Associate)  🟡 **IN PREP**

- From `[[onboarding-tracking-system]]`: Udemy practice exam done, **16 misses** to work through.
- **Validation = a passing score.** Book the exam for **week of Nov 10** so a retake still fits before
  Nov 30. Grind the 16-miss list first. **Evidence:** the pass certificate/badge.

---

## PART B — Rubric-domain validation (each of 4 must be Meets+)

Validate not just that objects exist, but that they *demonstrate* each scored domain. Flip each to
`Meets` in `BUILD_TRACKER.md` only when the evidence below exists.

| Domain | What proves **Meets** | Evidence to capture | Exceeds lever |
|---|---|---|---|
| **Industry** | Spec §1–2 frames the AP 3-way-match pain in a real vertical; deck tells it | deck slides + spec | fragrance-retail specifics, ERP contrast |
| **Product** | Pipeline + model+serving + Genie + app all demoed on-platform | the Gate 1–4 evidence | AI/BI dashboard (D1), UC column mask, Lakehouse Monitoring |
| **Build + AI Mindset** | End-to-end run works; you can defend the D-2/D-3/D-5 design calls | integrated-journey recording + spec §10 | AI Gateway act-layer (X1), feedback loop |
| **Customer Skills** | Roleplay dry-run: lead with value, tie to $/TCO, read the room | R2/R3 prep + a recorded dry-run | discovery framing, 4-week-POC-metrics close |

> **Brickster-chat rule for Customer Skills:** the Yoodli roleplay needs **≥80% (16 of 20)** across 4
> sections, business personas *will* ask technical questions, and **answers > code** — tie every
> answer to dollars/TCO/CIO metrics. Expect to retry; stay professional and "meet them where they are."

---

## PART C — Remaining build to validate (not yet built)

These aren't verification — they're build work that then gets its own build→run→assert→commit pass.

| Object | What | Validation when done |
|---|---|---|
| **A1–A6** | Invoice Reconciliation Workbench app (Phase 4) | app deploys; tiles match gold aggregates; bulk approve updates state; serving call renders; **audit row written** → unlocks Gate 4 |
| **R1** | Presentation deck (PDF) | full narrative arc; exported PDF (submission artifact) |
| **R2 / R3** | Business + technical stakeholder prep | recorded roleplay dry-run hitting ≥80% |
| *(opt)* **D1 / X1** | AI/BI dashboard, AI Gateway act-layer | Exceeds levers only — do after the gates are green |

---

## PART D — The evidence pack (what you actually submit)

Create `docs/evidence/` and drop each artifact as you verify it:

- [ ] `gate1-pipeline-dag.png` + `gate1-update-completed.txt` + `gate1-rowcounts.txt` + lineage shot
- [ ] `gate1b-dispositions.txt` (+ accuracy-vs-truth)
- [ ] `gate2-endpoint-ready.txt` + `gate2-query.txt`
- [ ] `gate3-genie-qa.png` (3–5 turns with SQL + correct numbers)
- [ ] `gate4-journey.mov` (full app journey + audit row) — *after app*
- [ ] `gate5-secretscan.txt` (clean)
- [ ] `gate6-gitlog.txt` (one author) + `ATTESTATION.md`
- [ ] `gate7-cert.png` (DE Associate pass)
- [ ] `R1-deck.pdf`, `R2R3-roleplay.mov`

---

## PART E — Execution timeline

### Today (Nov 2) — flip Phases 1–3 from 🔨 → ✅
1. Pre-flight + warm the endpoint.
2. Run **Gate 1, 1b, 2, 3** end-to-end; capture evidence; update `BUILD_TRACKER.md`.
3. Run **Gate 5** secret scan.
4. Decide on the **gmail-author commit** fix (Gate 6 Option A vs B).

### This Week (Nov 3–9)
- Build **Phase 4 app (A1–A6)**; then run **Gate 4** integrated journey.
- Draft **ATTESTATION.md**; clean up commit authorship.
- Grind the **16 cert misses**; book the DE Associate exam (~Nov 10).

### Next (Nov 10–30)
- Pass the cert (Gate 7). Build the deck (R1). Record a roleplay dry-run (R2/R3) → ≥80%.
- (Optional) D1 / X1 Exceeds levers.
- Final evidence-pack review → submit.

### Waiting on
- Cert exam slot.
- FEVM workspace TTL — if `accord-febar` is near expiry, request an extension (new-hire extension via
  **Sabrina** per the Brickster chat) so it survives through submission.

---

**Related:** [[fe-bar-accord-build]] · [[test-as-you-go]] · [[onboarding-tracking-system]] ·
`BUILD_TRACKER.md` · `RUBRIC.md` · `FE_BAR_REQUIREMENTS.md`
