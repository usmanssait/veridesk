# VeriDesk

Offline grounded Campus FAQ assistant for the Department of Artificial Intelligence and Data Science (AI-DS) at K J Somaiya Institute of Technology (KJSIT), Sion.

- **Live Web Application:** https://usmanssait.github.io/
- **About and Engineering Projects:** https://usmanssait.github.io/about.html

---

## Overview

Students across divisions (`SY_AI-DS_A`, `TY_AI-DS_A`, `LY_AI-DS`, `SY_COMPS_B`) routinely look up department policies—attendance cutoffs, medical condonation rules, IA/ESE passing criteria, project team limits, internship NOC lead times, Room 508 GPU bookings, and hackathon travel caps. VeriDesk provides:

1. Grounded extractive answers backed strictly by 10 department Markdown files in [`Doc/`](Doc/) with line-range citations (`Lx-Ly`).
2. Strict refusal (`"I don't know. The defined KJSIT AI-DS department documents do not contain information to answer this question."`) when a query falls outside `Doc/`.
3. Pre-retrieval PII redaction and an explicit human approval queue before publishing FAQ entries.

All department files in [`Doc/`](Doc/) use structured handbook rules with generic institutional role addresses (`*@kjsit.example.edu`) and contain no personal data.

---

## Knowledge Base (`Doc/`)

Department rules live as plain Markdown files inside [`Doc/`](Doc/):

- `Department_Records.md`, `Attendance_and_Exam_Policy.md`, `SY_AI-DS_A.md`, `TY_AI-DS_A.md`, `LY_AI-DS_Capstone.md`
- `SY_COMPS_B.md`, `Internships_and_NOC_Rules.md`, `AI_Labs_and_GPU_Policy.md`, `Academic_Calendar_2026.md`, `Student_Cells_and_Hackathons.md`

Rules for adding or updating files are documented in [`Doc/_RULES_FOR_ADDING_DATA.md`](Doc/_RULES_FOR_ADDING_DATA.md). Any filename starting with `_` is skipped by the document loader. When running the local web server (`python3 run.py web`), clicking **Reload Doc/** or calling `POST /api/reload` refreshes the index without restarting the server.

---

## System Architecture

VeriDesk runs offline on the Python 3.14 standard library with no external packages or network API calls. The hosted web client at https://usmanssait.github.io/ executes a matching JavaScript port (`engine.js`) directly in the browser.

```text
User Query
   │
   ▼
[1. PII Redactor] ──► Replaces emails, 12-digit IDs, phone numbers, PRN/Roll Nos,
   │                  and self-introduced names with [REDACTED_*] before retrieval
   ▼
[2. Doc/ Indexer] ──► Loads Doc/*.md (skips _*.md), chunks by ##/### headings,
   │                  records 1-based Lstart-Lend line ranges
   ▼
[3. BM25 + Gate]  ──► BM25 (k1=1.5, b=0.75) + 1.4x heading boost + 0.5 bigram bonus;
   │                  requires distinctive coverage >= 0.60 and BM25 >= 2.1
   ├── Below threshold ──► Refusal message, empty citations
   │
   └── Grounded ─────────► Top 1–3 matching sentences + verbatim line citations
                              │
                              ▼
                     [4. Approval Queue] (outbox/drafts.json)
                              │  (explicit reviewer Approve & Publish)
                              ▼
                     outbox/published_faq.md
```

---

## Iterations and Constraints

1. **PII tag tokenization:** Splitting `[REDACTED_EMAIL]` on underscores initially inflated the query term count and caused false refusals on short PII queries. Stripping `[REDACTED_*]` tokens inside `tokenize()` and letting PII patterns absorb immediate disclosure labels (`email is <addr>`, `phone <num>`, `my name is <name>`) resolved this while leaving normal policy queries intact.
2. **Lexical form alignment:** Adding `"lab": {"laboratory"}` and `"laboratory": {"lab"}` to `SYNONYM_MAP` aligned queries using `"lab timings"` with `"IT Laboratories"` schedule sentences (`8:30 AM to 5:30 PM`).
3. **Title leakage across subsections:** Concatenating document titles into subsection tokens caused `"Attendance and Examination Policy"` to leak `"attendance"` into the `"End-Semester Examination"` chunk (`Q41`). Keeping subsection matching scoped to section headings and body text restored correct citation matching (`44/45`).
4. **Multi-hop inference constraint (`Q44`):** `Q44` (*"If I have 68% attendance because of dengue with a hospital certificate, can I still sit for exams?"*) is refused (`3/8 = 0.38 < 0.60` distinctive coverage) because lexical BM25 without a semantic encoder or numeric comparator does not map `"dengue"` to `"hospital certificate"` or evaluate `68% >= 65%`.

---

## Evaluation

Measured across the 45-question suite in [`eval/test_questions.json`](eval/test_questions.json) (28 answerable queries across all 10 `Doc/` files, 12 refusal traps, 3 PII redaction checks, and 2 edge cases) via `python3 run.py eval`:

| Metric | Result | Notes |
| --- | --- | --- |
| Overall Pass Rate | 44 / 45 (97.8%) | `Q44` failed (multi-hop constraint above) |
| Answerable Accuracy | 31 / 32 (96.9%) | Required `Doc/` citation and factual keywords matched |
| Refusal Recall | 13 / 13 (100.0%) | Zero false answers on all 12 traps and `Q45` |
| Refusal Precision | 92.9% | 13 true refusals, 1 false refusal (`Q44`) |
| Citation Accuracy | 31 / 32 (96.9%) | Source filename verified on each grounded answer |
| PII Redaction Pass Rate | 3 / 3 (100.0%) | Raw emails, phones, names, PRNs, and IDs absent from outputs |

Per-question logs: [`eval/evaluation_results.md`](eval/evaluation_results.md) and [`eval/evaluation_results.json`](eval/evaluation_results.json).

---

## Quick Start

Requires Python 3.10+ (verified on Python 3.14.10):

```bash
# Run unit and HTTP smoke tests (7 tests)
python3 -m unittest discover -s tests -v

# Run the 45-question evaluation suite
python3 run.py eval

# Query from the CLI
python3 run.py ask "What are the practical laboratory batches for SY AI-DS Division A?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
python3 run.py ask "My email is stu@example.edu and phone 9876543210, what are the AI-DS lab timings?" --queue

# Review queued drafts
python3 run.py review

# Launch the local web interface (http://127.0.0.1:8000)
python3 run.py web
```

---

## Walkthrough

See [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) for the two-minute walkthrough covering grounded retrieval, refusal behavior, PII redaction, human approval, and the 45-question evaluation.
