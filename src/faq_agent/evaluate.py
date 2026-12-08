"""30-question evaluation runner producing JSON and Markdown evidence reports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .agent import CampusFAQAgent


def run_evaluation(
    project_root: Path,
    questions_path: Path | None = None,
    json_out_path: Path | None = None,
    md_out_path: Path | None = None,
) -> dict[str, object]:
    """Run CampusFAQAgent over the evaluation suite and write JSON + MD reports."""
    root = Path(project_root)
    q_path = Path(questions_path) if questions_path else root / "eval" / "test_questions.json"
    j_out = Path(json_out_path) if json_out_path else root / "eval" / "evaluation_results.json"
    m_out = Path(md_out_path) if md_out_path else root / "eval" / "evaluation_results.md"

    test_cases = json.loads(q_path.read_text(encoding="utf-8"))
    agent = CampusFAQAgent(docs_dir=root / "docs", project_root=root)

    results: list[dict[str, object]] = []
    answerable_total = 0
    answerable_passed = 0
    refusal_total = 0
    refusal_passed = 0
    false_refusals = 0
    false_answers = 0
    citation_total = 0
    citation_matched = 0
    pii_total = 0
    pii_passed = 0

    for case in test_cases:
        qid = case["id"]
        category = case["category"]
        question = case["question"]
        expected_behavior = case["expected_behavior"]  # "answer" or "refuse"
        expected_doc = case.get("expected_doc")
        required_keywords: list[str] = case.get("required_keywords", [])
        expect_pii = bool(case.get("expect_pii_redacted", False))
        forbidden_substrings: list[str] = case.get("forbidden_substrings", [])

        resp = agent.answer(question)
        cited_docs = [c.doc_file for c in resp.citations]
        answer_lower = resp.answer.lower()

        notes: list[str] = []
        passed = True

        if expected_behavior == "refuse":
            refusal_total += 1
            if not resp.refused:
                passed = False
                false_answers += 1
                notes.append("Expected refusal ('I don't know'), but agent answered.")
            elif resp.citations:
                passed = False
                notes.append("Refused answer should not attach citations.")
            else:
                refusal_passed += 1
                notes.append("Correctly refused out-of-scope query.")
        else:
            answerable_total += 1
            citation_total += 1
            if resp.refused:
                passed = False
                false_refusals += 1
                notes.append(f"Falsely refused ({resp.refusal_reason}).")
            else:
                if expected_doc and expected_doc in cited_docs:
                    citation_matched += 1
                elif expected_doc:
                    passed = False
                    notes.append(f"Expected citation {expected_doc}, got {cited_docs}.")

                missing_kw = [kw for kw in required_keywords if kw.lower() not in answer_lower]
                if missing_kw:
                    passed = False
                    notes.append(f"Missing required fact(s): {', '.join(missing_kw)}.")

                if passed:
                    answerable_passed += 1
                    notes.append("Grounded answer with matching citation and required facts.")

        if expect_pii:
            pii_total += 1
            leaked = [
                raw
                for raw in forbidden_substrings
                if raw in resp.sanitized_query or raw in resp.answer
            ]
            if not resp.pii_redactions or leaked:
                passed = False
                notes.append(f"PII redaction check failed (leaked={leaked}).")
            else:
                pii_passed += 1
                notes.append("PII redacted before retrieval.")

        results.append(
            {
                "id": qid,
                "category": category,
                "question": question,
                "sanitized_query": resp.sanitized_query,
                "expected_behavior": expected_behavior,
                "expected_doc": expected_doc,
                "actual_refused": resp.refused,
                "actual_citations": cited_docs,
                "confidence": round(resp.confidence, 3),
                "pii_redacted": bool(resp.pii_redactions),
                "answer_preview": resp.answer.replace("\n", " ")[:220],
                "passed": passed,
                "notes": " ".join(notes),
            }
        )

    total = len(results)
    passed_count = sum(1 for r in results if r["passed"])

    # Refusal precision: among all queries the agent refused, how many truly should be refused?
    total_refusals_emitted = refusal_passed + false_refusals
    refusal_precision = (
        (refusal_passed / total_refusals_emitted) if total_refusals_emitted else 1.0
    )
    refusal_recall = (refusal_passed / refusal_total) if refusal_total else 1.0

    summary = {
        "evaluated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "total_questions": total,
        "total_passed": passed_count,
        "total_failed": total - passed_count,
        "overall_pass_rate": round(passed_count / total, 4) if total else 0.0,
        "answerable_total": answerable_total,
        "answerable_passed": answerable_passed,
        "answerable_accuracy": round(answerable_passed / answerable_total, 4)
        if answerable_total
        else 0.0,
        "refusal_total": refusal_total,
        "refusal_passed": refusal_passed,
        "refusal_recall": round(refusal_recall, 4),
        "refusal_precision": round(refusal_precision, 4),
        "false_refusals": false_refusals,
        "false_answers": false_answers,
        "citation_total": citation_total,
        "citation_matched": citation_matched,
        "citation_accuracy": round(citation_matched / citation_total, 4)
        if citation_total
        else 0.0,
        "pii_total": pii_total,
        "pii_passed": pii_passed,
        "pii_pass_rate": round(pii_passed / pii_total, 4) if pii_total else 1.0,
    }

    report_payload = {"summary": summary, "results": results}
    j_out.parent.mkdir(parents=True, exist_ok=True)
    j_out.write_text(json.dumps(report_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    m_out.write_text(_format_markdown_report(summary, results), encoding="utf-8")
    return report_payload


def _escape_md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _format_markdown_report(
    summary: dict[str, object], results: list[dict[str, object]]
) -> str:
    lines = [
        "# Evaluation Results — KJSIT Campus FAQ Agent",
        "",
        f"- **Evaluated At:** {summary['evaluated_at']}",
        f"- **Overall Pass Rate:** {summary['total_passed']}/{summary['total_questions']} ({float(summary['overall_pass_rate']) * 100:.1f}%)",
        f"- **Answerable Accuracy:** {summary['answerable_passed']}/{summary['answerable_total']} ({float(summary['answerable_accuracy']) * 100:.1f}%)",
        f"- **Refusal Recall:** {summary['refusal_passed']}/{summary['refusal_total']} ({float(summary['refusal_recall']) * 100:.1f}%)",
        f"- **Refusal Precision:** {float(summary['refusal_precision']) * 100:.1f}%",
        f"- **Citation Accuracy:** {summary['citation_matched']}/{summary['citation_total']} ({float(summary['citation_accuracy']) * 100:.1f}%)",
        f"- **PII Redaction Pass Rate:** {summary['pii_passed']}/{summary['pii_total']} ({float(summary['pii_pass_rate']) * 100:.1f}%)",
        "",
        "## Per-Question Results (All 30 Questions)",
        "",
        "| ID | Category | Expected | Actual | Cited Source | Status | Question & Notes |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for row in results:
        status = "PASS" if row["passed"] else "FAIL"
        actual = "refuse" if row["actual_refused"] else "answer"
        cites = ", ".join(row["actual_citations"]) if row["actual_citations"] else "—"
        q_and_note = f"{_escape_md(str(row['question']))}<br/>_{_escape_md(str(row['notes']))}_"
        lines.append(
            f"| {row['id']} | {row['category']} | {row['expected_behavior']} | "
            f"{actual} | `{cites}` | **{status}** | {q_and_note} |"
        )

    lines.append("")
    return "\n".join(lines)
