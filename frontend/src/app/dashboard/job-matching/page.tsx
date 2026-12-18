import type { Metadata } from "next";

import { JobMatchingWorkspace } from "@/components/job-matching/job-matching-workspace";

export const metadata: Metadata = {
  title: "Job Matching — CareerLens AI",
  description:
    "Rank indexed job opportunities against your analyzed PDF resume using local hybrid JM-1 (default) or JM-3 Stage 3 matching (ESCO/O*NET skills, MiniLM semantic similarity, BM25, occupation, and seniority alignment).",
};

export default function JobMatchingPage() {
  return <JobMatchingWorkspace />;
}
