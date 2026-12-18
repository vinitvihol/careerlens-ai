from dataclasses import dataclass
import re
from typing import Any, Callable, Iterable, Literal

# Versioned canonical skill taxonomy & alias map.
# Strict non-equivalence guarantee:
# - "Java" != "JavaScript"
# - "C" != "C++" != "C#"
# - "React" != "React Native"
# - "SQL" != "PostgreSQL" != "MySQL" != "NoSQL"
# - "AWS" != "GCP" != "Azure"

# Maps normalized lowercase alias -> canonical display name.
SKILL_ALIASES: dict[str, str] = {
    # Programming languages
    "python": "Python",
    "python3": "Python",
    "python 3": "Python",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "ecmascript": "JavaScript",
    "es6": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "java": "Java",
    "c": "C",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "c sharp": "C#",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
    "ruby": "Ruby",
    "php": "PHP",
    "swift": "Swift",
    "kotlin": "Kotlin",
    "scala": "Scala",
    "r": "R",
    "bash": "Bash",
    "shell scripting": "Bash",
    # Query & databases
    "sql": "SQL",
    "nosql": "NoSQL",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "psql": "PostgreSQL",
    "mysql": "MySQL",
    "sqlite": "SQLite",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "redis": "Redis",
    "elasticsearch": "Elasticsearch",
    "snowflake": "Snowflake",
    "dynamodb": "DynamoDB",
    # Backend & web frameworks
    "fastapi": "FastAPI",
    "fast api": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "spring": "Spring Boot",
    "spring boot": "Spring Boot",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "express": "Express",
    "express.js": "Express",
    "expressjs": "Express",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "react native": "React Native",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "next js": "Next.js",
    "vue": "Vue.js",
    "vue.js": "Vue.js",
    "vuejs": "Vue.js",
    "angular": "Angular",
    "tailwind": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "flutter": "Flutter",
    # ORM / validation / migrations
    "sqlalchemy": "SQLAlchemy",
    "alembic": "Alembic",
    "pydantic": "Pydantic",
    # Data science / AI / ML / NLP
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "dl": "Deep Learning",
    "natural language processing": "Natural Language Processing",
    "nlp": "Natural Language Processing",
    "pytorch": "PyTorch",
    "torch": "PyTorch",
    "tensorflow": "TensorFlow",
    "tf": "TensorFlow",
    "scikit-learn": "Scikit-learn",
    "scikitlearn": "Scikit-learn",
    "sklearn": "Scikit-learn",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "scipy": "SciPy",
    "spacy": "spaCy",
    "sentence transformers": "Sentence Transformers",
    "sentence-transformers": "Sentence Transformers",
    "hugging face": "Hugging Face",
    "huggingface": "Hugging Face",
    "langchain": "LangChain",
    "pymupdf": "PyMuPDF",
    "data analysis": "Data Analysis",
    "data analytics": "Data Analysis",
    "apache spark": "Apache Spark",
    "pyspark": "Apache Spark",
    "airflow": "Apache Airflow",
    "apache airflow": "Apache Airflow",
    "dbt": "dbt",
    "power bi": "Power BI",
    "powerbi": "Power BI",
    "tableau": "Tableau",
    "excel": "Excel",
    "microsoft excel": "Excel",
    # Cloud, DevOps & Infrastructure
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "GCP",
    "google cloud": "GCP",
    "google cloud platform": "GCP",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "git": "Git",
    "github": "GitHub",
    "gitlab": "GitLab",
    "linux": "Linux",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "ci cd": "CI/CD",
    "github actions": "GitHub Actions",
    "jenkins": "Jenkins",
    "prometheus": "Prometheus",
    "grafana": "Grafana",
    "kafka": "Kafka",
    "apache kafka": "Kafka",
    "rabbitmq": "RabbitMQ",
    # APIs, Auth & Security
    "graphql": "GraphQL",
    "rest": "REST API",
    "rest api": "REST API",
    "rest apis": "REST API",
    "restful": "REST API",
    "restful api": "REST API",
    "restful apis": "REST API",
    "oauth": "OAuth",
    "oauth2": "OAuth",
    "jwt": "JWT",
    "json web token": "JWT",
    "security": "Security",
    "cybersecurity": "Security",
    "cisco": "Cisco",
    # Testing
    "pytest": "Pytest",
    "jest": "Jest",
    "playwright": "Playwright",
    "selenium": "Selenium",
    "qa testing": "QA Testing",
    # Domain skills seen in catalog jobs
    "accounting": "Accounting",
    "bookkeeping": "Bookkeeping",
    "healthcare": "Healthcare",
    "insurance": "Insurance",
    "customer support": "Customer Support",
    "customer service": "Customer Support",
    "documentation": "Documentation",
    "technical writing": "Technical Writing",
    "copywriting": "Copywriting",
}

