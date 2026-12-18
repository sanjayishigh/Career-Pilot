import { useRef, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, ArrowRight, CheckCircle2, Download, FileText, Lightbulb, RefreshCw, Trash2, UploadCloud } from "lucide-react";
import { PolarAngleAxis, PolarGrid, Radar, RadarChart, ResponsiveContainer } from "recharts";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Progress } from "@/components/ui/progress";
import { AIPanel, Bar, Chip, EmptyState, PageHeader, Panel, SkeletonBlock, formatDate } from "@/components/app/shared";
import { deleteResume, getResumeAnalysis, reanalyzeResume, uploadResume } from "@/lib/api";

export const Route = createFileRoute("/app/resume")({
  head: () => ({ meta: [{ title: "Resume Intelligence — CareerPilot AI" }, { name: "description", content: "Analyze your resume strengths, ATS rubric scores, and gaps." }] }),
  component: ResumePage,
});

type UploadState = { kind: "idle" } | { kind: "uploading"; name: string; progress: number } | { kind: "success"; name: string } | { kind: "error"; message: string };

function UploadArea({ targetRole, jobDescription, onDone }: { targetRole: string; jobDescription: string; onDone: () => void }) {
  const [drag, setDrag] = useState(false);
  const [st, setSt] = useState<UploadState>({ kind: "idle" });
  const input = useRef<HTMLInputElement>(null);

  const handle = async (file?: File) => {
    if (!file) return;
    setSt({ kind: "uploading", name: file.name, progress: 10 });
    try {
      await uploadResume(file, (p) => setSt({ kind: "uploading", name: file.name, progress: p }), { targetRole, jobDescription });
      setSt({ kind: "success", name: file.name });
      toast.success("Resume analyzed", { description: "ATS breakdown and skill taxonomy updated." });
      onDone();
    } catch (e) {
      const msg = (e as Error).message;
      setSt({ kind: "error", message: msg });
      toast.error("Resume analysis failed", { description: msg });
    }
  };

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
        onClick={() => input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); handle(e.dataTransfer.files[0]); }}
        className={`flex cursor-pointer flex-col items-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${drag ? "border-primary bg-accent" : "border-border hover:border-primary/40 hover:bg-muted/50"}`}
      >
        <UploadCloud className="size-7 text-primary" />
        <div className="mt-2 text-sm font-medium">Drop your resume here, or click to browse</div>
        <div className="text-xs text-muted-foreground">PDF or DOCX, up to 10 MB</div>
        <input ref={input} type="file" accept=".pdf,.docx" className="sr-only" aria-label="Upload resume" onChange={(e) => handle(e.target.files?.[0])} />
      </div>
      {st.kind === "uploading" && (
        <div className="mt-3 rounded-lg border border-border p-3 text-sm">
          <div className="mb-2 flex justify-between"><span className="truncate">{st.name}</span><span className="tabular-nums text-muted-foreground">{st.progress}%</span></div>
          <Progress value={st.progress} />
        </div>
      )}
      {st.kind === "success" && <div className="mt-3 flex items-center gap-2 rounded-lg bg-success-soft p-3 text-sm text-success"><CheckCircle2 className="size-4" /> {st.name} parsed and stored securely.</div>}
      {st.kind === "error" && <div className="mt-3 flex items-center gap-2 rounded-lg bg-danger-soft p-3 text-sm text-destructive" role="alert"><AlertCircle className="size-4 shrink-0" /> {st.message}</div>}
    </div>
  );
}

