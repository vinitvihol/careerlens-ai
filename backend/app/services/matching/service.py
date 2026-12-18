import hashlib
import logging
import time
from typing import Literal
import uuid

from fastapi import HTTPException, status
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, defer

from app.core.config import Settings
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.matching import (
    ComponentWeights,
    MatchDataCompleteness,
    MatchDetailResponse,
    MatchedJobSummary,
    MatchExplanationDetails,
    MatchingHealthResponse,
    MatchItemResponse,
    MatchListResponse,
    OccupationSummary,
    RelatedSkillNote,
    ScoreBreakdown,
    SenioritySummary,
    SignalContribution,
    SkillEvidenceItem,
    SkillMatchSummary,
)
from app.services.matching.bm25_matcher import (
    build_bm25_index,
    probe_bm25_engine,
    score_with_bm25_index,
)
from app.services.matching.catalog_cache import (
    JobCatalogSnapshot,
    get_catalog_cache,
    get_catalog_cache_stats,
)
from app.services.matching.config import (
    DEFAULT_SCORING_WEIGHTS,
    JM3_METHODOLOGY_DESCRIPTION,
    JM3_SCORING_VERSION,
    JM3_SCORING_WEIGHTS,
    JM3_SKILL_TAXONOMY_VERSION,
    METHODOLOGY_DESCRIPTION,
    PREFERRED_SKILL_SUBWEIGHT,
    REQUIRED_SKILL_SUBWEIGHT,
    SCORING_VERSION,
    SKILL_TAXONOMY_VERSION,
    ScoringWeights,
)
from app.services.matching.occupation_intelligence import (
    OccupationClassification,
    classify_job_occupation,
    classify_resume_occupation,
    compute_occupation_alignment,
)
from app.services.matching.scoring import (
    compute_hybrid_rank_scores,
    compute_hybrid_score,
)
from app.services.matching.semantic_matcher import (
    SemanticMatcher,
    get_semantic_matcher,
)
from app.services.matching.seniority_intelligence import (
    SeniorityProfile,
    classify_job_seniority,
    classify_resume_seniority,
    compute_seniority_alignment,
)
from app.services.matching.skill_intelligence import (
    JobSkillProfile,
    SkillMatchResult,
    compare_skills,
    extract_job_skill_requirements,
    extract_resume_skills,
    normalize_skill_list,
)
from app.services.matching.taxonomy_v2 import (
    JobSkillProfileV2,
    extract_job_skill_requirements_v2,
    extract_resume_skills_v2,
    get_related_resume_skills,
    normalize_skill_list_v2,
)
from app.services.matching.text_preprocessing import (
    build_job_bm25_text,
    build_job_semantic_text,
    build_resume_bm25_query,
    build_resume_semantic_text,
    clean_job_text,
)
from app.services.resume_service import get_owned_resume

logger = logging.getLogger(__name__)


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


EngineVersion = Literal["jm1", "jm3"]

_ENGINE_CONFIG_MAP: dict[EngineVersion, tuple[str, str, str, ScoringWeights]] = {
    "jm1": (
        SCORING_VERSION,
        SKILL_TAXONOMY_VERSION,
        METHODOLOGY_DESCRIPTION,
        DEFAULT_SCORING_WEIGHTS,
    ),
    "jm3": (
        JM3_SCORING_VERSION,
        JM3_SKILL_TAXONOMY_VERSION,
        JM3_METHODOLOGY_DESCRIPTION,
        JM3_SCORING_WEIGHTS,
    ),
}


def _resolve_engine_version(
    settings: Settings, override: EngineVersion | None = None
) -> EngineVersion:
    candidate = (override or getattr(settings, "MATCHING_ENGINE_VERSION", "jm1") or "jm1").strip().lower()
    if candidate not in {"jm1", "jm3"}:
        return "jm1"
    return candidate  # type: ignore[return-value]


def _default_weights_schema(weights: ScoringWeights = DEFAULT_SCORING_WEIGHTS) -> ComponentWeights:
    return ComponentWeights(
        skill=weights.skill,
        semantic=weights.semantic,
        keyword=weights.keyword,
        occupation=weights.occupation,
        seniority=weights.seniority,
    )


