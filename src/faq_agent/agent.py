"""Grounded Campus FAQ Agent with strict refusal gating and PII sanitization."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .documents import DocumentChunk, load_documents
from .pii import redact_pii
from .retriever import BM25Retriever, RetrievalHit

REFUSAL_MESSAGE = (
    "I don't know. The defined KJSIT AI-DS department documents do not contain "
    "information to answer this question."
)


@dataclass(frozen=True)
class Citation:
    """Verbatim source span backing a grounded FAQ answer."""

    doc_file: str
    section: str
    start_line: int
    end_line: int
    quote: str

    def to_dict(self) -> dict[str, object]:
        return {
            "doc_file": self.doc_file,
            "section": self.section,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "quote": self.quote,
        }


@dataclass(frozen=True)
class AgentResponse:
    """Structured response produced by CampusFAQAgent."""

    sanitized_query: str
    answer: str
    refused: bool
    confidence: float
    refusal_reason: str | None = None
    citations: list[Citation] = field(default_factory=list)
    pii_redactions: list[tuple[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "sanitized_query": self.sanitized_query,
            "answer": self.answer,
            "refused": self.refused,
            "confidence": round(self.confidence, 3),
            "refusal_reason": self.refusal_reason,
            "citations": [c.to_dict() for c in self.citations],
            "pii_redactions": [
                {"type": ptype, "masked": masked} for ptype, masked in self.pii_redactions
            ],
        }


class CampusFAQAgent:
    """Offline grounded FAQ agent over a fixed set of department documents."""

    def __init__(
        self,
        docs_dir: Path,
        project_root: Path | None = None,
        min_bm25: float = 2.1,
        min_coverage: float = 0.60,
    ) -> None:
        self.docs_dir = Path(docs_dir)
        self.project_root = Path(project_root) if project_root else self.docs_dir.parent
        self.chunks: list[DocumentChunk] = load_documents(self.docs_dir, self.project_root)
        self.retriever = BM25Retriever(self.chunks)
        self.min_bm25 = min_bm25
        self.min_coverage = min_coverage

    def _refuse(
        self,
        sanitized_query: str,
        reason: str,
        confidence: float,
        redactions: list[tuple[str, str]],
    ) -> AgentResponse:
        return AgentResponse(
            sanitized_query=sanitized_query,
            answer=REFUSAL_MESSAGE,
            refused=True,
            confidence=confidence,
            refusal_reason=reason,
            citations=[],
            pii_redactions=redactions,
        )

    def _check_grounding(self, hit: RetrievalHit | None) -> tuple[bool, str | None]:
        if hit is None:
            return False, "No indexed department document chunks are available."
        if hit.distinctive_total == 0:
            return False, "Query contains no distinctive domain terms after filtering generic words."
        if hit.distinctive_coverage < self.min_coverage:
            return (
                False,
                f"Low distinctive-term coverage ({hit.distinctive_matched}/{hit.distinctive_total} "
                f"= {hit.distinctive_coverage:.2f} < {self.min_coverage:.2f}).",
            )
        if hit.bm25_score < self.min_bm25:
            return (
                False,
                f"BM25 relevance score below threshold ({hit.bm25_score:.2f} < {self.min_bm25:.2f}).",
            )
        if not hit.matched_sentences:
            return False, "No supporting sentence in the top section matched the query terms."
        return True, None

    def answer(self, question: str) -> AgentResponse:
        """Sanitize PII, retrieve relevant sections, and answer or refuse."""
        pii_result = redact_pii(question)
        sanitized = pii_result.sanitized_text.strip()

        if not sanitized:
            return self._refuse(
                sanitized_query=sanitized,
                reason="Empty query.",
                confidence=0.0,
                redactions=pii_result.redactions,
            )

        hits = self.retriever.search(sanitized, top_k=3)
        top_hit = hits[0] if hits else None
        grounded, reason = self._check_grounding(top_hit)

        if not grounded or top_hit is None:
            confidence = top_hit.distinctive_coverage if top_hit else 0.0
            return self._refuse(
                sanitized_query=sanitized,
                reason=reason or "Insufficient document grounding.",
                confidence=confidence,
                redactions=pii_result.redactions,
            )

        selected_sentences = [sent for sent, _ in top_hit.matched_sentences[:3]]
        citation = Citation(
            doc_file=top_hit.chunk.doc_file,
            section=top_hit.chunk.section,
            start_line=top_hit.chunk.start_line,
            end_line=top_hit.chunk.end_line,
            quote=" ".join(selected_sentences),
        )
        citations = [citation]

        # Include a second supporting sentence/citation only if a second chunk also clears threshold
        if len(hits) > 1:
            second = hits[1]
            second_ok, _ = self._check_grounding(second)
            if (
                second_ok
                and second.chunk.chunk_id != top_hit.chunk.chunk_id
                and second.distinctive_coverage >= max(self.min_coverage, top_hit.distinctive_coverage - 0.1)
                and second.bm25_score >= top_hit.bm25_score * 0.85
            ):
                extra_sent = second.matched_sentences[0][0]
                if extra_sent not in selected_sentences:
                    selected_sentences.append(extra_sent)
                    citations.append(
                        Citation(
                            doc_file=second.chunk.doc_file,
                            section=second.chunk.section,
                            start_line=second.chunk.start_line,
                            end_line=second.chunk.end_line,
                            quote=extra_sent,
                        )
                    )

        answer_body = " ".join(selected_sentences)
        cite_labels = " ".join(
            f"[{c.doc_file} § {c.section}, L{c.start_line}-L{c.end_line}]"
            for c in citations
        )
        full_answer = f"{answer_body}\n\nSource: {cite_labels}"

        confidence = min(1.0, 0.55 * top_hit.distinctive_coverage + 0.45 * min(1.0, top_hit.bm25_score / 8.0))
        return AgentResponse(
            sanitized_query=sanitized,
            answer=full_answer,
            refused=False,
            confidence=confidence,
            refusal_reason=None,
            citations=citations,
            pii_redactions=pii_result.redactions,
        )
