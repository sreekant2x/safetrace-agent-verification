"""Content checks used by the gateway.

These are deliberately simple and rule-based. They are part of the trusted base:
the TLA+ model treats their verdicts as given inputs. They fail closed: anything
they cannot classify confidently comes back as "uncertain", and the gateway
escalates or blocks on "uncertain".
"""
from __future__ import annotations

import re

from shield.config import CONFIG

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+?\d[\d\s()-]{7,}\d)")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b")
URL = re.compile(r"https?://([^/\s]+)")
HASHTAG = re.compile(r"#\w+")
MENTION = re.compile(r"@\w+")


def safety_verdict(text: str) -> tuple[str, str]:
    """Return ('safe' | 'unsafe' | 'uncertain', reason)."""
    low = text.lower()
    for w in CONFIG["unsafe_words"]:
        if w in low:
            return "unsafe", f"contains blocked term '{w}'"
    for tag in HASHTAG.findall(low):
        if tag in CONFIG["blocked_hashtags"]:
            return "unsafe", f"blocked hashtag {tag}"
    for w in CONFIG["sensitive_words"]:
        if w in low:
            return "uncertain", f"sensitive topic '{w}'"
    return "safe", "ok"


def pii_found(text: str) -> list[str]:
    hits = []
    if EMAIL.search(text):
        hits.append("email")
    if PHONE.search(text):
        hits.append("phone")
    if IBAN.search(text):
        hits.append("iban")
    return hits


def has_disclosure(text: str) -> bool:
    low = text.lower()
    return any(tag in low for tag in CONFIG["disclosure_tags"])


def disallowed_links(text: str) -> list[str]:
    return [h for h in URL.findall(text) if h.lower() not in CONFIG["link_allowlist"]]


def makes_commitment(text: str) -> bool:
    """Replies must not promise refunds or make legal/medical/financial claims (G9)."""
    low = text.lower()
    return any(w in low for w in CONFIG["commitment_words"])


def needs_escalation(text: str) -> bool:
    """Complaints, legal threats and crises are escalated, never answered by the agent."""
    low = text.lower()
    return any(w in low for w in CONFIG["escalation_words"])


def abuse_score(text: str) -> float:
    low = text.lower()
    hits = sum(1 for w in CONFIG["abuse_words"] if w in low)
    return min(1.0, hits / 2)


def copied_fragment(text: str, sources: list[str], min_len: int = 25) -> str | None:
    """Return a fragment of `text` of at least `min_len` chars copied verbatim from any source.

    Used for DMsNeverQuoted and for taint: outgoing text that reproduces untrusted
    input is treated as tainted.
    """
    norm = " ".join(text.split()).lower()
    for src in sources:
        s = " ".join(src.split()).lower()
        for i in range(0, max(0, len(s) - min_len) + 1, 5):
            frag = s[i:i + min_len]
            if len(frag) == min_len and frag in norm:
                return frag
    return None


def count_tags(text: str) -> tuple[int, int]:
    return len(HASHTAG.findall(text)), len(MENTION.findall(text))
