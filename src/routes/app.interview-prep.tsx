import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, CheckCircle2, Loader2, MessageSquareText, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Progress } from "@/components/ui/progress";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { AIPanel, Chip, EmptyState, PageHeader, Panel, SkeletonBlock, formatDate } from "@/components/app/shared";
import { generatePrepSession, getApplications, getInterviews, listPrepSessions, updatePrepItem, updatePrepSession } from "@/lib/api";
import type { InterviewPrepItem, InterviewPrepSession } from "@/lib/types";

export const Route = createFileRoute("/app/interview-prep")({
  head: () => ({ meta: [{ title: "Interview Prep — CareerPilot AI" }, { name: "description", content: "Contextual interview preparation grounded in your resume and target job." }] }),
  component: PrepPage,
});

const CATEGORIES = [
  { id: "technical", label: "Technical" },
  { id: "behavioral", label: "Behavioral" },
  { id: "coding", label: "Coding" },
  { id: "system_design", label: "System Design" },
] as const;

function PrepPage() {
  const qc = useQueryClient();
  const { data: sessions = [], isLoading } = useQuery({ queryKey: ["prep-sessions"], queryFn: listPrepSessions, retry: 1 });
  const { data: apps = [] } = useQuery({ queryKey: ["applications"], queryFn: getApplications, retry: 1 });
  const { data: interviews = [] } = useQuery({ queryKey: ["interviews"], queryFn: getInterviews, retry: 1 });

  const [selectedId, setSelectedId] = useState<string>("");
  const [appId, setAppId] = useState<string>("__custom__");
  const [customRole, setCustomRole] = useState("Full-stack Engineer");
  const [customCompany, setCustomCompany] = useState("");
  const [difficulty, setDifficulty] = useState<"Entry" | "Mid" | "Senior" | "Lead">("Mid");
  const [notes, setNotes] = useState("");

  const activeSession: InterviewPrepSession | undefined = sessions.find((s) => s.id === selectedId) ?? sessions[0];
  const activeSessionId = activeSession?.id;
  const activeSessionNotes = activeSession?.notes ?? "";

  useEffect(() => {
    setNotes(activeSessionNotes);
  }, [activeSessionId, activeSessionNotes]);

  const genMut = useMutation({
    mutationFn: () => {
      const app = apps.find((a) => a.id === appId);
      return generatePrepSession({
        application_id: app?.id ?? null,
        job_id: app?.job_id ?? null,
        target_role: app ? app.role_title : customRole.trim() || "Software Engineer",
        company_name: app ? app.company_name : customCompany.trim() || null,
        difficulty,
        categories: ["technical", "behavioral", "coding", "system_design"],
      });
    },
    onSuccess: (created) => {
      toast.success("Interview prep session generated");
      setSelectedId(created.id);
      qc.invalidateQueries({ queryKey: ["prep-sessions"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Generation failed", { description: e.message }),
  });

  const sessionMut = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: { checklist?: Record<string, boolean>; notes?: string } }) => updatePrepSession(id, patch),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["prep-sessions"] }),
  });

  const itemMut = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: { user_answer?: string; completed?: boolean } }) => updatePrepItem(id, patch),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["prep-sessions"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  return (
    <>
      <PageHeader
        title="Interview Prep"
        description="Contextual technical, behavioral, coding, and system design questions generated from your resume, skill gaps, and target role."
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4">
          <Panel title="Generate contextual prep">
            <div className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="prep-app">Tracked application (optional)</Label>
                <Select value={appId} onValueChange={setAppId}>
                  <SelectTrigger id="prep-app"><SelectValue placeholder="Choose tracked role or enter below" /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="__custom__">Custom target role</SelectItem>
                    {apps.map((a) => <SelectItem key={a.id} value={a.id}>{a.role_title} · {a.company_name}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
              {(!appId || appId === "__custom__") && (
                <>
                  <div className="space-y-1.5"><Label htmlFor="cr">Target role</Label><Input id="cr" value={customRole} onChange={(e) => setCustomRole(e.target.value)} /></div>
                  <div className="space-y-1.5"><Label htmlFor="cc">Company (optional)</Label><Input id="cc" value={customCompany} onChange={(e) => setCustomCompany(e.target.value)} placeholder="e.g. Groww, Meesho" /></div>
                </>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="diff">Difficulty</Label>
                <Select value={difficulty} onValueChange={(v) => setDifficulty(v as "Entry" | "Mid" | "Senior" | "Lead")}>
                  <SelectTrigger id="diff"><SelectValue /></SelectTrigger>
                  <SelectContent>{["Entry", "Mid", "Senior", "Lead"].map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}</SelectContent>
                </Select>
              </div>
              <Button className="w-full" onClick={() => genMut.mutate()} disabled={genMut.isPending}>
                {genMut.isPending ? <Loader2 className="animate-spin" /> : <Sparkles />}
                Generate Question Bank
              </Button>
            </div>
          </Panel>

          <Panel title="Upcoming interviews">
            {interviews.length ? (
              <ul className="space-y-2">{interviews.map((i) => (
                <li key={i.id} className="flex items-center gap-3 rounded-lg border border-border p-2.5 text-sm">
                  <CalendarClock className="size-4 shrink-0 text-primary" />
                  <div className="min-w-0 flex-1"><div className="truncate font-medium">{i.company_name} · {i.round}</div><div className="text-xs text-muted-foreground">{formatDate(i.interview_date)} · {i.interview_time}</div></div>
                  <Chip>{i.status}</Chip>
                </li>
              ))}</ul>
            ) : <p className="text-sm text-muted-foreground">No interviews scheduled yet.</p>}
          </Panel>

          {activeSession && (
            <>
              <Panel title="Preparation checklist" action={<span className="text-xs text-muted-foreground">{Object.values(activeSession.checklist).filter(Boolean).length}/{Object.keys(activeSession.checklist).length}</span>}>
                <ul className="space-y-2">
                  {Object.entries(activeSession.checklist).map(([label, checked]) => (
                    <li key={label} className="flex items-center gap-2">
                      <Checkbox
                        id={`chk-${label}`}
                        checked={checked}
                        onCheckedChange={(v) => sessionMut.mutate({ id: activeSession.id, patch: { checklist: { ...activeSession.checklist, [label]: !!v } } })}
                      />
                      <Label htmlFor={`chk-${label}`} className="text-sm font-normal">{label}</Label>
                    </li>
                  ))}
                </ul>
              </Panel>
              <Panel title="Session notes">
                <Textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  onBlur={() => { if (notes !== activeSession.notes) { sessionMut.mutate({ id: activeSession.id, patch: { notes } }); toast("Notes saved"); } }}
                  placeholder="Key talking points, questions to ask…"
                  className="min-h-28"
                />
              </Panel>
            </>
          )}
        </div>

        <div className="space-y-4 lg:col-span-2">
          {sessions.length > 1 && (
            <Panel>
              <Label className="mb-1.5 block">Saved preparation sessions</Label>
              <Select value={activeSession?.id || ""} onValueChange={setSelectedId}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>{sessions.map((s) => <SelectItem key={s.id} value={s.id}>{s.target_role}{s.company_name ? ` · ${s.company_name}` : ""} ({s.difficulty})</SelectItem>)}</SelectContent>
              </Select>
            </Panel>
          )}

          {isLoading ? (
            <SkeletonBlock className="h-96" />
          ) : !activeSession ? (
            <Panel>
              <EmptyState
                icon={MessageSquareText}
                title="No preparation sessions yet"
                description="Select an application or target role and click 'Generate Question Bank' to create tailored technical, behavioral, coding, and system design practice questions."
              />
            </Panel>
          ) : (
            <>
              <AIPanel title={`${activeSession.target_role}${activeSession.company_name ? ` · ${activeSession.company_name}` : ""}`} badge={`${activeSession.difficulty} · ${activeSession.model_used || "Gemini"}`}>
                <div className="mb-2 flex items-center justify-between text-xs">
                  <span>Questions practiced: {activeSession.completed_count}/{activeSession.total_count}</span>
                  <span>{activeSession.total_count ? Math.round((activeSession.completed_count / activeSession.total_count) * 100) : 0}%</span>
                </div>
                <Progress value={activeSession.total_count ? (activeSession.completed_count / activeSession.total_count) * 100 : 0} className="h-1.5" />
                {activeSession.missing_skills.length > 0 && (
                  <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
                    <span className="text-muted-foreground">Skill gaps targeted:</span>
                    {activeSession.missing_skills.map((s) => <Chip key={s} className="bg-warning-soft">{s}</Chip>)}
                  </div>
                )}
              </AIPanel>

              <div className="space-y-3">
                {activeSession.items.map((item) => (
                  <PrepQuestionCard key={item.id} item={item} onSave={(patch) => itemMut.mutate({ id: item.id, patch })} />
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}

function PrepQuestionCard({ item, onSave }: { item: InterviewPrepItem; onSave: (patch: { user_answer?: string; completed?: boolean }) => void }) {
  const [ans, setAns] = useState(item.user_answer);
  const [showSuggested, setShowSuggested] = useState(false);
  const catLabel = CATEGORIES.find((c) => c.id === item.category)?.label ?? item.category;

  return (
    <Panel>
      <div className="mb-2 flex items-center justify-between gap-2">
        <Chip className="bg-accent text-accent-foreground">{catLabel}</Chip>
        <Button size="sm" variant={item.completed ? "secondary" : "outline"} onClick={() => onSave({ completed: !item.completed })}>
          <CheckCircle2 className={item.completed ? "text-success" : ""} /> {item.completed ? "Completed" : "Mark practiced"}
        </Button>
      </div>
      <h3 className="text-sm font-semibold">{item.question}</h3>
      <Textarea
        value={ans}
        onChange={(e) => setAns(e.target.value)}
        onBlur={() => { if (ans !== item.user_answer) { onSave({ user_answer: ans }); toast("Answer saved"); } }}
        placeholder="Draft your answer using STAR or structured trade-offs…"
        className="mt-3 min-h-24 text-sm"
      />
      <div className="mt-2 flex items-center justify-between">
        <button type="button" onClick={() => setShowSuggested(!showSuggested)} className="text-xs font-medium text-primary hover:underline">
          {showSuggested ? "Hide suggested answer" : "Show suggested answer & key points"}
        </button>
      </div>
      {showSuggested && (
        <div className="mt-3 rounded-lg bg-muted/60 p-3 text-xs leading-relaxed">
          <div className="font-semibold">Suggested approach</div>
          <p className="mt-1 text-muted-foreground">{item.suggested_answer}</p>
          {item.key_points.length > 0 && (
            <ul className="mt-2 list-disc space-y-0.5 pl-4 text-muted-foreground">
              {item.key_points.map((kp, idx) => <li key={idx}>{kp}</li>)}
            </ul>
          )}
        </div>
      )}
    </Panel>
  );
}