# Tokens that are too ambiguous for uncontextualized prose scanning
# (e.g., "c", "r", "go", "rust", "torch", "tf", "dl") unless encountered
# in structured skill arrays or inline skill lists.
_PROSE_EXCLUDED_ALIASES = frozenset(
    {
        "c",
        "r",
        "go",
        "torch",
        "tf",
        "dl",
        "spring",
        "security",
        "insurance",
        "documentation",
        "healthcare",
        "accounting",
        "bookkeeping",
        "video",
    }
)

# Precompile prose extraction regexes (longest aliases first to avoid partial shadowing)
_PROSE_ALIASES_SORTED: list[tuple[str, str, re.Pattern[str]]] = []
for _alias, _canonical in sorted(
    SKILL_ALIASES.items(), key=lambda kv: (-len(kv[0]), kv[0])
):
    if _alias in _PROSE_EXCLUDED_ALIASES:
        continue
    _escaped = re.escape(_alias)
    _pattern = re.compile(
        rf"(?<![A-Za-z0-9_+#.]){_escaped}(?![A-Za-z0-9_+#.])",
        re.IGNORECASE,
    )
    _PROSE_ALIASES_SORTED.append((_alias, _canonical, _pattern))

# Special case-sensitive matcher for standalone "Go" in technical lists/prose
_EXACT_GO_RE = re.compile(
    r"(?:(?<=,\s)|(?<=/)|(?<=:\s)|^)\bGo\b(?=\s*(?:,|/|;|\)|$))"
)

