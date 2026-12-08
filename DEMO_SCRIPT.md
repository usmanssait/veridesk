# Walkthrough Script — VeriDesk

Two-minute technical walkthrough of VeriDesk over the 10-file `Doc/` knowledge base.

---

### 0:00 – 0:25 | Problem and `Doc/` Structure
> "VeriDesk is an offline Campus FAQ assistant for the KJSIT AI & Data Science department. Instead of calling external LLM APIs or guessing policies, it answers strictly from ten Markdown handbooks in `Doc/`—including `SY_AI-DS_A.md`, `TY_AI-DS_A.md`, `SY_COMPS_B.md`, and `Department_Records.md`—with authoring rules documented in `_RULES_FOR_ADDING_DATA.md`."

### 0:25 – 0:55 | Grounded Q&A and Strict Refusal
```bash
python3 run.py ask "What are the practical laboratory batches for SY AI-DS Division A?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
```
> "Asking about SY AI-DS Division A batches returns the exact policy and cites `Doc/SY_AI-DS_A.md` with line numbers. Asking about hostel fees triggers the distinctive-term coverage gate—since generic campus words like `KJSIT` and `Sion` are filtered out—and returns `'I don't know'` with zero citations."

### 0:55 – 1:25 | PII Redaction and Human Approval Queue
```bash
python3 run.py ask "My email is stu@example.edu and phone 9876543210, what are the AI-DS lab timings?" --queue
python3 run.py review
```
> "Before retrieval or logging runs, `redact_pii()` scrubs emails, phone numbers, names, Aadhaar-like IDs, and student PRNs. Queued replies remain in `outbox/drafts.json` as pending drafts until a human reviewer approves publishing to `outbox/published_faq.md`."

### 1:25 – 2:00 | Verification and Measured Results
```bash
python3 -m unittest discover -s tests -v
python3 run.py eval
```
> "The 7 unit and HTTP smoke tests pass, and the 45-question evaluation scores **44/45 (97.8%)** with **13/13 (100.0%)** refusal recall and **3/3 (100.0%)** PII redaction. The single failure is `Q44`—a multi-hop medical attendance calculation (`68%` due to dengue)—which is documented directly in the README."
