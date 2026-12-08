# Rules for Adding New Data to `Doc/`

> **Important:** Because this filename begins with an underscore (`_`), VeriDesk automatically skips it during indexing. Every normal `.md` file inside `Doc/` is automatically loaded as department ground truth.

Follow these rules whenever you add or update division handbooks, circulars, or policies for the AI agent:

---

## 1. File Naming Rules
- Place all active knowledge files directly inside `Doc/` with the `.md` extension.
- Use clear `PascalCase_With_Underscores` names matching the division, record, or policy scope:
  - Examples: `SY_AI-DS_A.md`, `TY_AI-DS_A.md`, `SY_COMPS_B.md`, `Department_Records.md`.
- Any file starting with `_` (such as `_RULES_FOR_ADDING_DATA.md` or `_template.md`) is **ignored** by `load_documents()`.

## 2. Structure & Writing Rules for Grounded Retrieval
1. **Start with a single `# Document Title`** at the top of the file.
2. **Group topics under descriptive `## Section Headings`** (e.g., `## SY AI-DS Division A Classroom and Schedule`). VeriDesk boosts heading words during BM25 retrieval and attaches the section name to every citation.
3. **Write self-contained atomic bullet points (`- ...`)**:
   - Include the division/subject name, exact numbers, dates, deadlines, or room numbers directly inside each bullet so extractive answers never lose context.
   - Good: `- The dedicated homeroom for TY AI-DS Division A (TY_AI-DS_A) is Room 502, 5th Floor, AI-DS Wing.`
   - Bad: `- Our classroom is Room 502.` *(ambiguous if retrieved alongside other divisions!)*
4. **Avoid Markdown tables for primary facts** — plain `-` bullet sentences split cleanly into line-tracked quotes (`Lx-Ly`).

## 3. Responsible Use & Privacy Rules
- **Never include personal data** (student names, personal phone numbers, personal Gmail/Outlook addresses, Aadhaar numbers, PRN/Roll numbers).
- Use **generic institutional role emails only** (e.g., `aids-office@kjsit.example.edu`).

## 4. Copy-Paste Template for New `Doc/` Files

```markdown
# <Division or Policy Title>

> **Note:** Sample KJSIT Department of AI & Data Science (AI-DS) handbook document.

## <Topic 1 — Include Division/Policy Name>

- <Explicit fact with exact room, date, percentage, or deadline.>
- <Explicit rule and approving authority.>

## <Topic 2 — Include Division/Policy Name>

- <Explicit procedure and lead time in working days.>
```

## 5. Verification Checklist After Editing `Doc/`
1. Add 2–3 new test questions (and any new refusal edge cases) to `eval/test_questions.json`.
2. Run the unit tests and evaluation benchmark:
   ```bash
   python3 -m unittest discover -s tests -v
   python3 run.py eval
   ```
3. If the Web UI is already running (`python3 run.py web`), click **Reload Doc/** on the Home dashboard (or call `POST /api/reload`) to refresh the live retriever immediately without restarting the server.
