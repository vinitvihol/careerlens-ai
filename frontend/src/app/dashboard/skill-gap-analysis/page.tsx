import { ModuleFoundationView } from "@/components/dashboard/module-foundation-view";

export default function SkillGapAnalysisPage() {
  return (
    <ModuleFoundationView
      title="Skill Gap Analysis"
      description="Identify missing technical and professional competencies across your target roles and prioritize high-leverage learning."
      plannedMilestone="Upcoming ML Analytics Milestone"
      capabilities={[
        "Compare extracted resume skills against target job requirement clusters",
        "Rank missing skills by frequency across saved opportunities",
        "Suggest resume phrasing updates where skills are already demonstrated in projects",
      ]}
      previewNotice="Automated skill gap extraction will connect to the spaCy/ML pipeline in a future milestone."
    />
  );
}
