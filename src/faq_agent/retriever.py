"""Offline BM25 retriever with distinctive-term coverage and sentence ranking."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .documents import DocumentChunk

_TOKEN_RE = re.compile(r"[a-z0-9]+%?")
_REDACTION_TAG_RE = re.compile(r"\[REDACTED_[A-Z_]+\]")

STOPWORDS = {
    "a",
    "about",
    "after",
    "all",
    "am",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "but",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "doing",
    "during",
    "each",
    "few",
    "for",
    "from",
    "further",
    "get",
    "give",
    "had",
    "has",
    "have",
    "he",
    "her",
    "here",
    "him",
    "his",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "just",
    "know",
    "many",
    "may",
    "me",
    "might",
    "more",
    "most",
    "much",
    "must",
    "my",
    "need",
    "no",
    "nor",
    "not",
    "now",
    "of",
    "off",
    "on",
    "once",
    "only",
    "or",
    "other",
    "our",
    "out",
    "over",
    "own",
    "please",
    "same",
    "shall",
    "she",
    "should",
    "so",
    "some",
    "such",
    "tell",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "to",
    "too",
    "under",
    "until",
    "up",
    "very",
    "want",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "whom",
    "why",
    "will",
    "with",
    "would",
    "you",
    "your",
}

# Generic campus/domain words that appear broadly or in out-of-scope traps
# (e.g. "KJSIT IT department hostel fee") and should not inflate coverage.
GENERIC_TERMS = {
    "kjsit",
    "somaiya",
    "sion",
    "depart",
    "department",
    "dept",
    "student",
    "students",
    "colleg",
    "college",
    "campu",
    "campus",
    "rule",
    "rules",
    "polici",
    "policy",
    "guideline",
    "guidelines",
    "inform",
    "information",
    "technolog",
    "technology",
    "redacted_email",
    "redacted_phone",
    "redacted_id",
    "redacted_student_id",
    "redacted_name",
}

# Small, transparent query-time synonym groups (keyed by stemmed token).
SYNONYM_MAP: dict[str, set[str]] = {
    "kt": {"re", "reexam", "atkt", "fail"},
    "atkt": {"kt", "re", "reexam", "fail"},
    "reexam": {"kt", "atkt", "re"},
    "time": {"hour", "timing", "schedul"},
    "timing": {"hour", "time", "schedul"},
    "hour": {"timing", "time", "schedul"},
    "schedul": {"hour", "timing", "date"},
    "start": {"begin", "commenc"},
    "begin": {"start", "commenc"},
    "plagiar": {"similar"},
    "similar": {"plagiar"},
    "gpu": {"workstat", "ai"},
    "workstat": {"gpu"},
    "hod": {"head"},
    "head": {"hod"},
    "mark": {"score", "pass"},
    "score": {"mark"},
    "pass": {"passing", "minimum"},
    "deadlin": {"last", "cutoff", "due", "freez"},
    "requir": {"must", "mandatori", "minimum", "criteria"},
    "size": {"team", "group", "consist"},
    "member": {"student", "team", "group"},
    "wipe": {"clear", "delet", "wiping"},
    "delet": {"wipe"},
    "appli": {"request", "submit"},
    "book": {"reserv", "slot"},
    "condon": {"medic", "relax"},
    "lab": {"laboratory"},
    "laboratory": {"lab"},
}


def stem_token(token: str) -> str:
    """Lightweight deterministic suffix stemmer for English FAQ tokens."""
    if token.endswith("%"):
        return token[:-1]
    if len(token) <= 3 or token.isdigit():
        return token
    for suffix in ("ingly", "ation", "ments", "ment", "ness", "ings", "ing", "ies", "ied", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            if suffix in ("ies", "ied"):
                return token[: -len(suffix)] + "y"
            return token[: -len(suffix)]
    if token.endswith("e") and len(token) >= 5:
        return token[:-1]
    return token


def tokenize(text: str, keep_generic: bool = True) -> list[str]:
    """Tokenize and stem text into normalized index/query terms."""
    cleaned = _REDACTION_TAG_RE.sub(" ", text)
    lowered = cleaned.lower()
    raw_tokens = _TOKEN_RE.findall(lowered)
    result: list[str] = []
    for raw in raw_tokens:
        if raw in STOPWORDS:
            continue
        stemmed = stem_token(raw)
        if not stemmed or stemmed in STOPWORDS:
            continue
        if not keep_generic and (raw in GENERIC_TERMS or stemmed in GENERIC_TERMS):
            continue
        result.append(stemmed)
    return result


def expand_concept_groups(query: str) -> list[set[str]]:
    """Build distinctive query concept groups (stem + query-time synonyms)."""
    tokens = tokenize(query, keep_generic=False)
    groups: list[set[str]] = []
    seen: set[str] = set()
    for tok in tokens:
        if tok in seen:
            continue
        seen.add(tok)
        group = {tok}
        if tok in SYNONYM_MAP:
            group.update(SYNONYM_MAP[tok])
        groups.append(group)
    return groups


def _bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    if len(tokens) < 2:
        return set()
    return {(tokens[i], tokens[i + 1]) for i in range(len(tokens) - 1)}


@dataclass(frozen=True)
class RetrievalHit:
    """Ranked chunk with BM25, distinctive-concept coverage, and best sentences."""

    chunk: DocumentChunk
    bm25_score: float
    distinctive_total: int
    distinctive_matched: int
    distinctive_coverage: float
    matched_sentences: list[tuple[str, float]]


class BM25Retriever:
    """Pure-stdlib BM25 retriever with heading boost and bigram matching."""

    def __init__(self, chunks: list[DocumentChunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self._doc_tokens: list[list[str]] = []
        self._doc_token_sets: list[set[str]] = []
        self._doc_tf: list[Counter[str]] = []
        self._heading_sets: list[set[str]] = []
        self._doc_bigrams: list[set[tuple[str, str]]] = []
        self._df: Counter[str] = Counter()

        for chunk in chunks:
            heading_toks = tokenize(chunk.section, keep_generic=True)
            body_toks = tokenize(chunk.text, keep_generic=True)
            # Heading boost: repeat heading tokens for BM25 weighting
            combined = heading_toks + heading_toks + body_toks
            tf = Counter(combined)
            self._doc_tokens.append(combined)
            self._doc_token_sets.append(set(combined))
            self._doc_tf.append(tf)
            self._heading_sets.append(set(heading_toks))
            self._doc_bigrams.append(_bigrams(heading_toks + body_toks))
            for term in set(combined):
                self._df[term] += 1

        self._num_docs = len(chunks)
        total_len = sum(len(t) for t in self._doc_tokens)
        self._avgdl = (total_len / self._num_docs) if self._num_docs else 1.0

    def _idf(self, term: str) -> float:
        df = self._df.get(term, 0)
        return math.log(1.0 + (self._num_docs - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = 3) -> list[RetrievalHit]:
        """Rank chunks for query and compute distinctive coverage + sentence scores."""
        if not self.chunks:
            return []

        concept_groups = expand_concept_groups(query)
        query_all_tokens = tokenize(query, keep_generic=True)
        query_bigrams = _bigrams(query_all_tokens)

        # Unique expanded query terms for BM25
        bm25_terms: list[str] = []
        seen_terms: set[str] = set()
        for group in concept_groups:
            for term in sorted(group):
                if term not in seen_terms:
                    seen_terms.add(term)
                    bm25_terms.append(term)

        hits: list[RetrievalHit] = []
        for idx, chunk in enumerate(self.chunks):
            tf = self._doc_tf[idx]
            doc_len = len(self._doc_tokens[idx]) or 1
            score = 0.0

            for term in bm25_terms:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                idf = self._idf(term)
                denom = freq + self.k1 * (1.0 - self.b + self.b * (doc_len / self._avgdl))
                term_score = idf * ((freq * (self.k1 + 1.0)) / denom)
                if term in self._heading_sets[idx]:
                    term_score *= 1.4
                score += term_score

            bigram_overlap = len(query_bigrams & self._doc_bigrams[idx])
            score += 0.5 * bigram_overlap

            doc_set = self._doc_token_sets[idx]
            matched_groups = sum(1 for group in concept_groups if group & doc_set)
            total_groups = len(concept_groups)
            coverage = (matched_groups / total_groups) if total_groups else 0.0

            sentence_scores: list[tuple[str, float]] = []
            for sent in chunk.sentences:
                sent_tokens = set(tokenize(sent, keep_generic=True))
                sent_matched = sum(1 for group in concept_groups if group & sent_tokens)
                if sent_matched > 0:
                    sent_ratio = sent_matched / max(total_groups, 1)
                    sentence_scores.append((sent, sent_matched + sent_ratio))
            sentence_scores.sort(key=lambda item: item[1], reverse=True)

            hits.append(
                RetrievalHit(
                    chunk=chunk,
                    bm25_score=score,
                    distinctive_total=total_groups,
                    distinctive_matched=matched_groups,
                    distinctive_coverage=coverage,
                    matched_sentences=sentence_scores,
                )
            )

        hits.sort(
            key=lambda h: (h.distinctive_coverage, h.bm25_score),
            reverse=True,
        )
        return hits[:top_k]
