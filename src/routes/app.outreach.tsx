import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Eye, Loader2, RefreshCw, Save, Send, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { AIPanel, Chip, PageHeader, Panel } from "@/components/app/shared";
import { generateOutreachDraft, getEmails, getResumeAnalysis, getSettings, listOutreachDrafts, saveOutreachDraft, searchJobs } from "@/lib/api";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/app/outreach")({
  validateSearch: (s: Record<string, unknown>): { job?: string | undefined; replyTo?: string | undefined } => ({
    job: typeof s["job"] === "string" ? s["job"] : undefined,
    replyTo: typeof s["replyTo"] === "string" ? s["replyTo"] : undefined,
  }),
  head: () => ({ meta: [{ title: "Outreach Composer — CareerPilot AI" }, { name: "description", content: "Draft outreach grounded in your resume." }] }),
  component: OutreachPage,
});

const PURPOSES = ["Recruiter outreach", "Referral request", "Follow-up", "Thank-you", "Interview confirmation"];
const TONES = ["Professional", "Concise", "Warm", "Confident"] as const;

function OutreachPage() {
  const qc = useQueryClient();
  const search = Route.useSearch();
  const { data: jobs = [] } = useQuery({ queryKey: ["jobs", {}], queryFn: () => searchJobs({ sort: "match" }), retry: 1 });
  const { data: emails = [] } = useQuery({ queryKey: ["emails"], queryFn: getEmails, retry: 1 });
  const { data: resume } = useQuery({ queryKey: ["resume"], queryFn: getResumeAnalysis, retry: 1 });
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: getSettings, retry: 1 });
  const { data: drafts = [] } = useQuery({ queryKey: ["outreach-drafts"], queryFn: listOutreachDrafts, retry: 1 });

  const reply = emails.find((e) => e.id === search.replyTo);
  const [jobId, setJobId] = useState(search.job ?? "");
  const [to, setTo] = useState(reply?.sender_email ?? "");
  const [purpose, setPurpose] = useState(reply?.category === "Interview Invitations" ? "Interview confirmation" : "Recruiter outreach");

  useEffect(() => {
    if (reply && !to) {
      setTo(reply.sender_email);
      if (reply.category === "Interview Invitations") setPurpose("Interview confirmation");
    }
  }, [reply, to]);
  const [tone, setTone] = useState<string>(settings?.ai_tone || "Professional");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [rationale, setRationale] = useState<string[]>([]);
  const [preview, setPreview] = useState(false);
  const [confirm, setConfirm] = useState(false);

  const selectedJob = jobs.find((j) => j.id === jobId) ?? jobs[0];

  const genMut = useMutation({
    mutationFn: () =>
      generateOutreachDraft({
        job_id: selectedJob?.id,
        reply_to_email_id: reply?.id,
        purpose,
        tone,
        recipient_name: reply?.sender_name,
      }),
    onSuccess: (r) => {
      setSubject(reply ? `Re: ${reply.subject}` : r.subject);
      setBody(r.body);
      setRationale(r.rationale);
      toast.success("Outreach draft generated");
    },
    onError: (e: Error) => toast.error("Generation failed", { description: e.message }),
  });

  const saveMut = useMutation({
    mutationFn: (status: "Draft" | "Approved") =>
      saveOutreachDraft({
        job_id: selectedJob?.id ?? null,
        recipient_email: to,
        recipient_name: reply?.sender_name ?? null,
        purpose,
        tone,
        subject: subject || "Outreach",
        body,
        rationale,
        status,
      }),
    onSuccess: (_d, status) => {
      toast.success(status === "Approved" ? "Approved draft saved & mailto opened" : "Draft saved to database");
      qc.invalidateQueries({ queryKey: ["outreach-drafts"] });
    },
    onError: (e: Error) => toast.error("Failed to save draft", { description: e.message }),
  });

  const emailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(to);
  const resumeHighlights = resume?.parsed_data?.experience?.flatMap((x) => x.highlights) ?? [];

  return (
    <>
      <PageHeader title="Outreach Composer" description={reply ? `Replying to ${reply.sender_name} — ${reply.subject}` : "Generate tailored outreach grounded in your uploaded resume and target role."} />

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <Panel>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="job">Target job</Label>
              <Select value={selectedJob?.id || ""} onValueChange={setJobId}>
                <SelectTrigger id="job"><SelectValue placeholder="Select a job (optional)" /></SelectTrigger>
                <SelectContent>{jobs.map((j) => <SelectItem key={j.id} value={j.id}>{j.title} · {j.company_name}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="to">Recipient email</Label>
              <Input id="to" type="email" value={to} onChange={(e) => setTo(e.target.value)} placeholder="recruiter@company.com" aria-invalid={!!to && !emailValid} />
              {to && !emailValid && <p className="text-xs text-destructive">Enter a valid email address.</p>}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="purpose">Purpose</Label>
              <Select value={purpose} onValueChange={setPurpose}><SelectTrigger id="purpose"><SelectValue /></SelectTrigger><SelectContent>{PURPOSES.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}</SelectContent></Select>
            </div>
            <div className="space-y-1.5">
              <span className="text-sm font-medium">Tone</span>
              <div className="flex rounded-md border border-input p-0.5" role="radiogroup" aria-label="Tone">
                {TONES.map((t) => <button key={t} type="button" role="radio" aria-checked={tone === t} onClick={() => setTone(t)} className={cn("flex-1 rounded px-2 py-1.5 text-xs font-medium transition-colors", tone === t ? "bg-primary text-primary-foreground" : "hover:bg-muted")}>{t}</button>)}
              </div>
            </div>
          </div>

          <div className="mt-4 space-y-1.5"><Label htmlFor="subject">Subject</Label><Input id="subject" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Click 'Generate Draft' or write your subject" /></div>
          <div className="mt-3 space-y-1.5">
            <div className="flex items-center justify-between"><Label htmlFor="body">Email body</Label><span className="text-xs text-muted-foreground">{body.split(/\s+/).filter(Boolean).length} words</span></div>
            <div className="relative">
              <Textarea id="body" value={body} onChange={(e) => setBody(e.target.value)} placeholder="Click 'Generate Draft' to tailor an email with Gemini using your resume and selected job…" className="min-h-[260px] resize-y font-[inherit] leading-relaxed" />
              {genMut.isPending && <div className="absolute inset-0 grid place-items-center rounded-md bg-card/80"><span className="flex items-center gap-2 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Generating draft…</span></div>}
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={() => genMut.mutate()} disabled={genMut.isPending}><RefreshCw /> Generate Draft</Button>
            <Button variant="outline" size="sm" disabled={!body} onClick={() => { navigator.clipboard.writeText(`${subject}\n\n${body}`); toast.success("Copied to clipboard"); }}><Copy /> Copy</Button>
            <div className="ml-auto flex gap-2">
              <Button variant="ghost" size="sm" disabled={!body} onClick={() => setPreview(true)}><Eye /> Preview</Button>
              <Button variant="secondary" size="sm" disabled={!subject.trim() || !body.trim() || saveMut.isPending} onClick={() => saveMut.mutate("Draft")}><Save /> Save Draft</Button>
              <Button size="sm" disabled={!emailValid || !body.trim()} onClick={() => setConfirm(true)}><Send /> Approve &amp; Open Mail</Button>
            </div>
          </div>
        </Panel>

        <div className="space-y-4">
          <Panel title="Context">
            <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Your resume highlights</h3>
            {resumeHighlights.length ? (
              <ul className="space-y-1.5 text-sm">{resumeHighlights.slice(0, 3).map((h, i) => <li key={i} className="text-muted-foreground">• {h}</li>)}</ul>
            ) : <p className="text-xs text-muted-foreground">Upload a resume to include your achievements automatically.</p>}
            {selectedJob && (
              <>
                <h3 className="mb-1.5 mt-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Target job skills</h3>
                <div className="flex flex-wrap gap-1">{selectedJob.all_skills.slice(0, 6).map((s) => <Chip key={s}>{s}</Chip>)}</div>
              </>
            )}
          </Panel>

          <AIPanel title="Alignment rationale" badge="Gemini">
            {rationale.length ? (
              <ul className="space-y-1.5 text-sm">{rationale.map((r, i) => <li key={i} className="flex gap-2"><Sparkles className="mt-0.5 size-3.5 shrink-0 text-primary" />{r}</li>)}</ul>
            ) : <p className="text-xs text-muted-foreground">Generate a draft to see how your resume connects to the role.</p>}
          </AIPanel>

          {drafts.length > 0 && (
            <Panel title="Saved drafts">
              <ul className="space-y-2">{drafts.slice(0, 5).map((d) => <li key={d.id}><button className="w-full rounded-md border border-border p-2 text-left text-sm hover:bg-muted" onClick={() => { setSubject(d.subject); setBody(d.body); setTo(d.recipient_email); }}><div className="truncate font-medium">{d.subject}</div><div className="text-xs text-muted-foreground">{d.status} · {new Date(d.created_at).toLocaleString()}</div></button></li>)}</ul>
            </Panel>
          )}
        </div>
      </div>

      <Dialog open={preview} onOpenChange={setPreview}>
        <DialogContent className="max-w-xl">
          <DialogHeader><DialogTitle>Preview</DialogTitle></DialogHeader>
          <div className="text-sm"><div className="text-muted-foreground">To: {to || "—"}</div><div className="mt-1 font-semibold">{subject}</div><div className="mt-3 whitespace-pre-line leading-relaxed">{body}</div></div>
        </DialogContent>
      </Dialog>

      <AlertDialog open={confirm} onOpenChange={setConfirm}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Approve and open email client for {to}?</AlertDialogTitle>
            <AlertDialogDescription>Nothing is sent automatically without your approval. Confirming marks the draft as Approved and opens your default mail client with this subject and body.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={() => {
              saveMut.mutate("Approved");
              window.open(`mailto:${encodeURIComponent(to)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`, "_blank");
            }}>Approve &amp; Send</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
