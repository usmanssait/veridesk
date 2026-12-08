"""Offline grounded Campus FAQ Agent for KJSIT Department of IT."""

from .agent import AgentResponse, CampusFAQAgent, Citation
from .approval import (
    DraftItem,
    approve_draft,
    create_draft,
    list_drafts,
    read_published,
    reject_draft,
)
from .documents import DocumentChunk, load_documents
from .pii import PIIRedactionResult, redact_pii

__version__ = "0.1.0"

__all__ = [
    "AgentResponse",
    "CampusFAQAgent",
    "Citation",
    "DocumentChunk",
    "DraftItem",
    "PIIRedactionResult",
    "approve_draft",
    "create_draft",
    "list_drafts",
    "load_documents",
    "read_published",
    "redact_pii",
    "reject_draft",
]
