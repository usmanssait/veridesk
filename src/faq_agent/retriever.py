"""Offline BM25 retriever with distinctive-term coverage, typo recovery, and sentence ranking."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .documents import DocumentChunk

_TOKEN_RE = re.compile(r"[a-z0-9]+%?")
_REDACTION_TAG_RE = re.compile(r"\[REDACTED_[A-Z_]+\]")

STOPWORDS = {
    "a", "about", "actually", "after", "all", "allow", "allowed", "am", "an", "and", "any",
    "are", "as", "asap", "ask", "at", "avail", "available", "basically", "be", "because", "been",
    "before", "being", "below", "between", "both", "bro", "but", "by", "call", "can", "check",
    "cos", "could", "cuz", "detail", "details", "did", "do", "does", "doing", "during", "each",
    "explain", "few", "file", "find", "for", "from", "further", "general", "generally", "get",
    "give", "had", "hai", "happen", "happens", "has", "have", "he", "help", "her", "here", "hey",
    "hi", "him", "his", "how", "i", "idk", "if", "im", "in", "info", "into", "is", "it", "its",
    "just", "kaise", "kitna", "know", "like", "list", "make", "many", "may", "me", "mean", "might",
    "milta", "more", "most", "much", "must", "my", "need", "needed", "no", "nor", "not", "now",
    "of", "off", "offer", "offered", "offers", "on", "once", "only", "or", "other", "our", "out",
    "over", "own", "please", "pls", "plz", "possible", "provide", "provided", "provides", "same",
    "shall", "she", "should", "show", "so", "some", "such", "take", "taught", "teach", "tell",
    "than", "thank", "thanks", "that", "the", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "to", "too", "under", "until", "up", "ur", "use", "usually",
    "very", "want", "was", "we", "were", "what", "whats", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "work", "would", "yo", "you", "your",
}

GENERIC_TERMS = {
    "kjsit", "somaiya", "sion", "depart", "department", "dept", "student", "students",
    "colleg", "college", "campu", "campus", "rule", "rules", "polici", "policy",
    "guideline", "guidelines", "inform", "information", "technolog", "technology",
    "institut", "institute", "univers", "university", "provid", "offer", "avail",
    "redacted_email", "redacted_phone", "redacted_id", "redacted_student_id", "redacted_name",
}

OUT_OF_SCOPE_TERMS = {
    "weather", "news", "headline", "fifa", "worldcup", "cricket", "ipl", "stock", "bitcoin",
    "hostel", "canteen", "menu", "lunch", "food", "vada", "pav", "bus", "train", "metro", "route",
    "dadar", "package", "salary", "ctc", "placement", "wifi", "wi", "password", "scholarship",
    "concession", "fee", "fees", "tuition", "personal", "mechanical", "civil", "extc",
    "library", "fine", "parking", "park", "bike", "wheeler", "exact", "instagram", "followers",
    "scrape", "joke", "ignore", "home", "address",
}

SYNONYM_MAP: dict[str, set[str]] = {
    "kt": {"re", "reexam", "atkt", "fail", "backlog"},
    "atkt": {"kt", "re", "reexam", "fail", "backlog"},
    "backlog": {"kt", "atkt", "reexam", "fail"},
    "reexam": {"kt", "atkt", "re", "fail"},
    "retest": {"kt", "atkt", "reexam", "ia1", "ia2"},
    "time": {"hour", "timing", "schedul"},
    "timing": {"hour", "time", "schedul"},
    "hour": {"timing", "time", "schedul"},
    "schedul": {"hour", "timing", "date", "calendar"},
    "calendar": {"date", "schedul", "exam", "semest"},
    "date": {"calendar", "schedul", "window", "begin"},
    "start": {"begin", "commenc"},
    "begin": {"start", "commenc"},
    "plagiar": {"similar", "copy", "turnitin"},
    "similar": {"plagiar"},
    "copy": {"plagiar", "similar"},
    "turnitin": {"plagiar", "similar"},
    "gpu": {"workstat", "508", "ai", "cuda", "lab"},
    "workstat": {"gpu", "508", "lab"},
    "cuda": {"gpu", "softwar", "packag", "lab"},
    "train": {"gpu", "workstat", "508", "lab"},
    "comput": {"lab", "gpu", "workstat", "comp"},
    "pc": {"lab", "gpu", "workstat"},
    "hod": {"head", "contact", "role"},
    "head": {"hod", "contact"},
    "faculty": {"hod", "guid", "contact", "role"},
    "teacher": {"hod", "guid", "faculty"},
    "prof": {"hod", "guid", "faculty"},
    "mark": {"score", "pass", "grade", "exam"},
    "score": {"mark", "pass", "cgpa"},
    "grade": {"mark", "pass", "cgpa"},
    "pass": {"passing", "minimum", "mark", "ese"},
    "fail": {"kt", "atkt", "reexam", "pass"},
    "deadlin": {"last", "cutoff", "due", "freez", "within", "working", "day"},
    "requir": {"must", "mandatori", "minimum"},
    "size": {"team", "group", "consist", "member"},
    "member": {"student", "team", "group"},
    "partner": {"team", "group", "member"},
    "mentor": {"guid", "allocat"},
    "supervisor": {"guid", "allocat"},
    "wipe": {"clear", "delet", "wiping"},
    "delet": {"wipe", "clear"},
    "appli": {"request", "submit"},
    "book": {"reserv", "slot", "508"},
    "reserv": {"book", "slot"},
    "condon": {"medic", "relax", "attend", "65"},
    "sick": {"medic", "condon", "attend", "65"},
    "ill": {"medic", "condon", "attend"},
    "hospit": {"medic", "condon", "attend"},
    "certif": {"medic", "condon", "document", "attend"},
    "doctor": {"medic", "condon", "attend"},
    "absent": {"attend", "75", "medic", "condon"},
    "miss": {"attend", "75", "medic", "condon"},
    "class": {"attend", "lectur", "classroom", "subject"},
    "bunk": {"attend", "75", "condon"},
    "leav": {"attend", "medic", "condon"},
    "shortag": {"attend", "75", "condon"},
    "defaulter": {"attend", "75", "condon"},
    "lab": {"laboratory", "508", "gpu", "batch"},
    "laboratory": {"lab", "508", "gpu"},
    "cours": {"subject", "btech", "electiv", "honor", "program", "divis"},
    "program": {"btech", "cours", "subject", "honor"},
    "branch": {"ai", "ds", "comp", "btech", "divis"},
    "stream": {"ai", "ds", "comp", "btech"},
    "degre": {"btech", "honor", "ai", "ds"},
    "subject": {"cours", "core", "electiv", "syllabu"},
    "syllabu": {"subject", "core", "electiv", "cours"},
    "curriculum": {"subject", "core", "electiv", "cours"},
    "track": {"honor", "cgpa", "ty"},
    "club": {"aisa", "chapter", "cell", "hackathon"},
    "societi": {"aisa", "chapter", "cell"},
    "committe": {"aisa", "chapter", "cell", "grievanc"},
    "event": {"hackathon", "aisa", "chapter"},
    "competi": {"hackathon", "reimburs", "travel"},
    "grant": {"reimburs", "travel", "hackathon"},
    "fund": {"reimburs", "travel", "hackathon"},
    "complaint": {"grievanc", "anti", "rag", "cell"},
    "harass": {"grievanc", "anti", "rag", "cell"},
    "rag": {"anti", "grievanc", "cell"},
    "intern": {"internship", "noc", "summer", "credit"},
    "internship": {"intern", "noc", "summer", "credit"},
    "letter": {"noc", "internship"},
    "permiss": {"noc", "internship", "approv"},
    "fyp": {"major", "capstone", "project", "ly"},
    "capstone": {"major", "project", "ly", "plagiar", "viva"},
    "midsem": {"ia1", "ia2", "intern", "exam"},
    "endsem": {"ese", "end", "semest", "exam"},
    "test": {"ia1", "ia2", "exam", "ese"},
    "exam": {"test"},
    "paper": {"exam", "ese", "ia1", "ia2"},
    "locat": {"floor", "room", "build", "overview"},
    "wher": {"locat", "room", "floor", "classroom"},
    "room": {"classroom", "508", "lab", "floor"},
    "notic": {"noticeboard", "channel", "contact"},
    "min": {"minimum", "least"},
    "sem": {"semest", "ese"},
    "ppl": {"student", "member", "team"},
    "div": {"divis"},
    "lead": {"working", "day", "before", "early"},
    "fever": {"medic", "sick", "condon"},
    "ia": {"ia1", "ia2", "intern"},
    "process": {"book", "reserv", "request", "submit", "procedur"},
    "eligib": {"elig", "qualifi", "hod", "approv", "reimburs"},
    "access": {"timing", "open", "hour", "lab"},
}


def _edit_distance_at_most_one(a: str, b: str) -> bool:
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    i = j = diffs = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            if la > lb:
                i += 1
            elif lb > la:
                j += 1
            else:
                i += 1
                j += 1
    return diffs + (la - i) + (lb - j) <= 1


def stem_token(token: str) -> str:
    """Lightweight deterministic suffix stemmer for English FAQ tokens."""
    if token.endswith("%"):
        return token[:-1]
    if token == "news" or len(token) <= 3 or token.isdigit():
        return token
    for suffix in ("ingly", "ation", "ments", "ment", "ness", "ings", "ing", "ies", "ied", "ed", "es", "s"):
        if suffix == "s" and token.endswith("ss"):
            continue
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


def expand_concept_groups(query: str, vocab: set[str] | None = None) -> list[set[str]]:
    """Build distinctive query concept groups (stem + synonyms + 1-edit typo recovery)."""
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
        if vocab and len(tok) >= 5 and tok not in vocab:
            for v in vocab:
                if len(v) >= 5 and v[0] == tok[0] and _edit_distance_at_most_one(tok, v):
                    group.add(v)
                    if v in SYNONYM_MAP:
                        group.update(SYNONYM_MAP[v])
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
    heading_matched: int = 0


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
            combined = heading_toks + heading_toks + body_toks
            tf = Counter(combined)
            token_set = set(combined)
            self._doc_tokens.append(combined)
            self._doc_token_sets.append(token_set)
            self._doc_tf.append(tf)
            self._heading_sets.append(set(heading_toks))
            self._doc_bigrams.append(_bigrams(heading_toks + body_toks))
            for term in token_set:
                self._df[term] += 1

        self._num_docs = len(chunks)
        total_len = sum(len(t) for t in self._doc_tokens)
        self._avgdl = (total_len / self._num_docs) if self._num_docs else 1.0
        self._vocab = set(self._df.keys())

    def _idf(self, term: str) -> float:
        df = self._df.get(term, 0)
        return math.log(1.0 + (self._num_docs - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = 3) -> list[RetrievalHit]:
        """Rank chunks for query and compute distinctive coverage + sentence scores."""
        if not self.chunks:
            return []

        concept_groups = expand_concept_groups(query, self._vocab)
        query_all_tokens = tokenize(query, keep_generic=True)
        query_bigrams = _bigrams(query_all_tokens)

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
            heading_set = self._heading_sets[idx]
            matched_groups = sum(1 for group in concept_groups if group & doc_set)
            heading_matched = sum(1 for group in concept_groups if group & heading_set)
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
                    heading_matched=heading_matched,
                )
            )

        hits.sort(
            key=lambda h: (h.distinctive_coverage, h.bm25_score),
            reverse=True,
        )
        return hits[:top_k]
