export type MatchingEngineVersion = "jm1" | "jm3";

export type SemanticEngineState =
  | "not_loaded"
  | "loading"
  | "ready"
  | "unavailable"
  | "disabled";

export type RequiredSkillsSource =
  | "structured_field"
  | "description_extracted"
  | "none";

export type SeniorityTier =
  | "intern"
  | "entry"
  | "mid"
  | "senior"
  | "lead_staff"
  | "unknown";

export type ConfidenceLevel = "high" | "medium" | "low";

export type SignalContributionStatus =
  | "active"
  | "unavailable"
  | "uncertain"
  | "degraded"
  | string;

export interface SkillMatchSummary {
  matched_required: string[];
  missing_required: string[];
  matched_preferred: string[];
  missing_preferred: string[];
  required_coverage: number | null;
  preferred_coverage: number | null;
}

export interface ComponentWeights {
  skill: number;
  semantic: number;
  keyword: number;
  occupation: number;
  seniority: number;
}

export interface SkillEvidenceItem {
  canonical_name: string;
  category: string;
  matched_text: string;
  requirement_level: "required" | "preferred" | "mentioned";
  evidence_source: string;
  evidence_snippet: string;
  esco_uri: string | null;
}

export interface OccupationSummary {
  role_family: string;
  secondary_role_family: string | null;
  confidence: ConfidenceLevel;
  confidence_score: number;
  is_uncertain: boolean;
  esco_occupations: Array<Record<string, string>>;
  onet_soc_codes: Array<Record<string, string>>;
  evidence: string[];
  uncertainty_reason: string | null;
}

export interface SenioritySummary {
  tier: SeniorityTier;
  confidence: ConfidenceLevel;
  is_uncertain: boolean;
  years_min: number | null;
  years_max: number | null;
  evidence: string[];
  uncertainty_reason: string | null;
}

export interface SignalContribution {
  signal: string;
  raw_score: number | null;
  effective_weight: number;
  weighted_points: number | null;
  status: SignalContributionStatus;
  note: string;
}

export interface RelatedSkillNote {
  missing_required: string;
  related_in_resume: string;
  note: string;
}

export interface MatchExplanationDetails {
  summary: string;
  matched_required_skills: string[];
  matched_preferred_skills: string[];
  missing_important_skills: string[];
  related_resume_skills: RelatedSkillNote[];
  signal_contributions: SignalContribution[];
  uncertainties_and_gaps: string[];
}

export interface ScoreBreakdown {
  skill_score: number | null;
  semantic_score: number | null;
  keyword_score: number | null;
  occupation_score: number | null;
  seniority_score: number | null;
  active_components: string[];
  effective_weights: ComponentWeights;
  default_weights: ComponentWeights;
}

export interface MatchDataCompleteness {
  has_resume_skills: boolean;
  has_job_required_skills: boolean;
  has_job_preferred_skills: boolean;
  required_skills_source: RequiredSkillsSource;
  has_experience_level: boolean;
  semantic_used: boolean;
}

export interface MatchedJobSummary {
  id: string;
  title: string;
  company: string;
  location: string;
  employment_type: string | null;
  experience_level: string | null;
  source_name: string | null;
  source_url: string | null;
  posted_at: string | null;
  required_skills: string[];
}

export interface MatchItemResponse {
  job: MatchedJobSummary;
  overall_score: number | null;
  score_breakdown: ScoreBreakdown;
  skills: SkillMatchSummary;
  data_completeness: MatchDataCompleteness;
  explanation: string[];
  explanation_details: MatchExplanationDetails | null;
  job_occupation: OccupationSummary | null;
  job_seniority: SenioritySummary | null;
}

export interface MatchListResponse {
  resume_id: string;
  scoring_version: string;
  skill_taxonomy_version: string;
  methodology: string;
  degraded_mode: boolean;
  degraded_reason: string | null;
  semantic_state: SemanticEngineState | string;
  keyword_engine: string;
  total: number;
  limit: number;
  offset: number;
  items: MatchItemResponse[];
}

export interface MatchDetailResponse {
  resume_id: string;
  scoring_version: string;
  skill_taxonomy_version: string;
  methodology: string;
  degraded_mode: boolean;
  degraded_reason: string | null;
  semantic_state: SemanticEngineState | string;
  keyword_engine: string;
  resume_skills_detected: string[];
  job_required_skills: string[];
  job_preferred_skills: string[];
  job_mentioned_skills: string[];
  job_skill_evidence: SkillEvidenceItem[];
  resume_occupation: OccupationSummary | null;
  resume_seniority: SenioritySummary | null;
  match: MatchItemResponse;
}

export interface MatchingHealthResponse {
  status: "operational" | "degraded";
  engine_version: MatchingEngineVersion | string;
  available_engine_versions: string[];
  scoring_version: string;
  skill_taxonomy_version: string;
  skill_engine_ready: boolean;
  keyword_engine: string;
  keyword_fallback_reason: string | null;
  semantic_model_id: string;
  semantic_enabled: boolean;
  semantic_state: SemanticEngineState | string;
  semantic_ready: boolean;
  degraded_mode: boolean;
  degraded_reason: string | null;
  cached_job_embeddings: number;
  catalog_cache_entries: number;
  catalog_cache_hits: number;
  catalog_cache_misses: number;
  default_weights: ComponentWeights;
}

export interface MatchQueryParams {
  resume_id: string;
  limit?: number;
  offset?: number;
  min_score?: number;
  q?: string;
  location?: string;
  employment_type?: string;
  experience_level?: string;
  include_semantic?: boolean;
  engine_version?: MatchingEngineVersion;
}

export type MatchSortOption =
  | "relevance"
  | "skill_coverage"
  | "keyword_score"
  | "posted_at";