def _to_occupation_summary(occ: OccupationClassification | None) -> OccupationSummary | None:
    if occ is None:
        return None
    return OccupationSummary(
        role_family=occ.role_family,
        secondary_role_family=occ.secondary_role_family,
        confidence=occ.confidence,
        confidence_score=occ.confidence_score,
        is_uncertain=occ.is_uncertain,
        esco_occupations=[dict(item) for item in occ.esco_occupations],
        onet_soc_codes=[dict(item) for item in occ.onet_soc_codes],
        evidence=list(occ.evidence),
        uncertainty_reason=occ.uncertainty_reason,
    )


def _to_seniority_summary(sen: SeniorityProfile | None) -> SenioritySummary | None:
    if sen is None:
        return None
    return SenioritySummary(
        tier=sen.tier,
        confidence=sen.confidence,
        is_uncertain=sen.is_uncertain,
        years_min=sen.years_min,
        years_max=sen.years_max,
        evidence=list(sen.evidence),
        uncertainty_reason=sen.uncertainty_reason,
    )


def _validate_matchable_resume(resume: Resume) -> None:
    """Ensure the resume finished extraction before running job matching."""
    if resume.processing_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Resume analysis is not completed yet "
                f"(status: {resume.processing_status})."
            ),
        )
    has_text = bool(resume.extracted_text and resume.extracted_text.strip())
    has_analysis = resume.structured_analysis is not None
    if not has_text and not has_analysis:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Resume has no extracted content available for matching.",
        )


def get_matching_health(
    settings: Settings,
    *,
    engine_version: EngineVersion | None = None,
) -> MatchingHealthResponse:
    """
    Report operational readiness of the hybrid matching engine without triggering
    a lazy SentenceTransformer load or touching any private resume data.
    """
    resolved_engine = _resolve_engine_version(settings, engine_version)
    scoring_ver, taxonomy_ver, _methodology, weights = _ENGINE_CONFIG_MAP[resolved_engine]
    keyword_engine, keyword_fallback_reason = probe_bm25_engine()
    semantic_snap = get_semantic_matcher(settings).get_health_snapshot()

    semantic_available_or_lazy = semantic_snap["enabled"] and semantic_snap[
        "state"
    ] in {"not_loaded", "loading", "ready"}
    degraded_reasons: list[str] = []
    if not semantic_available_or_lazy and semantic_snap["degraded_reason"]:
        degraded_reasons.append(str(semantic_snap["degraded_reason"]))
    if keyword_engine != "bm25s" and keyword_fallback_reason:
        degraded_reasons.append(
            f"BM25 fallback active ({keyword_fallback_reason})"
        )

    degraded_mode = bool(degraded_reasons)
    cache_stats = get_catalog_cache_stats()
    return MatchingHealthResponse(
        status="degraded" if degraded_mode else "operational",
        engine_version=resolved_engine,
        available_engine_versions=["jm1", "jm3"],
        scoring_version=scoring_ver,
        skill_taxonomy_version=taxonomy_ver,
        skill_engine_ready=True,
        keyword_engine=keyword_engine,
        keyword_fallback_reason=keyword_fallback_reason,
        semantic_model_id=semantic_snap["model_id"],
        semantic_enabled=semantic_snap["enabled"],
        semantic_state=semantic_snap["state"],
        semantic_ready=semantic_snap["ready"],
        degraded_mode=degraded_mode,
        degraded_reason="; ".join(degraded_reasons) if degraded_reasons else None,
        cached_job_embeddings=semantic_snap["cached_job_embeddings"],
        catalog_cache_entries=cache_stats["entries"],
        catalog_cache_hits=cache_stats["hits"],
        catalog_cache_misses=cache_stats["misses"],
        default_weights=_default_weights_schema(weights),
    )


