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
      previewNotice="The PostgreSQL applications schema and migrations are ready; application CRUD APIs and UI tracking are scheduled for an upcoming milestone."
    />
  );
}
