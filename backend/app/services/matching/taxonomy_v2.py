"""
ESCO v1.2.1 & O*NET(R) Grounded Canonical Skill Taxonomy & Evidence Extractor (v2.0).

Design principles:
- Zero fabricated ESCO URIs: only validated ESCO v1.2.1 URIs are stored; tools absent
  from ESCO carry `esco_uri = None`.
- Strict non-equivalence: longer/composite aliases shadow shorter substrings via span
  reservation so "React Native" never emits "React", "JavaScript" never emits "Java",
  "PostgreSQL" never emits "SQL", and "C++" / "C#" never emit "C".
- Evidence preservation: every extracted skill keeps source snippet, matched surface text,
  requirement level ("required" | "preferred" | "mentioned"), and taxonomy category.
- Restraint on body prose: technologies mentioned in company intro/benefits/boilerplate
  sections or uncued body prose stay "mentioned", never falsely promoted to mandatory.
"""

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Any, Iterable, Literal

TAXONOMY_DATA_PATH = Path(__file__).resolve().parent / "data" / "esco_onet_taxonomy_v2.json"

SkillCategory = Literal[
    "programming_language",
    "framework_library",
    "tool_technology",
    "platform_database",
    "occupational_competency",
]
RequirementLevel = Literal["required", "preferred", "mentioned"]
EvidenceSource = Literal[
    "structured_field",
    "required_section",
    "preferred_section",
    "contextual_requirement_cue",
    "contextual_preference_cue",
    "resume_structured",
    "resume_text",
    "body_mention",
]


@dataclass(frozen=True)
class SkillDefinition:
    """Canonical skill entry in the ESCO/O*NET-grounded v2 taxonomy."""

    canonical_name: str
    category: SkillCategory
    aliases: tuple[str, ...]
    prose_safe: bool
    prose_excluded_aliases: tuple[str, ...]
    esco_uri: str | None


@dataclass(frozen=True)
class SkillEvidence:
    """Factual provenance record linking an extracted canonical skill to text evidence."""

    canonical_name: str
    category: SkillCategory
    matched_text: str
    requirement_level: RequirementLevel
    evidence_source: EvidenceSource
    evidence_snippet: str
    esco_uri: str | None = None


@dataclass(frozen=True)
class JobSkillProfileV2:
    """Structured v2 job skill extraction profile compatible with JM-1/JM-3 contracts."""

    required_skills: list[str]
    preferred_skills: list[str]
    mentioned_skills: list[str]
    required_skills_source: Literal["structured_field", "description_extracted", "none"]
    evidence: tuple[SkillEvidence, ...]
    skills_by_category: dict[str, list[str]]


