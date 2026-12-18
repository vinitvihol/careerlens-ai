"""
ESCO v1.2.1 & O*NET(R) Grounded Occupation Intelligence (JM-3 Stage 2).

Classifies jobs and resumes into CareerLens AI's six target occupational families:
- Software Engineering
- Data Science
- AI & Machine Learning
- Data Analytics
- Cloud Computing
- DevOps
- Unknown / Uncertain (explicit abstention when evidence is missing or ambiguous)

Does NOT infer seniority, location, or academic qualifications without explicit evidence.
"""

from dataclasses import dataclass
import re
from typing import Any, Iterable, Literal

from app.services.matching.taxonomy_v2 import (
    load_taxonomy_v2_data,
    normalize_skill_list_v2,
)

RoleFamily = Literal[
    "Software Engineering",
    "Data Science",
    "AI & Machine Learning",
    "Data Analytics",
    "Cloud Computing",
    "DevOps",
    "Unknown / Uncertain",
]

ConfidenceLevel = Literal["high", "medium", "low"]

_OUT_OF_SCOPE_TITLE_RE = re.compile(
    r"\b(?:mechanical\s+design|structural\s+engineer|civil\s+engineer|electrical\s+engineer|"
    r"optical|photonics|hardware\s+(?:design|test)|manufacturing|industrial\s+engineer|"
    r"chemical\s+engineer|aerospace\s+engineer|biomedical\s+engineer|rf\s+engineer|"
    r"nurse|physician|medical|therapist|accountant|bookkeeper|auditor|sales\s+contractor|"
    r"inside\s+sales|account\s+executive|business\s+development|marketing\s+manager|"
    r"supply\s+chain|finance\s+manager|hr\s+generalist|recruiter|legal\s+counsel|"
    r"copywriter|patient\s+care|customer\s+service|transcription\s+rater)\b",
    re.IGNORECASE,
)

_SW_ML_OVERRIDE_RE = re.compile(
    r"\b(?:software|developer|backend|frontend|full\s*[-]?\s*stack|data\s+scientist|"
    r"machine\s+learning|ai\s+engineer|cloud|devops|sre)\b",
    re.IGNORECASE,
)

_FAMILY_TITLE_PATTERNS: dict[str, tuple[re.Pattern[str], float]] = {
    "AI & Machine Learning": (
        re.compile(
            r"\b(?:machine\s+learning|ml\s+engineer|ai\s+engineer|applied\s+ai|"
            r"ai\s+applied\s+(?:engineer|scientist)|applied\s+ml(?:\s+engineer)?|"
            r"(?:ai|ml|machine\s+learning)\s+(?:engineer\s+)?intern|"
            r"ai(?:/ml)?\s+platform\s+engineer|ml\s+platform\s+engineer|"
            r"ai\s+(?:solutions?|systems?)\s+engineer|applied\s+researcher|\bai/ml\b|"
            r"applied\s+scientist|deep\s+learning|nlp|computer\s+vision|llm|genai|"
            r"generative\s+ai|mlops|ai\s+agent)\b",
            re.IGNORECASE,
        ),
        0.60,
    ),
    "Data Science": (
        re.compile(
            r"\b(?:data\s+scientist|research\s+scientist|bioinformatics\s+scientist|"
            r"quantitative\s+research(?:er)?|decision\s+scientist|data\s+science)\b",
            re.IGNORECASE,
        ),
        0.58,
    ),
    "Data Analytics": (
        re.compile(
            r"\b(?:data\s+analyst|analytics\s+engineer|business\s+intelligence|"
            r"bi\s+(?:analyst|developer|engineer)|data\s+engineer(?:ing)?|etl\s+developer|"
            r"data\s+warehouse|product\s+analyst|insights\s+analyst|reporting\s+analyst)\b",
            re.IGNORECASE,
        ),
        0.56,
    ),
    "DevOps": (
        re.compile(
            r"\b(?:devops|sre|site\s+reliability|cloud\s+infrastructure|"
            r"release\s+engineer|infrastructure\s+engineer|ci/cd\s+engineer|"
            r"kubernetes\s+engineer)\b",
            re.IGNORECASE,
        ),
        0.58,
    ),
    "Cloud Computing": (
        re.compile(
            r"\b(?:cloud\s+(?:and\s+)?platform\s+engineer|cloud\s+engineer|cloud\s+architect|serverless\s+architect|"
            r"aws\s+(?:solutions\s+)?architect|azure\s+architect|gcp\s+architect)\b",
            re.IGNORECASE,
        ),
        0.58,
    ),
    "Software Engineering": (
        re.compile(
            r"\b(?:software\s+engineer|software\s+developer|software\s+development\s+engineer|\bsde\b|"
            r"backend\s+(?:engineer|developer)|"
            r"front[\s-]?end\s+(?:engineer|developer)|full[\s-]?stack\s+(?:engineer|developer)|"
            r"(?:ui|ux|web|mobile|ios|android|salesforce|drupal|sap|crm|erp|enterprise|"
            r"javascript|typescript|php|ruby|rust|c\+\+|c#)\s+(?:engineer|developer)|"
            r"(?:principal|staff|lead|senior)\s+software\b|"
            r"qa\s+engineer|sdet|security\s+engineer|"
            r"integration\s+engineer|product\s+engineer|developer\s+advocate|"
            r"application\s+engineer)\b",
            re.IGNORECASE,
        ),
        0.54,
    ),
}

