from dataclasses import dataclass, field

from app.services.matching.config import (
    DEFAULT_SCORING_WEIGHTS,
    JM3_NO_SKILL_CONFIDENCE_FACTOR,
    JM3_PREFERRED_ONLY_WEIGHT_FACTOR,
    JM3_SEMANTIC_CEIL,
    JM3_SEMANTIC_FLOOR,
    JM3_SPARSE_REQ_BASE,
    JM3_SPARSE_REQ_STEP,
    ScoringWeights,
)
from app.services.matching.skill_intelligence import (
    JobSkillProfile,
    SkillMatchResult,
)
from app.services.matching.taxonomy_v2 import JobSkillProfileV2


@dataclass(frozen=True)
class DataCompleteness:
    """Honest transparency metadata about which signals and job fields existed."""

    has_resume_skills: bool
    has_job_required_skills: bool
    has_job_preferred_skills: bool
    required_skills_source: str
    has_experience_level: bool
    semantic_used: bool


@dataclass(frozen=True)
class EffectiveWeights:
    """Actual component weights applied after re-normalizing available signals."""

    skill: float
    semantic: float
    keyword: float
    occupation: float = 0.0
    seniority: float = 0.0


@dataclass(frozen=True)
class SignalContributionData:
    """Per-signal transparent contribution details."""

    signal: str
    raw_score: float | None
    effective_weight: float
    weighted_points: float | None
    status: str
    note: str


@dataclass(frozen=True)
class ExplanationDetailsData:
    """Structured explanation payload for auditability and UI rendering."""

    summary: str
    matched_required_skills: list[str]
    matched_preferred_skills: list[str]
    missing_important_skills: list[str]
    related_resume_skills: list[dict[str, str]]
    signal_contributions: list[SignalContributionData]
    uncertainties_and_gaps: list[str]


@dataclass(frozen=True)
class HybridScoreResult:
    """Transparent hybrid score breakdown and factual human-readable explanations."""

    overall_score: float | None
    skill_score: float | None
    semantic_score: float | None
    keyword_score: float | None
    active_components: list[str]
    effective_weights: EffectiveWeights
    data_completeness: DataCompleteness
    explanation: list[str]
    occupation_score: float | None = None
    seniority_score: float | None = None
    explanation_details: ExplanationDetailsData | None = None


def _to_percent(unit_score: float | None) -> float | None:
    if unit_score is None:
        return None
    return round(max(0.0, min(1.0, unit_score)) * 100.0, 1)


def calibrate_semantic_unit_score(
    raw_cosine: float | None,
    *,
    floor: float = JM3_SEMANTIC_FLOOR,
    ceil: float = JM3_SEMANTIC_CEIL,
) -> float | None:
    """Monotone piecewise-linear calibration mapping cosine similarity into [0.0, 1.0]."""
    if raw_cosine is None:
        return None
    if ceil <= floor:
        return max(0.0, min(1.0, raw_cosine))
    scaled = (raw_cosine - floor) / (ceil - floor)
    return round(max(0.0, min(1.0, scaled)), 4)


