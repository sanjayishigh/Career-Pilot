import { useMemo, useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Bookmark, BookmarkCheck, ExternalLink, LayoutGrid, List, MapPin, PenLine, Plus, RefreshCw, SearchX, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Chip, CompanyLogo, EmptyState, MatchScore, PageHeader, Panel, SkeletonBlock } from "@/components/app/shared";
import { createApplication, ingestJobs, searchJobs, toggleSavedJob, type JobQuery } from "@/lib/api";
import type { Job } from "@/lib/types";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/app/jobs")({
  validateSearch: (s: Record<string, unknown>): { job?: string | undefined; q?: string | undefined } => ({
    job: typeof s["job"] === "string" ? s["job"] : undefined,
    q: typeof s["q"] === "string" ? s["q"] : undefined,
  }),
  head: () => ({ meta: [{ title: "Discover Jobs — CareerPilot AI" }, { name: "description", content: "Search and match real jobs with BAAI/bge-small-en-v1.5." }] }),
  component: JobsPage,
});

function formatSalary(j: Job): string {
  if (!j.salary_is_disclosed || (!j.salary_min && !j.salary_max)) return "Salary not listed";
  if (j.currency === "INR") {
    const lo = j.salary_min ? `₹${(j.salary_min / 100000).toFixed(1)}L` : "";
    const hi = j.salary_max ? `₹${(j.salary_max / 100000).toFixed(1)}L` : "";
    return [lo, hi].filter(Boolean).join(" – ");
  }
  const sym = j.currency === "USD" ? "$" : `${j.currency} `;
  const lo = j.salary_min ? `${sym}${Math.round(j.salary_min / 1000)}k` : "";
  const hi = j.salary_max ? `${sym}${Math.round(j.salary_max / 1000)}k` : "";
  return [lo, hi].filter(Boolean).join(" – ");
}

const MODES = ["Remote", "Hybrid", "On-site"] as const;

function JobCard({ j, view, onOpen, onToggleSave }: { j: Job; view: "list" | "grid"; onOpen: () => void; onToggleSave: () => void }) {
  return (
    <article className={cn("surface surface-hover animate-enter flex gap-4 p-4", view === "grid" && "flex-col")}>
      <div className="flex min-w-0 flex-1 gap-3">
        <CompanyLogo name={j.company_name} />
        <div className="min-w-0 flex-1">
          <button onClick={onOpen} className="text-left text-sm font-semibold hover:text-primary">{j.title}</button>
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
            <span>{j.company_name}</span>
            {j.source_platform && <Chip className="text-[10px]">{j.source_platform}</Chip>}
          </div>
          <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
            <span className="flex items-center gap-1"><MapPin className="size-3" />{j.location_display}</span>
            <span>{j.work_mode}</span><span>{j.level}</span><span>{formatSalary(j)}</span><span>{j.posted_days_ago}d ago</span>
          </div>
          <div className="mt-2 flex flex-wrap gap-1">{(j.matched_skills.length ? j.matched_skills : j.all_skills).slice(0, 4).map((s) => <Chip key={s}>{s}</Chip>)}</div>
        </div>
      </div>
      <div className={cn("flex shrink-0 items-center gap-2", view === "list" ? "flex-col items-end justify-between" : "justify-between")}>
        <MatchScore value={j.match_score} />
        <div className="flex gap-1.5">
          <Button variant="outline" size="sm" onClick={onToggleSave} aria-label={j.is_saved ? "Unsave job" : "Save job"}>
            {j.is_saved ? <BookmarkCheck className="text-primary" /> : <Bookmark />}{j.is_saved ? "Saved" : "Save"}
          </Button>
          <Button size="sm" onClick={onOpen}>View</Button>
        </div>
      </div>
    </article>
  );
}

