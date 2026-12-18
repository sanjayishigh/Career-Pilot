import { createFileRoute, Link } from "@tanstack/react-router";
import { SimplePage } from "@/components/app/MarketingLayout";

export const Route = createFileRoute("/privacy")({
  head: () => ({ meta: [{ title: "Privacy — CareerPilot AI" }, { name: "description", content: "How CareerPilot AI handles your data." }, { property: "og:title", content: "Privacy — CareerPilot AI" }, { property: "og:description", content: "How CareerPilot AI handles your data." }] }),
  component: () => (
    <SimplePage title="Privacy">
      <p>You stay in control. Nothing is sent on your behalf without explicit confirmation, and integrations like Gmail use read-only access whose tokens stay exclusively on the backend and can be revoked anytime.</p><p>Your workspace data is isolated per authenticated user with Row-Level Security and private storage.</p>
      <p><Link to="/signup" className="font-medium text-primary hover:underline">Start your career journey →</Link></p>
    </SimplePage>
  ),
});
