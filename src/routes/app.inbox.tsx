import { useMemo, useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, CalendarDays, CheckCheck, ChevronLeft, ChevronRight, ExternalLink, Inbox, Loader2, Mail, MailQuestion, MessageSquareReply, PenLine, Plus, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AIPanel, Chip, EmptyState, MetricCard, PageHeader, PriorityBadge, SkeletonBlock, formatTime, priorityLabel } from "@/components/app/shared";
import { analyzeEmail, classifyEmail, confirmEmailProposal, disconnectGmail, getApplications, getEmails, getGmailAuthUrl, getSettings, syncGmail } from "@/lib/api";
import type { Application, ApplicationStatus, Email, EmailCategory, Priority } from "@/lib/types";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/app/inbox")({
  validateSearch: (s: Record<string, unknown>): { email?: string | undefined } => ({ email: typeof s["email"] === "string" ? s["email"] : undefined }),
  head: () => ({ meta: [{ title: "Email Center — CareerPilot AI" }, { name: "description", content: "Prioritized recruiter email intelligence." }] }),
  component: InboxPage,
});

const PRIORITIES: Priority[] = ["P1", "P2", "P3", "P4", "P5"];
const CATEGORIES: EmailCategory[] = ["Recruiters", "Interview Invitations", "Offers", "Rejections", "Deadlines", "General Personal", "Other"];
const PAGE = 6;

