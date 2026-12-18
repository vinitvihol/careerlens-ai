"""
Deterministic, evidence-first Seniority Intelligence for CareerLens AI (JM-3 Stage 3).

Strict integrity invariants:
- Never infers experience from graduation years or indirect demographic signals.
- Strictly excludes Education sections/lines from employment duration calculation.
- Merges overlapping or concurrent employment date spans via unique month sets
  so parallel roles are never double-counted.
- Returns explicit `"unknown"` (`is_uncertain=True`, years=None) whenever explicit
  evidence is missing, allowing dynamic score weight re-normalization.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
from typing import Any, Literal

SeniorityTier = Literal["intern", "entry", "mid", "senior", "lead_staff", "unknown"]
SeniorityConfidence = Literal["high", "medium", "low"]

TIER_ORDER: dict[SeniorityTier, int] = {
    "intern": 0,
    "entry": 1,
    "mid": 2,
    "senior": 3,
    "lead_staff": 4,
}

# Provisional asymmetric alignment defaults (validated/calibrated on dev/val in Stage 3).
# Key = resume_rank - job_rank (positive = candidate above job tier; negative = below)
DEFAULT_SENIORITY_ALIGNMENT_MATRIX: dict[int, float] = {
    0: 1.00,
    1: 0.78,
    -1: 0.62,
    2: 0.20,
    -2: 0.25,
}

_INTERN_TITLE_RE = re.compile(
    r"\b(?:intern(?:ship)?|werkstudent|working\s+student|student\s+assistant|"
    r"graduate\s+assistant|research\s+assistant|co[\s-]?op|trainee|apprentice)\b",
    re.IGNORECASE,
)
_LEAD_STAFF_TITLE_RE = re.compile(
    r"\b(?:staff|principal|distinguished|fellow|chief|"
    r"(?:tech(?:nical)?|team|engineering|platform|architecture|back\s*[-]?\s*end|front\s*[-]?\s*end|"
    r"full\s*[-]?\s*stack|software|data|ml|ai|cloud|devops)\s+lead|"
    r"^lead\b|head\s+of|director|vp\s+of|"
    r"(?:engineering|data\s+science|analytics|platform)\s+manager|"
    r"enterprise\s+architect)\b",
    re.IGNORECASE,
)
_SENIOR_TITLE_RE = re.compile(
    r"\b(?:senior|sr\.?|iii|level\s*3|l5|l6|"
    r"solutions?\s+architect|cloud\s+architect|infrastructure\s+architect)\b",
    re.IGNORECASE,
)
_MID_TITLE_RE = re.compile(
    r"\b(?:mid\s*[-]?\s*level|medior|intermediate|ii|level\s*2)\b",
    re.IGNORECASE,
)
_ENTRY_TITLE_RE = re.compile(
    r"\b(?:junior|jr\.?|entry\s*[-]?\s*level|graduate(?!\s+(?:student|assistant|research))|new\s+grad|fresher|"
    r"associate\s+(?:software|backend|frontend|data|ml|ai|cloud|devops|analytics|engineer|developer|analyst|scientist))\b",
    re.IGNORECASE,
)

_EXPLICIT_YEARS_REQ_RE = re.compile(
    r"(?:\b(?:at\s+least|minimum(?:\s+of)?)\s+)?(\d{1,2})\s*(?:(?:-|to|–|—)\s*(\d{1,2}))?\s*\+?\s*"
    r"years?\s+(?:of\s+)?(?:(?:relevant|industry|professional|hands\s*[-]?\s*on|practical|proven|related|"
    r"software|engineering|data|salesforce|platform|cloud|backend|frontend|ml|ai|devops)\s+)*"
    r"(?:experience|development|engineering|background|practice)\b",
    re.IGNORECASE,
)
_EXPLICIT_SELF_YEARS_RE = re.compile(
    r"(?:\b(\d{1,2})\s*(?:(?:-|to|–|—)\s*\d{1,2})?\s*\+?\s+years?\s+(?:of\s+)?(?:(?:relevant|industry|professional|hands\s*[-]?\s*on|practical|commercial|production)\s+)*experience\b"
    r"|\(\s*(\d{1,2})\s*(?:(?:-|–|—)\s*\d{1,2})?\s*\+?\s+years?\s*\)"
    r"|\b(\d{1,2})\s*(?:(?:-|–|—)\s*\d{1,2})?\s*\+?\s+years?\s+(?:building|designing|developing|leading|architecting|managing|working)\b)",
    re.IGNORECASE,
)

_BOILERPLATE_LINE_RE = re.compile(
    r"^(?:founded\s+in|with\s+\d+\+?\s+years\s+of\s+history|since\s+19\d\d|for\s+over\s+\d+\s+years)",
    re.IGNORECASE,
)

_EDUCATION_LINE_RE = re.compile(
    r"\b(?:bachelor|master|b\.?sc\.?|m\.?sc\.?|b\.?tech|m\.?tech|ph\.?d\.?|doctorate|"
    r"university|college|institute\s+of\s+technology|cgpa|gpa\b|graduated)\b",
    re.IGNORECASE,
)
_STUDENT_CUE_RE = re.compile(
    r"\b(?:currently\s+pursuing|enrolled\s+in|(?:bsc|msc|b\.?tech|m\.?tech|bachelor|master)(?:'s)?\s+(?:student|candidate)|"
    r"student\s+assistant|graduate\s+assistant|working\s+student|werkstudent)\b",
    re.IGNORECASE,
)

_EXP_SECTION_HEADERS = frozenset(
    {
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "career history",
    }
)
_NON_EXP_SECTION_HEADERS = frozenset(
    {
        "education",
        "academic background",
        "academic qualifications",
        "qualifications",
        "projects",
        "key projects",
        "personal projects",
        "academic projects",
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "certifications & licenses",
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
        "soft skills",
        "interpersonal skills",
        "personal skills",
        "languages",
        "spoken languages",
        "publications",
        "awards",
        "summary",
        "professional summary",
        "profile",
        "about",
        "about me",
        "career objective",
        "objective",
    }
)

_MONTH_NAMES: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_DATE_ENDPOINT_PAT = (
    r"(?:(?P<mon>[A-Za-z]{3,9})\s+(?P<yr>(?:19|20)\d{2})"
    r"|(?P<mnum>0?[1-9]|1[0-2])/(?P<myr>(?:19|20)\d{2})"
    r"|(?P<yonly>(?:19|20)\d{2}))"
)
_DATE_END_PAT = (
    r"(?:(?P<pres>present|current|now|ongoing|today)"
    r"|(?P<emon>[A-Za-z]{3,9})\s+(?P<eyr>(?:19|20)\d{2})"
    r"|(?P<emnum>0?[1-9]|1[0-2])/(?P<emyr>(?:19|20)\d{2})"
    r"|(?P<eyonly>(?:19|20)\d{2}))"
)
_DATE_RANGE_RE = re.compile(
    rf"{_DATE_ENDPOINT_PAT}\s*(?:-|–|—|to)\s*{_DATE_END_PAT}\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SeniorityProfile:
    """Grounded job or candidate seniority assessment with explicit uncertainty."""

    tier: SeniorityTier
    confidence: SeniorityConfidence
    is_uncertain: bool
    years_min: float | None
    years_max: float | None
    evidence: tuple[str, ...]
    uncertainty_reason: str | None = None


def _years_to_tier(years: float) -> SeniorityTier:
    if years < 2.0:
        return "entry"
    if years < 5.0:
        return "mid"
    if years < 8.0:
        return "senior"
    return "lead_staff"


def _map_structured_experience_level(raw_level: str | None) -> SeniorityTier | None:
    if not raw_level:
        return None
    norm = raw_level.strip().lower()
    if norm in {"intern", "internship"}:
        return "intern"
    if norm in {"entry", "junior", "graduate", "fresher"}:
        return "entry"
    if norm in {"mid", "mid-level", "intermediate", "medior"}:
        return "mid"
    if norm in {"senior", "sr"}:
        return "senior"
    if norm in {"lead", "staff", "principal", "director"}:
        return "lead_staff"
    return None


def _parse_start_month_index(m: re.Match[str]) -> tuple[int, bool] | None:
    if m.group("yr") and m.group("mon"):
        mon_idx = _MONTH_NAMES.get(m.group("mon").lower())
        if mon_idx is None:
            return None
        return (int(m.group("yr")) * 12 + (mon_idx - 1), False)
    if m.group("myr") and m.group("mnum"):
        return (int(m.group("myr")) * 12 + (int(m.group("mnum")) - 1), False)
    if m.group("yonly"):
        return (int(m.group("yonly")) * 12, True)
    return None


def _parse_end_month_index(
    m: re.Match[str], *, ref_ym: int, start_year_only: bool
) -> int | None:
    if m.group("pres"):
        return ref_ym
    if m.group("eyr") and m.group("emon"):
        mon_idx = _MONTH_NAMES.get(m.group("emon").lower())
        if mon_idx is None:
            return None
        return min(ref_ym, int(m.group("eyr")) * 12 + (mon_idx - 1))
    if m.group("emyr") and m.group("emnum"):
        return min(ref_ym, int(m.group("emyr")) * 12 + (int(m.group("emnum")) - 1))
    if m.group("eyonly"):
        yr = int(m.group("eyonly"))
        return min(ref_ym, yr * 12 + (11 if start_year_only else 5))
    return None


def classify_job_seniority(
    title: str | None,
    experience_level: str | None,
    cleaned_description: str | None,
) -> SeniorityProfile:
    """
    Determine job seniority tier strictly from explicit title, metadata, and stated years.
    Abstains with `"unknown"` when no clear seniority evidence exists.
    """
    title_str = (title or "").strip()
    evidence: list[str] = []

    title_tier: SeniorityTier | None = None
    if title_str:
        if _INTERN_TITLE_RE.search(title_str):
            title_tier = "intern"
            evidence.append(f"Title explicitly indicates internship ({title_str}).")
        elif _LEAD_STAFF_TITLE_RE.search(title_str):
            title_tier = "lead_staff"
            evidence.append(f"Title indicates lead/staff/architect level ({title_str}).")
        elif _SENIOR_TITLE_RE.search(title_str):
            title_tier = "senior"
            evidence.append(f"Title indicates senior level ({title_str}).")
        elif _ENTRY_TITLE_RE.search(title_str):
            title_tier = "entry"
            evidence.append(f"Title indicates junior/entry level ({title_str}).")
        elif _MID_TITLE_RE.search(title_str):
            title_tier = "mid"
            evidence.append(f"Title indicates mid-level ({title_str}).")

    # Parse explicit required-years mentions while skipping company heritage lines
    years_candidates: list[tuple[int, int | None, str]] = []
    for raw_line in (cleaned_description or "").splitlines():
        ln = raw_line.strip()
        if not ln or _BOILERPLATE_LINE_RE.search(ln):
            continue
        for match in _EXPLICIT_YEARS_REQ_RE.finditer(ln):
            y1 = int(match.group(1))
            y2 = int(match.group(2)) if match.group(2) else None
            if 0 <= y1 <= 20:
                years_candidates.append((y1, y2, match.group(0)))

    years_min: float | None = None
    years_max: float | None = None
    years_tier: SeniorityTier | None = None
    if years_candidates:
        best_y1, best_y2, snippet = max(years_candidates, key=lambda x: x[0])
        years_min = float(best_y1)
        years_max = float(best_y2) if best_y2 is not None and best_y2 >= best_y1 else None
        years_tier = _years_to_tier(years_min)
        evidence.append(f"Description states experience expectation: '{snippet}'.")

    meta_tier = _map_structured_experience_level(experience_level)
    if meta_tier is not None:
        evidence.append(f"Structured job experience_level='{experience_level}'.")

    # Precedence: explicit intern title > explicit other title > explicit years > structured meta
    if title_tier == "intern":
        return SeniorityProfile(
            tier="intern",
            confidence="high",
            is_uncertain=False,
            years_min=years_min,
            years_max=years_max,
            evidence=tuple(evidence),
        )

    if title_tier is not None:
        return SeniorityProfile(
            tier=title_tier,
            confidence="high",
            is_uncertain=False,
            years_min=years_min,
            years_max=years_max,
            evidence=tuple(evidence),
        )

    if years_tier is not None:
        return SeniorityProfile(
            tier=years_tier,
            confidence="medium",
            is_uncertain=False,
            years_min=years_min,
            years_max=years_max,
            evidence=tuple(evidence),
        )

    if meta_tier is not None:
        return SeniorityProfile(
            tier=meta_tier,
            confidence="medium",
            is_uncertain=False,
            years_min=None,
            years_max=None,
            evidence=tuple(evidence),
        )

    return SeniorityProfile(
        tier="unknown",
        confidence="low",
        is_uncertain=True,
        years_min=None,
        years_max=None,
        evidence=(),
        uncertainty_reason="No title tier, structured experience_level, or explicit years stated on job.",
    )


def _extract_experience_lines_only(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
) -> list[str]:
    """
    Collect ONLY verified work-experience lines, strictly excluding Education
    and non-employment sections so graduation dates never masquerade as work history.
    """
    exp_lines: list[str] = []
    if isinstance(structured_analysis, dict):
        raw_exp = structured_analysis.get("work_experience")
        if isinstance(raw_exp, list):
            for entry in raw_exp:
                if isinstance(entry, str) and entry.strip():
                    ln = entry.strip()
                    if not _EDUCATION_LINE_RE.search(ln):
                        exp_lines.append(ln)
                elif isinstance(entry, dict):
                    parts = [
                        str(entry.get(k)).strip()
                        for k in ("role", "title", "company", "duration", "dates")
                        if entry.get(k)
                    ]
                    if parts:
                        ln = " | ".join(parts)
                        if not _EDUCATION_LINE_RE.search(ln):
                            exp_lines.append(ln)

    if extracted_text:
        in_exp = False
        for raw_line in extracted_text.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            header_key = re.sub(r"[:\-\s]+$", "", stripped).lower()
            if header_key in _EXP_SECTION_HEADERS:
                in_exp = True
                continue
            if header_key in _NON_EXP_SECTION_HEADERS:
                in_exp = False
                continue
            if in_exp and not _EDUCATION_LINE_RE.search(stripped):
                if stripped not in exp_lines:
                    exp_lines.append(stripped)

    return exp_lines


def classify_resume_seniority(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
    *,
    reference_date: date | None = None,
) -> SeniorityProfile:
    """
    Determine candidate seniority strictly from work-history date spans,
    self-stated years in summary/experience, and explicit role-level titles.
    Never infers experience from graduation years. Returns `"unknown"` if absent.
    """
    today = reference_date or date.today()
    ref_ym = today.year * 12 + (today.month - 1)
    min_ym = 1975 * 12

    exp_lines = _extract_experience_lines_only(extracted_text, structured_analysis)
    ft_months: set[int] = set()
    intern_months: set[int] = set()
    evidence: list[str] = []

    for line in exp_lines:
        is_intern_line = bool(_INTERN_TITLE_RE.search(line))
        for m in _DATE_RANGE_RE.finditer(line):
            parsed_start = _parse_start_month_index(m)
            if parsed_start is None:
                continue
            start_ym, start_year_only = parsed_start
            end_ym = _parse_end_month_index(
                m, ref_ym=ref_ym, start_year_only=start_year_only
            )
            if end_ym is None or end_ym < start_ym or start_ym < min_ym:
                continue
            target_set = intern_months if is_intern_line else ft_months
            # Inclusive start month through end month (min 1 month per dated spell)
            for ym in range(start_ym, end_ym + 1):
                target_set.add(ym)

    if ft_months:
        ft_years = round(len(ft_months) / 12.0, 1)
        evidence.append(
            f"Merged non-overlapping work-history spans total {ft_years:.1f} full-time years ({len(ft_months)} months)."
        )
    else:
        ft_years = None

    if intern_months:
        unique_intern_only = len(intern_months - ft_months)
        intern_years = round(len(intern_months) / 12.0, 1)
        evidence.append(
            f"Internship history spans {intern_years:.1f} years ({unique_intern_only} non-overlapping months)."
        )
    else:
        intern_years = None

    # Check explicit self-stated years in summary + experience lines (never graduation dates)
    summary_text = ""
    if isinstance(structured_analysis, dict) and isinstance(
        structured_analysis.get("professional_summary"), str
    ):
        summary_text = structured_analysis["professional_summary"].strip()

    raw_header_lines = [
        ln.strip()
        for ln in (extracted_text or "").splitlines()
        if ln.strip() and not _EDUCATION_LINE_RE.search(ln)
    ][:5]
    role_probe_text = "\n".join([summary_text, *raw_header_lines, *exp_lines[:6]]).strip()

    stated_years_vals: list[float] = []
    for m in _EXPLICIT_SELF_YEARS_RE.finditer(role_probe_text):
        raw_num = m.group(1) or m.group(2) or m.group(3)
        if raw_num:
            val = float(raw_num)
            if 0.0 <= val <= 40.0:
                stated_years_vals.append(val)
                evidence.append(f"Resume explicitly mentions '{m.group(0)}'.")
                break

    stated_years = max(stated_years_vals) if stated_years_vals else None

    # Explicit role-level title cues (ordered by precedence)
    title_tier: SeniorityTier | None = None
    summary_plus_top = "\n".join([summary_text, *raw_header_lines[:3]]).strip()
    most_recent_exp = exp_lines[0] if exp_lines else ""
    recent_role_text = f"{summary_plus_top}\n{most_recent_exp}".strip()

    if recent_role_text:
        if _STUDENT_CUE_RE.search(recent_role_text) and not ft_months and not stated_years:
            title_tier = "intern"
            evidence.append("Candidate profile indicates active student / intern level.")
        elif _INTERN_TITLE_RE.search(recent_role_text) and not ft_months and not stated_years:
            title_tier = "intern"
            evidence.append("Candidate summary/header indicates intern target.")
        elif _LEAD_STAFF_TITLE_RE.search(summary_plus_top):
            title_tier = "lead_staff"
            evidence.append("Candidate summary/header indicates lead/staff/architect level.")
        elif _SENIOR_TITLE_RE.search(summary_plus_top):
            title_tier = "senior"
            evidence.append("Candidate summary/header indicates senior level.")
        elif _ENTRY_TITLE_RE.search(summary_plus_top):
            title_tier = "entry"
            evidence.append("Candidate summary/header indicates junior/entry level.")
        elif _MID_TITLE_RE.search(summary_plus_top):
            title_tier = "mid"
            evidence.append("Candidate summary/header indicates mid-level.")

    # Resolve tier cleanly without fabricating missing duration
    if ft_years is not None:
        resolved_tier = _years_to_tier(ft_years)
        if title_tier == "lead_staff" and ft_years >= 6.0:
            resolved_tier = "lead_staff"
        elif title_tier == "entry" and ft_years <= 2.0:
            resolved_tier = "entry"
        return SeniorityProfile(
            tier=resolved_tier,
            confidence="high",
            is_uncertain=False,
            years_min=ft_years,
            years_max=ft_years,
            evidence=tuple(evidence),
        )

    if stated_years is not None:
        resolved_tier = _years_to_tier(stated_years)
        if title_tier == "lead_staff" and stated_years >= 6.0:
            resolved_tier = "lead_staff"
        return SeniorityProfile(
            tier=resolved_tier,
            confidence="high" if title_tier else "medium",
            is_uncertain=False,
            years_min=stated_years,
            years_max=stated_years,
            evidence=tuple(evidence),
        )

    if intern_years is not None:
        resolved_tier = "intern" if intern_years <= 1.0 or title_tier == "intern" else "entry"
        return SeniorityProfile(
            tier=resolved_tier,
            confidence="high",
            is_uncertain=False,
            years_min=intern_years,
            years_max=intern_years,
            evidence=tuple(evidence),
        )

    if title_tier is not None:
        return SeniorityProfile(
            tier=title_tier,
            confidence="medium",
            is_uncertain=False,
            years_min=None,
            years_max=None,
            evidence=tuple(evidence),
        )

    return SeniorityProfile(
        tier="unknown",
        confidence="low",
        is_uncertain=True,
        years_min=None,
        years_max=None,
        evidence=(),
        uncertainty_reason="No explicit employment dates, self-stated years, or seniority title cues found in resume.",
    )


def compute_seniority_alignment(
    resume_sen: SeniorityProfile,
    job_sen: SeniorityProfile,
    *,
    alignment_matrix: dict[int, float] = DEFAULT_SENIORITY_ALIGNMENT_MATRIX,
) -> tuple[float | None, str]:
    """
    Compute asymmetric [0.0, 1.0] seniority alignment between candidate and job.
    Returns `(None, reason)` if either side is `"unknown"` so weights re-normalize cleanly.
    """
    if resume_sen.is_uncertain or job_sen.is_uncertain:
        return (
            None,
            "Seniority alignment skipped because candidate or job seniority could not be verified from explicit evidence.",
        )

    r_rank = TIER_ORDER[resume_sen.tier]
    j_rank = TIER_ORDER[job_sen.tier]
    diff = r_rank - j_rank

    if job_sen.tier == "intern" and resume_sen.tier in {"senior", "lead_staff"}:
        score = 0.15
        note = (
            f"Substantial seniority mismatch: role is an internship ({job_sen.tier}) "
            f"while candidate profile indicates {resume_sen.tier} experience ({score * 100:.0f}%)."
        )
        return score, note

    if diff in alignment_matrix:
        score = alignment_matrix[diff]
    elif diff > 0:
        score = alignment_matrix[max(k for k in alignment_matrix if k > 0)]
    else:
        score = alignment_matrix[min(k for k in alignment_matrix if k < 0)]

    if diff == 0:
        note = f"Direct seniority fit: {resume_sen.tier} candidate aligns with {job_sen.tier} role ({score * 100:.0f}%)."
    elif diff > 0:
        note = (
            f"Overqualification signal: {resume_sen.tier} candidate vs {job_sen.tier} role "
            f"({score * 100:.0f}%)."
        )
    else:
        note = (
            f"Stretch seniority gap: {resume_sen.tier} candidate vs {job_sen.tier} role "
            f"({score * 100:.0f}%)."
        )
    return round(score, 4), note