def _prepare_job_artifacts(
    jobs: list[Job],
    *,
    engine_version: EngineVersion = "jm1",
) -> tuple[
    list[JobSkillProfile | JobSkillProfileV2],
    list[str],
    list[tuple[str, str]],
    list[OccupationClassification | None],
    list[SeniorityProfile | None],
]:
    profiles: list[JobSkillProfile | JobSkillProfileV2] = []
    bm25_corpus: list[str] = []
    semantic_inputs: list[tuple[str, str]] = []
    occupations: list[OccupationClassification | None] = []
    seniorities: list[SeniorityProfile | None] = []

    for job in jobs:
        cleaned_desc = clean_job_text(job.description)
        if engine_version == "jm3":
            profile: JobSkillProfile | JobSkillProfileV2 = extract_job_skill_requirements_v2(
                job.required_skills, cleaned_desc
            )
            occ: OccupationClassification | None = classify_job_occupation(
                job.title,
                cleaned_desc,
                [
                    *profile.required_skills,
                    *profile.preferred_skills,
                    *profile.mentioned_skills,  # type: ignore[attr-defined]
                ],
            )
            sen: SeniorityProfile | None = classify_job_seniority(
                job.title, job.experience_level, cleaned_desc
            )
        else:
            profile = extract_job_skill_requirements(job.required_skills, cleaned_desc)
            occ = None
            sen = None

        profiles.append(profile)
        occupations.append(occ)
        seniorities.append(sen)

        bm25_text = build_job_bm25_text(
            title=job.title,
            company=job.company,
            location=job.location,
            employment_type=job.employment_type,
            experience_level=job.experience_level,
            required_skills=profile.required_skills,
            preferred_skills=profile.preferred_skills,
            cleaned_description=cleaned_desc,
        )
        bm25_corpus.append(bm25_text)

        sem_text = build_job_semantic_text(
            title=job.title,
            employment_type=job.employment_type,
            experience_level=job.experience_level,
            required_skills=profile.required_skills,
            preferred_skills=profile.preferred_skills,
            cleaned_description=cleaned_desc,
        )
        semantic_inputs.append((str(job.id), sem_text))

    return profiles, bm25_corpus, semantic_inputs, occupations, seniorities


def _get_catalog_snapshot(
    db: Session,
    *,
    engine_version: EngineVersion,
    taxonomy_version: str,
    scoring_version: str,
) -> JobCatalogSnapshot:
    def _build(all_jobs: list[Job], fingerprint: str) -> JobCatalogSnapshot:
        profiles, bm25_corpus, semantic_inputs, occs, sens = _prepare_job_artifacts(
            all_jobs, engine_version=engine_version
        )
        bm25_idx = build_bm25_index(bm25_corpus)
        job_ids = [job.id for job in all_jobs]
        id_to_index = {jid: idx for idx, jid in enumerate(job_ids)}
        has_signals = [
            bool(bm25_corpus[i].strip() or profiles[i].required_skills or profiles[i].preferred_skills)
            for i in range(len(all_jobs))
        ]
        norm_fn = normalize_skill_list_v2 if engine_version == "jm3" else normalize_skill_list
        norm_req_skills = [norm_fn(job.required_skills) for job in all_jobs]
        sem_hashes = [
            hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()
            for _jid, text in semantic_inputs
        ]
        return JobCatalogSnapshot(
            engine_version=engine_version,
            taxonomy_version=taxonomy_version,
            scoring_version=scoring_version,
            fingerprint=fingerprint,
            job_ids=job_ids,
            id_to_index=id_to_index,
            profiles=profiles,
            occupations=occs,
            seniorities=sens,
            bm25_corpus=bm25_corpus,
            bm25_index=bm25_idx,
            semantic_inputs=semantic_inputs,
            has_job_signals=has_signals,
            normalized_required_skills=norm_req_skills,
            semantic_hashes=sem_hashes,
        )

    snapshot, _hit = get_catalog_cache().get_or_build(
        db=db,
        engine_version=engine_version,
        taxonomy_version=taxonomy_version,
        scoring_version=scoring_version,
        builder=_build,
    )
    return snapshot


