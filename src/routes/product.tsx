import { createFileRoute, Link } from "@tanstack/react-router";
import { SimplePage } from "@/components/app/MarketingLayout";

export const Route = createFileRoute("/product")({
  head: () => ({ meta: [{ title: "Product — CareerPilot AI" }, { name: "description", content: "Everything CareerPilot AI does for your job search." }, { property: "og:title", content: "Product — CareerPilot AI" }, { property: "og:description", content: "Everything CareerPilot AI does for your job search." }] }),
  component: () => (
    <SimplePage title="Product">
      <p>CareerPilot AI brings resume intelligence, semantic job discovery, company profiles, email extraction, outreach drafting, Kanban application tracking, and contextual interview practice into one workspace.</p><p>Powered by FastAPI, BAAI/bge-small-en-v1.5 embeddings, Gemini extraction, and Supabase PostgreSQL.</p>
      <p><Link to="/signup" className="font-medium text-primary hover:underline">Start your career journey →</Link></p>
    </SimplePage>
  ),
});
