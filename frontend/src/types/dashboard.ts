export interface ResumeMetricItem {
  label: string;
  score: number;
}

export interface ApplicationStat {
  label: string;
  value: string;
  change: string;
}

export interface ActivityItem {
  id: string;
  title: string;
  detail: string;
  timestamp: string;
  category: "resume" | "match" | "application" | "skill";
}

export interface RecommendedJob {
  id: string;
  title: string;
  company: string;
  location: string;
  workMode: string;
  matchScore: number;
  matchedSkills: string[];
  missingSkills: string[];
  postedAgo: string;
}

export interface CareerProgressItem {
  id: string;
  title: string;
  target: string;
  progress: number;
  statusLabel: string;
}
