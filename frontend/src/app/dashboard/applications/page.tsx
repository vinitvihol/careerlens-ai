import { ModuleFoundationView } from "@/components/dashboard/module-foundation-view";

export default function ApplicationsPage() {
  return (
    <ModuleFoundationView
      title="Applications"
      description="Track job applications from saved opportunities through screening, technical interviews, and offers."
      plannedMilestone="Upcoming Full-Stack Milestone"
      capabilities={[
        "Kanban and table views for Saved, Applied, Interviewing, and Offer stages",
        "Link each application to the exact resume version submitted",
        "Track follow-up dates, recruiter notes, and compatibility snapshots",
      ]}
      previewNotice="Application CRUD endpoints and PostgreSQL models are scheduled after database configuration is approved."
    />
  );
}