_FAMILY_SECONDARY_TITLE_PATTERNS: dict[str, tuple[re.Pattern[str], float]] = {
    "DevOps": (
        re.compile(r"(?<!ai\s)(?<!ml\s)(?<!ai/ml\s)(?<!data\s)\bplatform\s+engineer\b", re.IGNORECASE),
        0.36,
    ),
    "Cloud Computing": (re.compile(r"\bsolutions\s+architect\b", re.IGNORECASE), 0.34),
    "Software Engineering": (
        re.compile(
            r"\b(?:systems?\s+engineer|(?:software\s+)?engineering\s+(?:manager|lead)|"
            r"(?:golang|java|python|react|angular|node\.?js|\.net|wordpress)\s+(?:engineer|developer|lead))\b",
            re.IGNORECASE,
        ),
        0.34,
    ),
    "Data Analytics": (
        re.compile(
            r"\b(?:data\s+platform(?:\s+engineer)?|market\s+analyst|reporting\s+specialist)\b",
            re.IGNORECASE,
        ),
        0.34,
    ),
    "Data Science": (re.compile(r"\bdata\s+principal\b", re.IGNORECASE), 0.36),
}

_FAMILY_CONTEXT_PATTERNS: dict[str, re.Pattern[str]] = {
    "AI & Machine Learning": re.compile(
        r"\b(?:train(?:ing)?\s+(?:models|llms)|fine[\s-]?tun(?:e|ing)|"
        r"neural\s+(?:networks?|retrieval|search|models?)|"
        r"rag\s+pipelines?|retrieval[\s-]augmented|prompt\s+engineering|inference\s+pipelines?|"
        r"model\s+deployment|embeddings?|vector\s+database|transformer\s+models?)\b",
        re.IGNORECASE,
    ),
    "Data Science": re.compile(
        r"\b(?:statistical\s+modeling|hypothesis\s+testing|predictive\s+modeling|"
        r"experimentation|causal\s+inference|feature\s+engineering|a/b\s+testing|"
        r"quantitative\s+analysis|time\s+series|data\s+practice|modern\s+data\s+platforms?)\b",
        re.IGNORECASE,
    ),
    "Data Analytics": re.compile(
        r"\b(?:dashboards?|kpi\s+reporting|business\s+intelligence|data\s+warehouse|"
        r"etl\s+pipelines?|elt\s+pipelines?|data\s+modeling|sql\s+queries|"
        r"reporting\s+tables?|stakeholder\s+reporting)\b",
        re.IGNORECASE,
    ),
    "DevOps": re.compile(
        r"\b(?:ci/cd\s+pipelines?|infrastructure\s+as\s+code|container\s+orchestration|"
        r"kubernetes\s+clusters?|monitoring\s+and\s+alerting|incident\s+response|"
        r"observability|slo|sli|deployment\s+automation|terraform\s+modules?)\b",
        re.IGNORECASE,
    ),
    "Cloud Computing": re.compile(
        r"\b(?:cloud\s+architecture|multi[\s-]cloud|cloud\s+migration|vpc|iam\s+policies|"
        r"serverless\s+architecture|aws\s+lambda|cloud\s+security|cloud\s+infrastructure)\b",
        re.IGNORECASE,
    ),
    "Software Engineering": re.compile(
        r"\b(?:rest(?:ful)?\s+apis?|microservices?|unit\s+tests?|code\s+reviews?|"
        r"software\s+architecture|web\s+applications?|backend\s+services?|"
        r"frontend\s+components?|system\s+design|api\s+endpoints?|sdlc|"
        r"software\s+engineering|shipping\s+features|"
        r"salesforce|lwc|lightning\s+web\s+components|visualforce|drupal)\b",
        re.IGNORECASE,
    ),
}


