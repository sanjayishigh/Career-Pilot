import { useMemo, useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, AlertCircle, Briefcase, CalendarCheck, Download, ExternalLink, KanbanSquare, Plus, Table2, Target, Trash2, Trophy } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { CompanyLogo, EmptyState, MetricCard, PageHeader, Panel, SkeletonBlock, StatusBadge, formatDate } from "@/components/app/shared";
import { createApplication, createInterview, deleteApplication, getApplications, getEmails, getInterviews, updateApplication } from "@/lib/api";
import type { Application, ApplicationStatus, Interview } from "@/lib/types";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/app/applications")({
  validateSearch: (s: Record<string, unknown>): { app?: string | undefined } => ({ app: typeof s["app"] === "string" ? s["app"] : undefined }),
  head: () => ({ meta: [{ title: "Application Tracker — CareerPilot AI" }, { name: "description", content: "Track every application from saved to offer." }] }),
  component: TrackerPage,
});

export const STATUSES: ApplicationStatus[] = ["Saved", "Applied", "Assessment", "Interviewing", "Offer", "Rejected"];

function TrackerPage() {
  const qc = useQueryClient();
  const { app: openId } = Route.useSearch();
  const navigate = useNavigate({ from: "/app/applications" });
  const [view, setView] = useState<"board" | "table">("board");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<string>("all");
  const [dragId, setDragId] = useState<string | null>(null);
  const [overCol, setOverCol] = useState<string | null>(null);
  const [addOpen, setAddOpen] = useState(false);

  const { data: apps = [], isLoading, isError, error, refetch } = useQuery({ queryKey: ["applications"], queryFn: getApplications, retry: 1 });
  const { data: interviews = [] } = useQuery({ queryKey: ["interviews"], queryFn: getInterviews, retry: 1 });
  const { data: emails = [] } = useQuery({ queryKey: ["emails"], queryFn: getEmails, retry: 1 });

  const updateMut = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: Partial<Application> }) => updateApplication(id, patch),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Update failed", { description: e.message }),
  });

  const deleteMut = useMutation({
    mutationFn: deleteApplication,
    onSuccess: () => {
      toast("Application deleted");
      setOpen(undefined);
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Delete failed", { description: e.message }),
  });

  const filtered = useMemo(
    () => apps.filter((a) => (status === "all" || a.status === status) && `${a.role_title} ${a.company_name}`.toLowerCase().includes(q.toLowerCase())),
    [apps, q, status],
  );
  const sent = apps.filter((a) => a.status !== "Saved");
  const responded = sent.filter((a) => a.status !== "Applied").length;
  const open = apps.find((a) => a.id === openId);
  const setOpen = (id?: string) => navigate({ search: { app: id } });

  const move = (id: string, s: ApplicationStatus) => {
    const a = apps.find((x) => x.id === id);
    if (!a || a.status === s) return;
    updateMut.mutate({ id, patch: { status: s } }, { onSuccess: () => toast(`${a.company_name} moved to ${s}`) });
  };

  const exportCsv = () => {
    const rows = [["Role", "Company", "Status", "Applied", "Match", "Recruiter", "Next action", "Due"], ...filtered.map((a) => [a.role_title, a.company_name, a.status, a.applied_date || "—", a.match_score, a.recruiter_name || "—", a.next_action, a.next_due_date || "—"])];
    const csv = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n");
    const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); link.download = "applications.csv"; link.click();
    toast.success(`Exported ${filtered.length} applications`);
  };

  return (
    <>
      <PageHeader title="Application Tracker" description="Drag cards between columns or open any application to edit recruiter info, deadlines, and notes." actions={<><Button variant="outline" size="sm" onClick={exportCsv}><Download /> Export CSV</Button><Button size="sm" onClick={() => setAddOpen(true)}><Plus /> Add Application</Button></>} />

      <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-5">
        <MetricCard label="Total" value={apps.length} icon={Briefcase} />
        <MetricCard label="Active" value={apps.filter((a) => !["Rejected", "Offer"].includes(a.status)).length} icon={Activity} delay={40} />
        <MetricCard label="Interviews" value={apps.filter((a) => a.status === "Interviewing").length} icon={CalendarCheck} delay={80} />
        <MetricCard label="Offers" value={apps.filter((a) => a.status === "Offer").length} icon={Trophy} delay={120} />
        <MetricCard label="Response rate" value={sent.length ? `${Math.round((responded / sent.length) * 100)}%` : "—"} hint="Moved past Applied" icon={Target} delay={160} />
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search role or company" aria-label="Search applications" className="h-9 max-w-xs" />
        <Select value={status} onValueChange={setStatus}><SelectTrigger className="h-9 w-40 text-xs" aria-label="Filter status"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">All statuses</SelectItem>{STATUSES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent></Select>
        <div className="ml-auto flex rounded-md border border-input">
          <button aria-pressed={view === "board"} onClick={() => setView("board")} className={cn("flex h-9 items-center gap-1.5 rounded-l-md px-3 text-xs font-medium", view === "board" && "bg-muted")}><KanbanSquare className="size-4" /> Board</button>
          <button aria-pressed={view === "table"} onClick={() => setView("table")} className={cn("flex h-9 items-center gap-1.5 rounded-r-md px-3 text-xs font-medium", view === "table" && "bg-muted")}><Table2 className="size-4" /> Table</button>
        </div>
      </div>

      {isLoading ? (
        <div className="grid gap-3 md:grid-cols-3">{[0, 1, 2].map((i) => <SkeletonBlock key={i} className="h-52" />)}</div>
      ) : isError ? (
        <Panel><EmptyState icon={AlertCircle} title="Failed to load applications" description={error instanceof Error ? error.message : "Backend error"} action={<Button size="sm" onClick={() => refetch()}>Retry</Button>} /></Panel>
      ) : filtered.length === 0 ? (
        <EmptyState icon={Briefcase} title="No applications yet" description="Save jobs from Discover Jobs or create a manual application." action={<Button size="sm" onClick={() => setAddOpen(true)}><Plus /> Add Application</Button>} />
      ) : view === "board" ? (
        <div className="-mx-4 overflow-x-auto px-4 pb-2 sm:mx-0 sm:px-0">
          <div className="grid min-w-[1100px] grid-cols-6 gap-3">
            {STATUSES.map((s) => {
              const col = filtered.filter((a) => a.status === s);
              return (
                <div key={s} onDragOver={(e) => { e.preventDefault(); setOverCol(s); }} onDragLeave={() => setOverCol(null)} onDrop={() => { if (dragId) move(dragId, s); setDragId(null); setOverCol(null); }} className={cn("rounded-2xl border border-transparent bg-muted/50 p-2 transition-all duration-200", overCol === s && "border-primary/30 bg-accent/70 shadow-glow")}>
                  <div className="mb-2 flex items-center justify-between px-1.5"><StatusBadge s={s} /><span className="text-xs text-muted-foreground">{col.length}</span></div>
                  <div className="space-y-2">{col.map((a) => <AppCard key={a.id} a={a} onOpen={() => setOpen(a.id)} onDrag={() => setDragId(a.id)} />)}</div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="surface overflow-x-auto">
          <Table>
            <TableHeader><TableRow><TableHead>Role</TableHead><TableHead>Company</TableHead><TableHead>Status</TableHead><TableHead>Applied</TableHead><TableHead>Match</TableHead><TableHead>Next action</TableHead></TableRow></TableHeader>
            <TableBody>{filtered.map((a) => (
              <TableRow key={a.id} className="cursor-pointer" onClick={() => setOpen(a.id)}>
                <TableCell className="font-medium">{a.role_title}</TableCell><TableCell>{a.company_name}</TableCell><TableCell><StatusBadge s={a.status} /></TableCell><TableCell>{formatDate(a.applied_date || "—")}</TableCell><TableCell className="tabular-nums">{a.match_score}%</TableCell><TableCell className="text-muted-foreground">{a.next_action} · {formatDate(a.next_due_date || "—")}</TableCell>
              </TableRow>
            ))}</TableBody>
          </Table>
        </div>
      )}

      <Sheet open={!!open} onOpenChange={(o) => !o && setOpen(undefined)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
          {open && (
            <AppDetail
              a={open}
              interviews={interviews.filter((i) => i.application_id === open.id)}
              emails={emails.filter((e) => e.related_application_id === open.id)}
              onUpdate={(patch) => updateMut.mutate({ id: open.id, patch })}
              onDelete={() => deleteMut.mutate(open.id)}
            />
          )}
        </SheetContent>
      </Sheet>
      <AddDialog open={addOpen} onOpenChange={setAddOpen} />
    </>
  );
}

function AppCard({ a, onOpen, onDrag }: { a: Application; onOpen: () => void; onDrag: () => void }) {
  const [drag, setDrag] = useState(false);
  return (
    <button draggable onDragStart={() => { setDrag(true); onDrag(); }} onDragEnd={() => setDrag(false)} onClick={onOpen} className={cn("surface surface-hover block w-full cursor-grab p-3.5 text-left transition-transform active:cursor-grabbing", drag && "dragging")}>
      <div className="flex items-start gap-2"><CompanyLogo name={a.company_name} size="sm" /><div className="min-w-0"><div className="truncate text-sm font-medium">{a.role_title}</div><div className="truncate text-xs text-muted-foreground">{a.company_name}</div></div></div>
      <div className="mt-2 flex justify-between text-[11px] text-muted-foreground"><span>Applied {formatDate(a.applied_date || "—")}</span><span className="font-medium text-primary">{a.match_score}%</span></div>
      {a.recruiter_name && <div className="mt-1 truncate text-[11px] text-muted-foreground">Recruiter: {a.recruiter_name}</div>}
      <div className="mt-2 rounded-md bg-muted px-2 py-1 text-[11px]"><span className="font-medium">{a.next_action}</span> · {formatDate(a.next_due_date || "—")}</div>
    </button>
  );
}

function AppDetail({
  a,
  interviews,
  emails,
  onUpdate,
  onDelete,
}: {
  a: Application;
  interviews: Interview[];
  emails: { id: string; subject: string; sender_name: string }[];
  onUpdate: (patch: Partial<Application>) => void;
  onDelete: () => void;
}) {
  const qc = useQueryClient();
  const [notes, setNotes] = useState(a.notes);
  const [recName, setRecName] = useState(a.recruiter_name || "");
  const [recEmail, setRecEmail] = useState(a.recruiter_email || "");
  const [ivRound, setIvRound] = useState("Technical Round");
  const [ivDate, setIvDate] = useState(new Date().toISOString().slice(0, 10));
  const [ivTime, setIvTime] = useState("11:00 AM");

  const ivMut = useMutation({
    mutationFn: () =>
      createInterview({
        application_id: a.id,
        company_name: a.company_name,
        role_title: a.role_title,
        round: ivRound,
        interview_date: ivDate,
        interview_time: ivTime,
      }),
    onSuccess: () => {
      toast.success("Interview scheduled");
      qc.invalidateQueries({ queryKey: ["interviews"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Failed to schedule interview", { description: e.message }),
  });

  return (
    <div className="space-y-5 text-sm">
      <SheetHeader className="text-left">
        <div className="flex items-start justify-between gap-2">
          <div><SheetTitle>{a.role_title}</SheetTitle><SheetDescription>{a.company_name}</SheetDescription></div>
          <Button variant="ghost" size="icon" aria-label="Delete application" onClick={onDelete}><Trash2 className="text-destructive" /></Button>
        </div>
      </SheetHeader>

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5"><Label htmlFor="st">Status</Label><Select value={a.status} onValueChange={(v) => { onUpdate({ status: v as ApplicationStatus }); toast(`Moved to ${v}`); }}><SelectTrigger id="st"><SelectValue /></SelectTrigger><SelectContent>{STATUSES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent></Select></div>
        <div className="space-y-1.5"><Label htmlFor="ad">Applied date</Label><Input id="ad" type="date" value={a.applied_date || ""} onChange={(e) => onUpdate({ applied_date: e.target.value })} /></div>
        <div className="space-y-1.5"><Label htmlFor="na">Next follow-up</Label><Input id="na" defaultValue={a.next_action} onBlur={(e) => { if (e.target.value !== a.next_action) onUpdate({ next_action: e.target.value }); }} /></div>
        <div className="space-y-1.5"><Label htmlFor="nd">Follow-up / Due date</Label><Input id="nd" type="date" value={a.follow_up_date || a.next_due_date || ""} onChange={(e) => onUpdate({ follow_up_date: e.target.value, next_due_date: e.target.value })} /></div>
        <div className="space-y-1.5"><Label htmlFor="rn">Recruiter name</Label><Input id="rn" value={recName} onChange={(e) => setRecName(e.target.value)} onBlur={() => { if (recName !== (a.recruiter_name || "")) onUpdate({ recruiter_name: recName }); }} placeholder="Priya Nair" /></div>
        <div className="space-y-1.5"><Label htmlFor="re">Recruiter email</Label><Input id="re" value={recEmail} onChange={(e) => setRecEmail(e.target.value)} onBlur={() => { if (recEmail !== (a.recruiter_email || "")) onUpdate({ recruiter_email: recEmail }); }} placeholder="recruiter@company.com" /></div>
      </div>

      <div>
        <h3 className="mb-2 font-semibold">Activity timeline</h3>
        <ol className="relative space-y-3 border-l border-border pl-4">
          {a.timeline.map((t, i) => (
            <li key={t.id ?? i}><span className="absolute -left-[5px] mt-1.5 size-2.5 rounded-full border-2 border-card bg-primary" /><div className="font-medium">{t.label}</div><div className="text-xs text-muted-foreground">{formatDate(t.date)}</div></li>
          ))}
        </ol>
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-lg border border-border p-3">
        <div><div className="text-xs text-muted-foreground">Resume version</div><div className="truncate">{a.resume_version_name || "Not specified"}</div></div>
        <div><div className="text-xs text-muted-foreground">Job posting</div>{a.application_url ? <a href={a.application_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-primary hover:underline">Open <ExternalLink className="size-3" /></a> : <span>—</span>}</div>
      </div>

      <div className="space-y-2">
        <h3 className="font-semibold">Interview schedule</h3>
        {interviews.length ? <ul className="space-y-1.5">{interviews.map((i) => <li key={i.id} className="flex justify-between rounded-md bg-muted px-3 py-2"><span>{i.round}</span><span className="text-muted-foreground">{formatDate(i.interview_date)} · {i.interview_time}</span></li>)}</ul> : <p className="text-muted-foreground">No interviews scheduled yet.</p>}
        <div className="grid grid-cols-3 gap-2 pt-1">
          <Input value={ivRound} onChange={(e) => setIvRound(e.target.value)} placeholder="Round" aria-label="Interview round" />
          <Input type="date" value={ivDate} onChange={(e) => setIvDate(e.target.value)} aria-label="Interview date" />
          <Input value={ivTime} onChange={(e) => setIvTime(e.target.value)} placeholder="Time" aria-label="Interview time" />
        </div>
        <Button variant="outline" size="sm" onClick={() => ivMut.mutate()} disabled={ivMut.isPending}>Schedule Interview</Button>
      </div>

      <div>
        <h3 className="mb-2 font-semibold">Related emails</h3>
        {emails.length ? <ul className="space-y-1.5">{emails.map((e) => <li key={e.id}><Link to="/app/inbox" search={{ email: e.id }} className="block rounded-md border border-border px-3 py-2 hover:bg-muted"><div className="font-medium">{e.subject}</div><div className="text-xs text-muted-foreground">{e.sender_name}</div></Link></li>)}</ul> : <p className="text-muted-foreground">No linked emails.</p>}
        <Button variant="outline" size="sm" className="mt-2" asChild><Link to="/app/outreach" search={{ job: a.job_id ?? undefined }}>Draft follow-up</Link></Button>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="notes">Notes</Label>
        <Textarea id="notes" value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={() => { if (notes !== a.notes) { onUpdate({ notes }); toast("Notes saved"); } }} placeholder="Recruiter names, assessment deadlines, compensation, impressions…" />
      </div>
    </div>
  );
}

function AddDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const [role, setRole] = useState("");
  const [company, setCompany] = useState("");
  const [status, setStatus] = useState<ApplicationStatus>("Applied");
  const [url, setUrl] = useState("");
  const [err, setErr] = useState("");

  const createMut = useMutation({
    mutationFn: () => createApplication({ role_title: role.trim(), company_name: company.trim(), status, application_url: url.trim() || null }),
    onSuccess: () => {
      toast.success("Application saved");
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setRole(""); setCompany(""); setUrl(""); setErr(""); onOpenChange(false);
    },
    onError: (e: Error) => setErr(e.message),
  });

  const submit = () => {
    if (!role.trim() || !company.trim()) return setErr("Role and company are required.");
    createMut.mutate();
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Add application</DialogTitle></DialogHeader>
        <div className="grid gap-3">
          <div className="space-y-1.5"><Label htmlFor="r">Role</Label><Input id="r" value={role} onChange={(e) => setRole(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="c">Company</Label><Input id="c" value={company} onChange={(e) => setCompany(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="u">Job URL (optional)</Label><Input id="u" value={url} onChange={(e) => setUrl(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="s">Status</Label><Select value={status} onValueChange={(v) => setStatus(v as ApplicationStatus)}><SelectTrigger id="s"><SelectValue /></SelectTrigger><SelectContent>{STATUSES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent></Select></div>
          {err && <p className="text-sm text-destructive" role="alert">{err}</p>}
        </div>
        <DialogFooter><Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button><Button onClick={submit} disabled={createMut.isPending}>Add</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