def _build_match_item(
    *,
    job: Job,
    job_profile: JobSkillProfile | JobSkillProfileV2,
    resume_skills: list[str],
    has_resume_signal: bool,
    semantic_score: float | None,
    keyword_score: float | None,
    has_job_signal: bool,
    degraded_mode: bool,
    degraded_reason: str | None,
    engine_version: EngineVersion = "jm1",
    weights: ScoringWeights = DEFAULT_SCORING_WEIGHTS,
    resume_occupation: OccupationClassification | None = None,
    job_occupation: OccupationClassification | None = None,
    resume_seniority: SeniorityProfile | None = None,
    job_seniority: SeniorityProfile | None = None,
    precomputed_skill_result: SkillMatchResult | None = None,
    precomputed_occ_align: tuple[float | None, str | None] | None = None,
    precomputed_sen_align: tuple[float | None, str | None] | None = None,
    precomputed_normalized_req_skills: list[str] | None = None,
    pre_normalized_candidate_map: dict[str, str] | None = None,
) -> MatchItemResponse:
    normalize_fn = (
        normalize_skill_list_v2 if engine_version == "jm3" else normalize_skill_list
    )
    skill_result = (
        precomputed_skill_result
        if precomputed_skill_result is not None
        else compare_skills(
            resume_skills,
            job_profile,
            required_subweight=REQUIRED_SKILL_SUBWEIGHT,
            preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
            normalize_fn=normalize_fn,
            pre_normalized_candidate_map=pre_normalized_candidate_map,
        )
    )

    occ_score: float | None = None
    occ_note: str | None = None
    sen_score: float | None = None
    sen_note: str | None = None
    related_skills: list[dict[str, str]] | None = None
    if engine_version == "jm3":
        if precomputed_occ_align is not None:
            occ_score, occ_note = precomputed_occ_align
        elif resume_occupation is not None and job_occupation is not None:
            occ_score, occ_note = compute_occupation_alignment(
                resume_occupation, job_occupation
            )
        if precomputed_sen_align is not None:
            sen_score, sen_note = precomputed_sen_align
        elif resume_seniority is not None and job_seniority is not None:
            sen_score, sen_note = compute_seniority_alignment(
                resume_seniority, job_seniority
            )
        related_skills = get_related_resume_skills(
            skill_result.missing_required, resume_skills
        )

    hybrid = compute_hybrid_score(
        skill_result=skill_result,
        job_profile=job_profile,
        semantic_score=semantic_score,
        keyword_score=keyword_score,
        has_resume_signal=has_resume_signal,
        has_resume_skills=bool(resume_skills),
        has_job_signal=has_job_signal,
        job_experience_level=job.experience_level,
        degraded_mode=degraded_mode,
        degraded_reason=degraded_reason,
        weights=weights,
        occupation_score=occ_score,
        occupation_explanation=occ_note,
        seniority_score=sen_score,
        seniority_explanation=sen_note,
        apply_calibration=(engine_version == "jm3"),
        related_resume_skills=related_skills,
    )

    expl_details_schema: MatchExplanationDetails | None = None
    if hybrid.explanation_details is not None:
        d = hybrid.explanation_details
        expl_details_schema = MatchExplanationDetails(
            summary=d.summary,
            matched_required_skills=d.matched_required_skills,
            matched_preferred_skills=d.matched_preferred_skills,
            missing_important_skills=d.missing_important_skills,
            related_resume_skills=[
                RelatedSkillNote(**item) for item in d.related_resume_skills
            ],
            signal_contributions=[
                SignalContribution(
                    signal=sc.signal,
                    raw_score=sc.raw_score,
                    effective_weight=sc.effective_weight,
                    weighted_points=sc.weighted_points,
                    status=sc.status,
                    note=sc.note,
                )
                for sc in d.signal_contributions
            ],
            uncertainties_and_gaps=d.uncertainties_and_gaps,
        )

    return MatchItemResponse(
        job=MatchedJobSummary(
            id=job.id,
            title=job.title,
            company=job.company,
            location=job.location,
            employment_type=job.employment_type,
            experience_level=job.experience_level,
            source_name=job.source_name,
            source_url=job.source_url,
            posted_at=job.posted_at,
            required_skills=(
                precomputed_normalized_req_skills
                if precomputed_normalized_req_skills is not None
                else normalize_fn(job.required_skills)
            ),
        ),
        overall_score=hybrid.overall_score,
        score_breakdown=ScoreBreakdown(
            skill_score=hybrid.skill_score,
            semantic_score=hybrid.semantic_score,
            keyword_score=hybrid.keyword_score,
            occupation_score=hybrid.occupation_score,
            seniority_score=hybrid.seniority_score,
            active_components=hybrid.active_components,
            effective_weights=ComponentWeights(
                skill=hybrid.effective_weights.skill,
                semantic=hybrid.effective_weights.semantic,
                keyword=hybrid.effective_weights.keyword,
                occupation=hybrid.effective_weights.occupation,
                seniority=hybrid.effective_weights.seniority,
            ),
            default_weights=_default_weights_schema(weights),
        ),
        skills=SkillMatchSummary(
            matched_required=skill_result.matched_required,
            missing_required=skill_result.missing_required,
            matched_preferred=skill_result.matched_preferred,
            missing_preferred=skill_result.missing_preferred,
            required_coverage=skill_result.required_coverage,
            preferred_coverage=skill_result.preferred_coverage,
        ),
        data_completeness=MatchDataCompleteness(
            has_resume_skills=hybrid.data_completeness.has_resume_skills,
            has_job_required_skills=hybrid.data_completeness.has_job_required_skills,
            has_job_preferred_skills=hybrid.data_completeness.has_job_preferred_skills,
            required_skills_source=hybrid.data_completeness.required_skills_source,
            has_experience_level=hybrid.data_completeness.has_experience_level,
            semantic_used=hybrid.data_completeness.semantic_used,
        ),
        explanation=hybrid.explanation,
        explanation_details=expl_details_schema,
        job_occupation=(
            _to_occupation_summary(job_occupation) if engine_version == "jm3" else None
        ),
        job_seniority=(
            _to_seniority_summary(job_seniority) if engine_version == "jm3" else None
        ),
    )


