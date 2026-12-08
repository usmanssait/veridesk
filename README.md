# VeriDesk — Offline Grounded Campus FAQ Assistant

A zero-dependency, 100% offline **VeriDesk** Campus FAQ assistant built for the **Department of Information Technology, K J Somaiya Institute of Technology (KJSIT), Sion** as part of the *AI-agent skills for KJSIT students* portfolio exercise.

> **Disclaimer:** The five Markdown documents in [`docs/`](docs/) are sample department handbook files created specifically for this exercise. They contain zero real personal data and use generic placeholder role emails (`*@kjsit.example.edu`).

---

## 1. The Problem

Students repeatedly ask routine departmental questions — minimum attendance, medical condonation limits, IA/ESE passing marks, project team sizes, internship NOC lead times, lab timings, and exam dates — while generic chatbots either hallucinate plausible-sounding college policies or leak student PII into external APIs.

Employers and academic coordinators need an assistant that:
1. Answers **strictly** from a defined set of department documents with exact line-level citations.
2. Refuses honestly with **"I don't know."** whenever a question falls outside those documents.
3. Scrubs personal data before retrieval/logging and requires **human approval** before publishing any FAQ entry.

---

## 2. The Approach

This project runs **100% offline** using only the **Python 3.14 standard library** (no `pip` packages, no external LLM APIs, and no external UI CDNs):

