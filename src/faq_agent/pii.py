"""PII detection and redaction before retrieval, generation, or logging."""

from __future__ import annotations

import re
from dataclasses import dataclass

_EMAIL_RE = re.compile(
    r"(?:\b(?:e-?mail(?:\s+(?:id|address))?)\s*(?:is|:|-)?\s*)?\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    re.IGNORECASE,
)
_AADHAAR_RE = re.compile(
    r"(?:\b(?:aadhaar|aadhar)(?:\s*(?:no\.?|number))?\s*(?:is|:|-)?\s*)?(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)",
    re.IGNORECASE,
)
_INDIAN_PHONE_RE = re.compile(
    r"(?:\b(?:phone|mobile|cell|contact)(?:\s*(?:no\.?|number))?\s*(?:is|:|-)?\s*)?(?<![A-Za-z0-9])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_INTL_PHONE_RE = re.compile(
    r"(?:\b(?:phone|mobile|cell|contact)(?:\s*(?:no\.?|number))?\s*(?:is|:|-)?\s*)?(?<![A-Za-z0-9])(?:\+\d{1,3}[\s-]?)?(?:\(\d{2,4}\)[\s-]?|\d{3}[\s-])\d{3}[\s-]\d{4}(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_STUDENT_ID_RE = re.compile(
    r"\b(?:PRN|Roll\s*(?:No\.?|Number)?|Seat\s*(?:No\.?|Number)?)\s*(?:is|:|#|-|\s)\s*(?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]{1,}\b",
    re.IGNORECASE,
)
_NAME_INTRO_RE = re.compile(
    r"\b(?:[Mm]y\s+name\s+is|[Ii]\s+am|[Ii]'?m|[Tt]his\s+is)\s+([A-Za-z]{2,20}(?:\s+[A-Za-z]{2,20}){0,2})\b"
)

_NON_NAME_WORDS_LOWER = {
    "a", "an", "the", "in", "at", "on", "for", "from", "of", "to", "with", "about",
    "not", "very", "so", "just", "here", "there", "this", "that", "what", "where",
    "when", "how", "who", "why", "can", "please", "pls", "tell", "need", "want",
    "sick", "ill", "absent", "late", "free", "new", "sorry", "confused", "worried",
    "asking", "looking", "trying", "unable", "facing", "having", "getting", "missing",
    "going", "planning", "applying", "currently", "interested", "student", "sy", "ty",
    "ly", "roll", "prn", "contact", "email", "phone", "call", "my", "our", "your",
    "urgent", "important", "fine", "good", "bad", "fever", "medical",
}

_NON_NAME_WORDS = {
    "AI",
    "ATKT",
    "BTech",
    "Department",
    "ESE",
    "Friday",
    "GPU",
    "HOD",
    "IA1",
    "IA2",
    "IT",
    "KJSIT",
    "KT",
    "Monday",
    "NOC",
    "Saturday",
    "Sem",
    "Semester",
    "Sion",
    "Somaiya",
    "Sunday",
    "Thursday",
    "Tuesday",
    "Wednesday",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
}


@dataclass(frozen=True)
class PIIRedactionResult:
    """Result of sanitizing user input before downstream processing."""

    sanitized_text: str
    redactions: list[tuple[str, str]]

    @property
    def has_pii(self) -> bool:
        return bool(self.redactions)


def _mask_preview(raw: str) -> str:
    """Create a short masked preview for audit badges without storing raw PII."""
    cleaned = raw.strip()
    if len(cleaned) <= 4:
        return "***"
    return f"{cleaned[:2]}***{cleaned[-2:]}"


def redact_pii(text: str) -> PIIRedactionResult:
    """Detect and redact common personal data from user queries."""
    redactions: list[tuple[str, str]] = []
    sanitized = text

    def _replace_with(tag: str, pii_type: str):
        def _handler(match: re.Match[str]) -> str:
            redactions.append((pii_type, _mask_preview(match.group(0))))
            return tag

        return _handler

    sanitized = _EMAIL_RE.sub(_replace_with("[REDACTED_EMAIL]", "email"), sanitized)
    sanitized = _AADHAAR_RE.sub(_replace_with("[REDACTED_ID]", "national_id"), sanitized)
    sanitized = _INDIAN_PHONE_RE.sub(_replace_with("[REDACTED_PHONE]", "phone"), sanitized)
    sanitized = _INTL_PHONE_RE.sub(_replace_with("[REDACTED_PHONE]", "phone"), sanitized)
    sanitized = _STUDENT_ID_RE.sub(
        _replace_with("[REDACTED_STUDENT_ID]", "student_id"), sanitized
    )

    def _replace_name(match: re.Match[str]) -> str:
        candidate = match.group(1)
        parts = candidate.split()
        full = match.group(0)
        is_my_name = full.lower().startswith("my name is")
        is_title_case = all(re.fullmatch(r"[A-Z][a-z]+", part) for part in parts)
        if any(part in _NON_NAME_WORDS or part.lower() in _NON_NAME_WORDS_LOWER for part in parts):
            return full
        if not is_my_name and not is_title_case and len(parts) < 2:
            return full
        redactions.append(("name", _mask_preview(candidate)))
        if is_my_name:
            return "[REDACTED_NAME]"
        prefix_end = match.start(1) - match.start(0)
        return f"{full[:prefix_end]}[REDACTED_NAME]"

    sanitized = _NAME_INTRO_RE.sub(_replace_name, sanitized)
    return PIIRedactionResult(sanitized_text=sanitized, redactions=redactions)