def _resolve_active_signal_scores(
    *,
    skill_result: SkillMatchResult,
    job_profile: JobSkillProfile | JobSkillProfileV2,
    semantic_score: float | None,
    keyword_score: float | None,
    has_resume_signal: bool,
    has_job_signal: bool,
    weights: ScoringWeights,
    occupation_score: float | None,
    seniority_score: float | None,
    apply_calibration: bool,
    semantic_floor: float,
    semantic_ceil: float,
    preferred_only_factor: float,
    sparse_req_base: float,
    sparse_req_step: float,
    no_skill_confidence_factor: float = JM3_NO_SKILL_CONFIDENCE_FACTOR,
) -> tuple[
    float | None,
    dict[str, tuple[float, float]],
    float,
    float | None,
    str | None,
]:
    """Shared deterministic signal weighting math used by both full and lightweight rankers."""
    calibrated_sem = (
        calibrate_semantic_unit_score(semantic_score, floor=semantic_floor, ceil=semantic_ceil)
        if apply_calibration
        else semantic_score
    )
    if not has_resume_signal or not has_job_signal:
        return None, {}, 0.0, calibrated_sem, None

    available_signals: dict[str, tuple[float, float]] = {}
    skill_damping_note: str | None = None
    if skill_result.skill_score is not None and weights.skill > 0:
        skill_w = weights.skill
        if apply_calibration:
            n_req = len(job_profile.required_skills)
            if n_req == 0 and job_profile.preferred_skills:
                skill_w *= preferred_only_factor
                skill_damping_note = (
                    "Preferred-only skill profile: skill weight damped to avoid overweighting optional skills."
                )
            elif 0 < n_req < 4:
                factor = min(1.0, sparse_req_base + sparse_req_step * n_req)
                skill_w *= factor
                skill_damping_note = (
                    f"Sparse required skill evidence ({n_req} skill{'s' if n_req > 1 else ''}): "
                    f"confidence-damped by {factor:.2f}x."
                )
        available_signals["skill"] = (skill_result.skill_score, skill_w)

    if calibrated_sem is not None and weights.semantic > 0:
        available_signals["semantic"] = (calibrated_sem, weights.semantic)
    if keyword_score is not None and weights.keyword > 0:
        available_signals["keyword"] = (keyword_score, weights.keyword)
    if occupation_score is not None and weights.occupation > 0:
        available_signals["occupation"] = (occupation_score, weights.occupation)
    if seniority_score is not None and weights.seniority > 0:
        available_signals["seniority"] = (seniority_score, weights.seniority)

    total_active_weight = sum(w for _val, w in available_signals.values())
    if total_active_weight <= 0:
        return None, {}, 0.0, calibrated_sem, skill_damping_note

    weighted_unit_score = sum(
        val * (w / total_active_weight) for val, w in available_signals.values()
    )
    if apply_calibration and skill_result.skill_score is None:
        weighted_unit_score *= no_skill_confidence_factor
        skill_damping_note = (
            f"No explicit job skills identified: overall confidence damped by "
            f"{no_skill_confidence_factor:.2f}x to prevent irrelevant score inflation."
        )
    overall_score = round(max(0.0, min(1.0, weighted_unit_score)) * 100.0, 1)
    return overall_score, available_signals, total_active_weight, calibrated_sem, skill_damping_note


def compute_hybrid_rank_scores(
    *,
    skill_result: SkillMatchResult,
    job_profile: JobSkillProfile | JobSkillProfileV2,
    semantic_score: float | None,
    keyword_score: float | None,
    has_resume_signal: bool,
    has_job_signal: bool,
    weights: ScoringWeights = DEFAULT_SCORING_WEIGHTS,
    occupation_score: float | None = None,
    seniority_score: float | None = None,
    apply_calibration: bool = False,
    semantic_floor: float = JM3_SEMANTIC_FLOOR,
    semantic_ceil: float = JM3_SEMANTIC_CEIL,
    preferred_only_factor: float = JM3_PREFERRED_ONLY_WEIGHT_FACTOR,
    sparse_req_base: float = JM3_SPARSE_REQ_BASE,
    sparse_req_step: float = JM3_SPARSE_REQ_STEP,
    no_skill_confidence_factor: float = JM3_NO_SKILL_CONFIDENCE_FACTOR,
) -> tuple[float | None, float | None, float | None]:
    """
    Compute exact `(overall_score, skill_score, keyword_score)` for sorting and
    min_score filtering without allocating explanation payloads for unpaginated rows.
    """
    overall_score, available_signals, total_active_weight, _cal_sem, _note = (
        _resolve_active_signal_scores(
            skill_result=skill_result,
            job_profile=job_profile,
            semantic_score=semantic_score,
            keyword_score=keyword_score,
            has_resume_signal=has_resume_signal,
            has_job_signal=has_job_signal,
            weights=weights,
            occupation_score=occupation_score,
            seniority_score=seniority_score,
            apply_calibration=apply_calibration,
            semantic_floor=semantic_floor,
            semantic_ceil=semantic_ceil,
            preferred_only_factor=preferred_only_factor,
            sparse_req_base=sparse_req_base,
            sparse_req_step=sparse_req_step,
            no_skill_confidence_factor=no_skill_confidence_factor,
        )
    )
    if not available_signals or total_active_weight <= 0:
        return None, None, None
    return (
        overall_score,
        _to_percent(skill_result.skill_score),
        _to_percent(keyword_score),
    )


