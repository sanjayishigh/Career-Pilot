import { createFileRoute, Link } from "@tanstack/react-router";
import { SimplePage } from "@/components/app/MarketingLayout";

export const Route = createFileRoute("/about")({
  head: () => ({ meta: [{ title: "About — CareerPilot AI" }, { name: "description", content: "The team and thinking behind CareerPilot AI." }, { property: "og:title", content: "About — CareerPilot AI" }, { property: "og:description", content: "The team and thinking behind CareerPilot AI." }] }),
  component: () => (
    <SimplePage title="About">
      <p>Job searching is a second job. CareerPilot AI exists to make it calmer: fewer tabs, clearer priorities, and honest guidance about where you stand.</p><p>We label estimates as estimates and never present unverified reports as facts.</p>
      <p><Link to="/signup" className="font-medium text-primary hover:underline">Start your career journey →</Link></p>
    </SimplePage>
  ),
});