function JobDetail({ j, onTrack }: { j: Job; onTrack: () => void }) {
  return (
    <div className="space-y-5 text-sm">
      <div className="flex flex-wrap gap-2">
        <Chip>{j.work_mode}</Chip>
        <Chip>{j.level}</Chip>
        <Chip>{j.employment_type}</Chip>
        <Chip>{formatSalary(j)}</Chip>
        {j.source_platform && <Chip className="bg-success-soft text-success">{j.source_platform} verified</Chip>}
      </div>
      <div className="rounded-lg border border-primary/15 bg-gradient-ai-soft p-4">
        <div className="mb-1 flex items-center justify-between">
          <span className="font-semibold">Hybrid Relevance Estimate</span>
          <span className="text-lg font-semibold text-primary">{j.match_score}%</span>
        </div>
        <p className="text-muted-foreground">{j.match_explanation}</p>
        <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-muted-foreground sm:grid-cols-4">
          <div className="rounded bg-card p-2">Semantic (55%): <b>{Math.round(j.semantic_similarity * 100)}%</b></div>
          <div className="rounded bg-card p-2">Skills (25%): <b>{Math.round(j.skill_overlap * 100)}%</b></div>
          <div className="rounded bg-card p-2">Exp (10%): <b>{Math.round(j.experience_compatibility * 100)}%</b></div>
          <div className="rounded bg-card p-2">Loc (10%): <b>{Math.round(j.location_compatibility * 100)}%</b></div>
        </div>
        <p className="mt-2 text-[11px] text-muted-foreground">{j.score_disclaimer}</p>
      </div>
      <div className="whitespace-pre-line leading-relaxed text-muted-foreground">{j.description.slice(0, 2200)}</div>
      {j.responsibilities.length > 0 && (
        <div><h3 className="mb-1.5 font-semibold">Responsibilities</h3><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{j.responsibilities.map((r, i) => <li key={i}>{r}</li>)}</ul></div>
      )}
      {j.requirements.length > 0 && (
        <div><h3 className="mb-1.5 font-semibold">Requirements</h3><ul className="list-disc space-y-1 pl-5 text-muted-foreground">{j.requirements.map((r, i) => <li key={i}>{r}</li>)}</ul></div>
      )}
      <div className="grid grid-cols-2 gap-4">
        <div><h3 className="mb-1.5 font-semibold">Matched skills</h3><div className="flex flex-wrap gap-1">{j.matched_skills.length ? j.matched_skills.map((s) => <Chip key={s} className="bg-success-soft text-success">{s}</Chip>) : <span className="text-xs text-muted-foreground">Upload resume to match</span>}</div></div>
        <div><h3 className="mb-1.5 font-semibold">Missing skills</h3><div className="flex flex-wrap gap-1">{j.missing_skills.length ? j.missing_skills.map((s) => <Chip key={s} className="bg-warning-soft">{s}</Chip>) : <span className="text-xs text-muted-foreground">None identified</span>}</div></div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onClick={onTrack}><Plus /> Add to Tracker</Button>
        <Button variant="outline" asChild><Link to="/app/outreach" search={{ job: j.id }}><PenLine /> Generate Outreach Email</Link></Button>
        <Button variant="ghost" asChild><a href={j.apply_url} target="_blank" rel="noreferrer"><ExternalLink /> Apply directly</a></Button>
      </div>
    </div>
  );
}