def match_resume_to_jobs(
    db: Session,
    current_user: User,
    resume_id: uuid.UUID,
    settings: Settings,
    *,
    limit: int = 20,
    offset: int = 0,
    min_score: float | None = None,
    q: str | None = None,
    location: str | None = None,
    employment_type: str | None = None,
    experience_level: str | None = None,
    include_semantic: bool = True,
    engine_version: EngineVersion | None = None,
    semantic_matcher: SemanticMatcher | None = None,
) -> MatchListResponse:
    """Rank jobs against an authenticated user's resume using local hybrid matching."""
    started = time.perf_counter()
    resolved_engine = _resolve_engine_version(settings, engine_version)
    scoring_ver, taxonomy_ver, methodology_desc, weights = _ENGINE_CONFIG_MAP[
        resolved_engine
    ]
    resume = get_owned_resume(db, current_user, resume_id)
    _validate_matchable_resume(resume)

    stmt = select(Job).options(defer(Job.description))
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(
                Job.title.ilike(pattern, escape="\\"),
                Job.company.ilike(pattern, escape="\\"),
                Job.location.ilike(pattern, escape="\\"),
                Job.description.ilike(pattern, escape="\\"),
                cast(Job.required_skills, Text).ilike(pattern, escape="\\"),
            )
        )
    if location and location.strip():
        stmt = stmt.where(
            Job.location.ilike(f"%{_escape_like(location.strip())}%", escape="\\")
        )
    if employment_type and employment_type.strip():
        stmt = stmt.where(
            func.lower(Job.employment_type) == employment_type.strip().lower()
        )
    if experience_level and experience_level.strip():
        stmt = stmt.where(
            func.lower(Job.experience_level) == experience_level.strip().lower()
        )

    try:
        candidate_jobs = list(
            db.scalars(stmt.order_by(Job.posted_at.desc().nullslast(), Job.id))
        )
    except SQLAlchemyError as exc:
        logger.warning("Database error querying candidate jobs for matching: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve jobs for matching.",
        ) from exc

    if resolved_engine == "jm3":
        resume_skills = extract_resume_skills_v2(
            resume.extracted_text, resume.structured_analysis
        )
        resume_occ: OccupationClassification | None = classify_resume_occupation(
            resume.extracted_text, resume.structured_analysis, resume_skills
        )
        resume_sen: SeniorityProfile | None = classify_resume_seniority(
            resume.extracted_text, resume.structured_analysis
        )
    else:
        resume_skills = extract_resume_skills(
            resume.extracted_text, resume.structured_analysis
        )
        resume_occ = None
        resume_sen = None

    resume_sem_text = build_resume_semantic_text(
        resume.extracted_text, resume.structured_analysis, resume_skills
    )
    resume_bm25_query = build_resume_bm25_query(
        resume.extracted_text, resume.structured_analysis, resume_skills
    )
    has_resume_signal = bool(resume_skills or resume_sem_text.strip())

    matcher = semantic_matcher or get_semantic_matcher(settings)
    if not candidate_jobs:
        kw_engine, kw_reason = probe_bm25_engine()
        snap = matcher.get_health_snapshot()
        degraded_mode = (not snap["enabled"]) or (snap["state"] == "unavailable") or (
            kw_engine != "bm25s"
        )
        return MatchListResponse(
            resume_id=resume.id,
            scoring_version=scoring_ver,
            skill_taxonomy_version=taxonomy_ver,
            methodology=methodology_desc,
            degraded_mode=degraded_mode,
            degraded_reason=snap["degraded_reason"] or kw_reason,
            semantic_state=snap["state"],
            keyword_engine=kw_engine,
            total=0,
            limit=limit,
            offset=offset,
            items=[],
        )

    # Pull public catalog snapshot (cached BM25 index + public job profiles) so
    # filtered list and detail endpoints share identical IDF weights without reparsing.
    snapshot = _get_catalog_snapshot(
        db,
        engine_version=resolved_engine,
        taxonomy_version=taxonomy_ver,
        scoring_version=scoring_ver,
    )
    bm25_res = score_with_bm25_index(resume_bm25_query, snapshot.bm25_index)

    candidate_sem_inputs: list[tuple[str, str]] = []
    candidate_sem_hashes: dict[str, str] = {}
    candidate_artifacts: list[tuple[Any, Any, Any, float, bool, list[str] | None]] = []
    has_snap_norm_req = len(snapshot.normalized_required_skills) == len(snapshot.job_ids)
    has_snap_sem_hashes = len(snapshot.semantic_hashes) == len(snapshot.job_ids)
    for job in candidate_jobs:
        cat_idx = snapshot.id_to_index.get(job.id)
        if cat_idx is not None:
            prof = snapshot.profiles[cat_idx]
            occ = snapshot.occupations[cat_idx]
            sen = snapshot.seniorities[cat_idx]
            kw_score = bm25_res.scores[cat_idx]
            has_sig = snapshot.has_job_signals[cat_idx]
            norm_req = snapshot.normalized_required_skills[cat_idx] if has_snap_norm_req else None
            sem_pair = snapshot.semantic_inputs[cat_idx]
            candidate_sem_inputs.append(sem_pair)
            if has_snap_sem_hashes:
                candidate_sem_hashes[sem_pair[0]] = snapshot.semantic_hashes[cat_idx]
        else:
            p_list, c_list, s_list, o_list, sn_list = _prepare_job_artifacts(
                [job], engine_version=resolved_engine
            )
            prof, occ, sen = p_list[0], o_list[0], sn_list[0]
            kw_score = 0.0
            has_sig = bool(
                c_list[0].strip() or prof.required_skills or prof.preferred_skills
            )
            norm_req = None
            candidate_sem_inputs.append(s_list[0])
        candidate_artifacts.append((prof, occ, sen, kw_score, has_sig, norm_req))

    sem_res = matcher.score_jobs(
        resume_sem_text,
        candidate_sem_inputs,
        include_semantic=include_semantic,
        precomputed_hashes=candidate_sem_hashes or None,
    )

    degraded_reasons: list[str] = []
    if not sem_res.available and sem_res.degraded_reason:
        degraded_reasons.append(sem_res.degraded_reason)
    if bm25_res.engine != "bm25s" and bm25_res.fallback_reason:
        degraded_reasons.append(f"BM25 fallback active ({bm25_res.fallback_reason})")
    degraded_mode = bool(degraded_reasons)
    degraded_reason = "; ".join(degraded_reasons) if degraded_reasons else None

    normalize_fn = (
        normalize_skill_list_v2 if resolved_engine == "jm3" else normalize_skill_list
    )
    candidate_skill_map = {
        skill.lower(): skill for skill in normalize_fn(resume_skills)
    }

    # Pass 1: Score, filter (min_score), sort, and paginate using lightweight scalars only
    ranked_entries: list[
        tuple[
            float,
            float,
            float,
            float,
            str,
            Job,
            Any,
            Any,
            Any,
            float,
            bool,
            float | None,
            list[str] | None,
            SkillMatchResult,
            tuple[float | None, str | None] | None,
            tuple[float | None, str | None] | None,
        ]
    ] = []
    for idx, job in enumerate(candidate_jobs):
        job_profile, job_occ, job_sen, keyword_score, job_has_signal, norm_req = candidate_artifacts[idx]
        sem_score = sem_res.scores.get(str(job.id))
        skill_result = compare_skills(
            resume_skills,
            job_profile,
            required_subweight=REQUIRED_SKILL_SUBWEIGHT,
            preferred_subweight=PREFERRED_SKILL_SUBWEIGHT,
            normalize_fn=normalize_fn,
            pre_normalized_candidate_map=candidate_skill_map,
        )
        occ_align: tuple[float | None, str | None] | None = None
        sen_align: tuple[float | None, str | None] | None = None
        if resolved_engine == "jm3":
            if resume_occ is not None and job_occ is not None:
                occ_align = compute_occupation_alignment(resume_occ, job_occ)
            if resume_sen is not None and job_sen is not None:
                sen_align = compute_seniority_alignment(resume_sen, job_sen)

        overall_s, skill_s, kw_s = compute_hybrid_rank_scores(
            skill_result=skill_result,
            job_profile=job_profile,
            semantic_score=sem_score,
            keyword_score=keyword_score,
            has_resume_signal=has_resume_signal,
            has_job_signal=job_has_signal,
            weights=weights,
            occupation_score=occ_align[0] if occ_align is not None else None,
            seniority_score=sen_align[0] if sen_align is not None else None,
            apply_calibration=(resolved_engine == "jm3"),
        )
        if min_score is not None:
            if overall_s is None or overall_s < min_score:
                continue

        ranked_entries.append(
            (
                -(overall_s if overall_s is not None else -1.0),
                -(skill_s if skill_s is not None else -1.0),
                -(kw_s if kw_s is not None else -1.0),
                -(job.posted_at.timestamp() if job.posted_at is not None else 0.0),
                str(job.id),
                job,
                job_profile,
                job_occ,
                job_sen,
                keyword_score,
                job_has_signal,
                sem_score,
                norm_req,
                skill_result,
                occ_align,
                sen_align,
            )
        )

    ranked_entries.sort(key=lambda entry: entry[:5])

    total = len(ranked_entries)
    paged_entries = ranked_entries[offset : offset + limit]

    # Pass 2: Materialize full Pydantic items & explanations ONLY for the returned page
    paged_items = [
        _build_match_item(
            job=entry[5],
            job_profile=entry[6],
            resume_skills=resume_skills,
            has_resume_signal=has_resume_signal,
            semantic_score=entry[11],
            keyword_score=entry[9],
            has_job_signal=entry[10],
            degraded_mode=degraded_mode,
            degraded_reason=degraded_reason,
            engine_version=resolved_engine,
            weights=weights,
            resume_occupation=resume_occ,
            job_occupation=entry[7],
            resume_seniority=resume_sen,
            job_seniority=entry[8],
            precomputed_skill_result=entry[13],
            precomputed_occ_align=entry[14],
            precomputed_sen_align=entry[15],
            precomputed_normalized_req_skills=entry[12],
            pre_normalized_candidate_map=candidate_skill_map,
        )
        for entry in paged_entries
    ]
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
    logger.info(
        "Matched resume against %d jobs (%s) using keyword=%s semantic=%s degraded=%s in %.1fms",
        len(candidate_jobs),
        resolved_engine,
        bm25_res.engine,
        sem_res.state,
        degraded_mode,
        elapsed_ms,
    )

    return MatchListResponse(
        resume_id=resume.id,
        scoring_version=scoring_ver,
        skill_taxonomy_version=taxonomy_ver,
        methodology=methodology_desc,
        degraded_mode=degraded_mode,
        degraded_reason=degraded_reason,
        semantic_state=sem_res.state,
        keyword_engine=bm25_res.engine,
        total=total,
        limit=limit,
        offset=offset,
        items=paged_items,
    )


