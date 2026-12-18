from html import unescape
from html.parser import HTMLParser
import re
from typing import Any, Iterable

from app.services.matching.config import MAX_BM25_TEXT_CHARS, MAX_SEMANTIC_TEXT_CHARS

_BLOCK_TAGS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "td",
        "th",
        "tr",
        "ul",
    }
)
_IGNORED_TAGS = frozenset({"script", "style", "noscript", "svg"})

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s\-.]?)?(?:\(?\d{2,4}\)?[\s\-.]?)\d{3,4}[\s\-.]?\d{3,4}"
)
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


class _HTMLTextExtractor(HTMLParser):
    """Lightweight stdlib HTML-to-plain-text extractor preserving section line breaks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in _IGNORED_TAGS:
            self._ignored_depth += 1
            return
        if self._ignored_depth == 0 and tag_lower in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in _IGNORED_TAGS:
            if self._ignored_depth > 0:
                self._ignored_depth -= 1
            return
        if self._ignored_depth == 0 and tag_lower in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._ignored_depth == 0 and data:
            self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def clean_job_text(raw_text: str | None) -> str:
    """
    Strip HTML tags, unescape entities, and normalize whitespace while keeping
    line boundaries intact so requirement/preference sections remain parseable.
    """
    if not raw_text:
        return ""
    text = unescape(raw_text)
    if "<" in text and ">" in text:
        parser = _HTMLTextExtractor()
        try:
            parser.feed(text)
            parser.close()
            text = parser.get_text()
        except Exception:
            # Fallback regex tag strip if HTML is severely malformed
            text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    lines: list[str] = []
    for raw_line in text.splitlines():
        normalized_line = re.sub(r"[ \t\f\v]+", " ", raw_line).strip()
        if normalized_line:
            lines.append(normalized_line)
    return "\n".join(lines)


def _truncate_cleanly(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars].rsplit(" ", 1)[0].strip()
    return truncated if truncated else text[:max_chars]


def build_job_bm25_text(
    *,
    title: str | None,
    company: str | None,
    location: str | None,
    employment_type: str | None,
    experience_level: str | None,
    required_skills: Iterable[str],
    preferred_skills: Iterable[str],
    cleaned_description: str,
) -> str:
    """Construct clean, bounded text for BM25 keyword indexing of a job."""
    parts: list[str] = []
    if title:
        parts.append(title.strip())
    meta_tokens = [
        item.strip()
        for item in (company, location, employment_type, experience_level)
        if item and item.strip()
    ]
    if meta_tokens:
        parts.append(" | ".join(meta_tokens))
    req_list = [s.strip() for s in required_skills if s and s.strip()]
    if req_list:
        parts.append("Required skills: " + ", ".join(req_list))
    pref_list = [s.strip() for s in preferred_skills if s and s.strip()]
    if pref_list:
        parts.append("Preferred skills: " + ", ".join(pref_list))
    if cleaned_description:
        parts.append(cleaned_description)
    combined = "\n".join(parts).strip()
    return _truncate_cleanly(combined, MAX_BM25_TEXT_CHARS)


def build_job_semantic_text(
    *,
    title: str | None,
    employment_type: str | None,
    experience_level: str | None,
    required_skills: Iterable[str],
    preferred_skills: Iterable[str],
    cleaned_description: str,
) -> str:
    """
    Construct a concise high-signal representation for MiniLM (~256 tokens).
    Places job title, seniority, and explicit skills first so boilerplate
    does not crowd out core role requirements.
    """
    parts: list[str] = []
    if title:
        parts.append(f"Role: {title.strip()}")
    if experience_level or employment_type:
        role_meta = ", ".join(
            part.strip()
            for part in (experience_level, employment_type)
            if part and part.strip()
        )
        if role_meta:
            parts.append(f"Type: {role_meta}")
    req_list = [s.strip() for s in required_skills if s and s.strip()]
    if req_list:
        parts.append("Required skills: " + ", ".join(req_list))
    pref_list = [s.strip() for s in preferred_skills if s and s.strip()]
    if pref_list:
        parts.append("Preferred skills: " + ", ".join(pref_list))
    if cleaned_description:
        parts.append("Details: " + cleaned_description)
    combined = "\n".join(parts).strip()
    return _truncate_cleanly(combined, MAX_SEMANTIC_TEXT_CHARS)


def _strip_pii(text: str) -> str:
    """Remove email addresses, phone numbers, and URLs before semantic/BM25 use."""
    cleaned = _EMAIL_RE.sub(" ", text)
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = _PHONE_RE.sub(" ", cleaned)
    return re.sub(r"[ \t\f\v]+", " ", cleaned).strip()


def build_resume_semantic_text(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
    canonical_skills: Iterable[str] = (),
) -> str:
    """
    Build a concise, PII-stripped career profile text for semantic and BM25 matching.
    Structured sections are prioritized; falls back to stripped extracted_text when sparse.
    """
    parts: list[str] = []
    skill_list = [s.strip() for s in canonical_skills if s and s.strip()]
    if skill_list:
        parts.append("Technical skills: " + ", ".join(skill_list))

    if isinstance(structured_analysis, dict):
        summary = structured_analysis.get("professional_summary")
        if isinstance(summary, str) and summary.strip():
            parts.append("Summary: " + _strip_pii(summary))

        for key, label in (
            ("work_experience", "Experience"),
            ("projects", "Projects"),
            ("education", "Education"),
            ("certifications", "Certifications"),
            ("soft_skills", "Soft skills"),
        ):
            values = structured_analysis.get(key)
            if isinstance(values, list) and values:
                cleaned_items = [
                    _strip_pii(str(item))
                    for item in values[:8]
                    if isinstance(item, str) and item.strip()
                ]
                if cleaned_items:
                    parts.append(f"{label}: " + "; ".join(cleaned_items))

    combined = "\n".join(parts).strip()

    # If structured analysis is sparse or empty, include sanitized raw resume lines
    if extracted_text and len(combined) < 400:
        sanitized_lines: list[str] = []
        for raw_line in extracted_text.splitlines():
            line = _strip_pii(raw_line)
            if line:
                sanitized_lines.append(line)
        fallback_body = " ".join(sanitized_lines)
        if fallback_body:
            combined = f"{combined}\n{fallback_body}".strip() if combined else fallback_body

    return _truncate_cleanly(combined, MAX_SEMANTIC_TEXT_CHARS)


def build_resume_bm25_query(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
    canonical_skills: Iterable[str] = (),
) -> str:
    """Build a PII-stripped keyword query string from the candidate's resume."""
    return build_resume_semantic_text(
        extracted_text=extracted_text,
        structured_analysis=structured_analysis,
        canonical_skills=canonical_skills,
    )