@dataclass(frozen=True)
class OccupationClassification:
    """Grounded occupational classification with explicit uncertainty & ESCO/O*NET links."""

    role_family: RoleFamily
    confidence: ConfidenceLevel
    confidence_score: float
    is_uncertain: bool
    esco_occupations: tuple[dict[str, str], ...]
    onet_soc_codes: tuple[dict[str, str], ...]
    evidence: tuple[str, ...]
    uncertainty_reason: str | None = None
    secondary_role_family: RoleFamily | None = None
    is_out_of_scope: bool = False


def _score_occupation_signals(
    *,
    title: str,
    context_text: str,
    extracted_skills: Iterable[str],
) -> OccupationClassification:
    title_clean = re.sub(
        r"\b(full|front|back)\s*-\s*(stack|end)\b",
        r"\1-\2",
        (title or "").strip(),
        flags=re.IGNORECASE,
    )
    body_clean = (context_text or "").strip()
    norm_skills = normalize_skill_list_v2(extracted_skills)
    skill_set = {s.lower() for s in norm_skills}

    # Explicit non-tech / out-of-scope rejection before any inference
    if title_clean and _OUT_OF_SCOPE_TITLE_RE.search(title_clean) and not _SW_ML_OVERRIDE_RE.search(title_clean):
        return OccupationClassification(
            role_family="Unknown / Uncertain",
            confidence="low",
            confidence_score=0.0,
            is_uncertain=True,
            is_out_of_scope=True,
            esco_occupations=(),
            onet_soc_codes=(),
            evidence=(f"Title '{title_clean}' falls outside supported software/data/cloud domains.",),
            uncertainty_reason="Role title indicates an out-of-scope occupation.",
        )

    if not title_clean and not body_clean and not skill_set:
        return OccupationClassification(
            role_family="Unknown / Uncertain",
            confidence="low",
            confidence_score=0.0,
            is_uncertain=True,
            esco_occupations=(),
            onet_soc_codes=(),
            evidence=(),
            uncertainty_reason="Insufficient title, description, or skill evidence.",
        )

    taxonomy_data = load_taxonomy_v2_data()
    occupations_cfg: dict[str, Any] = taxonomy_data["occupations"]

    scores: dict[str, float] = {}
    evidences_by_family: dict[str, list[str]] = {}

    for family, cfg in occupations_cfg.items():
        score = 0.0
        ev_notes: list[str] = []

        if title_clean:
            primary_pat, primary_wt = _FAMILY_TITLE_PATTERNS[family]
            m1 = primary_pat.search(title_clean)
            if m1 is not None:
                score += primary_wt
                ev_notes.append(f"Title signal '{m1.group(0)}' matched {family}")
            elif family in _FAMILY_SECONDARY_TITLE_PATTERNS:
                sec_pat, sec_wt = _FAMILY_SECONDARY_TITLE_PATTERNS[family]
                m2 = sec_pat.search(title_clean)
                if m2 is not None:
                    score += sec_wt
                    ev_notes.append(f"Secondary title signal '{m2.group(0)}' matched {family}")

        if body_clean:
            ctx_matches = list(
                dict.fromkeys(
                    m.group(0).lower()
                    for m in _FAMILY_CONTEXT_PATTERNS[family].finditer(body_clean[:4000])
                )
            )
            if ctx_matches:
                ctx_boost = min(0.32, 0.14 * len(ctx_matches))
                score += ctx_boost
                ev_notes.append(
                    f"Context phrases ({', '.join(ctx_matches[:3])}) support {family}"
                )

        core_skills = [s.lower() for s in cfg.get("core_skills", [])]
        matched_core = [s for s in norm_skills if s.lower() in core_skills]
        if matched_core:
            skill_boost = min(0.28, 0.08 * len(matched_core))
            score += skill_boost
            ev_notes.append(
                f"Core ESCO/O*NET skill overlap ({', '.join(matched_core[:4])})"
            )

        scores[family] = round(min(1.0, score), 4)
        evidences_by_family[family] = ev_notes

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    top_family, top_score = ranked[0]
    second_family, second_score = ranked[1]
    margin = top_score - second_score

    # Explicit uncertainty / abstention when evidence is too weak or conflicted
    if top_score < 0.28:
        return OccupationClassification(
            role_family="Unknown / Uncertain",
            confidence="low",
            confidence_score=top_score,
            is_uncertain=True,
            esco_occupations=(),
            onet_soc_codes=(),
            evidence=tuple(evidences_by_family.get(top_family, [])[:3]),
            uncertainty_reason=(
                f"Insufficient occupational evidence (top score {top_score:.2f} < 0.28 threshold)."
            ),
        )

    if margin < 0.06 and top_score < 0.50:
        return OccupationClassification(
            role_family="Unknown / Uncertain",
            confidence="low",
            confidence_score=top_score,
            is_uncertain=True,
            esco_occupations=(),
            onet_soc_codes=(),
            evidence=tuple(
                [
                    *evidences_by_family.get(top_family, [])[:2],
                    *evidences_by_family.get(second_family, [])[:1],
                ]
            ),
            uncertainty_reason=(
                f"Ambiguous role signals between {top_family} ({top_score:.2f}) and "
                f"{second_family} ({second_score:.2f})."
            ),
        )

    confidence: ConfidenceLevel = "high" if top_score >= 0.62 else "medium"
    cfg = occupations_cfg[top_family]
    adj_map: dict[str, float] = cfg.get("adjacent_weights", {})
    secondary_family: RoleFamily | None = None
    if second_score >= 0.34 and adj_map.get(second_family, 0.0) >= 0.65:
        secondary_family = second_family  # type: ignore[assignment]
    return OccupationClassification(
        role_family=top_family,  # type: ignore[arg-type]
        confidence=confidence,
        confidence_score=top_score,
        is_uncertain=False,
        esco_occupations=tuple(cfg.get("esco_occupations", [])),
        onet_soc_codes=tuple(cfg.get("onet_soc_codes", [])),
        evidence=tuple(evidences_by_family[top_family]),
        uncertainty_reason=None,
        secondary_role_family=secondary_family,
    )


