# Accord — Demo Walkthrough Voice-Over Script

> **Purpose:** narration for the FE Bar **integrated-journey screen recording** (the build-evidence
> video that shows one invoice flow end-to-end: landed → matched → scored → analyst decision → audit).
> **Target length:** ~4–4.5 min (full) · a 75-sec elevator cut is at the bottom.
> **How to use:** record your screen walking the app spine while reading the narration, **or** generate
> the narration as AI voice-over (TTS) and lay it over a silent screen capture. Timings are a guide —
> speak naturally, don't rush.
> **Voice:** confident, warm, outcome-led — you're an SE showing an AP leader how their month gets
> easier, not a feature tour.

---

## Pre-flight checklist (do this before you hit record)

- [ ] **Warm the serving endpoint** — open **Line detail**, load any line once, ~1–2 min before recording (first call after idle is a slow cold start; after that it's instant). Or ping me to disable scale-to-zero for the session.
- [ ] **Know your current numbers** — the Summary reflects the live audit overlay (your analyst decisions). As of now: **~9,300 resolved** (71% auto-touchless + ~500 analyst-approved), **~3,017 on hold** (~$22.3M at risk), 1 rejected. These shift as you approve/reject — this script is written to the current state.
- [ ] **Window** — full-screen the app; hide bookmarks/other tabs; zoom so tiles and the grid are legible on video.
- [ ] **Have the hero line ready** — Line detail for **INV002676**, line **1** (a 23% price-variance hold worth ~$12.9K). Clean, vivid mismatch.
- [ ] **Audio** — quiet room; if using TTS, see the TTS notes at the bottom.

---

## Full script (~4:15)

### [0:00 – 0:30] — Open: the problem & the stakes
**On screen:** Start on the **Summary** page.

> "This is Accord — an AP invoice-reconciliation workbench for Maison Lumière, a prestige fragrance
> retailer. Every invoice they pay is supposed to clear a three-way match: the purchase order, the
> goods receipt, and the invoice all have to agree. Done by hand, that match is slow, it's
> high-touch, and it leaks money — duplicate invoices, quiet price creep, and bills for goods that
> were never received. Accord automates the match and puts an AI-assisted workflow on top. Let me
> show you a month on their books."

### [0:30 – 1:05] — Summary: the book at a glance
**On screen:** Point to the KPI tiles, then the disposition tiles (with the new percentages).

> "Across the period, 25 suppliers, just over twelve thousand three hundred invoice lines. And here's
> the first win: **71% of those lines auto-approved** — matched cleanly, three ways, no human touched
> them. That's the touchless rate. Analysts have already cleared another five hundred by hand, so about
> **three-quarters of the book — roughly 9,300 lines — is resolved**. That leaves **about 3,000 lines,
> a quarter of the book, on hold — roughly $22 million at risk** in the exception queue. The whole
> point of Accord is to shrink that queue safely. The trend chart shows how dispositions move period
> over period — so you can watch the touchless rate improve."

### [1:05 – 1:55] — Reconciliation: filter + bulk approve (the productivity story)
**On screen:** Go to **Reconciliation**. Show the ranked queue, apply a filter (e.g., Supplier or Reason), select a few clean holds, click **Bulk approve**.

> "This is where an analyst actually works. Every held line, ranked by **dollars at risk times the
> model's hold-probability** — so the biggest, most-likely-bad items float to the top. I can filter
> by supplier, by reason code, by dollar threshold. Say I've already chased this supplier and I'm
> comfortable — I select these lines and **bulk-approve** them in one action, and they drop out of the
> queue. That's the backlog-clearing story: analysts stop clicking through hundreds of clean items and
> spend their time on the judgment calls. And notice — the AI never approves anything. It recommends
> and ranks; **the analyst decides**, and every decision is written to an audit log."

### [1:55 – 2:50] — Line detail: the AI recommendation & root cause
**On screen:** Open **Line detail** for **INV002676, line 1** (or click through from the queue). Show the PO / GR / Invoice side-by-side with the match chips, then the AI panel.

> "Let's open a judgment call. Here's a line from Rivas Inc Parfums. Accord lays the three documents
> side by side — purchase order, goods receipt, invoice — and checks every field. Product matches,
> quantity matches, it was received… but look at unit price: the PO says **$293.63**, the invoice
> bills **$361.69**. That's **23% over** — well past the 2% tolerance — about **$12,900** at risk on
> this one line. The model agrees: it recommends **Hold** with high confidence. And this is the part
> AP teams care about — the **plain-language root cause**: 'Invoiced unit price is 23% above the PO
> price, exceeding tolerance — hold for price variance.' No invented numbers; it cites the real PO and
> invoice values. The analyst has everything they need to approve or reject, right here, with a reason
> code — and that writes to the audit trail."

### [2:50 – 3:30] — Ask Accord: governed natural-language Q&A
**On screen:** Open the **Ask Accord** page (or the floating **Ask Accord** chat on any page). Ask: *"How many lines are on hold and what's the total at risk?"* and *"Top 5 suppliers by dollars at risk."*

> "The last piece: anyone — an analyst, a controller — can just ask. This is Genie, running natural
> language over the same governed tables. 'How many lines are on hold, and what's the total at risk?'
> …and it answers from the live data, and shows the SQL it ran, so it's auditable. 'Top five suppliers
> by dollars at risk' — now I know exactly where to focus my team. And this assistant is available on
> **every page** of the app, so the data is always a question away."

### [3:30 – 4:15] — Close: governance & the value recap
**On screen:** Briefly show the **Audit trail** page, then land back on **Summary**.

> "Everything you saw is governed end to end in Unity Catalog — lineage from the raw feeds through the
> match, the vendor bank and remit fields are masked, the data here is fully synthetic, and every
> analyst decision is captured in this append-only audit trail. So the story is simple: Accord
> auto-clears the clean 71%, ranks the risky 29% by real dollar exposure, explains every hold in plain
> language, and keeps a human in the loop with a full paper trail. For a six-week POC on your own data,
> we'd measure three things: your touchless-match rate, exception cycle time, and dollars recovered
> from duplicates and overbilling. That's Accord."

---

## Elevator cut (~75 sec) — if you need a short version

**On screen:** Summary → Reconciliation (bulk approve) → Line detail (INV002676).

> "This is Accord, an AP three-way-match workbench for Maison Lumière. Across the book, **71% of
> invoice lines auto-approve** with no human touch — and analysts have already cleared more by hand,
> leaving about **3,000 lines, roughly $22 million at risk**, in this queue, ranked by dollars at risk
> times the model's hold-probability. An
> analyst filters, bulk-approves the clean ones, and focuses on the judgment calls — like this line:
> invoiced **23% over** the PO price, $12,900 at risk, which the model flags **Hold** with a
> plain-language root cause citing the real numbers. The AI recommends and ranks; the analyst decides;
> every action hits a governed audit trail. And anyone can ask the data a question in plain English.
> Auto-clear the clean, prioritize the risky, explain every hold, human in the loop — that's Accord."

---

## TTS / AI voice-over notes (if you generate the audio)

- **Pacing:** the full script is ~620 words ≈ 4:15 at a natural ~150 wpm. If the TTS runs long, trim the
  governance sentence in the close rather than speeding up.
- **Pauses:** insert a short pause at each scene break (the `[m:ss]` markers) so the visuals can catch up
  to the narration. In most TTS tools a line break or an ellipsis `…` gives a natural beat.
- **Numbers:** read "$22 million" and "23%" as written — most engines handle these well; spot-check the
  dollar figures and "three-way" (not "three dash way").
- **Pronunciation:** "Maison Lumière" ≈ *may-ZOHN loo-mee-AIR*; "Parfums" ≈ *par-FUM*. Add phonetic hints
  in your TTS tool if it stumbles.
- **Suggested voices:** a calm, mid-register professional voice suits this better than an energetic
  "promo" read. Keep it consultative.
- If you want, I can hand you a plain-text, timestamp-free version formatted for direct paste into a
  TTS tool — just ask.
