from dataclasses import dataclass

SCORING_VERSION = "jm1-hybrid-v1"
SKILL_TAXONOMY_VERSION = "v1.0"
JM3_SCORING_VERSION = "jm3-stage3-v1"
JM3_SKILL_TAXONOMY_VERSION = "v2.2-esco-onet"
DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

METHODOLOGY_DESCRIPTION = (
    "Provisional transparent hybrid relevance score combining deterministic canonical "
    "skill evidence (50% default), local all-MiniLM-L6-v2 semantic similarity (35% default), "
    "and BM25 keyword relevance (15% default). Weights are re-normalized across available "
    "valid signals only. Scores are ranking estimates, not hiring probabilities."
)

JM3_METHODOLOGY_DESCRIPTION = (
    "JM-3 Stage 3 ESCO v1.2.1 & O*NET(R) calibrated hybrid relevance score combining "
    "confidence-damped explicit skill alignment (45%), local all-MiniLM-L6-v2 semantic "
    "similarity (20%), BM25 keyword relevance (15%), occupational role-family alignment (12%), "
    "and evidence-first seniority alignment (8%). Weights re-normalize across valid non-uncertain "
    "signals only. Scores are ranking estimates, not hiring probabilities."
)

# Sub-weights inside the deterministic explicit skill component
REQUIRED_SKILL_SUBWEIGHT = 0.80
PREFERRED_SKILL_SUBWEIGHT = 0.20

# Stage 3 explicit skill confidence damping (calibrated strictly on dev/val)
JM3_PREFERRED_ONLY_WEIGHT_FACTOR = 0.45
JM3_SPARSE_REQ_BASE = 0.50
JM3_SPARSE_REQ_STEP = 0.15
JM3_NO_SKILL_CONFIDENCE_FACTOR = 0.78

# Semantic similarity bounds: [0.0, 1.0] identity retained after dev/val ablation
# showed [0.20, 0.78] linear stretching over-amplified cosine variance.
JM3_SEMANTIC_FLOOR = 0.0
JM3_SEMANTIC_CEIL = 1.0

# Saturation constant for mapping non-negative BM25 scores into [0.0, 1.0)
# raw / (raw + BM25_SATURATION_K) avoids min-max distortion on small batches
BM25_SATURATION_K = 5.0

# Character budgets tailored for MiniLM's ~256-token window and BM25 indexing
MAX_SEMANTIC_TEXT_CHARS = 1800
MAX_BM25_TEXT_CHARS = 12000


@dataclass(frozen=True)
class ScoringWeights:
    """Provisional component weights for hybrid relevance scoring."""

    skill: float = 0.50
    semantic: float = 0.35
    keyword: float = 0.15
    occupation: float = 0.0
    seniority: float = 0.0


DEFAULT_SCORING_WEIGHTS = ScoringWeights()
JM3_SCORING_WEIGHTS = ScoringWeights(
    skill=0.45,
    semantic=0.20,
    keyword=0.15,
    occupation=0.12,
    seniority=0.08,
)