def classify_job_occupation(
    title: str | None,
    cleaned_description: str | None,
    extracted_skills: Iterable[str] = (),
) -> OccupationClassification:
    """Classify a job posting using title, description context, and ESCO/O*NET skill priors."""
    return _score_occupation_signals(
        title=title or "",
        context_text=cleaned_description or "",
        extracted_skills=extracted_skills,
    )


def classify_resume_occupation(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
    extracted_skills: Iterable[str] = (),
) -> OccupationClassification:
    """Classify a candidate resume from explicit target/experience text and extracted skills."""
    title_hints: list[str] = []
    body_parts: list[str] = []
    if isinstance(structured_analysis, dict):
        summary = structured_analysis.get("professional_summary")
        if isinstance(summary, str) and summary.strip():
            title_hints.append(summary.strip()[:160])
            body_parts.append(summary.strip())
        work_exp = structured_analysis.get("work_experience")
        if isinstance(work_exp, list):
            for entry in work_exp[:4]:
                if isinstance(entry, str) and entry.strip():
                    title_hints.append(entry.strip()[:100])
                    body_parts.append(entry.strip())
                elif isinstance(entry, dict):
                    parts = [
                        str(entry.get(k)).strip()
                        for k in ("role", "title", "company", "duration")
                        if entry.get(k)
                    ]
                    if parts:
                        joined = " | ".join(parts)
                        title_hints.append(joined[:100])
                        body_parts.append(joined)

    # If no structured sections, use first few non-empty lines as lightweight role header
    raw_lines = [ln.strip() for ln in (extracted_text or "").splitlines() if ln.strip()]
    if not title_hints and raw_lines:
        title_hints.extend(raw_lines[:4])
    if extracted_text:
        body_parts.append(extracted_text)

    return _score_occupation_signals(
        title=" | ".join(title_hints[:3]),
        context_text="\n".join(body_parts),
        extracted_skills=extracted_skills,
    )


