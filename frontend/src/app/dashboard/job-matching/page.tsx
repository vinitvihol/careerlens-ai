import { ModuleFoundationView } from "@/components/dashboard/module-foundation-view";

export default function JobMatchingPage() {
  return (
    <ModuleFoundationView
      title="Job Matching"
      description="Compute semantic resume-to-job similarity and transparent multi-factor compatibility scores."
      plannedMilestone="Upcoming ML Matching Milestone"
      capabilities={[
        "TF-IDF and Sentence Transformer similarity scoring between resumes and job specs",
        "Weighted compatibility breakdown across skills, domain, and seniority",
        "Side-by-side comparison of matched qualifications and missing requirements",
      ]}
      previewNotice="Matching algorithms using Scikit-learn and Sentence Transformers are reserved for the ML matching milestone. Sample match scores are shown only on the Overview preview."
    />
  );
}
