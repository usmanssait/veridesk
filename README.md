# VeriDesk — Offline Grounded Campus FAQ Assistant

A zero-dependency, 100% offline **VeriDesk** Campus FAQ assistant built by an **AI & Data Science (AI-DS)** engineering student for the **Department of Artificial Intelligence & Data Science, K J Somaiya Institute of Technology (KJSIT), Sion**.

> **Disclaimer:** The ten Markdown documents in [`Doc/`](Doc/) are sample department handbook files created specifically for this exercise. They contain zero real personal data and use generic placeholder role emails (`*@kjsit.example.edu`).

---

## 1. The Problem

Students across divisions (`SY_AI-DS_A`, `TY_AI-DS_A`, `LY_AI-DS`, `SY_COMPS_B`) repeatedly ask routine departmental questions — attendance cutoffs, medical condonation, IA/ESE passing marks, project team sizes, internship NOC lead times, Room 508 GPU bookings, and hackathon travel reimbursements — while generic chatbots either hallucinate policies or send student PII to external APIs.

VeriDesk solves this by:
1. Answering **strictly** from a curated, easy-to-update `Doc/` folder of 10 department documents with exact line-level citations (`Lx-Ly`).
2. Refusing honestly with **"I don't know."** whenever a question falls outside `Doc/`.
3. Scrubbing personal data before retrieval/logging and enforcing **human approval** before publishing any FAQ entry.

---

## 2. Easy-to-Update `Doc/` Knowledge Base & Rules

All department knowledge lives as plain Markdown files inside [`Doc/`](Doc/):
- `Department_Records.md`, `Attendance_and_Exam_Policy.md`, `SY_AI-DS_A.md`, `TY_AI-DS_A.md`, `LY_AI-DS_Capstone.md`, `SY_COMPS_B.md`, `Internships_and_NOC_Rules.md`, `AI_Labs_and_GPU_Policy.md`, `Academic_Calendar_2026.md`, `Student_Cells_and_Hackathons.md`.
- **Adding More Data:** Follow [`Doc/_RULES_FOR_ADDING_DATA.md`](Doc/_RULES_FOR_ADDING_DATA.md) (files starting with `_` are automatically ignored by the indexer). Once you drop a new `.md` file into `Doc/`, click **Reload Doc/** in the Web UI (or call `POST /api/reload`) to index it immediately.

---

## 3. Architecture

100% offline **Python 3.14 standard library** (zero `pip` packages, zero external LLM APIs, zero external UI CDNs):

```text
User Query
   │
   ▼
[1. PII Redactor] ──► Scrubs emails, phones, Aadhaar-like IDs, PRN/Roll Nos,
   │                  and self-introduced names BEFORE retrieval or logging
   ▼
[2. BM25 Retriever] ► Indexes Doc/*.md (skips _*.md), tracks exact Lx-Ly ranges,
   │                  filters generic campus words, boosts section headings
   ▼
[3. Refusal Gate] ──► Requires distinctive-term coverage >= 0.60 AND BM25 >= 2.1
   │
   ├── Below threshold ──► "I don't know. The defined KJSIT AI-DS department documents
   │                        do not contain information to answer this question."
   │
   └── Grounded ─────────► Extractive top sentences + verbatim Citation(doc, section, Lx-Ly)
                              │
                              ▼
                     [4. Human Approval Queue] (outbox/drafts.json)
                              │  (explicit human Approve & Publish)
                              ▼
                     outbox/published_faq.md
```

---

## 4. What Failed & Iterations

1. **Failure #1 — PII placeholders & intro words diluting coverage:**
   Splitting `[REDACTED_EMAIL]` on `_` added stray tokens and reduced distinctive-term coverage on short PII queries. Stripping `[REDACTED_*]` tags in `tokenize()` and letting PII patterns absorb immediate disclosure labels (`email is <addr>`, `phone <num>`) fixed PII queries cleanly.
2. **Failure #2 — Word-form mismatch (`lab` vs `Laboratories`):**
   Adding `"lab": {"laboratory"}` and `"laboratory": {"lab"}` to `SYNONYM_MAP` ensured `"What are the AI-DS lab timings?"` retrieves the opening schedule sentence (`8:30 AM to 5:30 PM`).
3. **Failure #3 — Title leakage across policy subsections (`Q41`):**
   Concatenating `doc_title` into every subsection caused `"Attendance and Examination Policy"` to leak `"attendance"` into the `"End-Semester Examination"` chunk, letting `Q41` cite the wrong section on an early 45-question run (`43/45`). Removing `doc_title` from subsection matching and tightening `"requir"` synonyms restored `Attendance Policy` cleanly (`44/45`).
4. **Remaining Genuine Failure (`Q44` — Conditional multi-hop & unseen condition):**
   `Q44` (*"If I have 68% attendance because of dengue with a hospital certificate, can I still sit for exams?"*) still **fails honestly** (`3/8 = 0.38 < 0.60` distinctive coverage -> refused). Lexical BM25 without an LLM or numeric comparator cannot map `"dengue"` to `"hospital certificate"` or evaluate `68% >= 65%`.

---

## 5. How It Was Measured (45-Question Suite)

Measured via [`eval/test_questions.json`](eval/test_questions.json) (28 answerable across all 10 `Doc/` files, 12 refusal traps, 3 PII checks, 2 hard edge cases) by running `python3 run.py eval`:

| Metric | Result | Notes |
| --- | --- | --- |
| **Overall Pass Rate** | **44 / 45 (97.8%)** | Only `Q44` failed (documented above) |
| **Answerable Accuracy** | **31 / 32 (96.9%)** | Required `Doc/` citation + factual keywords present |
| **Refusal Recall** | **13 / 13 (100.0%)** | Zero hallucinations across all 12 traps + `Q45` |
| **Refusal Precision** | **92.9%** | 13 true refusals, 1 false refusal (`Q44`) |
| **Citation Accuracy** | **31 / 32 (96.9%)** | Exact `Doc/*.md` file verified on every answer |
| **PII Redaction Pass Rate** | **3 / 3 (100.0%)** | Zero raw emails/phones/names/PRNs/Aadhaar leaked |

Full per-question evidence: [`eval/evaluation_results.md`](eval/evaluation_results.md) and [`eval/evaluation_results.json`](eval/evaluation_results.json).

---

## 6. Quick Start

```bash
# 1. Run unit & HTTP smoke tests (7 tests)
python3 -m unittest discover -s tests -v

# 2. Run the 45-question evaluation suite
python3 run.py eval

# 3. Ask questions from the CLI
python3 run.py ask "What are the practical laboratory batches for SY AI-DS Division A?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
python3 run.py ask "My email is stu@example.edu and phone 9876543210, what are the AI-DS lab timings?" --queue

# 4. Review & approve queued drafts
python3 run.py review

# 5. Launch the local Web UI (http://127.0.0.1:8000)
python3 run.py web
```

---

## 7. Two-Minute Walkthrough

See [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) for the timed 2-minute plain-English demo script.
- **Screen Recording:** _[Add your 2-minute unlisted video link here after recording]_
