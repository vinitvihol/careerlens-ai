import { ModuleFoundationView } from "@/components/dashboard/module-foundation-view";

export default function JobDiscoveryPage() {
  return (
    <ModuleFoundationView
      title="Job Discovery"
      description="Browse, import, and organize target job descriptions to evaluate compatibility against your resume profile."
      plannedMilestone="Upcoming Backend & Data Milestone"
      capabilities={[
        "Search and filter curated or user-submitted job opportunities",
        "Parse required vs. preferred skills from job descriptions",
        "Save target roles for compatibility scoring and application tracking",
      ]}
      previewNotice="Job catalog persistence requires database setup and job ingestion endpoints, which are intentionally deferred until database infrastructure is approved."
    />
  );
}
