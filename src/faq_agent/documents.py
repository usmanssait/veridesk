"""Markdown document loader and section-level chunker with line tracking."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DocumentChunk:
    """A section of a department Markdown document with exact line range."""

    chunk_id: str
    doc_file: str
    doc_title: str
    section: str
    text: str
    sentences: list[str]
    start_line: int
    end_line: int

    @property
    def citation_label(self) -> str:
        return f"{self.doc_file} § {self.section}, L{self.start_line}-L{self.end_line}"


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def _clean_markdown_line(line: str) -> str:
    stripped = line.strip()
    if stripped.startswith(("- ", "* ")):
        stripped = stripped[2:].strip()
    stripped = stripped.replace("`", "")
    return stripped


def _extract_sentences(lines: list[str]) -> list[str]:
    """Extract clean, quotable statements from section body lines."""
    items: list[str] = []
    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(">") or stripped.startswith("#"):
            continue
        cleaned = _clean_markdown_line(stripped)
        if not cleaned:
            continue
        if raw_line.lstrip().startswith(("- ", "* ")):
            items.append(cleaned)
        else:
            for part in _SENTENCE_SPLIT_RE.split(cleaned):
                part = part.strip()
                if part:
                    items.append(part)
    return items


def load_documents(docs_dir: Path, project_root: Path | None = None) -> list[DocumentChunk]:
    """Load and section-chunk all Markdown files in docs_dir in sorted order."""
    docs_path = Path(docs_dir)
    if not docs_path.exists():
        raise FileNotFoundError(f"Documents directory not found: {docs_path}")

    base_root = Path(project_root) if project_root else docs_path.parent
    chunks: list[DocumentChunk] = []

    for md_path in sorted(docs_path.glob("*.md")):
        if md_path.name.startswith("_"):
            continue
        raw_lines = md_path.read_text(encoding="utf-8").splitlines()
        try:
            rel_path = md_path.relative_to(base_root).as_posix()
        except ValueError:
            rel_path = md_path.name

        doc_title = md_path.stem
        current_section = "Overview"
        section_start = 1
        buffer: list[str] = []

        def _flush_section(end_line: int) -> None:
            sentences = _extract_sentences(buffer)
            body_text = "\n".join(line for line in buffer if line.strip()).strip()
            if sentences and body_text:
                chunk_id = f"{rel_path}#{len(chunks) + 1}"
                chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        doc_file=rel_path,
                        doc_title=doc_title,
                        section=current_section,
                        text=body_text,
                        sentences=sentences,
                        start_line=section_start,
                        end_line=end_line,
                    )
                )

        for idx, line in enumerate(raw_lines, start=1):
            stripped = line.strip()
            if stripped.startswith("# "):
                doc_title = stripped[2:].strip()
                continue
            if stripped.startswith("## ") or stripped.startswith("### "):
                _flush_section(idx - 1)
                current_section = stripped.lstrip("#").strip()
                section_start = idx
                buffer = []
                continue
            if stripped.startswith(">"):
                continue
            buffer.append(line)

        _flush_section(len(raw_lines))

    return chunks
