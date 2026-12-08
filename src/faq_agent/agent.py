"""Grounded Campus FAQ Agent with strict refusal gating and PII sanitization."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .documents import DocumentChunk, load_documents
from .pii import redact_pii
from .retriever import BM25Retriever, OUT_OF_SCOPE_TERMS, RetrievalHit, stem_token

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
        min_bm25: float = 1.85,
        min_coverage: float = 0.50,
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

    def _has_out_of_scope_guard(
        self, sanitized_query: str, top_hit: RetrievalHit | None
    ) -> str | None:
        raw_words = re.findall(r"[a-z0-9]+", sanitized_query.lower())
        doc_set = (
            self.retriever._doc_token_sets[self.chunks.index(top_hit.chunk)]
            if top_hit is not None
            else None
        )
        for word in raw_words:
            stemmed = stem_token(word)
            if word in OUT_OF_SCOPE_TERMS:
                if doc_set is None or word not in doc_set:
                    return word
            elif stemmed in OUT_OF_SCOPE_TERMS:
                if doc_set is None or (word not in doc_set and stemmed not in doc_set):
                    return word
        return None

    def _try_synthesize_overview(
        self, sanitized_query: str, redactions: list[tuple[str, str]]
    ) -> AgentResponse | None:
        q = sanitized_query.lower().strip()

        if re.fullmatch(
            r"(hi|hello|hey|yo|hola|namaste|good\s+(morning|afternoon|evening))[\s!?.]*",
            q,
        ) or re.search(
            r"\b(what can you (do|help|answer)|who are you|what do you know|how can you help)\b",
            q,
        ):
            return AgentResponse(
                sanitized_query=sanitized_query,
                answer=(
                    "Hi! I'm VeriDesk, the KJSIT AI-DS department assistant. I answer strictly from verified department handbooks covering:\n"
                    "- Courses, divisions, core subjects & Honors eligibility (SY/TY/LY AI-DS & shared SY COMPS electives)\n"
                    "- Attendance (75% rule, medical condonation), IA1/IA2, ESE & KT/ATKT exams\n"
                    "- AI Labs, CUDA software requests & Room 508 GPU workstation booking\n"
                    "- Mini-projects, Final Year Capstone teams & plagiarism rules\n"
                    "- Internships, NOC lead time, academic calendar dates, student cells & hackathons"
                ),
                refused=False,
                confidence=0.95,
                refusal_reason=None,
                citations=[],
                pii_redactions=redactions,
            )

        asks_courses = bool(
            re.search(
                r"\b(courses?|programs?|branches?|streams?|degrees?|curriculum|syllabus|what\s+subjects|which\s+subjects|list\s+subjects)\b",
                q,
            )
            and not re.search(
                r"\b(hostel|fee|fees|scholarship|placement|package|mechanical|civil|extc|parking|library|canteen|weather|news|attendance|minimum|required|condonation|deadline|exam)\b",
                q,
            )
        )
        asks_specific = bool(
            re.search(
                r"\b(sy|ty|ly|comps|division|honors?|cgpa|mini[-\s]?project|swap|batch|batches|classroom|room\s+\d+|plagiarism|guide|viva|ia1|ia2|noc)\b",
                q,
            )
        )

        if asks_courses and not asks_specific:
            wanted_docs = [
                "Doc/Department_Records.md",
                "Doc/SY_AI-DS_A.md",
                "Doc/TY_AI-DS_A.md",
                "Doc/SY_COMPS_B.md",
                "Doc/LY_AI-DS_Capstone.md",
            ]
            picked: list[DocumentChunk] = []
            for doc_path in wanted_docs:
                matching = [
                    c
                    for c in self.chunks
                    if c.doc_file == doc_path
                    and re.search(r"overview|subject|elective|honor|capstone", c.section, re.I)
                ]
                if matching:
                    picked.append(matching[0])

            if picked:
                lines = [
                    "Based on the loaded KJSIT AI-DS department records, here is what is documented across programs and subjects:"
                ]
                citations: list[Citation] = []
                for ch in picked:
                    lead = " ".join(ch.sentences[:2])
                    lines.append(f"- {ch.doc_title} ({ch.section}): {lead}")
                    citations.append(
                        Citation(
                            doc_file=ch.doc_file,
                            section=ch.section,
                            start_line=ch.start_line,
                            end_line=ch.end_line,
                            quote=lead,
                        )
                    )
                cite_labels = " ".join(
                    f"[{c.doc_file} § {c.section}, L{c.start_line}-L{c.end_line}]"
                    for c in citations
                )
                return AgentResponse(
                    sanitized_query=sanitized_query,
                    answer=f"{chr(10).join(lines)}\n\nSource: {cite_labels}",
                    refused=False,
                    confidence=0.9,
                    refusal_reason=None,
                    citations=citations,
                    pii_redactions=redactions,
                )

        return None

    def _check_grounding(
        self, hit: RetrievalHit | None, sanitized_query: str = ""
    ) -> tuple[bool, str | None]:
        if hit is None:
            return False, "No indexed department document chunks are available."
        if hit.distinctive_total == 0:
            return False, "Query contains no distinctive domain terms after filtering generic words."
        oos_term = self._has_out_of_scope_guard(sanitized_query, hit)
        if oos_term:
            return (
                False,
                f"Query asks about out-of-scope topic ('{oos_term}') not present in department records.",
            )

        heading_bonus_pass = hit.heading_matched >= 1 and (
            (hit.distinctive_coverage >= 0.40 and hit.bm25_score >= 1.65)
            or (hit.distinctive_matched >= 3 and hit.bm25_score >= 3.2)
        )

        if not heading_bonus_pass and hit.distinctive_coverage < self.min_coverage:
            return (
                False,
                f"Low distinctive-term coverage ({hit.distinctive_matched}/{hit.distinctive_total} "
                f"= {hit.distinctive_coverage:.2f} < {self.min_coverage:.2f}).",
            )
        if not heading_bonus_pass and hit.bm25_score < self.min_bm25:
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

        synth = self._try_synthesize_overview(sanitized, pii_result.redactions)
        if synth is not None:
            return synth

        hits = self.retriever.search(sanitized, top_k=3)
        top_hit = hits[0] if hits else None
        grounded, reason = self._check_grounding(top_hit, sanitized)

        if not grounded or top_hit is None:
            confidence = top_hit.distinctive_coverage if top_hit else 0.0
            return self._refuse(
                sanitized_query=sanitized,
                reason=reason or "Insufficient document grounding.",
                confidence=confidence,
                redactions=pii_result.redactions,
            )

        selected_sentences = [sent for sent, _ in top_hit.matched_sentences[:4]]
        citation = Citation(
            doc_file=top_hit.chunk.doc_file,
            section=top_hit.chunk.section,
            start_line=top_hit.chunk.start_line,
            end_line=top_hit.chunk.end_line,
            quote=" ".join(selected_sentences),
        )
        citations = [citation]

        if len(hits) > 1:
            second = hits[1]
            second_ok, _ = self._check_grounding(second, sanitized)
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
