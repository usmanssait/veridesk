"""CLI entrypoint for the KJSIT Campus FAQ Agent."""

from __future__ import annotations

import argparse
from pathlib import Path

from .agent import CampusFAQAgent
from .approval import approve_draft, create_draft, list_drafts, reject_draft
from .evaluate import run_evaluation
from .web import serve_web


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _print_response(resp) -> None:
    if resp.pii_redactions:
        redacted_types = ", ".join(f"{ptype} ({masked})" for ptype, masked in resp.pii_redactions)
        print(f"[PII Redacted Before Retrieval]: {redacted_types}")
        print(f"[Sanitized Query]: {resp.sanitized_query}")
    print()
    print(resp.answer)
    if resp.refused and resp.refusal_reason:
        print(f"\n[Refusal Gate]: {resp.refusal_reason}")


def _cmd_ask(args: argparse.Namespace) -> int:
    root = _project_root()
    agent = CampusFAQAgent(docs_dir=root / "Doc", project_root=root)
    resp = agent.answer(args.question)
    _print_response(resp)
    if args.queue:
        draft = create_draft(resp, root / "outbox")
        print(f"\n[Queued for Human Approval]: draft_id={draft.draft_id} (status={draft.status})")
    return 0


def _cmd_chat(_args: argparse.Namespace) -> int:
    root = _project_root()
    agent = CampusFAQAgent(docs_dir=root / "Doc", project_root=root)
    outbox = root / "outbox"
    last_resp = None
    print("VeriDesk — KJSIT AI-DS Campus FAQ Assistant (Offline Mode). Type '/queue' to stage last answer, '/quit' to exit.\n")
    while True:
        try:
            query = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            return 0
        if not query:
            continue
        if query in {"/quit", "/exit", "quit", "exit"}:
            return 0
        if query == "/queue":
            if last_resp is None:
                print("No answer yet to queue.\n")
                continue
            draft = create_draft(last_resp, outbox)
            print(f"Queued draft {draft.draft_id} for human approval.\n")
            continue
        last_resp = agent.answer(query)
        _print_response(last_resp)
        print()


def _cmd_review(_args: argparse.Namespace) -> int:
    root = _project_root()
    outbox = root / "outbox"
    pending = list_drafts(outbox, status="pending")
    if not pending:
        print("No pending drafts waiting for human approval.")
        return 0

    print(f"Found {len(pending)} pending draft(s) for review.\n")
    reviewer = input("Reviewer name: ").strip()
    if not reviewer:
        print("Aborted: reviewer name is required.")
        return 1

    for item in pending:
        print("-" * 60)
        print(f"Draft ID: {item.draft_id} | Created: {item.created_at}")
        print(f"Sanitized Question: {item.sanitized_query}")
        print(f"Answer:\n{item.answer}\n")
        action = input("Action [a=approve / r=reject / s=skip]: ").strip().lower()
        if action == "a":
            note = input("Optional reviewer note: ").strip()
            approve_draft(outbox, item.draft_id, reviewer, note)
            print(f"Approved and published draft {item.draft_id} to outbox/published_faq.md.\n")
        elif action == "r":
            reason = input("Rejection reason: ").strip()
            reject_draft(outbox, item.draft_id, reviewer, reason)
            print(f"Rejected draft {item.draft_id}.\n")
        else:
            print(f"Skipped draft {item.draft_id}.\n")
    return 0


def _cmd_eval(_args: argparse.Namespace) -> int:
    root = _project_root()
    report = run_evaluation(root)
    s = report["summary"]
    print("KJSIT Campus FAQ Agent — Evaluation Summary")
    print(f"  Overall Pass Rate : {s['total_passed']}/{s['total_questions']} ({s['overall_pass_rate'] * 100:.1f}%)")
    print(f"  Answerable        : {s['answerable_passed']}/{s['answerable_total']} ({s['answerable_accuracy'] * 100:.1f}%)")
    print(f"  Refusal Recall    : {s['refusal_passed']}/{s['refusal_total']} ({s['refusal_recall'] * 100:.1f}%)")
    print(f"  Refusal Precision : {s['refusal_precision'] * 100:.1f}%")
    print(f"  Citation Accuracy : {s['citation_matched']}/{s['citation_total']} ({s['citation_accuracy'] * 100:.1f}%)")
    print(f"  PII Redaction     : {s['pii_passed']}/{s['pii_total']} ({s['pii_pass_rate'] * 100:.1f}%)")
    print("\nWrote eval/evaluation_results.json and eval/evaluation_results.md")
    return 0


def _cmd_web(args: argparse.Namespace) -> int:
    root = _project_root()
    serve_web(project_root=root, host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run.py",
        description="KJSIT IT Department Campus FAQ Agent (100% Offline)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ask = sub.add_parser("ask", help="Ask a single question")
    p_ask.add_argument("question", help="Student question")
    p_ask.add_argument("--queue", action="store_true", help="Queue response for human approval")
    p_ask.set_defaults(func=_cmd_ask)

    p_chat = sub.add_parser("chat", help="Interactive terminal chat")
    p_chat.set_defaults(func=_cmd_chat)

    p_review = sub.add_parser("review", help="Human-in-the-loop review of pending drafts")
    p_review.set_defaults(func=_cmd_review)

    p_eval = sub.add_parser("eval", help="Run the 30-question evaluation suite")
    p_eval.set_defaults(func=_cmd_eval)

    p_web = sub.add_parser("web", help="Launch the local Web UI")
    p_web.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_web.add_argument("--port", type=int, default=8000, help="Port number (default: 8000)")
    p_web.set_defaults(func=_cmd_web)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
