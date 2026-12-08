"""Human-in-the-loop approval queue for publishing verified FAQ responses."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .agent import AgentResponse


@dataclass
class DraftItem:
    """Pending, approved, or rejected FAQ response waiting for human review."""

    draft_id: str
    created_at: str
    status: str  # "pending" | "approved" | "rejected"
    sanitized_query: str
    answer: str
    refused: bool
    citations: list[dict[str, object]]
    pii_redactions: list[dict[str, str]]
    reviewer: str | None = None
    reviewed_at: str | None = None
    review_note: str | None = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _drafts_path(outbox_dir: Path) -> Path:
    return Path(outbox_dir) / "drafts.json"


def _published_path(outbox_dir: Path) -> Path:
    return Path(outbox_dir) / "published_faq.md"


def _load_raw_drafts(outbox_dir: Path) -> list[dict[str, object]]:
    path = _drafts_path(outbox_dir)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return []
    return data


def _save_raw_drafts(outbox_dir: Path, items: list[dict[str, object]]) -> None:
    out_dir = Path(outbox_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _drafts_path(out_dir).write_text(
        json.dumps(items, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def create_draft(response: AgentResponse, outbox_dir: Path) -> DraftItem:
    """Queue an AgentResponse as a pending draft; never publishes automatically."""
    payload = response.to_dict()
    item = DraftItem(
        draft_id=uuid.uuid4().hex[:8],
        created_at=_utc_now(),
        status="pending",
        sanitized_query=str(payload["sanitized_query"]),
        answer=str(payload["answer"]),
        refused=bool(payload["refused"]),
        citations=list(payload["citations"]),  # type: ignore[arg-type]
        pii_redactions=list(payload["pii_redactions"]),  # type: ignore[arg-type]
    )
    items = _load_raw_drafts(outbox_dir)
    items.append(asdict(item))
    _save_raw_drafts(outbox_dir, items)
    return item


def list_drafts(outbox_dir: Path, status: str | None = None) -> list[DraftItem]:
    """Return queued drafts, optionally filtered by status."""
    items = [DraftItem(**row) for row in _load_raw_drafts(outbox_dir)]
    if status is not None:
        return [item for item in items if item.status == status]
    return items


def approve_draft(
    outbox_dir: Path,
    draft_id: str,
    reviewer_name: str,
    note: str = "",
) -> DraftItem:
    """Explicitly approve a pending draft and append it to published_faq.md."""
    reviewer = reviewer_name.strip()
    if not reviewer:
        raise ValueError("Reviewer name is required to approve a FAQ draft.")

    items = _load_raw_drafts(outbox_dir)
    target: DraftItem | None = None
    for idx, row in enumerate(items):
        if row.get("draft_id") == draft_id:
            if row.get("status") != "pending":
                raise ValueError(f"Draft {draft_id} is already {row.get('status')}.")
            row["status"] = "approved"
            row["reviewer"] = reviewer
            row["reviewed_at"] = _utc_now()
            row["review_note"] = note.strip() or None
            target = DraftItem(**row)
            items[idx] = asdict(target)
            break

    if target is None:
        raise KeyError(f"Draft not found: {draft_id}")

    _save_raw_drafts(outbox_dir, items)
    _append_to_published(outbox_dir, target)
    return target


def reject_draft(
    outbox_dir: Path,
    draft_id: str,
    reviewer_name: str,
    reason: str = "",
) -> DraftItem:
    """Reject a pending draft without publishing anything."""
    reviewer = reviewer_name.strip()
    if not reviewer:
        raise ValueError("Reviewer name is required to reject a FAQ draft.")

    items = _load_raw_drafts(outbox_dir)
    target: DraftItem | None = None
    for idx, row in enumerate(items):
        if row.get("draft_id") == draft_id:
            if row.get("status") != "pending":
                raise ValueError(f"Draft {draft_id} is already {row.get('status')}.")
            row["status"] = "rejected"
            row["reviewer"] = reviewer
            row["reviewed_at"] = _utc_now()
            row["review_note"] = reason.strip() or "Rejected during review"
            target = DraftItem(**row)
            items[idx] = asdict(target)
            break

    if target is None:
        raise KeyError(f"Draft not found: {draft_id}")

    _save_raw_drafts(outbox_dir, items)
    return target


def _append_to_published(outbox_dir: Path, item: DraftItem) -> None:
    pub_path = _published_path(outbox_dir)
    pub_path.parent.mkdir(parents=True, exist_ok=True)
    if not pub_path.exists():
        pub_path.write_text(
            "# Published KJSIT IT Campus FAQ\n\n"
            "_All entries below were explicitly reviewed and approved by a human._\n\n",
            encoding="utf-8",
        )

    note_line = f"- **Reviewer Note:** {item.review_note}\n" if item.review_note else ""
    entry = (
        f"## Q: {item.sanitized_query}\n\n"
        f"{item.answer}\n\n"
        f"- **Draft ID:** `{item.draft_id}`\n"
        f"- **Approved By:** {item.reviewer} at {item.reviewed_at}\n"
        f"{note_line}\n---\n\n"
    )
    with pub_path.open("a", encoding="utf-8") as fh:
        fh.write(entry)


def read_published(outbox_dir: Path) -> str:
    """Read published FAQ Markdown contents, or empty string if none published yet."""
    pub_path = _published_path(outbox_dir)
    if not pub_path.exists():
        return ""
    return pub_path.read_text(encoding="utf-8")
