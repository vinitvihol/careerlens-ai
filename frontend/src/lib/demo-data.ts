import type {
  ActivityItem,
  ApplicationStat,
  CareerProgressItem,
  RecommendedJob,
  ResumeMetricItem,
} from "@/types/dashboard";

/**
 * Demonstration data for Milestone 2 UI foundation.
 * Clearly labelled in the UI; real ML parsing, matching, and database
 * persistence will replace these static fixtures in upcoming milestones.
 */

export const DEMO_PROFILE = {
  name: "Alex Rivera",
  targetRole: "Full-Stack & ML Engineer",
  resumeFileName: "Alex_Rivera_Resume_2026.pdf",
  lastAnalyzedLabel: "Sample preview · Not yet connected to ML parser",
};

export const DEMO_RESUME_SCORE = {
  overall: 84,
  benchmarkNote: "Sample benchmark score (+6 pts vs baseline)",
  metrics: [
    { label: "Technical Skills Alignment", score: 88 },
    { label: "Impact & Measurable Outcomes", score: 79 },
    { label: "ATS Structure & Readability", score: 91 },
    { label: "Role Keyword Coverage", score: 76 },
  ] satisfies ResumeMetricItem[],
};

export const DEMO_JOB_MATCH_SUMMARY = {
  totalMatches: 14,
  highCompatibilityCount: 6,
  topCompatibility: 91,
  topRoleTitle: "Junior Machine Learning Engineer",
  topCompany: "Northstar Labs",
};

export const DEMO_APPLICATION_STATS: ApplicationStat[] = [
  {
    label: "Active Applications",
    value: "18",
    change: "Sample pipeline",
  },
  {
    label: "Interviews Scheduled",
    value: "5",
    change: "27.8% stage rate",
  },
  {
    label: "Skill Gaps Flagged",
    value: "4",
    change: "2 high priority",
  },
  {
    label: "Avg. Match Score",
    value: "82%",
    change: "Across top 10 roles",
  },
];

export const DEMO_RECENT_ACTIVITY: ActivityItem[] = [
  {
    id: "act-1",
    title: "Sample resume breakdown generated",
    detail: "Extracted 18 technical skills and 4 measurable impact bullets (demo).",
    timestamp: "Preview · 2h ago",
    category: "resume",
  },
  {
    id: "act-2",
    title: "High-fit role identified: ML Engineer",
    detail: "91% compatibility with Northstar Labs based on Python & FastAPI overlap.",
    timestamp: "Preview · 5h ago",
    category: "match",
  },
  {
    id: "act-3",
    title: "Skill gap highlighted: Docker & CI/CD",
    detail: "Appears in 7 of 10 saved backend engineering job descriptions.",
    timestamp: "Preview · 1d ago",
    category: "skill",
  },
  {
    id: "act-4",
    title: "Application stage updated",
    detail: "Moved CloudScale AI — Backend Engineer from Applied to Technical Screen.",
    timestamp: "Preview · 2d ago",
    category: "application",
  },
];

export const DEMO_RECOMMENDED_JOBS: RecommendedJob[] = [
  {
    id: "job-1",
    title: "Junior Machine Learning Engineer",
    company: "Northstar Labs",
    location: "Remote · US/Global",
    workMode: "Full-time",
    matchScore: 91,
    matchedSkills: ["Python", "Scikit-learn", "FastAPI", "Pandas"],
    missingSkills: ["MLflow", "Docker"],
    postedAgo: "2d ago",
  },
  {
    id: "job-2",
    title: "Full-Stack Software Engineer (AI)",
    company: "Veloce Analytics",
    location: "Hybrid · New York",
    workMode: "Full-time",
    matchScore: 86,
    matchedSkills: ["TypeScript", "Next.js", "Python", "REST APIs"],
    missingSkills: ["PostgreSQL Indexing"],
    postedAgo: "4d ago",
  },
  {
    id: "job-3",
    title: "Backend Python Engineer",
    company: "CloudScale AI",
    location: "Remote",
    workMode: "Full-time",
    matchScore: 81,
    matchedSkills: ["Python", "FastAPI", "Pydantic", "Git"],
    missingSkills: ["Redis", "Kubernetes"],
    postedAgo: "6d ago",
  },
];

export const DEMO_CAREER_PROGRESS: CareerProgressItem[] = [
  {
    id: "prog-1",
    title: "Core Backend & API Engineering",
    target: "FastAPI, Pydantic, REST design",
    progress: 85,
    statusLabel: "Strong foundation",
  },
  {
    id: "prog-2",
    title: "Applied NLP & Resume Parsing",
    target: "PyMuPDF, spaCy, Scikit-learn",
    progress: 64,
    statusLabel: "In progress",
  },
  {
    id: "prog-3",
    title: "Production Deployment & Containers",
    target: "Docker, CI/CD, PostgreSQL",
    progress: 42,
    statusLabel: "Recommended focus",
  },
];