@lru_cache(maxsize=1)
def load_taxonomy_v2_data() -> dict[str, Any]:
    """Load and cache the curated ESCO v1.2.1 & O*NET(R) taxonomy specification."""
    return json.loads(TAXONOMY_DATA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _compiled_taxonomy() -> tuple[
    dict[str, SkillDefinition],
    dict[str, SkillDefinition],
    list[tuple[str, SkillDefinition, re.Pattern[str]]],
]:
    payload = load_taxonomy_v2_data()
    by_canonical_lower: dict[str, SkillDefinition] = {}
    alias_to_def: dict[str, SkillDefinition] = {}
    prose_matchers: list[tuple[str, SkillDefinition, re.Pattern[str]]] = []

    raw_patterns: list[tuple[str, SkillDefinition]] = []
    for entry in payload["skills"]:
        skill_def = SkillDefinition(
            canonical_name=entry["canonical_name"],
            category=entry["category"],
            aliases=tuple(entry["aliases"]),
            prose_safe=bool(entry.get("prose_safe", True)),
            prose_excluded_aliases=tuple(a.lower() for a in entry.get("prose_excluded_aliases", [])),
            esco_uri=entry.get("esco_uri"),
        )
        by_canonical_lower[skill_def.canonical_name.lower()] = skill_def
        for alias in skill_def.aliases:
            alias_l = alias.lower()
            alias_to_def[alias_l] = skill_def
            if skill_def.prose_safe and alias_l not in skill_def.prose_excluded_aliases:
                raw_patterns.append((alias, skill_def))

    # Longest aliases first so multi-word skills ("React Native", "Spring Boot", "SQL Server")
    # reserve their span before shorter prefixes ("React", "SQL") can match inside them.
    raw_patterns.sort(key=lambda item: (-len(item[0]), item[0].lower()))
    for alias, skill_def in raw_patterns:
        escaped = re.escape(alias)
        pattern = re.compile(
            rf"(?<![A-Za-z0-9_+#]){escaped}(?![A-Za-z0-9_+#]|\.[A-Za-z0-9_])",
            re.IGNORECASE,
        )
        prose_matchers.append((alias.lower(), skill_def, pattern))

    return by_canonical_lower, alias_to_def, prose_matchers


# Contextual short-token matchers for Go, R, and C in unambiguous programming contexts
_CONTEXTUAL_GO_RE = re.compile(
    r"(?:(?<=,\s)|(?<=/)|(?<=:\s)|(?<=\bor\s)|(?<=\band\s)|(?<=\bin\s)|(?<=\bwith\s)|^)"
    r"\bGo\b(?=\s*(?:,|/|\bor\b|\band\b|;|\)|$))"
)
_CONTEXTUAL_R_RE = re.compile(
    r"(?:(?<=Python,\s)|(?<=Python/\s)|(?<=Python/)|(?<=SQL,\s)|(?<=Python\sor\s)|(?<=Python\sand\s))"
    r"\bR\b(?![A-Za-z0-9_+#.])"
    r"|\bR\b(?=\s*(?:,|/|\bor\b|\band\b)\s*(?:Python|SQL|SAS|Julia|Scala)\b)"
)
_CONTEXTUAL_C_RE = re.compile(
    r"\bC\b(?=\s*(?:/\s*C\+\+|,\s*C\+\+|\band\s+C\+\+|\bor\s+C\+\+))"
    r"|(?<=\bembedded\s)\bC\b(?![+#.])"
)
_CONTEXTUAL_APEX_RE = re.compile(r"\bApex\b")
_SALESFORCE_CONTEXT_RE = re.compile(
    r"\b(?:salesforce|sfdc|soql|sosl|lwc|lightning\s+web\s+components|visualforce|force\.com)\b",
    re.IGNORECASE,
)


def _norm_apostrophes(text: str) -> str:
    return text.replace("\u2019", "'").replace("\u2018", "'")


def _clean_heading_candidate(raw_line: str, *, strip_trailing_req_paren: bool = False) -> str:
    """Normalize apostrophes, decorative emojis/markdown symbols, and trailing colons on headings."""
    cleaned = _norm_apostrophes(raw_line).strip()
    cleaned = cleaned.strip("#*_•- \t\r\n")
    # Remove decorative symbols/emojis while preserving letters, digits, spaces, &, /, ,, -, ', (, )
    cleaned = re.sub(r"[^\w\s&/,'().-]", " ", cleaned)
    if strip_trailing_req_paren:
        cleaned = re.sub(
            r"\(\s*(?:non[\s-]?negotiable|required|essential|mandatory|must[\s-]?have)\s*\)\s*$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" \t\r\n:.-?!#*_")
    return cleaned


_REQUIRED_HEADING_RE = re.compile(
    r"^(?:"
    r"required(?:\s+(?:skills?|qualifications?|experience|expertise|competencies|profile))?|essential(?:\s+(?:skills?|qualifications?|experience))?|"
    r"requirements?(?:\s*(?:&|and|/|,)\s*(?:skills?|qualifications?|experience|expectations))?|"
    r"must[\s-]+have(?:s)?(?:\s+skills?)?|minimum\s+(?:qualifications?|requirements?|skills?)|"
    r"(?:what\s+(?:you(?:'ll|\s+will)?\s+(?:need(?:\s+to\s+(?:succeed|thrive|excel))?|bring)|you\s+bring|(?:we(?:'re|\s+are)|are\s+we)\s+looking\s+for(?:\s+in\s+(?:you|a\s+candidate))?))|"
    r"we(?:'d|\s+would)\s+love\s+to\s+(?:meet|hear\s+from)\s+you(?:\s+if)?|"
    r"who\s+(?:you\s+are|we(?:'re|\s+are)\s+looking\s+for)|(?:about|ideal)\s+(?:you|candidate)|your\s+(?:profile|skills|background|experience)|"
    r"(?:(?:technical|key|core|essential|hard|tech|minimum|selection)\s+)?"
    r"(?:skills?(?:\s+set)?|qualifications?|competencies|expertise|criteria|skill\s+set\s+requirement)"
    r"(?:\s*(?:,|&|and|/)\s*(?:skills?(?:\s+set)?|knowledge|experience|qualifications?|abilities|skill\s+set\s+requirement|requirement))*|"
    r"knowledge,\s*skills,?\s*(?:and/or|and|&)\s*abilities(?:\s+required)?|"
    r"(?:required\s+)?tech(?:nical)?\s+(?:stack|skill\s*sets?)|"
    r"skills\s+required"
    r")$",
    re.IGNORECASE,
)

_PREFERRED_HEADING_RE = re.compile(
    r"^(?:"
    r"preferred(?:\s+(?:skills?|qualifications?|experience))?|"
    r"nice[\s-]+to[\s-]+have(?:s)?|"
    r"(?:added\s+)?bonus(?:\s+(?:skills?|points))?|"
    r"it\s+(?:will\s+be|is)\s+(?:an\s+added\s+|a\s+)bonus\s+if\s+you\s+have|"
    r"good[\s-]+to[\s-]+have|plus(?:es)?|huge\s+plus(?:es)?|"
    r"desir(?:ed|able)(?:\s+(?:skills?|qualifications?))?|optional\s+skills?|"
    r"what\s+sets\s+you\s+apart"
    r")$",
    re.IGNORECASE,
)

_BOILERPLATE_HEADING_RE = re.compile(
    r"^(?:"
    r"about\s+us|about\s+the\s+company|company\s+overview|who\s+we\s+are|"
    r"benefits(?:\s*(?:&|and)\s*perks)?|perks|compensation(?:\s+structure)?|"
    r"salary(?:\s*(?:&|and)\s*benefits)?|what\s+we\s+offer|how\s+we\s+work|"
    r"(?:interview|hiring|application)\s+process|how\s+to\s+apply|eeo\s+statement|"
    r"equal\s+(?:opportunity|employment)(?:\s+employer)?|our\s+(?:culture|mission|values)|"
    r"start\s+timeline(?:\s*(?:&|and)\s*availability)?|why\s+join\s+us"
    r")$",
    re.IGNORECASE,
)

_INTRO_BODY_HEADING_RE = re.compile(
    r"^(?:"
    r"about\s+(?:the\s+role|the\s+team|the\s+position)|the\s+role|role\s+(?:overview|summary)|"
    r"(?:job|role|position)\s+(?:description|overview|summary)|description|overview|summary|"
    r"how\s+we\s+work(?:\s*\([^)]*\))?|our\s+tech(?:nical)?\s+stack|tools\s+we\s+use|"
    r"stack\s+overview|you\s+will\s+work\s+with"
    r")$",
    re.IGNORECASE,
)

_RESPONSIBILITIES_HEADING_RE = re.compile(
    r"^(?:"
    r"(?:key\s+|core\s+|main\s+|role\s+|your\s+)?responsibilities|tasks|duties|your\s+mission|"
    r"what\s+you(?:'ll|\s+will)\s+(?:do|work\s+on|own|be\s+doing)|"
    r"in\s+this\s+role,?\s+you\s+will|day[\s-]+to[\s-]+day|what\s+success\s+looks\s+like"
    r")$",
    re.IGNORECASE,
)

_INLINE_PREF_PREFIX_RE = re.compile(
    r"^(?:preferred(?:\s+skills)?|nice[\s-]+to[\s-]+have|bonus(?:\s+skills)?|"
    r"good[\s-]+to[\s-]+have|plus|optional)\s*:\s*(.+)$",
    re.IGNORECASE,
)
_INLINE_REQ_PREFIX_RE = re.compile(
    r"^(?:required(?:\s+skills)?|must[\s-]+have|requirements|tech(?:nical)?\s+stack|skills?)\s*:\s*(.+)$",
    re.IGNORECASE,
)

_TRAILING_PLUS_CUE_RE = re.compile(
    r"(?:\b(?:is|are|would\s+be)\s+(?:a\s+plus|an?\s+(?:added\s+)?bonus|an?\s+asset|preferred|desirable|helpful|optional)\b"
    r"|\b(?:is\s+)?an?\s+asset\b"
    r"|\bnice\s+to\s+have\b"
    r"|\(\s*with\s+.+?\b(?:a\s+plus|preferred|bonus)\s*\))",
    re.IGNORECASE,
)

_PARENTHETICAL_PLUS_SPLIT_RE = re.compile(
    r"\(\s*(?:with\s+)?([^()]*?\b(?:a\s+plus|preferred|bonus|nice\s+to\s+have|optional|an\s+asset)\b[^()]*?)\)",
    re.IGNORECASE,
)

_CONTEXTUAL_REQ_LINE_RE = re.compile(
    r"\b(?:"
    r"must\s+have|required|proficiency\s+in|proficient\s+(?:in|with)|"
    r"hands[\s-]on\s+(?:experience|expertise)?|strong\s+(?:knowledge|background|experience|command|expertise|proficiency)\s+(?:of|in|with)|"
    r"proven\s+(?:experience|track\s+record)\s+(?:in|with|building)|solid\s+(?:programming\s+|technical\s+)?(?:skills|experience|foundation)\s+(?:in|with)|"
    r"working\s+knowledge\s+of|deep\s+(?:understanding|expertise|knowledge)\s+of|expertise\s+in|"
    r"\d+\+?\s+years\s+(?:of\s+)?experience\s+(?:with|in)"
    r")\b",
    re.IGNORECASE,
)
_STRONG_INTRO_REQ_CUE_RE = re.compile(
    r"\b(?:"
    r"must\s+have|required\s+(?:skills?|experience|proficiency)|minimum\s+\d+\+?\s+years|"
    r"proficiency\s+in|proficient\s+(?:in|with)|"
    r"hands[\s-]on\s+(?:experience|expertise)\s+(?:with|in)|"
    r"strong\s+(?:expertise|proficiency|command|background|experience)\s+(?:in|with|of)|"
    r"proven\s+(?:experience|track\s+record)\s+(?:in|with|building)|"
    r"solid\s+(?:programming\s+|technical\s+)?(?:skills|experience|foundation)\s+(?:in|with)|"
    r"deep\s+(?:understanding|expertise)\s+of|"
    r"\d+\+?\s+years\s+(?:of\s+)?(?:hands[\s-]on\s+|practical\s+|relevant\s+|professional\s+)?experience\s+(?:with|in)"
    r")\b",
    re.IGNORECASE,
)
_COMPANY_BOAST_PREFIX_RE = re.compile(
    r"^(?:we|our\s+(?:team|company|platform|engineering|organization))\b",
    re.IGNORECASE,
)


def get_taxonomy_metadata() -> dict[str, Any]:
    """Return version, ESCO/O*NET attribution metadata, and category counts."""
    payload = load_taxonomy_v2_data()
    return {
        "version": payload["version"],
        "sources": payload["sources"],
        "skill_count": len(payload["skills"]),
        "categories": payload["skill_categories"],
        "non_equivalent_pairs_count": len(payload["non_equivalent_pairs"]),
    }


def get_skill_definition(canonical_or_alias: str | None) -> SkillDefinition | None:
    """Look up a canonical SkillDefinition by exact canonical name or alias."""
    if not canonical_or_alias:
        return None
    cleaned = re.sub(r"\s+", " ", canonical_or_alias).strip(" \t\r\n,;•-")
    if not cleaned:
        return None
    key = cleaned.lower()
    by_canonical, alias_to_def, _ = _compiled_taxonomy()
    return by_canonical.get(key) or alias_to_def.get(key)


_SPACED_PLUS_RE = re.compile(r"\b([Cc])\s+\+\+")
_SPACED_SHARP_RE = re.compile(r"\b([CcFf])\s+#")
_SPACED_HYPHEN_TECH_RE = re.compile(
    r"\b(full|front|back|end|cross|multi|ci|cd)\s*-\s*(stack|end|to|platform|cloud|cd)\b",
    re.IGNORECASE,
)
_SPACED_CICD_RE = re.compile(r"\bci\s*/\s*cd\b", re.IGNORECASE)
_SPACED_JS_DOT_RE = re.compile(
    r"\b(node|next|vue|react|nuxt|express|three)\s*\.\s*(js)\b",
    re.IGNORECASE,
)
_SPACED_NET_DOT_RE = re.compile(r"(?<!\w)(?:(asp)\s*)?\.\s*(net)\b", re.IGNORECASE)


def _normalize_spaced_tech_tokens(text: str) -> str:
    """Collapse OCR/PDF-extracted spaces around tech punctuation without changing normal words."""
    if not text:
        return text
    cleaned = _SPACED_PLUS_RE.sub(r"\1++", text)
    cleaned = _SPACED_SHARP_RE.sub(r"\1#", cleaned)
    cleaned = _SPACED_CICD_RE.sub("CI/CD", cleaned)
    cleaned = _SPACED_HYPHEN_TECH_RE.sub(r"\1-\2", cleaned)
    cleaned = _SPACED_JS_DOT_RE.sub(r"\1.\2", cleaned)
    cleaned = _SPACED_NET_DOT_RE.sub(
        lambda m: f"{m.group(1)}.{m.group(2)}" if m.group(1) else f".{m.group(2)}",
        cleaned,
    )
    return cleaned


def normalize_skill_name_v2(raw_skill: str | None) -> str:
    """Normalize a skill via the ESCO/O*NET v2 taxonomy while preserving unknown custom skills cleanly."""
    if not raw_skill:
        return ""
    cleaned = _normalize_spaced_tech_tokens(
        re.sub(r"\s+", " ", raw_skill).strip(" \t\r\n,;•-")
    )
    if not cleaned:
        return ""
    skill_def = get_skill_definition(cleaned)
    if skill_def is not None:
        return skill_def.canonical_name
    return cleaned


def get_related_resume_skills(
    missing_required: Iterable[str],
    resume_skills: Iterable[str],
) -> list[dict[str, str]]:
    """
    Identify advisory related skills present on the resume for missing required skills.
    NEVER grants exact-match credit toward required skill coverage or scores.
    """
    related_map: dict[str, list[str]] = load_taxonomy_v2_data().get("related_skills", {})
    normalized_resume = normalize_skill_list_v2(resume_skills)
    resume_by_lower = {s.lower(): s for s in normalized_resume}

    advisories: list[dict[str, str]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for missing in missing_required:
        canon_missing = normalize_skill_name_v2(missing)
        if not canon_missing or canon_missing.lower() in resume_by_lower:
            continue
        candidates = related_map.get(canon_missing, [])
        for rel_name in candidates:
            if rel_name.lower() in resume_by_lower:
                pair = (canon_missing, rel_name)
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    advisories.append(
                        {
                            "missing_required": canon_missing,
                            "related_in_resume": resume_by_lower[rel_name.lower()],
                            "note": (
                                f"Related technology ({resume_by_lower[rel_name.lower()]} vs "
                                f"{canon_missing}); advisory context only, not counted as matched."
                            ),
                        }
                    )
                break
    return advisories


def normalize_skill_list_v2(skills: Iterable[str] | None) -> list[str]:
    """Normalize and deduplicate skill tokens case-insensitively while preserving order."""
    if not skills:
        return []
    seen: set[str] = set()
    out: list[str] = []
    for raw in skills:
        if not isinstance(raw, str):
            continue
        canonical = normalize_skill_name_v2(raw)
        if not canonical:
            continue
        key = canonical.lower()
        if key not in seen:
            seen.add(key)
            out.append(canonical)
    return out


def _extract_matches_from_segment(
    text: str, *, allow_apex: bool = False
) -> list[tuple[int, SkillDefinition, str]]:
    """Extract non-overlapping skill matches from one cleaned segment, longest-alias first."""
    if not text:
        return []
    text = _normalize_spaced_tech_tokens(text)
    by_canonical, _alias_map, prose_matchers = _compiled_taxonomy()
    occupied: list[tuple[int, int]] = []
    seen_canonical: set[str] = set()
    matches: list[tuple[int, SkillDefinition, str]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= o_start or start >= o_end) for o_start, o_end in occupied)

    text_lower = text.lower()
    for alias_lower, skill_def, pattern in prose_matchers:
        if alias_lower not in text_lower:
            continue
        key = skill_def.canonical_name.lower()
        if key in seen_canonical:
            continue
        for m in pattern.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            seen_canonical.add(key)
            occupied.append((m.start(), m.end()))
            matches.append((m.start(), skill_def, m.group(0)))
            break

    # Contextual short-token matchers (Go, R, C, plus Apex when Salesforce context exists)
    contextual_matchers: list[tuple[str, re.Pattern[str]]] = [
        ("go", _CONTEXTUAL_GO_RE),
        ("r", _CONTEXTUAL_R_RE),
        ("c", _CONTEXTUAL_C_RE),
    ]
    if allow_apex:
        contextual_matchers.append(("apex", _CONTEXTUAL_APEX_RE))

    for key_name, ctx_re in contextual_matchers:
        if key_name in seen_canonical:
            continue
        skill_def = by_canonical.get(key_name)
        if skill_def is None:
            continue
        for m in ctx_re.finditer(text):
            if _overlaps(m.start(), m.end()):
                continue
            seen_canonical.add(key_name)
            occupied.append((m.start(), m.end()))
            matches.append((m.start(), skill_def, m.group(0)))
            break

    matches.sort(key=lambda item: item[0])
    return matches


def extract_skills_with_evidence_v2(
    text: str | None,
    *,
    requirement_level: RequirementLevel = "mentioned",
    evidence_source: EvidenceSource = "body_mention",
    allow_apex: bool = False,
) -> list[SkillEvidence]:
    """Deterministically extract canonical skills with category and snippet evidence."""
    if not text:
        return []
    seen: set[str] = set()
    evidences: list[SkillEvidence] = []
    for raw_line in text.splitlines():
        line = _norm_apostrophes(raw_line).strip()
        if not line:
            continue
        snippet = line if len(line) <= 180 else f"{line[:177]}..."
        for _pos, skill_def, matched_text in _extract_matches_from_segment(
            line, allow_apex=allow_apex
        ):
            key = skill_def.canonical_name.lower()
            if key in seen:
                continue
            seen.add(key)
            evidences.append(
                SkillEvidence(
                    canonical_name=skill_def.canonical_name,
                    category=skill_def.category,
                    matched_text=matched_text,
                    requirement_level=requirement_level,
                    evidence_source=evidence_source,
                    evidence_snippet=snippet,
                    esco_uri=skill_def.esco_uri,
                )
            )
    return evidences


def _split_inline_preference_clauses(line: str) -> tuple[str | None, str]:
    """
    Separate parenthetical preference clauses like
    'Across AWS and Azure (with GCP a plus)' -> (preferred='GCP a plus', remainder='Across AWS and Azure').
    Also detects whole-clause preference statements like 'Kubernetes is a plus'.
    """
    pref_fragments: list[str] = []

    def _collect(match: re.Match[str]) -> str:
        pref_fragments.append(match.group(1))
        return " "

    remainder = _PARENTHETICAL_PLUS_SPLIT_RE.sub(_collect, line)
    remainder = re.sub(r"\s{2,}", " ", remainder).strip()

    if not pref_fragments and _TRAILING_PLUS_CUE_RE.search(remainder):
        # Split on semicolon/comma/and only if trailing subclause carries the plus cue
        clauses = re.split(r"\s*;\s*", remainder)
        kept: list[str] = []
        for clause in clauses:
            if _TRAILING_PLUS_CUE_RE.search(clause):
                pref_fragments.append(clause)
            elif clause.strip():
                kept.append(clause)
        remainder = "; ".join(kept)

    pref_text = " ".join(pref_fragments).strip() or None
    return pref_text, remainder


def extract_job_skill_requirements_v2(
    job_required_skills: list[str] | None,
    cleaned_description: str,
) -> JobSkillProfileV2:
    """
    Extract required, preferred, and body-mentioned skills with full evidence provenance.

    Rules:
    - Structured `Job.required_skills` are trusted as `required` ("structured_field").
    - Boilerplate sections (About Us, Benefits, Compensation, EEO) never yield mandatory skills.
    - Explicit Requirements/Qualifications/What-You-Bring sections yield `required` unless an
      inline preference cue ("a plus", "preferred", "nice to have") flags a clause as `preferred`.
    - Role/body lines yield `required` ONLY when guarded by explicit requirement cues;
      otherwise skills stay in `mentioned` (`body_mention`) so boilerplate never inflates requirements.
    """
    evidence_list: list[SkillEvidence] = []
    seen_req: set[str] = set()
    seen_pref: set[str] = set()
    seen_ment: set[str] = set()

    def _add_ev(ev: SkillEvidence) -> None:
        key = ev.canonical_name.lower()
        if ev.requirement_level == "required":
            if key in seen_req:
                return
            seen_req.add(key)
            evidence_list.append(ev)
        elif ev.requirement_level == "preferred":
            if key in seen_req or key in seen_pref:
                return
            seen_pref.add(key)
            evidence_list.append(ev)
        else:
            if key in seen_req or key in seen_pref or key in seen_ment:
                return
            seen_ment.add(key)
            evidence_list.append(ev)

    structured_norm = normalize_skill_list_v2(job_required_skills)
    has_structured_field = bool(structured_norm)
    for skill in structured_norm:
        sdef = get_skill_definition(skill)
        cat: SkillCategory = sdef.category if sdef is not None else "tool_technology"
        uri = sdef.esco_uri if sdef is not None else None
        _add_ev(
            SkillEvidence(
                canonical_name=skill,
                category=cat,
                matched_text=skill,
                requirement_level="required",
                evidence_source="structured_field",
                evidence_snippet="Structured Job.required_skills field",
                esco_uri=uri,
            )
        )

    has_salesforce_ctx = bool(
        _SALESFORCE_CONTEXT_RE.search(cleaned_description or "")
        or any(_SALESFORCE_CONTEXT_RE.search(s) for s in structured_norm)
    )

    bucket: Literal["required", "preferred", "boilerplate", "intro", "responsibilities"] | None = None
    has_desc_required = False

    preprocessed_desc = re.sub(r"\s*#{2,4}\s+", "\n", cleaned_description or "")
    preprocessed_desc = re.sub(r"\*\s+", "\n", preprocessed_desc)
    for raw_line in _norm_apostrophes(preprocessed_desc).splitlines():
        line = raw_line.strip()
        if not line:
            continue

        heading_candidate_raw = _clean_heading_candidate(line, strip_trailing_req_paren=False)
        heading_candidate_req = _clean_heading_candidate(line, strip_trailing_req_paren=True)
        if heading_candidate_raw and len(heading_candidate_raw) <= 80:
            if _PREFERRED_HEADING_RE.match(heading_candidate_raw):
                bucket = "preferred"
                continue
            if _REQUIRED_HEADING_RE.match(heading_candidate_req):
                bucket = "required"
                continue
            if _BOILERPLATE_HEADING_RE.match(heading_candidate_raw):
                bucket = "boilerplate"
                continue
            if _RESPONSIBILITIES_HEADING_RE.match(heading_candidate_raw):
                bucket = "responsibilities"
                continue
            if _INTRO_BODY_HEADING_RE.match(heading_candidate_raw):
                bucket = "intro"
                continue

        # 1. Boilerplate sections only record non-mandatory mentions if desired, never required
        if bucket == "boilerplate":
            for ev in extract_skills_with_evidence_v2(
                line,
                requirement_level="mentioned",
                evidence_source="body_mention",
                allow_apex=has_salesforce_ctx,
            ):
                _add_ev(ev)
            continue

        # 2. Inline prefix labels override enclosing bucket cleanly
        inline_pref = _INLINE_PREF_PREFIX_RE.match(line)
        if inline_pref is not None:
            for ev in extract_skills_with_evidence_v2(
                inline_pref.group(1),
                requirement_level="preferred",
                evidence_source="contextual_preference_cue",
                allow_apex=has_salesforce_ctx,
            ):
                _add_ev(ev)
            continue

        inline_req = _INLINE_REQ_PREFIX_RE.match(line)
        if inline_req is not None:
            req_target = "mentioned" if has_structured_field else "required"
            pref_sub, rem_sub = _split_inline_preference_clauses(inline_req.group(1))
            if pref_sub:
                for ev in extract_skills_with_evidence_v2(
                    pref_sub,
                    requirement_level="preferred",
                    evidence_source="contextual_preference_cue",
                    allow_apex=has_salesforce_ctx,
                ):
                    _add_ev(ev)
            if rem_sub:
                evs = extract_skills_with_evidence_v2(
                    rem_sub,
                    requirement_level=req_target,
                    evidence_source=(
                        "contextual_requirement_cue"
                        if req_target == "required"
                        else "body_mention"
                    ),
                    allow_apex=has_salesforce_ctx,
                )
                for ev in evs:
                    _add_ev(ev)
                    if req_target == "required":
                        has_desc_required = True
            continue

        # 3. Extract any inline preference clause ("... a plus") first
        pref_clause, main_clause = _split_inline_preference_clauses(line)
        if pref_clause:
            for ev in extract_skills_with_evidence_v2(
                pref_clause,
                requirement_level="preferred",
                evidence_source="contextual_preference_cue",
                allow_apex=has_salesforce_ctx,
            ):
                _add_ev(ev)

        if not main_clause:
            continue

        is_company_boast = bool(_COMPANY_BOAST_PREFIX_RE.match(main_clause.strip()))
        has_ctx_req = (
            (bucket is None and not is_company_boast and bool(_CONTEXTUAL_REQ_LINE_RE.search(main_clause)))
            or (bucket == "intro" and not is_company_boast and bool(_STRONG_INTRO_REQ_CUE_RE.search(main_clause)))
        )

        # 4. Route main_clause based on explicit section or contextual requirement cues
        if bucket == "preferred":
            for ev in extract_skills_with_evidence_v2(
                main_clause,
                requirement_level="preferred",
                evidence_source="preferred_section",
                allow_apex=has_salesforce_ctx,
            ):
                _add_ev(ev)
        elif bucket == "required":
            if not has_structured_field:
                evs = extract_skills_with_evidence_v2(
                    main_clause,
                    requirement_level="required",
                    evidence_source="required_section",
                    allow_apex=has_salesforce_ctx,
                )
                for ev in evs:
                    _add_ev(ev)
                    has_desc_required = True
            else:
                for ev in extract_skills_with_evidence_v2(
                    main_clause,
                    requirement_level="mentioned",
                    evidence_source="body_mention",
                    allow_apex=has_salesforce_ctx,
                ):
                    _add_ev(ev)
        elif has_ctx_req:
            if not has_structured_field:
                evs = extract_skills_with_evidence_v2(
                    main_clause,
                    requirement_level="required",
                    evidence_source="contextual_requirement_cue",
                    allow_apex=has_salesforce_ctx,
                )
                for ev in evs:
                    _add_ev(ev)
                    has_desc_required = True
            else:
                for ev in extract_skills_with_evidence_v2(
                    main_clause,
                    requirement_level="mentioned",
                    evidence_source="body_mention",
                    allow_apex=has_salesforce_ctx,
                ):
                    _add_ev(ev)
        else:
            for ev in extract_skills_with_evidence_v2(
                main_clause,
                requirement_level="mentioned",
                evidence_source="body_mention",
                allow_apex=has_salesforce_ctx,
            ):
                _add_ev(ev)

    required_skills = [
        ev.canonical_name for ev in evidence_list if ev.requirement_level == "required"
    ]
    preferred_skills = [
        ev.canonical_name
        for ev in evidence_list
        if ev.requirement_level == "preferred"
        and ev.canonical_name.lower() not in seen_req
    ]
    mentioned_skills = [
        ev.canonical_name
        for ev in evidence_list
        if ev.requirement_level == "mentioned"
        and ev.canonical_name.lower() not in seen_req
        and ev.canonical_name.lower() not in seen_pref
    ]

    if has_structured_field:
        source: Literal["structured_field", "description_extracted", "none"] = (
            "structured_field"
        )
    elif has_desc_required and required_skills:
        source = "description_extracted"
    else:
        source = "none"

    by_category: dict[str, list[str]] = {}
    for ev in evidence_list:
        if ev.requirement_level in {"required", "preferred"}:
            cat_bucket = by_category.setdefault(ev.category, [])
            if ev.canonical_name not in cat_bucket:
                cat_bucket.append(ev.canonical_name)

    return JobSkillProfileV2(
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        mentioned_skills=mentioned_skills,
        required_skills_source=source,
        evidence=tuple(evidence_list),
        skills_by_category=by_category,
    )


def extract_resume_skills_v2(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
) -> list[str]:
    """Extract and canonicalize candidate skills using ESCO/O*NET v2 taxonomy."""
    structured_tokens: list[str] = []
    if isinstance(structured_analysis, dict):
        raw_tech = structured_analysis.get("technical_skills")
        if isinstance(raw_tech, list):
            structured_tokens.extend(
                item for item in raw_tech if isinstance(item, str)
            )
    combined_resume_text = "\n".join([*structured_tokens, extracted_text or ""])
    has_salesforce_ctx = bool(_SALESFORCE_CONTEXT_RE.search(combined_resume_text))
    prose_evs = extract_skills_with_evidence_v2(
        extracted_text,
        requirement_level="required",
        evidence_source="resume_text",
        allow_apex=has_salesforce_ctx,
    )
    prose_tokens = [ev.canonical_name for ev in prose_evs]
    return normalize_skill_list_v2([*structured_tokens, *prose_tokens])