function InboxPage() {
  const qc = useQueryClient();
  const { email: openId } = Route.useSearch();
  const navigate = useNavigate({ from: "/app/inbox" });
  const [q, setQ] = useState("");
  const [pf, setPf] = useState<Priority | "all">("all");
  const [cf, setCf] = useState<EmailCategory | "all">("all");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(0);
  const [connectOpen, setConnectOpen] = useState(false);
  const [pasteOpen, setPasteOpen] = useState(false);

  const { data: emails = [], isLoading } = useQuery({ queryKey: ["emails"], queryFn: getEmails, retry: 1 });
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: getSettings, retry: 1 });
  const { data: apps = [] } = useQuery({ queryKey: ["applications"], queryFn: getApplications, retry: 1 });

  const gmailConnected = !!settings?.integrations?.gmail;

  const updateMut = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: { priority?: Priority; category?: EmailCategory; unread?: boolean; reviewed?: boolean } }) => classifyEmail(id, patch),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["emails"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const syncMut = useMutation({
    mutationFn: syncGmail,
    onSuccess: (res) => {
      toast.success(`Synced ${res.synced} new email(s)`, { description: `${res.skipped_duplicates} duplicate(s) skipped.` });
      qc.invalidateQueries({ queryKey: ["emails"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Gmail sync failed", { description: e.message }),
  });

  const handleConnectGmail = async () => {
    try {
      const { auth_url } = await getGmailAuthUrl();
      window.location.href = auth_url;
    } catch (e) {
      toast.error("Gmail OAuth not configured", { description: (e as Error).message });
    }
  };

  const handleDisconnectGmail = async () => {
    try {
      await disconnectGmail();
      toast("Gmail disconnected");
      setConnectOpen(false);
      qc.invalidateQueries({ queryKey: ["settings"] });
    } catch (e) {
      toast.error("Disconnect failed", { description: (e as Error).message });
    }
  };

  const filtered = useMemo(
    () =>
      emails
        .filter((e) => (pf === "all" || e.priority === pf) && (cf === "all" || e.category === cf) && (!unreadOnly || e.unread))
        .filter((e) => [e.sender_name, e.organization, e.subject, e.summary].join(" ").toLowerCase().includes(q.toLowerCase()))
        .sort((a, b) => a.priority.localeCompare(b.priority) || b.received_at.localeCompare(a.received_at)),
    [emails, pf, cf, unreadOnly, q],
  );
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE));
  const shown = filtered.slice(page * PAGE, page * PAGE + PAGE);
  const open = emails.find((e) => e.id === openId);
  const select = (e: Email) => {
    if (e.unread) updateMut.mutate({ id: e.id, patch: { unread: false } });
    navigate({ search: { email: e.id } });
  };

  return (
    <>
      <PageHeader
        title="Email Center"
        description="Paste any recruiter email or sync read-only Gmail for structured Gemini extraction and tracker updates."
        actions={
          <>
            <Button size="sm" onClick={() => setPasteOpen(true)}><Plus /> Analyze Email</Button>
            {gmailConnected && (
              <Button variant="outline" size="sm" onClick={() => syncMut.mutate()} disabled={syncMut.isPending}>
                <RefreshCw className={syncMut.isPending ? "animate-spin" : ""} /> Sync Gmail
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={() => setConnectOpen(true)}>
              <Mail /> {gmailConnected ? `Gmail (${settings?.integrations?.gmail_email || "Connected"})` : "Connect Gmail"}
            </Button>
          </>
        }
      />

      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard label="Emails reviewed" value={`${emails.filter((e) => e.reviewed).length} / ${emails.length}`} icon={CheckCheck} />
        <MetricCard label="Needs a reply" value={emails.filter((e) => e.reply_required && !e.reviewed).length} icon={MessageSquareReply} delay={40} />
        <MetricCard label="Urgent / deadlines" value={emails.filter((e) => e.priority === "P1" || e.deadline_date).length} icon={AlarmClock} delay={80} />
        <MetricCard label="Interview-related" value={emails.filter((e) => e.category === "Interview Invitations").length} icon={CalendarDays} delay={120} />
      </div>

      <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Filter by priority">
        <PriorityTab active={pf === "all"} onClick={() => { setPf("all"); setPage(0); }}>All</PriorityTab>
        {PRIORITIES.map((p) => (
          <PriorityTab key={p} active={pf === p} onClick={() => { setPf(p); setPage(0); }}>
            {p} — {priorityLabel[p]} <span className="text-muted-foreground">{emails.filter((e) => e.priority === p).length}</span>
          </PriorityTab>
        ))}
      </div>

      {isLoading ? (
        <div className="grid gap-4 lg:grid-cols-2"><SkeletonBlock className="h-96" /><SkeletonBlock className="h-96" /></div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
          <div className="surface flex min-w-0 flex-col">
            <div className="flex flex-wrap gap-2 border-b border-border p-3">
              <Input value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder="Search email" aria-label="Search email" className="h-9 min-w-0 flex-1" />
              <Select value={cf} onValueChange={(v) => { setCf(v as EmailCategory | "all"); setPage(0); }}>
                <SelectTrigger className="h-9 w-40 text-xs" aria-label="Category"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="all">All categories</SelectItem>{CATEGORIES.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
              </Select>
              <Button size="sm" variant={unreadOnly ? "secondary" : "ghost"} className="h-9" aria-pressed={unreadOnly} onClick={() => setUnreadOnly(!unreadOnly)}>Unread</Button>
            </div>
            {shown.length ? (
              <ul className="divide-y divide-border">
                {shown.map((e) => (
                  <li key={e.id}>
                    <button onClick={() => select(e)} className={cn("flex w-full gap-3 px-4 py-3 text-left transition-colors hover:bg-muted/60", open?.id === e.id && "bg-accent/60")}>
                      <span className={cn("mt-1.5 size-2 shrink-0 rounded-full", e.unread ? "bg-primary" : "bg-transparent")} aria-label={e.unread ? "Unread" : undefined} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2"><span className={cn("truncate text-sm", e.unread && "font-semibold")}>{e.sender_name}</span><span className="truncate text-xs text-muted-foreground">{e.organization}</span><span className="ml-auto shrink-0 text-[11px] text-muted-foreground">{formatTime(e.received_at)}</span></div>
                        <div className="truncate text-sm">{e.subject}</div>
                        <div className="truncate text-xs text-muted-foreground">{e.summary}</div>
                        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                          <PriorityBadge p={e.priority} />
                          <Chip>{e.category}</Chip>
                          {e.confirmation_status === "pending" && <Chip className="bg-warning-soft">Confirm update</Chip>}
                          {e.reviewed && <Chip className="bg-success-soft text-success">Reviewed</Chip>}
                        </div>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="p-4">
                <EmptyState
                  icon={Inbox}
                  title="No emails yet"
                  description="Click 'Analyze Email' to paste a recruiter email and extract structured dates, meeting links, and stage updates."
                  action={<Button size="sm" onClick={() => setPasteOpen(true)}><Plus /> Analyze Email</Button>}
                />
              </div>
            )}
            <div className="mt-auto flex items-center justify-between border-t border-border px-4 py-2 text-xs text-muted-foreground">
              <span>{filtered.length} emails · page {page + 1} of {pages}</span>
              <div className="flex gap-1"><Button size="icon" variant="ghost" className="size-7" disabled={page === 0} onClick={() => setPage(page - 1)} aria-label="Previous page"><ChevronLeft /></Button><Button size="icon" variant="ghost" className="size-7" disabled={page >= pages - 1} onClick={() => setPage(page + 1)} aria-label="Next page"><ChevronRight /></Button></div>
            </div>
          </div>

          <div className="min-w-0">
            {open ? <EmailDetail e={open} apps={apps} onUpdate={(patch) => updateMut.mutate({ id: open.id, patch })} /> : <div className="surface h-full p-6"><EmptyState icon={MailQuestion} title="Select an email" description="Pick a message to inspect structured JSON extraction, meeting links, and tracker match proposals." /></div>}
          </div>
        </div>
      )}

      <AnalyzeEmailDialog open={pasteOpen} onOpenChange={setPasteOpen} onSuccess={(created) => navigate({ search: { email: created.id } })} />

      <Dialog open={connectOpen} onOpenChange={setConnectOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Gmail Read-Only OAuth</DialogTitle>
            <DialogDescription>Grant read-only access (gmail.readonly) to sync recruitment messages. OAuth tokens remain server-side only and are never exposed to the client.</DialogDescription>
          </DialogHeader>
          <ol className="space-y-2 text-sm">
            <li className="flex gap-2"><span className="grid size-5 shrink-0 place-items-center rounded-full bg-muted text-[10px] font-semibold">1</span>Sign in with Google using read-only Gmail scope.</li>
            <li className="flex gap-2"><span className="grid size-5 shrink-0 place-items-center rounded-full bg-muted text-[10px] font-semibold">2</span>CareerPilot extracts structured dates, companies, and links with prompt-injection guards.</li>
            <li className="flex gap-2"><span className="grid size-5 shrink-0 place-items-center rounded-full bg-muted text-[10px] font-semibold">3</span>Review and confirm any proposed tracker stage or interview updates.</li>
          </ol>
          <DialogFooter>
            {gmailConnected ? (
              <Button variant="outline" onClick={handleDisconnectGmail}>Disconnect Gmail</Button>
            ) : (
              <Button onClick={handleConnectGmail}>Continue with Google OAuth</Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function PriorityTab({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return <button onClick={onClick} aria-pressed={active} className={cn("rounded-full border px-3 py-1 text-xs font-medium transition-colors", active ? "border-primary/30 bg-accent text-accent-foreground" : "border-border bg-card hover:bg-muted")}>{children}</button>;
}

function EmailDetail({
  e,
  apps,
  onUpdate,
}: {
  e: Email;
  apps: Application[];
  onUpdate: (patch: { priority?: Priority; category?: EmailCategory; unread?: boolean; reviewed?: boolean }) => void;
}) {
  const qc = useQueryClient();
  const [selectedApp, setSelectedApp] = useState(e.proposed_application_id || e.related_application_id || "__new__");
  const [stage, setStage] = useState<string>(e.proposed_stage || "Interviewing");
  const [schedIv, setSchedIv] = useState(!!e.proposed_interview_date);

  const confirmMut = useMutation({
    mutationFn: (dismiss: boolean) =>
      confirmEmailProposal(e.id, {
        dismiss,
        application_id: selectedApp === "__new__" ? null : selectedApp,
        create_new_application: selectedApp === "__new__",
        apply_stage: stage as ApplicationStatus,
        schedule_interview: schedIv,
        interview_date: e.proposed_interview_date ?? e.extracted_json?.interview_date ?? null,
        interview_time: e.proposed_interview_time ?? e.extracted_json?.interview_time ?? null,
      }),
    onSuccess: (_res, dismiss) => {
      toast.success(dismiss ? "Proposal dismissed" : "Application & schedule updated");
      qc.invalidateQueries({ queryKey: ["emails"] });
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["interviews"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (err: Error) => toast.error("Confirmation failed", { description: err.message }),
  });

  const ex = e.extracted_json || {};

  return (
    <div className="surface animate-enter space-y-4 p-5" key={e.id}>
      <div>
        <div className="flex flex-wrap items-center gap-2"><PriorityBadge p={e.priority} full /><Chip>{e.category}</Chip><Chip>{e.source}</Chip></div>
        <h2 className="mt-2 text-lg font-semibold">{e.subject}</h2>
        <div className="text-sm text-muted-foreground">{e.sender_name} &lt;{e.sender_email}&gt; · {formatTime(e.received_at)}</div>
      </div>

      <div className="max-h-56 overflow-y-auto whitespace-pre-line rounded-lg bg-muted/60 p-4 text-sm leading-relaxed">{e.body}</div>

      <AIPanel title="Structured Extraction" badge="Gemini JSON">
        <p className="text-sm">{e.summary}</p>
        <dl className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
          <div><dt className="text-muted-foreground">Category</dt><dd className="font-medium">{ex.category || e.detected_intent || "—"}</dd></div>
          <div><dt className="text-muted-foreground">Company / Role</dt><dd className="font-medium">{[ex.company, ex.job_role].filter(Boolean).join(" · ") || "—"}</dd></div>
          <div><dt className="text-muted-foreground">Interview Date / Time</dt><dd className="font-medium">{[ex.interview_date, ex.interview_time, ex.timezone].filter(Boolean).join(" ") || "—"}</dd></div>
          <div><dt className="text-muted-foreground">Deadline</dt><dd className="font-medium">{ex.deadline || "—"}</dd></div>
          <div className="sm:col-span-2"><dt className="text-muted-foreground">Next Action</dt><dd className="font-medium">{ex.next_action || e.suggested_next_action || "—"}</dd></div>
          {ex.meeting_link && (
            <div className="sm:col-span-2">
              <dt className="text-muted-foreground">Meeting Link</dt>
              <dd><a href={ex.meeting_link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-primary hover:underline">{ex.meeting_link} <ExternalLink className="size-3" /></a></dd>
            </div>
          )}
        </dl>
      </AIPanel>

      {e.confirmation_status === "pending" && (
        <div className="space-y-3 rounded-xl border border-primary/25 bg-accent/40 p-4 text-sm">
          <div className="font-semibold">Review &amp; Confirm Tracker Update</div>
          <div className="grid gap-2 sm:grid-cols-2">
            <div>
              <Label className="text-xs">Target application</Label>
              <Select value={selectedApp} onValueChange={setSelectedApp}>
                <SelectTrigger className="mt-1 h-8 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="__new__">+ Create new application ({ex.company || e.sender_name})</SelectItem>
                  {apps.map((a) => <SelectItem key={a.id} value={a.id}>{a.company_name} · {a.role_title} ({a.status})</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs">Proposed stage</Label>
              <Select value={stage} onValueChange={setStage}>
                <SelectTrigger className="mt-1 h-8 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>{["Saved", "Applied", "Assessment", "Interviewing", "Offer", "Rejected"].map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
              </Select>
            </div>
          </div>
          {(ex.interview_date || e.proposed_interview_date) && (
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={schedIv} onChange={(ev) => setSchedIv(ev.target.checked)} />
              Also add interview on {ex.interview_date || e.proposed_interview_date} {ex.interview_time || e.proposed_interview_time || ""}
            </label>
          )}
          <div className="flex gap-2">
            <Button size="sm" onClick={() => confirmMut.mutate(false)} disabled={confirmMut.isPending}>Confirm &amp; Update</Button>
            <Button size="sm" variant="ghost" onClick={() => confirmMut.mutate(true)} disabled={confirmMut.isPending}>Dismiss</Button>
          </div>
        </div>
      )}

      <div className="grid gap-2 sm:grid-cols-2">
        <Select value={e.priority} onValueChange={(v) => { onUpdate({ priority: v as Priority }); toast("Priority updated"); }}>
          <SelectTrigger aria-label="Priority"><SelectValue /></SelectTrigger>
          <SelectContent>{PRIORITIES.map((p) => <SelectItem key={p} value={p}>{p} — {priorityLabel[p]}</SelectItem>)}</SelectContent>
        </Select>
        <Select value={e.category} onValueChange={(v) => { onUpdate({ category: v as EmailCategory }); toast("Category updated"); }}>
          <SelectTrigger aria-label="Category"><SelectValue /></SelectTrigger>
          <SelectContent>{CATEGORIES.map((c) => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
        </Select>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button asChild><Link to="/app/outreach" search={{ replyTo: e.id }}><PenLine /> Draft Reply</Link></Button>
        <Button variant="outline" onClick={() => onUpdate({ reviewed: !e.reviewed })}><CheckCheck /> {e.reviewed ? "Unmark reviewed" : "Mark Reviewed"}</Button>
        <Button variant="ghost" onClick={() => onUpdate({ unread: true })}>Mark unread</Button>
      </div>
    </div>
  );
}

function AnalyzeEmailDialog({ open, onOpenChange, onSuccess }: { open: boolean; onOpenChange: (o: boolean) => void; onSuccess: (email: Email) => void }) {
  const qc = useQueryClient();
  const [senderName, setSenderName] = useState("");
  const [senderEmail, setSenderEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");

  const analyzeMut = useMutation({
    mutationFn: () => analyzeEmail({ sender_name: senderName, sender_email: senderEmail, subject, body, received_at: new Date().toISOString() }),
    onSuccess: (created) => {
      toast.success("Email analyzed & stored");
      qc.invalidateQueries({ queryKey: ["emails"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setSenderName(""); setSenderEmail(""); setSubject(""); setBody("");
      onOpenChange(false);
      onSuccess(created);
    },
    onError: (e: Error) => toast.error("Analysis failed", { description: e.message }),
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>Analyze Recruitment Email</DialogTitle>
          <DialogDescription>Paste an email below. Gemini extracts structured recruitment fields while treating email text as untrusted input.</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5"><Label htmlFor="sn">Sender name</Label><Input id="sn" value={senderName} onChange={(e) => setSenderName(e.target.value)} placeholder="Ananya Rao" /></div>
            <div className="space-y-1.5"><Label htmlFor="se">Sender email</Label><Input id="se" value={senderEmail} onChange={(e) => setSenderEmail(e.target.value)} placeholder="recruiting@company.com" /></div>
          </div>
          <div className="space-y-1.5"><Label htmlFor="sub">Subject</Label><Input id="sub" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Interview Invitation: Backend Engineer" /></div>
          <div className="space-y-1.5"><Label htmlFor="eb">Email body</Label><Textarea id="eb" value={body} onChange={(e) => setBody(e.target.value)} placeholder="Paste the full email text here…" className="min-h-40" /></div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={!subject.trim() || !body.trim() || analyzeMut.isPending} onClick={() => analyzeMut.mutate()}>
            {analyzeMut.isPending && <Loader2 className="animate-spin" />}
            Analyze &amp; Extract
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
