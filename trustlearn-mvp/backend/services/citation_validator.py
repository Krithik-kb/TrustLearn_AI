"""Deterministic citation existence and URL validation helpers for PS-2 verification."""

import ipaddress
import re
from typing import List
from urllib.parse import urlparse

from backend.schemas.verification import EvidenceItem

_URL_PATTERN = re.compile(r"\b(?:https?|ftp|javascript):[^\s<>\"')]+", re.IGNORECASE)
_EXPLICIT_CITATION_PATTERN = re.compile(
    r"\b(?:according to|cited in|source:|reference:)\s+([A-Z][A-Za-z0-9 .&'-]{2,40})",
    re.IGNORECASE,
)


def _is_unsafe_or_local_url(raw_url: str) -> bool:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        return True
    host = (parsed.hostname or "").strip().lower()
    if not host or host in {"localhost", "127.0.0.1", "::1"} or host.endswith((".local", ".internal")):
        return True
    try:
        ip_obj = ipaddress.ip_address(host)
        return bool(ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved)
    except ValueError:
        return False


def inspect_claim_citations(
    claim_text: str,
    predicted_label: str,
    evidence_items: List[EvidenceItem],
) -> List[str]:
    """Check inline URLs and explicit citations for validity and grounding in retrieved evidence."""
    issues: List[str] = []

    inline_urls = _URL_PATTERN.findall(claim_text or "")
    for url in inline_urls:
        if _is_unsafe_or_local_url(url):
            issues.append(f"Invalid or unsafe inline citation URL detected: '{url}'.")
        elif evidence_items:
            matched = any(
                ev.source_url and urlparse(ev.source_url).netloc.lower() == urlparse(url).netloc.lower()
                for ev in evidence_items
            )
            if not matched:
                issues.append(
                    f"Inline citation URL '{url}' is not corroborated by any retrieved corpus source."
                )
        else:
            issues.append(f"Inline citation URL '{url}' could not be verified against the evidence corpus.")

    explicit_refs = _EXPLICIT_CITATION_PATTERN.findall(claim_text or "")
    for ref in explicit_refs:
        ref_clean = ref.strip().rstrip(".,;:")
        if predicted_label == "CONTRADICTED":
            issues.append(
                f"Potential fabricated citation: claim cites '{ref_clean}' but contradicts verified evidence."
            )
        elif predicted_label == "INSUFFICIENT_EVIDENCE":
            issues.append(
                f"Ungrounded citation '{ref_clean}': no matching supporting source was found in the corpus."
            )

    return issues
