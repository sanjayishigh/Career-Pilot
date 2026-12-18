import { createFileRoute, Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle, Bookmark, BookmarkCheck, Briefcase, CalendarClock, FileText, FileUp,
  Inbox, MailCheck, MessageSquareText, PenLine, RefreshCw, Search, Send,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { AIPanel, Bar, Chip, CompanyLogo, EmptyState, MatchScore, MetricCard, Panel, PriorityBadge, SkeletonBlock, formatDate } from "@/components/app/shared";
import { ActivityChart } from "@/components/app/ActivityChart";
import { getDashboardSummary, getProfile, toggleSavedJob } from "@/lib/api";
import type { ApplicationStatus, Priority } from "@/lib/types";

export const Route = createFileRoute("/app/")({
  head: () => ({ meta: [{ title: "Overview — CareerPilot AI" }, { name: "description", content: "Your daily job search overview." }] }),
  component: Overview,
});

const STAGES: ApplicationStatus[] = ["Saved", "Applied", "Assessment", "Interviewing", "Offer", "Rejected"];

function Overview() {
  const qc = useQueryClient();
  const { data: profile } = useQuery({ queryKey: ["profile"], queryFn: getProfile, retry: 1 });
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: getDashboardSummary,
    retry: 1,
  });

  const saveMut = useMutation({
    mutationFn: toggleSavedJob,
    onSuccess: (res) => {
      toast(res.saved ? "Job saved" : "Removed from saved");
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (e: Error) => toast.error("Failed to save job", { description: e.message }),
  });

  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const firstName = profile?.first_name || "there";

  if (isLoading) {
    return (
      <div className="space-y-6">
        <SkeletonBlock className="h-16 w-80" />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <SkeletonBlock key={i} className="h-28" />)}</div>
        <div className="grid gap-4 lg:grid-cols-3"><SkeletonBlock className="h-80 lg:col-span-2" /><SkeletonBlock className="h-80" /></div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <Panel>
        <EmptyState
          icon={AlertCircle}
          title="Could not load dashboard"
          description={error instanceof Error ? error.message : "Backend service unreachable. Start FastAPI on port 8000."}
          action={<Button size="sm" onClick={() => refetch()}><RefreshCw /> Retry</Button>}
        />
      </Panel>
    );
  }

  const totalPipeline = Math.max(1, STAGES.reduce((acc, s) => acc + (data.pipeline_counts[s] ?? 0), 0));
  const prep = data.interview_prep_progress;

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-3 pb-2">
        <h1 className="font-display text-5xl leading-[1.05] sm:text-6xl">{greet}, <em>{firstName}</em></h1>
        <p className="text-sm text-muted-foreground">
          You have {data.upcoming_interviews.length} upcoming interviews, {data.pending_assessments.length} pending assessments, and {data.reply_needed_count} emails needing a reply.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard label="Resume ATS Score" value={data.latest_resume ? data.latest_resume.ats_score : "—"} hint={data.latest_resume ? "Weighted readiness estimate" : "Upload resume to score"} icon={FileText} />
        <MetricCard label="Active Applications" value={data.active_applications_count} hint={`${data.applications_sent_count} submitted`} icon={Send} delay={40} />
        <MetricCard label="Recruiter Replies" value={data.recruiter_replies_count} hint={`${data.reply_needed_count} need response`} icon={MailCheck} delay={80} />
        <MetricCard label="Upcoming Interviews" value={data.upcoming_interviews.length} hint={`${data.total_jobs_matched} strong job matches`} icon={CalendarClock} delay={120} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Application activity · last 30 days" className="lg:col-span-2" action={<div className="flex gap-3 text-xs text-muted-foreground"><span className="flex items-center gap-1"><span className="size-2 rounded-full bg-chart-1" />Applications</span><span className="flex items-center gap-1"><span className="size-2 rounded-full bg-chart-3" />Replies</span></div>}>
          <ActivityChart data={data.activity_30d} height={280} />
        </Panel>

        <AIPanel title="Resume & Prep Snapshot" badge="Live data">
          {data.latest_resume ? (
            <div className="space-y-3">
              <div className="flex items-baseline justify-between">
                <span className="text-sm font-medium truncate">{data.latest_resume.file_name}</span>
                <span className="text-2xl font-semibold tabular-nums">{data.latest_resume.ats_score}<span className="text-xs text-muted-foreground">/100</span></span>
              </div>
              <ul className="space-y-2">
                {data.latest_resume.ats_breakdown.slice(0, 4).map((b) => (
                  <li key={b.key}>
                    <div className="mb-1 flex justify-between text-xs">
                      <span>{b.label} ({Math.round(b.weight * 100)}%)</span>
                      <span className="tabular-nums text-muted-foreground">{b.score}</span>
                    </div>
                    <Bar value={b.score} />
                  </li>
                ))}
              </ul>
              <Button asChild size="sm" variant="outline" className="w-full bg-card"><Link to="/app/resume">Open Resume Intelligence</Link></Button>
            </div>
          ) : (
            <div className="space-y-3 text-sm">
              <p className="text-muted-foreground">Upload your PDF or DOCX resume to unlock ATS rubric scoring and semantic job matching.</p>
              <Button asChild size="sm"><Link to="/app/resume"><FileUp /> Upload Resume</Link></Button>
            </div>
          )}

          <div className="mt-5 border-t border-border/60 pt-4">
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="flex items-center gap-1.5 font-medium"><MessageSquareText className="size-3.5 text-primary" /> Interview Prep Progress</span>
              <span className="tabular-nums">{prep.completed_items}/{prep.total_items}</span>
            </div>
            <Progress value={prep.completion_pct} className="h-1.5" />
            <Link to="/app/interview-prep" className="mt-2 inline-block text-xs font-medium text-primary hover:underline">
              {prep.sessions_count ? `${prep.sessions_count} prep session(s) active` : "Start interview prep →"}
            </Link>
          </div>
        </AIPanel>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Top job recommendations" className="lg:col-span-2" action={<Link to="/app/jobs" className="text-xs font-medium text-primary hover:underline">View all</Link>}>
          {data.top_jobs.length ? (
            <ul className="divide-y divide-border">
              {data.top_jobs.map((j) => (
                <li key={j.id} className="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
                  <CompanyLogo name={j.company_name} />
                  <Link to="/app/jobs" search={{ job: j.id }} className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium hover:text-primary">{j.title}</div>
                    <div className="truncate text-xs text-muted-foreground">{j.company_name} · {j.location_display} · {j.work_mode}</div>
                  </Link>
                  <MatchScore value={j.match_score} />
                  <Button size="icon" variant="ghost" aria-label={j.is_saved ? "Unsave job" : "Save job"} onClick={() => saveMut.mutate(j.id)}>
                    {j.is_saved ? <BookmarkCheck className="text-primary" /> : <Bookmark />}
                  </Button>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={Briefcase}
              title="No jobs indexed yet"
              description="Sync live openings from Greenhouse, Lever, Ashby, and SmartRecruiters in Discover Jobs."
              action={<Button asChild size="sm"><Link to="/app/jobs">Discover Jobs</Link></Button>}
            />
          )}
        </Panel>

        <Panel title="Application pipeline" action={<Link to="/app/applications" className="text-xs font-medium text-primary hover:underline">Open tracker</Link>}>
          <div className="mb-5 flex h-3 gap-0.5 overflow-hidden rounded-full bg-muted">
            {STAGES.map((s, i) => {
              const n = data.pipeline_counts[s] ?? 0;
              return n > 0 ? <div key={s} className="h-full rounded-full transition-[width] duration-700" style={{ width: `${(n / totalPipeline) * 100}%`, background: `var(--chart-${(i % 5) + 1})` }} /> : null;
            })}
          </div>
          <ul className="space-y-2.5">
            {STAGES.map((s, i) => (
              <li key={s} className="flex items-center justify-between text-sm">
                <span className="flex items-center gap-2"><span className="size-2 rounded-full" style={{ background: `var(--chart-${(i % 5) + 1})` }} />{s}</span>
                <span className="tabular-nums font-medium">{data.pipeline_counts[s] ?? 0}</span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Recent recruiter communications" className="lg:col-span-2" action={<Link to="/app/inbox" className="text-xs font-medium text-primary hover:underline">Email Center</Link>}>
          {data.recent_emails.length ? (
            <ul className="divide-y divide-border">
              {data.recent_emails.map((e) => (
                <li key={e.id} className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
                  <PriorityBadge p={e.priority as Priority} />
                  <Link to="/app/inbox" search={{ email: e.id }} className="min-w-0 flex-1">
                    <div className="truncate text-sm"><span className="font-medium">{e.sender_name}</span> <span className="text-muted-foreground">· {e.subject}</span></div>
                    <div className="truncate text-xs text-muted-foreground">{e.summary}</div>
                  </Link>
                  <Chip className="hidden sm:inline-flex">{e.category}</Chip>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={Inbox}
              title="No analyzed emails yet"
              description="Paste a recruiter email or connect Gmail (read-only) in the Email Center."
              action={<Button asChild size="sm" variant="outline"><Link to="/app/inbox">Open Email Center</Link></Button>}
            />
          )}
        </Panel>

        <div className="space-y-4">
          <Panel title="Upcoming interviews & deadlines">
            {data.upcoming_interviews.length || data.pending_assessments.length || data.follow_up_deadlines.length ? (
              <ul className="space-y-3">
                {data.upcoming_interviews.map((i) => (
                  <li key={i.id} className="flex gap-3">
                    <div className="w-12 shrink-0 rounded-xl border border-border bg-background py-1.5 text-center">
                      <div className="text-[10px] uppercase text-muted-foreground">{new Date(i.interview_date + "T00:00").toLocaleDateString("en-US", { month: "short" })}</div>
                      <div className="text-sm font-semibold">{new Date(i.interview_date + "T00:00").getDate()}</div>
                    </div>
                    <div className="min-w-0 text-sm">
                      <div className="truncate font-medium">{i.company_name} · {i.round}</div>
                      <div className="text-xs text-muted-foreground">{i.interview_time} · {i.format}</div>
                    </div>
                  </li>
                ))}
                {data.pending_assessments.map((a) => (
                  <li key={a.id} className="flex items-center justify-between text-sm">
                    <span className="truncate text-warning-foreground">Assessment: {a.company_name}</span>
                    <span className="text-xs text-muted-foreground">{formatDate(a.next_due_date || a.assessment_deadline || "—")}</span>
                  </li>
                ))}
                {data.follow_up_deadlines.slice(0, 3).map((a) => (
                  <li key={`f-${a.id}`} className="flex items-center justify-between text-sm">
                    <span className="truncate">{a.next_action} · {a.company_name}</span>
                    <span className="text-xs text-muted-foreground">{formatDate(a.follow_up_date || a.next_due_date || "—")}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">No upcoming interviews or deadlines scheduled.</p>
            )}
          </Panel>
          <Panel title="Quick actions">
            <div className="grid grid-cols-2 gap-2">
              {[
                { to: "/app/resume", label: "Upload Resume", icon: FileUp },
                { to: "/app/jobs", label: "Discover Jobs", icon: Search },
                { to: "/app/outreach", label: "Draft Outreach", icon: PenLine },
                { to: "/app/inbox", label: "Analyze Email", icon: Inbox },
              ].map((q) => (
                <Link key={q.to} to={q.to} className="surface-hover flex flex-col gap-3 rounded-xl border border-border bg-background p-3.5 text-sm font-medium">
                  <q.icon className="size-4 text-primary" />{q.label}
                </Link>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
