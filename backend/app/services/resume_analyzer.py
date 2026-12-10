import re

from app.schemas.resume import ResumeAnalysisData

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{4}\b"
)
_URL_RE = re.compile(r"https?://|www\.|linkedin\.com|github\.com", re.IGNORECASE)
_BULLET_PREFIX_RE = re.compile(r"^[\s\u2022\u2023\u25e6\u2043\-\*\•]+")

_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "profile",
        "about",
        "about me",
        "career objective",
        "objective",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "career history",
    ),
    "education": (
        "education",
        "academic background",
        "qualifications",
        "academic qualifications",
    ),
    "projects": (
        "projects",
        "key projects",
        "personal projects",
        "academic projects",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "certifications & licenses",
    ),
    "technical_skills": (
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
    ),
    "soft_skills": (
        "soft skills",
        "interpersonal skills",
        "personal skills",
    ),
    "languages": (
        "languages",
        "spoken languages",
    ),
}

_HEADER_TO_SECTION: dict[str, str] = {
    alias: section
    for section, aliases in _SECTION_ALIASES.items()
    for alias in aliases
}

_KNOWN_TECHNICAL_SKILLS: tuple[str, ...] = (
    "Python",
    "TypeScript",
    "JavaScript",
    "Java",
    "C++",
    "C#",
    "Go",
    "Rust",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "FastAPI",
    "Django",
    "Flask",
    "React",
    "Next.js",
    "Node.js",
    "Express",
    "Tailwind CSS",
    "HTML",
    "CSS",
    "SQLAlchemy",
    "Alembic",
    "Pydantic",
    "PyTorch",
    "TensorFlow",
    "Scikit-learn",
    "Pandas",
    "NumPy",
    "spaCy",
    "PyMuPDF",
    "Docker",
    "Kubernetes",
    "Terraform",
    "AWS",
    "GCP",
    "Azure",
    "Git",
    "GitHub",
    "Linux",
    "GraphQL",
    "REST API",
    "CI/CD",
)

_KNOWN_SOFT_SKILLS: tuple[str, ...] = (
    "Communication",
    "Leadership",
    "Teamwork",
    "Collaboration",
    "Problem Solving",
    "Critical Thinking",
    "Time Management",
    "Adaptability",
    "Mentoring",
    "Project Management",
    "Stakeholder Management",
    "Attention to Detail",
)

_KNOWN_LANGUAGES: tuple[str, ...] = (
    "English",
    "Spanish",
    "French",
    "German",
    "Hindi",
    "Gujarati",
    "Mandarin",
    "Chinese",
    "Japanese",
    "Korean",
    "Portuguese",
    "Arabic",
    "Italian",
)


def _clean_line(line: str) -> str:
    return _BULLET_PREFIX_RE.sub("", line).strip()


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        normalized = item.strip()
        key = normalized.lower()
        if normalized and key not in seen:
            seen.add(key)
            result.append(normalized)
    return result


def _detect_section_header(line: str) -> str | None:
    candidate = re.sub(r"[:\-\s]+$", "", line.strip()).lower()
    return _HEADER_TO_SECTION.get(candidate)


def _extract_name(lines: list[str]) -> str | None:
    for line in lines[:8]:
        cleaned = line.strip()
        if not cleaned or len(cleaned) > 60:
            continue
        if _detect_section_header(cleaned):
            continue
        if _EMAIL_RE.search(cleaned) or _PHONE_RE.search(cleaned) or _URL_RE.search(cleaned):
            continue
        if any(ch.isdigit() for ch in cleaned):
            continue
        words = [w for w in re.split(r"\s+", cleaned) if w]
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z][A-Za-z'.-]*$", w) for w in words):
            return " ".join(words)
    return None


def _extract_phone(text: str) -> str | None:
    for match in _PHONE_RE.finditer(text):
        candidate = match.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 7 <= len(digits) <= 15:
            return candidate
    return None


def _match_dictionary_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    for term in terms:
        escaped = re.escape(term)
        pattern = rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])"
        if re.search(pattern, text, re.IGNORECASE):
            found.append(term)
    return found


def _split_inline_items(lines: list[str]) -> list[str]:
    items: list[str] = []
    for line in lines:
        cleaned = _clean_line(line)
        if not cleaned:
            continue
        # Strip optional "Category:" prefix (e.g., "Languages: Python, SQL")
        if ":" in cleaned:
            prefix, rest = cleaned.split(":", 1)
            if len(prefix.split()) <= 3 and rest.strip():
                cleaned = rest.strip()
        for part in re.split(r"[,;|/]+", cleaned):
            token = part.strip()
            if token and len(token) <= 60:
                items.append(token)
    return items


def analyze_resume_text(extracted_text: str) -> ResumeAnalysisData:
    """
    Parse extracted resume text into structured career fields.

    Missing information remains None or empty; no fields are fabricated.
    """
    lines = [line.strip() for line in extracted_text.splitlines() if line.strip()]

    email_match = _EMAIL_RE.search(extracted_text)
    email = email_match.group(0) if email_match else None
    phone = _extract_phone(extracted_text)
    full_name = _extract_name(lines)

    sections: dict[str, list[str]] = {key: [] for key in _SECTION_ALIASES}
    current_section: str | None = None

    for line in lines:
        detected = _detect_section_header(line)
        if detected is not None:
            current_section = detected
            continue
        if current_section is not None:
            sections[current_section].append(line)

    summary_lines = [_clean_line(line) for line in sections["summary"] if _clean_line(line)]
    professional_summary = " ".join(summary_lines) if summary_lines else None

    education = _dedupe_preserve_order(
        [_clean_line(line) for line in sections["education"] if _clean_line(line)]
    )
    work_experience = _dedupe_preserve_order(
        [_clean_line(line) for line in sections["experience"] if _clean_line(line)]
    )
    projects = _dedupe_preserve_order(
        [_clean_line(line) for line in sections["projects"] if _clean_line(line)]
    )
    certifications = _dedupe_preserve_order(
        [_clean_line(line) for line in sections["certifications"] if _clean_line(line)]
    )

    tech_from_section = _split_inline_items(sections["technical_skills"])
    tech_from_dict = _match_dictionary_terms(extracted_text, _KNOWN_TECHNICAL_SKILLS)
    technical_skills = _dedupe_preserve_order(tech_from_dict + tech_from_section)

    soft_from_section = _split_inline_items(sections["soft_skills"])
    soft_from_dict = _match_dictionary_terms(extracted_text, _KNOWN_SOFT_SKILLS)
    soft_skills = _dedupe_preserve_order(soft_from_dict + soft_from_section)

    lang_from_section = _split_inline_items(sections["languages"])
    lang_from_dict = _match_dictionary_terms(extracted_text, _KNOWN_LANGUAGES)
    languages = _dedupe_preserve_order(lang_from_dict + lang_from_section)

    return ResumeAnalysisData(
        full_name=full_name,
        email=email,
        phone=phone,
        professional_summary=professional_summary,
        education=education,
        work_experience=work_experience,
        projects=projects,
        certifications=certifications,
        technical_skills=technical_skills,
        soft_skills=soft_skills,
        languages=languages,
    )
