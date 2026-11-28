import { ModuleFoundationView } from "@/components/dashboard/module-foundation-view";

export default function ResumeAnalyzerPage() {
  return (
    <ModuleFoundationView
      title="Resume Analyzer"
      description="Upload PDF resumes, parse structured sections with PyMuPDF, and extract technical and professional skills using spaCy."
      plannedMilestone="Upcoming AI/ML Milestone"
      capabilities={[
        "Secure PDF resume upload stored outside Git tracking",
        "Structured extraction of contact summary, education, experience, and projects",
        "Automated technical and soft-skill tagging",
        "Actionable formatting and impact bullet recommendations",
      ]}
      previewNotice="The resume upload and NLP extraction pipeline is not wired up yet. This foundation route defines the navigation and workspace layout before PyMuPDF and spaCy modules are implemented."
    />
  );
}