function JobsPage() {
  const qc = useQueryClient();
  const search = Route.useSearch();
  const navigate = useNavigate({ from: "/app/jobs" });
  const [q, setQ] = useState(search.q ?? "");
  const [f, setF] = useState<JobQuery>({ location: "any", level: "any", type: "any", modes: [], minSalary: 0, maxDays: 0, savedOnly: false, sort: "match" });
  const [view, setView] = useState<"list" | "grid">("list");
  const query = useMemo(() => ({ ...f, q }), [f, q]);

  const { data, isLoading, isError, error, refetch } = useQuery({ queryKey: ["jobs", query], queryFn: () => searchJobs(query), retry: 1 });

  const ingestMut = useMutation({
    mutationFn: () => ingestJobs(6),
    onSuccess: (res) => {
      toast.success(`Synced ${res.jobs_upserted} live jobs`, {
        description: `Checked ${res.sources_checked} ATS boards, generated ${res.embeddings_generated} BGE embeddings.`,
      });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["companies"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Job sync failed", { description: e.message }),
  });

  const saveMut = useMutation({
    mutationFn: toggleSavedJob,
    onSuccess: (res) => {
      toast(res.saved ? "Job saved" : "Removed from saved");
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (e: Error) => toast.error("Save failed", { description: e.message }),
  });

  const trackMut = useMutation({
    mutationFn: (j: Job) =>
      createApplication({
        job_id: j.id,
        company_id: j.company_id ?? null,
        role_title: j.title,
        company_name: j.company_name,
        status: "Saved",
        match_score: j.match_score,
        application_url: j.apply_url,
        next_action: "Tailor resume and apply",
      }),
    onSuccess: () => {
      toast.success("Added to Application Tracker");
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => {
      if (e.message.toLowerCase().includes("already")) {
        toast("Already in your Application Tracker");
      } else {
        toast.error("Failed to track application", { description: e.message });
      }
    },
  });

  const open = (data ?? []).find((j) => j.id === search.job);
  const setOpen = (id?: string) => navigate({ search: (s) => ({ ...s, job: id }) });

  const chips: { label: string; clear: () => void }[] = [];
  if (q) chips.push({ label: `"${q}"`, clear: () => setQ("") });
  if (f.location !== "any") chips.push({ label: f.location!, clear: () => setF({ ...f, location: "any" }) });
  f.modes?.forEach((m) => chips.push({ label: m, clear: () => setF({ ...f, modes: f.modes!.filter((x) => x !== m) }) }));
  if (f.level !== "any") chips.push({ label: f.level!, clear: () => setF({ ...f, level: "any" }) });
  if (f.type !== "any") chips.push({ label: f.type!, clear: () => setF({ ...f, type: "any" }) });
  if (f.maxDays) chips.push({ label: `Last ${f.maxDays} days`, clear: () => setF({ ...f, maxDays: 0 }) });
  const clearAll = () => { setQ(""); setF({ location: "any", level: "any", type: "any", modes: [], minSalary: 0, maxDays: 0, sort: f.sort }); };

  return (
    <>
      <PageHeader
        title="Discover Jobs"
        description="Live roles from Greenhouse, Lever, Ashby, and SmartRecruiters ranked with BAAI/bge-small-en-v1.5."
        actions={
          <Button size="sm" onClick={() => ingestMut.mutate()} disabled={ingestMut.isPending}>
            <RefreshCw className={ingestMut.isPending ? "animate-spin" : ""} />
            {ingestMut.isPending ? "Syncing ATS boards…" : "Sync Live Jobs"}
          </Button>
        }
      />

      <div className="surface mb-4 space-y-3 p-3">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title, skills, company, or keywords" aria-label="Search jobs" />
        <div className="flex flex-wrap items-center gap-2">
          <FilterSelect
            label="Location"
            value={f.location!}
            onChange={(v) => setF({ ...f, location: v })}
            options={[
              ["any", "Any location"],
              ["Bengaluru", "Bengaluru"],
              ["Hyderabad", "Hyderabad"],
              ["Pune", "Pune"],
              ["Chennai", "Chennai"],
              ["Mumbai", "Mumbai"],
              ["Gurugram", "Delhi NCR / Gurugram"],
              ["Remote", "Remote"],
            ]}
          />
          <div className="flex rounded-md border border-input" role="group" aria-label="Work arrangement">
            {MODES.map((m) => {
              const on = f.modes!.includes(m);
              return <button key={m} aria-pressed={on} onClick={() => setF({ ...f, modes: on ? f.modes!.filter((x) => x !== m) : [...f.modes!, m] })} className={cn("h-9 px-3 text-xs font-medium first:rounded-l-md last:rounded-r-md", on ? "bg-accent text-accent-foreground" : "hover:bg-muted")}>{m}</button>;
            })}
          </div>
          <FilterSelect label="Experience" value={f.level!} onChange={(v) => setF({ ...f, level: v })} options={[["any", "Any level"], ["Internship", "Internship"], ["Fresher", "Fresher"], ["Entry", "Entry"], ["Mid", "Mid"], ["Senior", "Senior"], ["Lead", "Lead"]]} />
          <FilterSelect label="Type" value={f.type!} onChange={(v) => setF({ ...f, type: v })} options={[["any", "Any type"], ["Full-time", "Full-time"], ["Contract", "Contract"], ["Internship", "Internship"]]} />
          <FilterSelect label="Date posted" value={String(f.maxDays)} onChange={(v) => setF({ ...f, maxDays: Number(v) })} options={[["0", "Any time"], ["3", "Last 3 days"], ["7", "Last 7 days"], ["14", "Last 14 days"], ["30", "Last 30 days"]]} />
          <Button variant={f.savedOnly ? "secondary" : "outline"} size="sm" className="h-9" aria-pressed={!!f.savedOnly} onClick={() => setF({ ...f, savedOnly: !f.savedOnly })}>
            <Bookmark className="size-3.5" /> Saved only
          </Button>
        </div>
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="text-sm text-muted-foreground">{data?.length ?? 0} results</span>
        {chips.map((c) => <button key={c.label} onClick={c.clear} className="inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-xs text-accent-foreground hover:bg-accent/70">{c.label}<X className="size-3" /><span className="sr-only">Remove filter</span></button>)}
        {chips.length > 0 && <button onClick={clearAll} className="text-xs text-muted-foreground underline-offset-2 hover:underline">Clear all</button>}
        <div className="ml-auto flex items-center gap-2">
          <FilterSelect label="Sort" value={f.sort!} onChange={(v) => setF({ ...f, sort: v as JobQuery["sort"] })} options={[["match", "Best match"], ["relevance", "Semantic similarity"], ["newest", "Newest"]]} />
          <div className="flex rounded-md border border-input">
            <button aria-label="List view" aria-pressed={view === "list"} onClick={() => setView("list")} className={cn("grid size-9 place-items-center rounded-l-md", view === "list" && "bg-muted")}><List className="size-4" /></button>
            <button aria-label="Grid view" aria-pressed={view === "grid"} onClick={() => setView("grid")} className={cn("grid size-9 place-items-center rounded-r-md", view === "grid" && "bg-muted")}><LayoutGrid className="size-4" /></button>
          </div>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-3">{[0, 1, 2].map((i) => <SkeletonBlock key={i} className="h-28" />)}</div>
      ) : isError ? (
        <Panel><EmptyState icon={AlertCircle} title="Failed to load jobs" description={error instanceof Error ? error.message : "Backend error"} action={<Button size="sm" onClick={() => refetch()}>Retry</Button>} /></Panel>
      ) : data && data.length ? (
        <div className={cn("grid gap-3", view === "grid" && "sm:grid-cols-2 xl:grid-cols-3")}>
          {data.map((j) => <JobCard key={j.id} j={j} view={view} onOpen={() => setOpen(j.id)} onToggleSave={() => saveMut.mutate(j.id)} />)}
        </div>
      ) : (
        <EmptyState
          icon={SearchX}
          title="No jobs in your index yet"
          description="Click 'Sync Live Jobs' to fetch verified India & remote openings from Greenhouse, Lever, Ashby, and SmartRecruiters."
          action={<div className="flex gap-2"><Button size="sm" onClick={() => ingestMut.mutate()} disabled={ingestMut.isPending}>Sync Live Jobs</Button>{chips.length > 0 && <Button variant="outline" size="sm" onClick={clearAll}>Clear filters</Button>}</div>}
        />
      )}

      <Sheet open={!!open} onOpenChange={(o) => !o && setOpen(undefined)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
          {open && <>
            <SheetHeader className="mb-4 text-left"><div className="flex items-center gap-3"><CompanyLogo name={open.company_name} size="lg" /><div><SheetTitle>{open.title}</SheetTitle><SheetDescription>{open.company_name} · {open.location_display} · posted {open.posted_days_ago}d ago</SheetDescription></div></div></SheetHeader>
            <JobDetail j={open} onTrack={() => trackMut.mutate(open)} />
          </>}
        </SheetContent>
      </Sheet>
    </>
  );
}

function FilterSelect({ label, value, onChange, options }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][] }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className="h-9 w-auto min-w-[120px] text-xs" aria-label={label}><SelectValue /></SelectTrigger>
      <SelectContent>{options.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent>
    </Select>
  );
}
