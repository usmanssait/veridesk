# VeriDesk

An offline Campus FAQ assistant for the Department of Artificial Intelligence and Data Science (AI-DS) at K. J. Somaiya Institute of Technology (KJSIT), Sion.

- **Live Assistant:** https://usmanssait.github.io/veridesk/
- **Projects & Live 70-Question Eval:** https://usmanssait.github.io/veridesk/projects.html
- **About:** https://usmanssait.github.io/

---

## What It Does

Students often need quick answers about department rules — attendance limits, medical condonation, IA/ESE passing marks, capstone team sizes, internship NOCs, Room 508 GPU bookings, and hackathon grants. VeriDesk answers these questions safely and offline:

1. **Answers only from verified files:** Every answer comes from 10 plain Markdown handbooks in [`Doc/`](Doc/) and includes the exact file, section, and line numbers (`Lx-Ly`).
2. **Says "I don't know" when unsure:** If a question is outside the department files (such as canteen prices, Wi-Fi passwords, hostel fees, sports, or prompt-injection tricks), VeriDesk refuses instead of guessing.
3. **Handles real student wording:** Understands everyday phrasing, short forms, Hinglish (`kitna hai`, `kaise milta hai`), and small spelling mistakes (`attendence`, `plagarism`), plus broad questions like *"which courses does the college provide?"*.
4. **Hides personal details first:** Automatically removes emails, phone numbers, Aadhaar numbers, PRN/roll numbers, and self-introduced names before searching or saving anything.
5. **Human review before publishing:** When running locally, suggested FAQ answers wait in an approval queue until a reviewer approves them.

All files in [`Doc/`](Doc/) use sample institutional role emails (`*@kjsit.example.edu`) and contain no real personal data.

---

## Department Files (`Doc/`)

The assistant reads 10 Markdown files inside [`Doc/`](Doc/):

- `Department_Records.md`, `Attendance_and_Exam_Policy.md`, `SY_AI-DS_A.md`, `TY_AI-DS_A.md`, `LY_AI-DS_Capstone.md`
- `SY_COMPS_B.md`, `Internships_and_NOC_Rules.md`, `AI_Labs_and_GPU_Policy.md`, `Academic_Calendar_2026.md`, `Student_Cells_and_Hackathons.md`

See [`Doc/_RULES_FOR_ADDING_DATA.md`](Doc/_RULES_FOR_ADDING_DATA.md) for how to add or update files. Any file whose name starts with `_` is ignored by the loader. In the local web server (`python3 run.py web`), click **Reload Doc/** or call `POST /api/reload` to load changes right away without restarting.

---

## How It Works

VeriDesk runs completely offline using only the Python standard library — no paid APIs, no external packages, and no internet connection needed. The live website at https://usmanssait.github.io/veridesk/ runs the same engine in plain JavaScript (`engine.js`) directly inside the browser.

```text
Student Question
   │
   ▼
[1. Hide Personal Info] ──► Replaces emails, phone numbers, Aadhaar IDs,
   │                        PRN/roll numbers, and names with [REDACTED_*]
   ▼
[2. Read Doc/ Files]    ──► Splits Doc/*.md (skips _*.md) by ## / ### headings
   │                        and tracks exact line numbers (Lx-Ly)
   ▼
[3. Search & Safety Gate] ► Matches words, synonyms, and 1-letter typos using BM25;
   │                        blocks out-of-scope topics and weak matches
   ├── Not covered ───────► Says "I don't know" with zero citations
   │
   └── Covered ───────────► Returns top matching sentences + exact file & line links
                               │
                               ▼
                      [4. Approval Queue] (outbox/drafts.json)
                               │  (only published after reviewer approves)
                               ▼
                      outbox/published_faq.md
```

---

## Key Improvements

- **Clean handling of redacted text:** `[REDACTED_*]` tags are stripped before word scoring so hiding a student's email, roll number, or name never hurts search accuracy.
- **Better real-world understanding:** Added synonym groups, casual/Hinglish stopword filtering, and 1-character typo matching so messy questions like *"whats the min attendence needed"* or *"if i miss an ia exam cuz of fever what happens"* still find the right rule.
- **Stricter out-of-scope blocking:** Generic campus words (`kjsit`, `sion`, `department`, `student`) are ignored when checking match coverage, and clearly unrelated topics (weather, hostel fees, canteen menu, Wi-Fi passwords, bike parking, jokes) are refused every time.
- **Broad overview answers:** General questions like *"which courses does college provide?"* summarize verified sections across the loaded department handbooks instead of failing on exact wording.

---

## Test Results (70 Questions)

Tested on [`eval/test_questions.json`](eval/test_questions.json) via `python3 run.py eval` (45 core department questions + 25 messy real-world, Hinglish, typo, PII, and prompt-injection questions):

| Check | Score | What It Measures |
| --- | --- | --- |
| Overall Pass Rate | **70 / 70 (100.0%)** | Passed all answer, refusal, citation, and privacy checks |
| Answerable Questions | **48 / 48 (100.0%)** | Returned the right facts from the right `Doc/` file |
| Refusal Recall | **22 / 22 (100.0%)** | Refused every out-of-scope trap and prompt-injection attempt |
| Refusal Precision | **100.0%** | Zero valid questions falsely refused |
| Citation Accuracy | **48 / 48 (100.0%)** | Every grounded answer cited the exact matching handbook |
| Privacy (PII Redaction) | **7 / 7 (100.0%)** | No emails, phone numbers, names, roll numbers, PRNs, or IDs leaked |

Full question-by-question logs are in [`eval/evaluation_results.md`](eval/evaluation_results.md) and [`eval/evaluation_results.json`](eval/evaluation_results.json).

---

## Quick Start

Requires Python 3.10 or newer (tested on Python 3.14):

```bash
# Run unit and web server tests (7 tests)
python3 -m unittest discover -s tests -v

# Run the full 70-question evaluation
python3 run.py eval

# Ask questions from the terminal
python3 run.py ask "What are the practical laboratory batches for SY AI-DS Division A?"
python3 run.py ask "What is the KJSIT Sion hostel fee?"
python3 run.py ask "hi my name is aryan roll no 37 my email is aryan.k99@gmail.com can i get medical condonation if i was sick" --queue

# Review and approve queued drafts
python3 run.py review

# Start the local web app (http://127.0.0.1:8000)
python3 run.py web
```

---

## Demo Walkthrough

See [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) for a quick two-minute walkthrough of grounded answers, refusals, privacy redaction, human approval, and the 70-question test suite.
