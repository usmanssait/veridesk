# 2-Minute Demo Script — VeriDesk

**Goal:** Explain the problem, show VeriDesk working live (grounded answer, honest refusal, PII redaction, human approval), and show honest evaluation evidence in under 2 minutes.

---

### 0:00 – 0:25 | The Problem & Setup
> "Hi, I built an offline **Campus FAQ Agent** for KJSIT's IT Department. Students constantly ask basic questions about attendance, exams, internship NOCs, and lab hours—and normal chatbots either make up wrong rules or send student data to external servers. Mine runs 100% offline in pure Python, reads only five defined department Markdown documents, and refuses with *'I don't know'* whenever a question isn't in those docs."

*(Show `docs/` folder briefly in editor or terminal.)*

### 0:25 – 0:55 | Live Demo: Grounded Q&A & Strict Refusal
Run in terminal or click quick cards in `python3 run.py web`:
```bash
python3 run.py ask "What is the minimum attendance required?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
```
> "When I ask about minimum attendance, it quotes the exact 75% policy and cites `docs/02_attendance_and_exams.md` with line numbers. When I ask a campus trap question like KJSIT hostel fees—even though it mentions 'KJSIT'—our distinctive-term coverage check catches that hostel fees aren't in the IT docs and strictly replies *'I don't know'* with zero citations."

### 0:55 – 1:25 | Responsible Use: PII Guard & Human Approval
```bash
python3 run.py ask "My email is stu@example.edu and phone 9876543210, what are the lab timings?" --queue
python3 run.py review
```
> "If a student accidentally includes their email or phone number, the PII redactor scrubs it before retrieval or logging, then answers the lab timings question safely. Queued answers go to a pending draft queue—nothing is published to `published_faq.md` until a human reviewer explicitly approves it."

*(Or show the Web UI Chat → Queue for Human Approval → Approve tab.)*

### 1:25 – 2:00 | Honest Evaluation & What Failed
```bash
python3 -m unittest discover -s tests -v
python3 run.py eval
```
> "Finally, I tested it with 7 unit tests and a 30-question benchmark: 16 standard questions, 10 refusal traps, 2 PII redaction checks, and 2 hard edge cases. It scores **29/30 (96.7%)** with **100% refusal recall** on all 10 traps and **100% PII redaction**. The one honest failure is `Q29`, a multi-hop scenario asking about 68% attendance due to dengue—because lexical BM25 can't infer medical conditions or compare numbers yet. That failure and how to fix it are documented right in the README. Thanks!"
