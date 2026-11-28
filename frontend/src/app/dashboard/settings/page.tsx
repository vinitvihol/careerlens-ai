import { BackendHealthPanel } from "@/components/dashboard/backend-health-panel";
import { ModuleFoundationView } from "@/components/dashboard/module-foundation-view";

export default function SettingsPage() {
  return (
    <ModuleFoundationView
      title="Settings"
      description="Inspect live backend connectivity, environment configuration, and workspace preferences."
      plannedMilestone="Milestone 2 · Live API Health"
      capabilities={[
        "Live FastAPI health check verification via NEXT_PUBLIC_API_BASE_URL",
        "Dark and light theme preference persistence in browser storage",
        "Future profile and authentication preferences (planned)",
      ]}
      previewNotice="Account authentication and database-backed user preferences are not implemented yet. Below is the live health monitor connected to the FastAPI backend."
    >
      <BackendHealthPanel />
    </ModuleFoundationView>
  );
}
