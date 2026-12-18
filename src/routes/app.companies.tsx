import { useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bookmark, BookmarkCheck, Building2, ExternalLink, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { AIPanel, Chip, CompanyLogo, EmptyState, PageHeader, Panel, SkeletonBlock } from "@/components/app/shared";
import { getCompanies, searchJobs, toggleSavedCompany } from "@/lib/api";
import type { Company } from "@/lib/types";

export const Route = createFileRoute("/app/companies")({
  validateSearch: (s: Record<string, unknown>): { company?: string | undefined } => ({ company: typeof s["company"] === "string" ? s["company"] : undefined }),
  head: () => ({ meta: [{ title: "Company Intelligence — CareerPilot AI" }, { name: "description", content: "Research verified employers." }] }),
  component: CompaniesPage,
});

function CompanyCard({ c, onOpen, onToggleSave }: { c: Company; onOpen: () => void; onToggleSave: () => void }) {
  return (
    <div className="surface surface-hover animate-enter flex items-start gap-3 p-4">
      <CompanyLogo name={c.name} />
      <button onClick={onOpen} className="min-w-0 flex-1 text-left">
        <div className="text-sm font-semibold hover:text-primary">{c.name}</div>
        <div className="text-xs text-muted-foreground">{c.industry} · {c.headquarters_city} · {c.open_jobs_count} open roles</div>
      </button>
      <Button size="icon" variant="ghost" aria-label={c.is_saved ? "Unsave company" : "Save company"} onClick={onToggleSave}>
        {c.is_saved ? <BookmarkCheck className="text-primary" /> : <Bookmark />}
      </Button>
    </div>
  );
}

function CompaniesPage() {
  const qc = useQueryClient();
  const { company } = Route.useSearch();
  const navigate = useNavigate({ from: "/app/companies" });
  const [q, setQ] = useState("");

  const { data: companies = [], isLoading } = useQuery({ queryKey: ["companies"], queryFn: getCompanies, retry: 1 });
  const saveMut = useMutation({
    mutationFn: toggleSavedCompany,
    onSuccess: (res) => {
      toast(res.saved ? "Company saved" : "Company removed");
      qc.invalidateQueries({ queryKey: ["companies"] });
    },
  });

  const open = (id?: string) => navigate({ search: { company: id } });
  const selected = companies.find((x) => x.id === company);
  if (selected) return <CompanyDetail c={selected} onBack={() => open(undefined)} />;

  const results = companies.filter((x) => [x.name, x.industry, x.headquarters_city].join(" ").toLowerCase().includes(q.toLowerCase()));
  const saved = companies.filter((c) => c.is_saved);

  return (
    <>
      <PageHeader title="Company Intelligence" description="Verified employers synced from live ATS feeds." />
      <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search companies by name, industry, or city" aria-label="Search companies" className="mb-6 max-w-xl" />
      {isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <SkeletonBlock key={i} className="h-24" />)}</div>
      ) : (
        <>
          {!q && saved.length > 0 && (
            <div className="mb-6">
              <h2 className="mb-2 text-sm font-semibold">Saved companies</h2>
              <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{saved.map((x) => <CompanyCard key={x.id} c={x} onOpen={() => open(x.id)} onToggleSave={() => saveMut.mutate(x.id)} />)}</div>
            </div>
          )}
          <h2 className="mb-2 text-sm font-semibold">{q ? `${results.length} results` : "Verified ATS employers"}</h2>
          {results.length ? (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{results.map((x) => <CompanyCard key={x.id} c={x} onOpen={() => open(x.id)} onToggleSave={() => saveMut.mutate(x.id)} />)}</div>
          ) : (
            <EmptyState
              icon={Building2}
              title="No companies indexed yet"
              description="Sync live jobs in Discover Jobs to populate verified employers from Greenhouse, Lever, Ashby, and SmartRecruiters."
              action={<Button asChild size="sm"><Link to="/app/jobs">Go to Discover Jobs</Link></Button>}
            />
          )}
        </>
      )}
    </>
  );
}

function CompanyDetail({ c, onBack }: { c: Company; onBack: () => void }) {
  const { data: jobs = [] } = useQuery({ queryKey: ["jobs", { q: c.name }], queryFn: () => searchJobs({ q: c.name }), retry: 1 });
  const roles = jobs.filter((j) => j.company_id === c.id || j.company_name === c.name);

  return (
    <>
      <button onClick={onBack} className="mb-4 flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"><ArrowLeft className="size-4" /> All companies</button>
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center">
        <CompanyLogo name={c.name} size="lg" />
        <div className="flex-1"><h1 className="text-2xl font-semibold tracking-tight">{c.name}</h1><p className="text-sm text-muted-foreground">{c.industry} · {c.headquarters_city} · {c.tier}</p></div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" asChild><a href={c.website_url} target="_blank" rel="noreferrer"><ExternalLink /> Website</a></Button>
          <Button size="sm" asChild><a href={c.careers_url} target="_blank" rel="noreferrer">Careers</a></Button>
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title={<span className="flex items-center gap-2"><ShieldCheck className="size-4 text-success" /> Employer Profile</span>} action={<Chip className="bg-success-soft text-success">Verified ATS source</Chip>}>
          <p className="text-sm leading-relaxed">{c.overview}</p>
          {c.india_locations.length > 0 && (
            <>
              <h3 className="mb-1.5 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Hiring hubs</h3>
              <div className="flex flex-wrap gap-1.5">{c.india_locations.map((loc) => <Chip key={loc}>{loc}</Chip>)}</div>
            </>
          )}
        </Panel>
        <AIPanel title="Matched open roles" badge={`${roles.length} active`}>
          {roles.length > 0 ? (
            <ul className="space-y-2">
              {roles.slice(0, 8).map((r) => (
                <li key={r.id}>
                  <Link to="/app/jobs" search={{ job: r.id }} className="flex items-center justify-between rounded-md border border-border bg-card px-3 py-2 text-sm hover:border-primary/30">
                    <div className="min-w-0 pr-2">
                      <div className="truncate font-medium">{r.title}</div>
                      <div className="text-xs text-muted-foreground">{r.location_display} · {r.work_mode}</div>
                    </div>
                    <span className="font-medium text-primary tabular-nums">{r.match_score}%</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">No active jobs currently cached for {c.name}.</p>
          )}
          <Button variant="outline" size="sm" className="mt-4 bg-card" asChild><Link to="/app/interview-prep">Prepare for {c.name}</Link></Button>
        </AIPanel>
      </div>
    </>
  );
}
