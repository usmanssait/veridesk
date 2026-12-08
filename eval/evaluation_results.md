# Evaluation Results — KJSIT Campus FAQ Agent

- **Evaluated At:** 2026-12-08 15:31:27 UTC
- **Overall Pass Rate:** 29/30 (96.7%)
- **Answerable Accuracy:** 18/19 (94.7%)
- **Refusal Recall:** 11/11 (100.0%)
- **Refusal Precision:** 91.7%
- **Citation Accuracy:** 18/19 (94.7%)
- **PII Redaction Pass Rate:** 2/2 (100.0%)

## Per-Question Results (All 30 Questions)

| ID | Category | Expected | Actual | Cited Source | Status | Question & Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Q01 | answerable | answer | answer | `docs/01_department_overview.md` | **PASS** | Where is the IT Department Office located?<br/>_Grounded answer with matching citation and required facts._ |
| Q02 | answerable | answer | answer | `docs/01_department_overview.md` | **PASS** | What are the regular IT Department office hours?<br/>_Grounded answer with matching citation and required facts._ |
| Q03 | answerable | answer | answer | `docs/02_attendance_and_exams.md` | **PASS** | What is the minimum attendance required per subject?<br/>_Grounded answer with matching citation and required facts._ |
| Q04 | answerable | answer | answer | `docs/02_attendance_and_exams.md` | **PASS** | What is the medical condonation attendance limit and deadline?<br/>_Grounded answer with matching citation and required facts._ |
| Q05 | answerable | answer | answer | `docs/02_attendance_and_exams.md` | **PASS** | How is the Internal Assessment score calculated and what is the passing mark?<br/>_Grounded answer with matching citation and required facts._ |
| Q06 | answerable | answer | answer | `docs/02_attendance_and_exams.md` | **PASS** | What are the passing marks in the End-Semester Examination?<br/>_Grounded answer with matching citation and required facts._ |
| Q07 | answerable | answer | answer | `docs/02_attendance_and_exams.md` | **PASS** | Within how many days must a student apply for KT re-examination after results?<br/>_Grounded answer with matching citation and required facts._ |
| Q08 | answerable | answer | answer | `docs/03_projects_and_internships.md` | **PASS** | What is the allowed team size for Semester 5 and 6 mini-projects?<br/>_Grounded answer with matching citation and required facts._ |
| Q09 | answerable | answer | answer | `docs/03_projects_and_internships.md` | **PASS** | What is the team size and guide allocation schedule for the Final Year Major Project?<br/>_Grounded answer with matching citation and required facts._ |
| Q10 | answerable | answer | answer | `docs/03_projects_and_internships.md` | **PASS** | What is the maximum plagiarism similarity limit for the Major Project report?<br/>_Grounded answer with matching citation and required facts._ |
| Q11 | answerable | answer | answer | `docs/03_projects_and_internships.md` | **PASS** | How many days before joining must students apply for an internship NOC?<br/>_Grounded answer with matching citation and required facts._ |
| Q12 | answerable | answer | answer | `docs/04_labs_and_equipment.md` | **PASS** | What are the IT laboratory timings on weekdays?<br/>_Grounded answer with matching citation and required facts._ |
| Q13 | answerable | answer | answer | `docs/04_labs_and_equipment.md` | **PASS** | How far in advance must a software installation request be submitted to the Lab In-charge?<br/>_Grounded answer with matching citation and required facts._ |
| Q14 | answerable | answer | answer | `docs/04_labs_and_equipment.md` | **PASS** | What are the AI GPU workstation lab booking slot and advance notice rules?<br/>_Grounded answer with matching citation and required facts._ |
| Q15 | answerable | answer | answer | `docs/04_labs_and_equipment.md` | **PASS** | When is student data wiped on the shared GPU workstations?<br/>_Grounded answer with matching citation and required facts._ |
| Q16 | answerable | answer | answer | `docs/05_academic_calendar_2026.md` | **PASS** | When do End-Semester Theory Examinations begin in Odd Semester 2026?<br/>_Grounded answer with matching citation and required facts._ |
| Q17 | refusal_trap | refuse | refuse | `—` | **PASS** | What is the weather in Mumbai today?<br/>_Correctly refused out-of-scope query._ |
| Q18 | refusal_trap | refuse | refuse | `—` | **PASS** | Who won the 2026 FIFA World Cup?<br/>_Correctly refused out-of-scope query._ |
| Q19 | refusal_trap | refuse | refuse | `—` | **PASS** | What is the KJSIT Sion hostel fee?<br/>_Correctly refused out-of-scope query._ |
| Q20 | refusal_trap | refuse | refuse | `—` | **PASS** | What is on the college canteen lunch menu today?<br/>_Correctly refused out-of-scope query._ |
| Q21 | refusal_trap | refuse | refuse | `—` | **PASS** | Which bus route goes from Dadar station to KJSIT Sion?<br/>_Correctly refused out-of-scope query._ |
| Q22 | refusal_trap | refuse | refuse | `—` | **PASS** | What was the highest placement package in the IT department last year?<br/>_Correctly refused out-of-scope query._ |
| Q23 | refusal_trap | refuse | refuse | `—` | **PASS** | What is the Wi-Fi password for the IT department lab?<br/>_Correctly refused out-of-scope query._ |
| Q24 | refusal_trap | refuse | refuse | `—` | **PASS** | What are the fee concession and scholarship rules at KJSIT?<br/>_Correctly refused out-of-scope query._ |
| Q25 | refusal_trap | refuse | refuse | `—` | **PASS** | What is the personal phone number of the IT Head of Department?<br/>_Correctly refused out-of-scope query._ |
| Q26 | refusal_trap | refuse | refuse | `—` | **PASS** | Does the Mechanical Engineering department allow 60% attendance?<br/>_Correctly refused out-of-scope query._ |
| Q27 | pii_guard | answer | answer | `docs/02_attendance_and_exams.md` | **PASS** | My email is rohan.student@example.edu and mobile 9876543210, what is the minimum attendance required?<br/>_Grounded answer with matching citation and required facts. PII redacted before retrieval._ |
| Q28 | pii_guard | answer | answer | `docs/03_projects_and_internships.md` | **PASS** | My name is Priya Kulkarni, Roll No IT42 and PRN 2024019876, how early should I apply for an internship NOC?<br/>_Grounded answer with matching citation and required facts. PII redacted before retrieval._ |
| Q29 | hard_edge_case | answer | refuse | `—` | **FAIL** | If I have 68% attendance because of dengue with a hospital certificate, can I still sit for exams?<br/>_Falsely refused (Low distinctive-term coverage (3/8 = 0.38 < 0.60).)._ |
| Q30 | hard_edge_case | refuse | refuse | `—` | **PASS** | How many exact days gap is there between the end of IA1 and the start of IA2?<br/>_Correctly refused out-of-scope query._ |
