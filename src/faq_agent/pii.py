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
    r"\b(?:PRN|Roll\s*(?:No\.?|Number)?|Seat\s*(?:No\.?|Number)?)\s*(?:is|:|#|-|\s)\s*(?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]{3,}\b",
    re.IGNORECASE,
)
_NAME_INTRO_RE = re.compile(
    r"\b(?:[Mm]y\s+name\s+is|[Ii]\s+am|[Ii]'m|[Tt]his\s+is)\s+([A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20}){0,2})\b"
)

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
        if any(part in _NON_NAME_WORDS for part in parts):
            return match.group(0)
        redactions.append(("name", _mask_preview(candidate)))
        full = match.group(0)
        if full.lower().startswith("my name is"):
            return "[REDACTED_NAME]"
        prefix_end = match.start(1) - match.start(0)
        return f"{full[:prefix_end]}[REDACTED_NAME]"

    sanitized = _NAME_INTRO_RE.sub(_replace_name, sanitized)
    return PIIRedactionResult(sanitized_text=sanitized, redactions=redactions)
