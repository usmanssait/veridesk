# 2-Minute Demo Script — VeriDesk

**Goal:** Explain the problem, show VeriDesk working live over 10 AI-DS department documents in `Doc/`, demonstrate honest refusal + PII redaction + human approval, and present the 45-question evaluation results in under 2 minutes.

---

### 0:00 – 0:25 | The Problem & Easy-to-Update `Doc/` Folder
> "Hi, I'm Usman, an AI & Data Science engineering student at KJSIT Sion, and I built **VeriDesk** — an offline Campus FAQ assistant. Normal chatbots either hallucinate college policies or send student data off campus. VeriDesk runs 100% offline in pure Python, reads only ten defined department Markdown documents inside `Doc/` — like `SY_AI-DS_A.md`, `TY_AI-DS_A.md`, `SY_COMPS_B.md`, and `Department_Records.md` — and follows strict formatting rules in `_RULES_FOR_ADDING_DATA.md` so anyone can drop in new circulars and click Reload."

### 0:25 – 0:55 | Live Demo: Grounded Q&A & Strict Refusal
```bash
python3 run.py ask "What are the practical laboratory batches for SY AI-DS Division A?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
```
> "Asking about SY AI-DS Division A batches quotes the exact rules and cites `Doc/SY_AI-DS_A.md` with line numbers. Asking a trap question like KJSIT hostel fees triggers our distinctive-term coverage gate and strictly replies *'I don't know'* with zero citations."

### 0:55 – 1:25 | Responsible Use: PII Guard & Human Approval
```bash
python3 run.py ask "My email is stu@example.edu and phone 9876543210, what are the AI-DS lab timings?" --queue
python3 run.py review
```
> "If a student includes personal data, the PII redactor scrubs emails, phones, names, Aadhaar-like numbers, and PRNs before retrieval or logging. Queued answers stay in a pending draft queue until a human reviewer explicitly approves publishing."

### 1:25 – 2:00 | Honest 45-Question Evaluation & What Failed
```bash
python3 -m unittest discover -s tests -v
python3 run.py eval
```
> "Across 7 unit tests and a 45-question evaluation suite covering all 10 `Doc/` files, VeriDesk scores **44/45 (97.8%)** with **100% refusal recall (13/13)** and **100% PII redaction (3/3)**. The one honest failure is `Q44` — a multi-hop scenario asking about 68% attendance due to dengue — because lexical BM25 can't reason over unseen medical terms or compare numbers yet, which is openly documented in the README. Thanks!"
