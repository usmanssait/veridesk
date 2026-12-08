#!/usr/bin/env python3
"""Export VeriDesk Doc/ files, rules, and eval suite into a static JS bundle."""

from __future__ import annotations

import json
from pathlib import Path

VERIDESK_ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO_ROOT = VERIDESK_ROOT.parent / "usmanssait.github.io"
OUT_PATH = PORTFOLIO_ROOT / "data" / "veridesk-bundle.js"


def main() -> int:
    doc_dir = VERIDESK_ROOT / "Doc"
    docs: list[dict[str, str]] = []
    for md_path in sorted(doc_dir.glob("*.md")):
        if md_path.name.startswith("_"):
            continue
        docs.append(
            {
                "doc_file": f"Doc/{md_path.name}",
                "filename": md_path.name,
                "content": md_path.read_text(encoding="utf-8"),
            }
        )

    rules_path = doc_dir / "_RULES_FOR_ADDING_DATA.md"
    rules_content = rules_path.read_text(encoding="utf-8") if rules_path.exists() else ""

    test_questions = json.loads(
        (VERIDESK_ROOT / "eval" / "test_questions.json").read_text(encoding="utf-8")
    )
    python_eval = json.loads(
        (VERIDESK_ROOT / "eval" / "evaluation_results.json").read_text(encoding="utf-8")
    )

    payload = {
        "docs": docs,
        "rules": {
            "filename": "Doc/_RULES_FOR_ADDING_DATA.md",
            "content": rules_content,
        },
        "testQuestions": test_questions,
        "pythonEval": python_eval,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        "// Auto-generated from /veridesk/Doc and /veridesk/eval by export_web_bundle.py\n"
        f"window.VERIDESK_BUNDLE = {json.dumps(payload, indent=2, ensure_ascii=False)};\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUT_PATH} ({len(docs)} docs, {len(test_questions)} eval questions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