def compute_occupation_alignment(
    resume_occ: OccupationClassification,
    job_occ: OccupationClassification,
) -> tuple[float | None, str]:
    """
    Compute deterministic [0.0, 1.0] occupational alignment between resume and job.

    Returns (None, explanation) if either occupation is Unknown / Uncertain so scoring
    dynamically re-normalizes across remaining valid signals without guessing.
    """
    if job_occ.is_out_of_scope and not resume_occ.is_uncertain:
        return (
            0.10,
            "Job role falls outside supported technical domains; low occupational fit applied.",
        )
    if resume_occ.is_uncertain or job_occ.is_uncertain:
        return (
            None,
            "Occupational alignment skipped because candidate or job role family was Unknown / Uncertain.",
        )

    occupations_cfg = load_taxonomy_v2_data()["occupations"]
    adj_map: dict[str, float] = occupations_cfg.get(resume_occ.role_family, {}).get(
        "adjacent_weights", {}
    )
    score = float(adj_map.get(job_occ.role_family, 0.15))

    if resume_occ.role_family == job_occ.role_family:
        note = (
            f"Direct ESCO/O*NET role-family alignment: {job_occ.role_family} ({score * 100:.0f}%)."
        )
    elif (
        job_occ.secondary_role_family == resume_occ.role_family
        or resume_occ.secondary_role_family == job_occ.role_family
    ):
        score = max(score, 0.90)
        matched_bridge = (
            job_occ.secondary_role_family
            if job_occ.secondary_role_family == resume_occ.role_family
            else resume_occ.secondary_role_family
        )
        note = (
            f"Hybrid ESCO/O*NET role-family alignment via secondary family "
            f"{matched_bridge}: {resume_occ.role_family} -> {job_occ.role_family} ({score * 100:.0f}%)."
        )
    elif score >= 0.60:
        note = (
            f"Close ESCO/O*NET adjacent role alignment: {resume_occ.role_family} -> "
            f"{job_occ.role_family} ({score * 100:.0f}%)."
        )
    else:
        note = (
            f"Cross-domain role comparison: {resume_occ.role_family} -> "
            f"{job_occ.role_family} ({score * 100:.0f}%)."
        )
    return round(score, 4), note