```text
User Query
   │
   ▼
[1. PII Redactor] ──► Replaces emails, phones, Aadhaar-like IDs, PRN/Roll Nos,
   │                  and self-introduced names BEFORE retrieval or logging
   ▼
[2. BM25 Retriever] ► Section-chunked Markdown loader (docs/*.md with Lx-Ly ranges)
   │                  + stemmer + small domain synonym map + heading boost
   ▼
[3. Refusal Gate] ──► Requires distinctive-term coverage >= 0.60 AND BM25 >= 2.1
   │
   ├── Below threshold ──► "I don't know. The defined KJSIT IT department documents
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

Key modules:
- [`src/faq_agent/pii.py`](src/faq_agent/pii.py) — Pre-retrieval PII scrubbing (`[REDACTED_EMAIL]`, `[REDACTED_PHONE]`, `[REDACTED_ID]`, `[REDACTED_STUDENT_ID]`, `[REDACTED_NAME]`).
- [`src/faq_agent/documents.py`](src/faq_agent/documents.py) — Markdown section splitter preserving exact 1-based line ranges.
- [`src/faq_agent/retriever.py`](src/faq_agent/retriever.py) — Pure-stdlib BM25 (`k1=1.5`, `b=0.75`), heading boost, bigram bonus, and **generic background term filtering** (`kjsit`, `department`, `student`, `rules`, etc.) so out-of-scope traps mentioning "KJSIT" or "IT department" cannot bypass refusal.
- [`src/faq_agent/agent.py`](src/faq_agent/agent.py) — Grounding check, strict refusal gate, and verbatim extractive response builder.
- [`src/faq_agent/approval.py`](src/faq_agent/approval.py) — Draft queue (`outbox/drafts.json`) and explicit human publishing gate (`outbox/published_faq.md`).
- [`src/faq_agent/web.py`](src/faq_agent/web.py) & [`src/faq_agent/static/`](src/faq_agent/static/) — Pastel mobile-first Web UI featuring an animated glowing AI orb assistant, quick topic cards, live chat with expandable citations, human approval queue, and 30-question evaluation viewer.

---

## 3. What Failed & Iterations

Documenting real failures encountered during development and evaluation:

1. **Failure #1 — PII redaction tags & intro words diluting query coverage:**
   In the first evaluation run (`27/30`, `90.0%`), `Q27` and `Q28` (`pii_guard`) were falsely refused (`3/7 = 0.43 < 0.60` distinctive coverage). Splitting `[REDACTED_EMAIL]` on `_` generated extra non-matching tokens (`redact`, `email`), and self-disclosure label phrases (`My email is ... and phone ...`) added non-domain words to the denominator.
   - **Fix:** Stripped `[REDACTED_*]` placeholders inside `tokenize()` before scoring, and allowed PII regexes to consume immediate self-disclosure labels (`email is <addr>`, `phone <num>`, `my name is <name>`) while leaving normal questions like *"What is the email of the office?"* untouched.

2. **Failure #2 — Word-form mismatch (`lab` vs `Laboratories`):**
   `test_http_endpoints` failed initially on `"What are the IT lab timings?"` because `"Laboratories"` stemmed to `"laboratory"`, which did not match `"lab"`, causing the opening sentence (`8:30 AM to 5:30 PM`) to be skipped in favor of later bullets containing `"lab"`.
   - **Fix:** Added `"lab": {"laboratory"}` and `"laboratory": {"lab"}` to `SYNONYM_MAP` in `retriever.py`.

3. **Remaining Genuine Failure (`Q29` — Conditional multi-hop & unseen condition):**
   `Q29` (*"If I have 68% attendance because of dengue with a hospital certificate, can I still sit for exams?"*) still **fails honestly** (`3/8 = 0.38 < 0.60` distinctive coverage -> refused). An offline lexical BM25 retriever without an LLM or numeric comparator cannot infer that `"dengue"` is a medical condition covered by `"hospital certificate"` or evaluate `68% >= 65%`.
   - **Next step:** Pair the strict retrieval gate with a lightweight local intent/numeric comparator or optional local LLM synthesizer (e.g., Ollama) while keeping the same citation & refusal guardrails.

---

## 4. How It Was Measured

Measured via [`eval/test_questions.json`](eval/test_questions.json) (30 questions across 5 docs, 10 out-of-scope refusal traps, 2 PII-redaction checks, and 2 hard edge cases) by running `python3 run.py eval`:

| Metric | Result | Notes |
| --- | --- | --- |
| **Overall Pass Rate** | **29 / 30 (96.7%)** | Only `Q29` failed (documented above) |
| **Answerable Accuracy** | **18 / 19 (94.7%)** | Required doc citation + factual keywords present |
| **Refusal Recall** | **11 / 11 (100.0%)** | Zero hallucinations across all 10 traps + `Q30` |
| **Refusal Precision** | **91.7%** | 11 true refusals, 1 false refusal (`Q29`) |
| **Citation Accuracy** | **18 / 19 (94.7%)** | Exact source file verified on every answer |
| **PII Redaction Pass Rate** | **2 / 2 (100.0%)** | Zero raw emails/phones/names/PRNs leaked |

Full per-question evidence: [`eval/evaluation_results.md`](eval/evaluation_results.md) and [`eval/evaluation_results.json`](eval/evaluation_results.json).

---

## 5. Responsible Use

- **No personal data in prompts or logs:** `redact_pii()` runs before retrieval, response creation, and draft storage. Sample documents use generic role addresses only.
- **Sources cited:** Every non-refusal answer returns exact `doc_file`, `section`, `Lstart-Lend` line numbers, and verbatim quotes.
- **Human-in-the-loop publishing:** Answers queued from CLI or Web UI enter `outbox/drafts.json` as `pending` and are **never** written to `outbox/published_faq.md` until an explicit reviewer approves them.

---

## 6. Quick Start

Requires only **Python 3.10+** (tested on Python 3.14.10, zero `pip` dependencies):

```bash
# 1. Run unit tests (7 tests)
python3 -m unittest discover -s tests -v

# 2. Run the 30-question evaluation suite
python3 run.py eval

# 3. Ask questions from the CLI
python3 run.py ask "What is the minimum attendance required?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
python3 run.py ask "My email is stu@example.edu and phone 9876543210, what are the lab timings?" --queue

# 4. Review & approve queued drafts in the terminal
python3 run.py review

# 5. Launch the local Web UI (http://127.0.0.1:8000)
python3 run.py web
```

---

## 7. Two-Minute Walkthrough

See [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) for the timed 2-minute plain-English demo script covering grounded Q&A, strict refusal, PII redaction, human-in-the-loop approval, and the 30-question evaluation report.

- **Screen Recording:** _[Add your 2-minute unlisted video / Loom / YouTube link here after recording]_
