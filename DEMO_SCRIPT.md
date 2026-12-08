# Walkthrough Script — VeriDesk

A simple two-minute walkthrough of VeriDesk over the 10-file `Doc/` knowledge base.

---

### 0:00 – 0:25 | What VeriDesk Solves
> "VeriDesk is an offline Campus FAQ assistant for the KJSIT AI & Data Science department. Instead of calling external AI APIs or guessing rules, it answers strictly from ten Markdown handbooks in `Doc/` — covering attendance, exams, labs, capstone projects, internships, and division schedules."

### 0:25 – 0:55 | Grounded Answers and Refusals
```bash
python3 run.py ask "What are the practical laboratory batches for SY AI-DS Division A?"
python3 run.py ask "idk like... if i miss an ia exam cuz of fever what happens"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
```
> "Asking about SY AI-DS batches — or even a messy, casual question about missing an IA exam with a fever — returns the exact policy with file and line citations. Asking about hostel fees or anything outside the department files triggers the safety gate and returns `'I don't know'` with zero citations."

### 0:55 – 1:25 | Privacy Redaction and Human Approval
```bash
python3 run.py ask "hi my name is aryan roll no 37 my email is aryan.k99@gmail.com can i get medical condonation if i was sick" --queue
python3 run.py review
```
> "Before searching or saving anything, `redact_pii()` hides names, roll numbers, PRNs, emails, phone numbers, and Aadhaar IDs. Queued answers wait in `outbox/drafts.json` until a human reviewer approves publishing them to `outbox/published_faq.md`."

### 1:25 – 2:00 | Live Verification (70/70)
```bash
python3 -m unittest discover -s tests -v
python3 run.py eval
```
> "All 7 unit and web server tests pass, and the 70-question evaluation suite scores **70/70 (100.0%)** — with **22/22** out-of-scope refusals, **48/48** exact source citations, and **7/7** privacy redaction checks."