def match_resume_to_single_job(
    db: Session,
    current_user: User,
    resume_id: uuid.UUID,
    job_id: uuid.UUID,
    settings: Settings,
    *,
    include_semantic: bool = True,
    engine_version: EngineVersion | None = None,
    semantic_matcher: SemanticMatcher | None = None,
) -> MatchDetailResponse:
    """Compute a detailed hybrid match explanation for one job and one owned resume."""
    resolved_engine = _resolve_engine_version(settings, engine_version)
    scoring_ver, taxonomy_ver, methodology_desc, weights = _ENGINE_CONFIG_MAP[
        resolved_engine
    ]
    resume = get_owned_resume(db, current_user, resume_id)
    _validate_matchable_resume(resume)

    try:
        target_job = db.scalar(select(Job).where(Job.id == job_id))
    except SQLAlchemyError as exc:
        logger.warning("Database error loading job %s for match detail: %s", job_id, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve job details for matching.",
        ) from exc

    if target_job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )

    if resolved_engine == "jm3":
        resume_skills = extract_resume_skills_v2(
            resume.extracted_text, resume.structured_analysis
        )
        resume_occ: OccupationClassification | None = classify_resume_occupation(
            resume.extracted_text, resume.structured_analysis, resume_skills
        )
        resume_sen: SeniorityProfile | None = classify_resume_seniority(
            resume.extracted_text, resume.structured_analysis
        )
    else:
        resume_skills = extract_resume_skills(
            resume.extracted_text, resume.structured_analysis
        )
        resume_occ = None
        resume_sen = None

    resume_sem_text = build_resume_semantic_text(
        resume.extracted_text, resume.structured_analysis, resume_skills
    )
    resume_bm25_query = build_resume_bm25_query(
        resume.extracted_text, resume.structured_analysis, resume_skills
    )
    has_resume_signal = bool(resume_skills or resume_sem_text.strip())

    snapshot = _get_catalog_snapshot(
        db,
        engine_version=resolved_engine,
        taxonomy_version=taxonomy_ver,
        scoring_version=scoring_ver,
    )
    bm25_res = score_with_bm25_index(resume_bm25_query, snapshot.bm25_index)
    target_idx = snapshot.id_to_index.get(target_job.id)

    if target_idx is not None:
        target_profile = snapshot.profiles[target_idx]
        target_occ = snapshot.occupations[target_idx]
        target_sen = snapshot.seniorities[target_idx]
        target_sem_input = snapshot.semantic_inputs[target_idx]
        target_kw_score = bm25_res.scores[target_idx]
        job_has_signal = snapshot.has_job_signals[target_idx]
        target_norm_req = (
            snapshot.normalized_required_skills[target_idx]
            if len(snapshot.normalized_required_skills) == len(snapshot.job_ids)
            else None
        )
        target_sem_hashes = (
            {target_sem_input[0]: snapshot.semantic_hashes[target_idx]}
            if len(snapshot.semantic_hashes) == len(snapshot.job_ids)
            else None
        )
    else:
        p_list, c_list, s_list, o_list, sn_list = _prepare_job_artifacts(
            [target_job], engine_version=resolved_engine
        )
        target_profile, target_occ, target_sen = p_list[0], o_list[0], sn_list[0]
        target_sem_input = s_list[0]
        target_kw_score = 0.0
        target_norm_req = None
        target_sem_hashes = None
        job_has_signal = bool(
            c_list[0].strip()
            or target_profile.required_skills
            or target_profile.preferred_skills
        )

    matcher = semantic_matcher or get_semantic_matcher(settings)
    sem_res = matcher.score_jobs(
        resume_sem_text,
        [target_sem_input],
        include_semantic=include_semantic,
        precomputed_hashes=target_sem_hashes,
    )

    degraded_reasons: list[str] = []
    if not sem_res.available and sem_res.degraded_reason:
        degraded_reasons.append(sem_res.degraded_reason)
    if bm25_res.engine != "bm25s" and bm25_res.fallback_reason:
        degraded_reasons.append(f"BM25 fallback active ({bm25_res.fallback_reason})")
    degraded_mode = bool(degraded_reasons)
    degraded_reason = "; ".join(degraded_reasons) if degraded_reasons else None

    match_item = _build_match_item(
        job=target_job,
        job_profile=target_profile,
        resume_skills=resume_skills,
        has_resume_signal=has_resume_signal,
        semantic_score=sem_res.scores.get(str(target_job.id)),
        keyword_score=target_kw_score,
        has_job_signal=job_has_signal,
        degraded_mode=degraded_mode,
        degraded_reason=degraded_reason,
        engine_version=resolved_engine,
        weights=weights,
        resume_occupation=resume_occ,
        job_occupation=target_occ,
        resume_seniority=resume_sen,
        job_seniority=target_sen,
        precomputed_normalized_req_skills=target_norm_req,
    )

    mentioned_skills: list[str] = []
    evidence_items: list[SkillEvidenceItem] = []
    if isinstance(target_profile, JobSkillProfileV2):
        mentioned_skills = target_profile.mentioned_skills
        evidence_items = [
            SkillEvidenceItem(
                canonical_name=ev.canonical_name,
                category=ev.category,
                matched_text=ev.matched_text,
                requirement_level=ev.requirement_level,
                evidence_source=ev.evidence_source,
                evidence_snippet=ev.evidence_snippet,
                esco_uri=ev.esco_uri,
            )
            for ev in target_profile.evidence
        ]

    return MatchDetailResponse(
        resume_id=resume.id,
        scoring_version=scoring_ver,
        skill_taxonomy_version=taxonomy_ver,
        methodology=methodology_desc,
        degraded_mode=degraded_mode,
        degraded_reason=degraded_reason,
        semantic_state=sem_res.state,
        keyword_engine=bm25_res.engine,
        resume_skills_detected=resume_skills,
        job_required_skills=target_profile.required_skills,
        job_preferred_skills=target_profile.preferred_skills,
        job_mentioned_skills=mentioned_skills,
        job_skill_evidence=evidence_items,
        resume_occupation=(
            _to_occupation_summary(resume_occ) if resolved_engine == "jm3" else None
        ),
        resume_seniority=(
            _to_seniority_summary(resume_sen) if resolved_engine == "jm3" else None
        ),
        match=match_item,
    )