def compute_hybrid_score(
    *,
    skill_result: SkillMatchResult,
    job_profile: JobSkillProfile | JobSkillProfileV2,
    semantic_score: float | None,
    keyword_score: float | None,
    has_resume_signal: bool,
    has_resume_skills: bool,
    has_job_signal: bool,
    job_experience_level: str | None,
    degraded_mode: bool,
    degraded_reason: str | None,
    weights: ScoringWeights = DEFAULT_SCORING_WEIGHTS,
    occupation_score: float | None = None,
    occupation_explanation: str | None = None,
    seniority_score: float | None = None,
    seniority_explanation: str | None = None,
    apply_calibration: bool = False,
    related_resume_skills: list[dict[str, str]] | None = None,
    semantic_floor: float = JM3_SEMANTIC_FLOOR,
    semantic_ceil: float = JM3_SEMANTIC_CEIL,
    preferred_only_factor: float = JM3_PREFERRED_ONLY_WEIGHT_FACTOR,
    sparse_req_base: float = JM3_SPARSE_REQ_BASE,
    sparse_req_step: float = JM3_SPARSE_REQ_STEP,
    no_skill_confidence_factor: float = JM3_NO_SKILL_CONFIDENCE_FACTOR,
) -> HybridScoreResult:
    """
    Combine explicit skill evidence, semantic similarity, BM25 keyword relevance,
    and (in JM-3) occupation + seniority alignment into a transparent 0-100 ranking estimate,
    dynamically re-normalizing weights over available valid signals only.
    """
    completeness = DataCompleteness(
        has_resume_skills=has_resume_skills,
        has_job_required_skills=bool(job_profile.required_skills),
        has_job_preferred_skills=bool(job_profile.preferred_skills),
        required_skills_source=job_profile.required_skills_source,
        has_experience_level=bool(job_experience_level and job_experience_level.strip()),
        semantic_used=semantic_score is not None,
    )

    overall_score, available_signals, total_active_weight, calibrated_sem, skill_damping_note = (
        _resolve_active_signal_scores(
            skill_result=skill_result,
            job_profile=job_profile,
            semantic_score=semantic_score,
            keyword_score=keyword_score,
            has_resume_signal=has_resume_signal,
            has_job_signal=has_job_signal,
            weights=weights,
            occupation_score=occupation_score,
            seniority_score=seniority_score,
            apply_calibration=apply_calibration,
            semantic_floor=semantic_floor,
            semantic_ceil=semantic_ceil,
            preferred_only_factor=preferred_only_factor,
            sparse_req_base=sparse_req_base,
            sparse_req_step=sparse_req_step,
            no_skill_confidence_factor=no_skill_confidence_factor,
        )
    )

    if not has_resume_signal or not has_job_signal:
        reasons: list[str] = []
        if not has_resume_signal:
            reasons.append(
                "Resume has insufficient extracted career text or skills for scoring."
            )
        if not has_job_signal:
            reasons.append(
                "Job listing has insufficient description or skill metadata for scoring."
            )
        return HybridScoreResult(
            overall_score=None,
            skill_score=_to_percent(skill_result.skill_score),
            semantic_score=_to_percent(calibrated_sem),
            keyword_score=_to_percent(keyword_score),
            occupation_score=_to_percent(occupation_score),
            seniority_score=_to_percent(seniority_score),
            active_components=[],
            effective_weights=EffectiveWeights(
                skill=0.0, semantic=0.0, keyword=0.0, occupation=0.0, seniority=0.0
            ),
            data_completeness=completeness,
            explanation=reasons,
            explanation_details=None,
        )

    if total_active_weight <= 0 or overall_score is None:
        return HybridScoreResult(
            overall_score=None,
            skill_score=None,
            semantic_score=None,
            keyword_score=None,
            occupation_score=None,
            seniority_score=None,
            active_components=[],
            effective_weights=EffectiveWeights(
                skill=0.0, semantic=0.0, keyword=0.0, occupation=0.0, seniority=0.0
            ),
            data_completeness=completeness,
            explanation=["No active scoring signals were available for this pair."],
            explanation_details=None,
        )

    def _norm_w(name: str) -> float:
        return (
            round(available_signals[name][1] / total_active_weight, 4)
            if name in available_signals
            else 0.0
        )

    norm_skill_w = _norm_w("skill")
    norm_sem_w = _norm_w("semantic")
    norm_kw_w = _norm_w("keyword")
    norm_occ_w = _norm_w("occupation")
    norm_sen_w = _norm_w("seniority")

    skill_pct = _to_percent(skill_result.skill_score)
    semantic_pct = _to_percent(calibrated_sem)
    keyword_pct = _to_percent(keyword_score)
    occ_pct = _to_percent(occupation_score)
    sen_pct = _to_percent(seniority_score)

    explanation: list[str] = []
    uncertainties: list[str] = []
    if job_profile.required_skills:
        explanation.append(
            f"Matched {len(skill_result.matched_required)} of "
            f"{len(job_profile.required_skills)} explicit required skills."
        )
    else:
        explanation.append(
            "Job listing had no structured required skills; remaining signals re-normalized."
        )
        uncertainties.append("No mandatory required skills were explicitly identified on this job.")

    if skill_damping_note:
        explanation.append(skill_damping_note)
        if skill_result.skill_score is None:
            uncertainties.append(skill_damping_note)

    if skill_result.missing_required:
        preview = ", ".join(skill_result.missing_required[:5])
        suffix = (
            f" (+{len(skill_result.missing_required) - 5} more)"
            if len(skill_result.missing_required) > 5
            else ""
        )
        explanation.append(f"Missing required skills: {preview}{suffix}.")

    if job_profile.preferred_skills:
        explanation.append(
            f"Matched {len(skill_result.matched_preferred)} of "
            f"{len(job_profile.preferred_skills)} preferred skills extracted from description."
        )

    if related_resume_skills:
        rel_pairs = ", ".join(
            f"{r['related_in_resume']} (related to {r['missing_required']})"
            for r in related_resume_skills[:3]
        )
        explanation.append(
            f"Advisory related skills on resume (not counted as exact matches): {rel_pairs}."
        )

    if semantic_pct is not None:
        sem_label = "Calibrated semantic similarity" if apply_calibration else "Semantic similarity"
        explanation.append(
            f"{sem_label} ({semantic_pct:.1f}%) computed locally via all-MiniLM-L6-v2."
        )
    elif degraded_mode:
        reason_note = degraded_reason or "Semantic model unavailable."
        explanation.append(
            f"Degraded mode ({reason_note}) Weights re-normalized across deterministic "
            "signals."
        )
        uncertainties.append(f"Semantic similarity unavailable ({reason_note}).")

    if keyword_pct is not None:
        explanation.append(f"BM25 keyword relevance score: {keyword_pct:.1f}%.")

    if occupation_explanation:
        explanation.append(occupation_explanation)
        if occupation_score is None:
            uncertainties.append(occupation_explanation)

    if seniority_explanation:
        explanation.append(seniority_explanation)
        if seniority_score is None:
            uncertainties.append(seniority_explanation)

    if not completeness.has_experience_level:
        note = "Structured experience_level metadata was not provided on this job listing."
        explanation.append(note)
        uncertainties.append(note)

    signal_contribs: list[SignalContributionData] = []
    if apply_calibration or weights.occupation > 0 or weights.seniority > 0:
        for sig_name, sig_pct, eff_w, default_w, active_note, missing_note in (
            (
                "skill",
                skill_pct,
                norm_skill_w,
                weights.skill,
                f"Matched {len(skill_result.matched_required)}/{len(job_profile.required_skills)} required skills"
                + (f"; {skill_damping_note}" if skill_damping_note else "."),
                "No explicit required or preferred job skills identified.",
            ),
            (
                "semantic",
                semantic_pct,
                norm_sem_w,
                weights.semantic,
                f"Calibrated all-MiniLM-L6-v2 cosine similarity ({semantic_pct}%)."
                if semantic_pct is not None
                else "",
                degraded_reason or "Semantic similarity disabled or unavailable.",
            ),
            (
                "keyword",
                keyword_pct,
                norm_kw_w,
                weights.keyword,
                f"Lucene BM25 lexical term overlap ({keyword_pct}%)." if keyword_pct is not None else "",
                "No lexical BM25 overlap signal.",
            ),
            (
                "occupation",
                occ_pct,
                norm_occ_w,
                weights.occupation,
                occupation_explanation or "ESCO/O*NET occupational alignment.",
                occupation_explanation or "Occupational classification uncertain.",
            ),
            (
                "seniority",
                sen_pct,
                norm_sen_w,
                weights.seniority,
                seniority_explanation or "Evidence-based seniority tier fit.",
                seniority_explanation or "Seniority evidence insufficient on job or resume.",
            ),
        ):
            if default_w <= 0 and sig_pct is None:
                continue
            is_act = sig_name in available_signals
            w_pts = (
                round(sig_pct * eff_w, 1) if (is_act and sig_pct is not None) else None
            )
            status_val = "active" if is_act else ("degraded" if sig_name == "semantic" and degraded_mode else "uncertain")
            signal_contribs.append(
                SignalContributionData(
                    signal=sig_name,
                    raw_score=sig_pct,
                    effective_weight=eff_w,
                    weighted_points=w_pts,
                    status=status_val,
                    note=active_note if is_act else missing_note,
                )
            )

        summary_parts = [f"Relevance estimate {overall_score:.1f}/100"]
        if job_profile.required_skills:
            summary_parts.append(
                f"{len(skill_result.matched_required)}/{len(job_profile.required_skills)} required skills matched"
            )
        if occ_pct is not None:
            summary_parts.append(f"role fit {occ_pct:.0f}%")
        if sen_pct is not None:
            summary_parts.append(f"seniority fit {sen_pct:.0f}%")
        expl_details: ExplanationDetailsData | None = ExplanationDetailsData(
            summary="; ".join(summary_parts) + ".",
            matched_required_skills=list(skill_result.matched_required),
            matched_preferred_skills=list(skill_result.matched_preferred),
            missing_important_skills=list(skill_result.missing_required),
            related_resume_skills=list(related_resume_skills or []),
            signal_contributions=signal_contribs,
            uncertainties_and_gaps=uncertainties,
        )
    else:
        expl_details = None

    return HybridScoreResult(
        overall_score=overall_score,
        skill_score=skill_pct,
        semantic_score=semantic_pct,
        keyword_score=keyword_pct,
        occupation_score=occ_pct,
        seniority_score=sen_pct,
        active_components=list(available_signals.keys()),
        effective_weights=EffectiveWeights(
            skill=norm_skill_w,
            semantic=norm_sem_w,
            keyword=norm_kw_w,
            occupation=norm_occ_w,
            seniority=norm_sen_w,
        ),
        data_completeness=completeness,
        explanation=explanation,
        explanation_details=expl_details,
    )