function ResumePage() {
  const qc = useQueryClient();
  const [targetRole, setTargetRole] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const { data, isLoading, isError, error, refetch } = useQuery({ queryKey: ["resume"], queryFn: getResumeAnalysis, retry: 1 });

  const reanalyzeMut = useMutation({
    mutationFn: () => reanalyzeResume(targetRole, jobDescription),
    onSuccess: (updated) => {
      toast.success("Resume re-scored against target role");
      qc.setQueryData(["resume"], updated);
      qc.invalidateQueries({ queryKey: ["resume"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Re-analysis failed", { description: e.message }),
  });

  const deleteMut = useMutation({
    mutationFn: deleteResume,
    onSuccess: () => {
      toast("Resume removed");
      qc.setQueryData(["resume"], null);
      qc.invalidateQueries({ queryKey: ["resume"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Delete failed", { description: e.message }),
  });

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: ["resume"] });
    qc.invalidateQueries({ queryKey: ["jobs"] });
    qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
  };

  if (isLoading) {
    return (
      <>
        <PageHeader title="Resume Intelligence" description="Parsing and scoring your resume…" />
        <div className="grid gap-4 lg:grid-cols-3">{[0, 1, 2, 3, 4, 5].map((i) => <SkeletonBlock key={i} className="h-40" />)}</div>
      </>
    );
  }

  if (isError) {
    return (
      <Panel>
        <EmptyState icon={AlertCircle} title="Unable to load resume" description={error instanceof Error ? error.message : "Backend unavailable."} action={<Button size="sm" onClick={() => refetch()}>Retry</Button>} />
      </Panel>
    );
  }

  const targetContextPanel = (
    <Panel title="Target role & job description (optional)">
      <div className="grid gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="target-role">Target role</Label>
          <Input id="target-role" value={targetRole} onChange={(e) => setTargetRole(e.target.value)} placeholder="e.g. Full-stack Engineer, Backend Engineer" />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="target-jd">Target job description (for job-specific compatibility)</Label>
          <Textarea id="target-jd" value={jobDescription} onChange={(e) => setJobDescription(e.target.value)} placeholder="Paste a job description to score keyword and experience alignment…" className="min-h-24" />
        </div>
      </div>
    </Panel>
  );

  if (!data) {
    return (
      <>
        <PageHeader title="Resume Intelligence" description="Upload a PDF or DOCX resume to compute ATS readiness, extract skills, and unlock BGE job matching." />
        <div className="grid gap-4 lg:grid-cols-2">
          <Panel><EmptyState icon={FileText} title="No resume uploaded yet" description="Files are stored privately in your account and parsed with pdfminer.six, python-docx, and spaCy." /><div className="mt-6"><UploadArea targetRole={targetRole} jobDescription={jobDescription} onDone={refreshAll} /></div></Panel>
          {targetContextPanel}
        </div>
      </>
    );
  }

  const pd = data.parsed_data;
  const sizeKb = Math.max(1, Math.round(data.file_size_bytes / 1024));

  return (
    <>
      <PageHeader
        title="Resume Intelligence"
        description="Explainable ATS readiness rubric and structured extraction from your uploaded resume."
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => reanalyzeMut.mutate()} disabled={reanalyzeMut.isPending}>
              <RefreshCw className={reanalyzeMut.isPending ? "animate-spin" : ""} /> Re-analyze
            </Button>
            <Button size="sm" onClick={() => {
              const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
              const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "resume-analysis.json"; a.click();
              toast.success("Analysis exported");
            }}><Download /> Export analysis</Button>
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Panel title="Current resume">
            <div className="flex items-center gap-3 rounded-lg border border-border p-3">
              <div className="grid size-10 place-items-center rounded-lg bg-danger-soft text-destructive"><FileText className="size-5" /></div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium">{data.file_name}</div>
                <div className="text-xs text-muted-foreground">{sizeKb} KB · Uploaded {formatDate(data.uploaded_at)}</div>
              </div>
              <Button variant="ghost" size="icon" aria-label="Remove resume" disabled={deleteMut.isPending} onClick={() => deleteMut.mutate(data.id)}><Trash2 /></Button>
            </div>
            <div className="mt-4"><UploadArea targetRole={targetRole} jobDescription={jobDescription} onDone={refreshAll} /></div>
          </Panel>

          {targetContextPanel}

          <Panel title="Extracted overview">
            <div className="text-base font-semibold">{pd.name || "Name not detected"}</div>
            <div className="text-sm text-muted-foreground">{data.headline}</div>
            <div className="mt-2 flex flex-wrap gap-2 text-xs text-muted-foreground">
              {pd.email && <Chip>{pd.email}</Chip>}
              {pd.phone && <Chip>{pd.phone}</Chip>}
              {pd.links.slice(0, 3).map((l) => <Chip key={l}>{l}</Chip>)}
            </div>
            <p className="mt-3 text-sm leading-relaxed">{data.summary}</p>
            <div className="mt-5 grid gap-5 sm:grid-cols-2">
              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Experience &amp; Internships</h3>
                {[...pd.experience, ...pd.internships].length ? (
                  <ul className="space-y-3">
                    {[...pd.experience, ...pd.internships].map((x, idx) => (
                      <li key={idx} className="text-sm">
                        <div className="font-medium">{x.role} · {x.company} {x.is_internship ? "(Intern)" : ""}</div>
                        {x.years && <div className="text-xs text-muted-foreground">{x.years}</div>}
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-xs text-muted-foreground">No structured experience entries detected.</p>}

                <h3 className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Education</h3>
                {pd.education.length ? pd.education.map((e, i) => (
                  <div key={i} className="mb-2 text-sm"><div className="font-medium">{e.degree}</div><div className="text-xs text-muted-foreground">{e.school} {e.years ? `· ${e.years}` : ""}</div></div>
                )) : <p className="text-xs text-muted-foreground">No education section detected.</p>}
              </div>
              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Projects</h3>
                {pd.projects.length ? (
                  <ul className="space-y-3">{pd.projects.map((p, i) => <li key={i} className="text-sm"><div className="font-medium">{p.name}</div><div className="text-xs text-muted-foreground">{p.description}</div><div className="mt-1 flex flex-wrap gap-1">{p.stack.map((s) => <Chip key={s}>{s}</Chip>)}</div></li>)}</ul>
                ) : <p className="text-xs text-muted-foreground">No projects detected.</p>}

                {(pd.certifications.length > 0 || pd.achievements.length > 0) && (
                  <>
                    <h3 className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Certifications &amp; Achievements</h3>
                    <ul className="space-y-1 text-xs text-muted-foreground">
                      {[...pd.certifications, ...pd.achievements].slice(0, 5).map((c, idx) => <li key={idx}>• {c}</li>)}
                    </ul>
                  </>
                )}
              </div>
            </div>
          </Panel>

          {data.bullet_rewrites.length > 0 && (
            <Panel title="Bullet improvements (evidence-based)">
              <div className="space-y-4">
                {data.bullet_rewrites.map((b, i) => (
                  <div key={i} className="grid gap-2 md:grid-cols-[1fr_auto_1fr] md:items-center">
                    <div className="rounded-lg bg-muted p-3 text-sm text-muted-foreground"><div className="mb-1 text-[10px] font-semibold uppercase">Original</div>{b.before}</div>
                    <ArrowRight className="mx-auto size-4 rotate-90 text-muted-foreground md:rotate-0" />
                    <div className="rounded-lg border border-primary/20 bg-accent p-3 text-sm"><div className="mb-1 text-[10px] font-semibold uppercase text-primary">Suggested</div>{b.after}</div>
                    <div className="text-xs text-muted-foreground md:col-span-3">Why: {b.reason}</div>
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>

        <div className="space-y-4">
          <Panel title="ATS Readiness Estimate">
            <div className="flex items-end gap-2"><span className="text-4xl font-semibold tabular-nums">{data.ats_score}</span><span className="pb-1 text-sm text-muted-foreground">/ 100</span></div>
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              <Chip>Generic Quality: {data.generic_quality_score}/100</Chip>
              {data.job_specific_score !== null && data.job_specific_score !== undefined && (
                <Chip className="bg-accent text-accent-foreground">Job-Specific Fit: {data.job_specific_score}/100</Chip>
              )}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">{data.ats_disclaimer}</p>
            <h3 className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Weighted Rubric Breakdown</h3>
            <ul className="space-y-3">
              {data.ats_breakdown.map((c) => (
                <li key={c.key}>
                  <div className="mb-1 flex justify-between text-xs font-medium">
                    <span>{c.label} ({Math.round(c.weight * 100)}%)</span>
                    <span className="tabular-nums text-muted-foreground">{c.score}/100</span>
                  </div>
                  <Bar value={c.score} />
                  <p className="mt-1 text-[11px] text-muted-foreground">{c.explanation}</p>
                </li>
              ))}
            </ul>
          </Panel>

          <Panel title="Skills coverage">
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={data.coverage} outerRadius="72%">
                  <PolarGrid stroke="var(--border)" />
                  <PolarAngleAxis dataKey="area" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} />
                  <Radar dataKey="score" stroke="var(--primary)" fill="var(--primary)" fillOpacity={0.2} animationDuration={700} />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <Panel title="Technical skills">
            {pd.technical_skills.length ? (
              <ul className="space-y-2.5">{pd.technical_skills.slice(0, 10).map((s) => <li key={s.name}><div className="mb-1 flex justify-between text-xs"><span className="font-medium">{s.name}</span><span className="text-muted-foreground">{s.level}</span></div><Bar value={s.level} /></li>)}</ul>
            ) : <p className="text-xs text-muted-foreground">No technical skills matched from taxonomy.</p>}
            {pd.soft_skills.length > 0 && (
              <>
                <h3 className="mb-2 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Soft skills</h3>
                <div className="flex flex-wrap gap-1.5">{pd.soft_skills.map((s) => <Chip key={s}>{s}</Chip>)}</div>
              </>
            )}
          </Panel>

          <AIPanel title="Recommendations" badge="Rubric analysis">
            <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Recommended titles</h3>
            <div className="flex flex-wrap gap-1.5">{data.recommended_titles.map((t) => <Link key={t} to="/app/jobs" search={{ q: t.split(",")[0] }}><Chip className="bg-card hover:border-primary/40">{t}</Chip></Link>)}</div>
            <h3 className="mb-1.5 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Strengths</h3>
            <ul className="space-y-1.5 text-sm">{data.strengths.map((s) => <li key={s} className="flex gap-2"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" />{s}</li>)}</ul>
            <h3 className="mb-1.5 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Actionable improvements</h3>
            <ul className="space-y-1.5 text-sm">{data.improvements.map((s) => <li key={s} className="flex gap-2"><Lightbulb className="mt-0.5 size-4 shrink-0 text-warning" />{s}</li>)}</ul>
          </AIPanel>
        </div>
      </div>
    </>
  );
}