_REQUIRED_HEADING_RE = re.compile(
    r"^(?:required(?:\s+skills|\s+qualifications)?|requirements|must\s+have|"
    r"minimum\s+qualifications|what\s+you(?:'ll|\s+will)?\s+need|qualifications)\s*:?$",
    re.IGNORECASE,
)
_PREFERRED_HEADING_RE = re.compile(
    r"^(?:preferred(?:\s+skills|\s+qualifications)?|nice\s+to\s+have|"
    r"bonus(?:\s+skills|\s+points)?|good\s+to\s+have|plus(?:es)?|"
    r"desired\s+skills|optional\s+skills)\s*:?$",
    re.IGNORECASE,
)
_OTHER_SECTION_HEADING_RE = re.compile(
    r"^(?:about(?:\s+us|\s+the\s+role)?|responsibilities|what\s+you(?:'ll|\s+will)?\s+do|"
    r"benefits|perks|compensation|salary|how\s+to\s+apply|overview|summary)\s*:?$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class JobSkillProfile:
    """Normalized required and preferred skill evidence extracted for a job."""

    required_skills: list[str]
    preferred_skills: list[str]
    required_skills_source: Literal["structured_field", "description_extracted", "none"]


@dataclass(frozen=True)
class SkillMatchResult:
    """Deterministic skill comparison outcome between a resume and a job."""

    matched_required: list[str]
    missing_required: list[str]
    matched_preferred: list[str]
    missing_preferred: list[str]
    required_coverage: float | None
    preferred_coverage: float | None
    skill_score: float | None


def normalize_skill_name(raw_skill: str | None) -> str:
    """
    Canonicalize a skill token via SKILL_ALIASES while preserving valid custom
    terms (with normalized whitespace) when no alias rule applies.
    """
    if not raw_skill:
        return ""
    cleaned = re.sub(r"\s+", " ", raw_skill).strip(" \t\r\n,;•-")
    if not cleaned:
        return ""
    lookup_key = cleaned.lower()
    if lookup_key in SKILL_ALIASES:
        return SKILL_ALIASES[lookup_key]
    return cleaned


def normalize_skill_list(skills: Iterable[str] | None) -> list[str]:
    """Normalize and deduplicate skills case-insensitively while preserving order."""
    if not skills:
        return []
    seen: set[str] = set()
    normalized_items: list[str] = []
    for raw in skills:
        if not isinstance(raw, str):
            continue
        canonical = normalize_skill_name(raw)
        if not canonical:
            continue
        key = canonical.lower()
        if key not in seen:
            seen.add(key)
            normalized_items.append(canonical)
    return normalized_items


def extract_skills_from_text(text: str | None) -> list[str]:
    """
    Deterministically extract canonical skills supported by explicit text evidence.
    Never equates distinct technologies or infers unstated skills.
    """
    if not text:
        return []

    found_with_pos: list[tuple[int, str]] = []
    seen_lower: set[str] = set()
    text_lower = text.lower()

    for alias_str, canonical, pattern in _PROSE_ALIASES_SORTED:
        if alias_str.lower() not in text_lower:
            continue
        key = canonical.lower()
        if key in seen_lower:
            continue
        match = pattern.search(text)
        if match is not None:
            seen_lower.add(key)
            found_with_pos.append((match.start(), canonical))

    if "go" not in seen_lower:
        for line in text.splitlines():
            go_match = _EXACT_GO_RE.search(line.strip())
            if go_match is not None:
                seen_lower.add("go")
                found_with_pos.append((0, "Go"))
                break

    found_with_pos.sort(key=lambda item: item[0])
    return [canonical for _pos, canonical in found_with_pos]


def _extract_section_lines(
    cleaned_description: str,
) -> tuple[list[str], list[str]]:
    """
    Extract lines belonging explicitly to Required vs Preferred sections of a
    cleaned job description. Supports inline prefixes like 'Nice to have: Docker, K8s'.
    """
    required_lines: list[str] = []
    preferred_lines: list[str] = []
    current_bucket: Literal["required", "preferred", "other"] | None = None

    for raw_line in cleaned_description.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        # Check standalone heading lines
        heading_candidate = line.rstrip(":").strip()
        if len(heading_candidate) <= 60:
            if _PREFERRED_HEADING_RE.match(line):
                current_bucket = "preferred"
                continue
            if _REQUIRED_HEADING_RE.match(line):
                current_bucket = "required"
                continue
            if _OTHER_SECTION_HEADING_RE.match(line):
                current_bucket = "other"
                continue

        # Check inline prefixes like "Preferred: GraphQL, Redis" or "Bonus: AWS"
        lowered = line.lower()
        inline_pref = re.match(
            r"^(?:preferred(?:\s+skills)?|nice\s+to\s+have|bonus(?:\s+skills)?|good\s+to\s+have|plus)\s*:\s*(.+)$",
            line,
            re.IGNORECASE,
        )
        if inline_pref is not None:
            preferred_lines.append(inline_pref.group(1))
            continue

        inline_req = re.match(
            r"^(?:required(?:\s+skills)?|must\s+have|requirements)\s*:\s*(.+)$",
            line,
            re.IGNORECASE,
        )
        if inline_req is not None:
            required_lines.append(inline_req.group(1))
            continue

        if current_bucket == "preferred":
            preferred_lines.append(line)
        elif current_bucket == "required":
            required_lines.append(line)
        elif "nice to have" in lowered or "bonus points" in lowered:
            preferred_lines.append(line)

    return required_lines, preferred_lines


def extract_job_skill_requirements(
    job_required_skills: list[str] | None,
    cleaned_description: str,
) -> JobSkillProfile:
    """
    Build normalized required and preferred skill lists for a job.

    - Required skills come primarily from `Job.required_skills`.
    - Only when `Job.required_skills` is empty are deterministic skills extracted
      from explicit Requirements/Qualifications sections of `cleaned_description`.
    - Preferred skills are deterministically extracted from explicit Preferred /
      Nice-to-Have / Bonus sections, excluding skills already listed as required.
    """
    structured_required = normalize_skill_list(job_required_skills)
    req_lines, pref_lines = _extract_section_lines(cleaned_description)

    if structured_required:
        required_skills = structured_required
        source: Literal["structured_field", "description_extracted", "none"] = (
            "structured_field"
        )
    else:
        desc_req_text = "\n".join(req_lines)
        extracted_req = extract_skills_from_text(desc_req_text)
        if extracted_req:
            required_skills = extracted_req
            source = "description_extracted"
        else:
            required_skills = []
            source = "none"

    required_keys = {skill.lower() for skill in required_skills}
    raw_preferred = extract_skills_from_text("\n".join(pref_lines))
    preferred_skills = [
        skill for skill in raw_preferred if skill.lower() not in required_keys
    ]

    return JobSkillProfile(
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        required_skills_source=source,
    )


def extract_resume_skills(
    extracted_text: str | None,
    structured_analysis: dict[str, Any] | None,
) -> list[str]:
    """
    Extract and normalize explicit skills from a candidate's parsed resume.
    Combines `structured_analysis.technical_skills` and explicit prose evidence.
    """
    structured_tokens: list[str] = []
    if isinstance(structured_analysis, dict):
        raw_tech = structured_analysis.get("technical_skills")
        if isinstance(raw_tech, list):
            structured_tokens.extend(
                item for item in raw_tech if isinstance(item, str)
            )
    prose_tokens = extract_skills_from_text(extracted_text)
    return normalize_skill_list([*structured_tokens, *prose_tokens])


def compare_skills(
    resume_skills: Iterable[str],
    job_profile: JobSkillProfile | Any,
    *,
    required_subweight: float = 0.80,
    preferred_subweight: float = 0.20,
    normalize_fn: Callable[[Iterable[str] | None], list[str]] = normalize_skill_list,
    pre_normalized_candidate_map: dict[str, str] | None = None,
) -> SkillMatchResult:
    """
    Compare normalized candidate skills against required and preferred job skills.
    Returns matched/missing lists and deterministic [0.0, 1.0] component skill_score.
    """
    candidate_map = (
        pre_normalized_candidate_map
        if pre_normalized_candidate_map is not None
        else {skill.lower(): skill for skill in normalize_fn(resume_skills)}
    )

    matched_required: list[str] = []
    missing_required: list[str] = []
    for req in job_profile.required_skills:
        if req.lower() in candidate_map:
            matched_required.append(req)
        else:
            missing_required.append(req)

    matched_preferred: list[str] = []
    missing_preferred: list[str] = []
    for pref in job_profile.preferred_skills:
        if pref.lower() in candidate_map:
            matched_preferred.append(pref)
        else:
            missing_preferred.append(pref)

    req_total = len(job_profile.required_skills)
    pref_total = len(job_profile.preferred_skills)

    required_coverage = (
        round(len(matched_required) / req_total, 4) if req_total > 0 else None
    )
    preferred_coverage = (
        round(len(matched_preferred) / pref_total, 4) if pref_total > 0 else None
    )

    if required_coverage is not None and preferred_coverage is not None:
        skill_score = (
            required_subweight * required_coverage
            + preferred_subweight * preferred_coverage
        )
    elif required_coverage is not None:
        skill_score = required_coverage
    elif preferred_coverage is not None:
        skill_score = preferred_coverage
    else:
        skill_score = None

    return SkillMatchResult(
        matched_required=matched_required,
        missing_required=missing_required,
        matched_preferred=matched_preferred,
        missing_preferred=missing_preferred,
        required_coverage=required_coverage,
        preferred_coverage=preferred_coverage,
        skill_score=round(skill_score, 4) if skill_score is not None else None,
    )
