import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Mail, X } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Slider } from "@/components/ui/slider";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Chip, PageHeader, Panel, SkeletonBlock } from "@/components/app/shared";
import { disconnectGmail, getGmailAuthUrl, getProfile, getSettings, updateProfile, updateSettings } from "@/lib/api";
import type { UserSettings, WorkMode } from "@/lib/types";

export const Route = createFileRoute("/app/settings")({
  head: () => ({ meta: [{ title: "Settings — CareerPilot AI" }, { name: "description", content: "Profile, job preferences, integrations and privacy." }] }),
  component: SettingsPage,
});

const NOTIF_LABELS: Record<string, string> = {
  recruiterReplies: "Recruiter replies",
  interviews: "Interview invitations",
  deadlines: "Upcoming deadlines",
  followUps: "Follow-up reminders",
  statusChanges: "Application status changes",
  product: "Product updates",
};

function TagEditor({ label, values, onChange }: { label: string; values: string[]; onChange: (v: string[]) => void }) {
  const [v, setV] = useState("");
  const id = label.replace(/\s/g, "");
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <div className="flex flex-wrap gap-1.5">{values.map((x) => <Chip key={x}>{x}<button type="button" aria-label={`Remove ${x}`} onClick={() => onChange(values.filter((y) => y !== x))}><X className="size-3" /></button></Chip>)}</div>
      <Input id={id} value={v} placeholder="Type and press Enter" onChange={(e) => setV(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && v.trim()) { e.preventDefault(); onChange([...values, v.trim()]); setV(""); } }} />
    </div>
  );
}

function Row({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return <div className="flex items-center justify-between gap-4 py-2.5"><div><div className="text-sm font-medium">{label}</div>{hint && <div className="text-xs text-muted-foreground">{hint}</div>}</div>{children}</div>;
}

function SettingsPage() {
  const qc = useQueryClient();
  const { data: profile, isLoading: profLoading } = useQuery({ queryKey: ["profile"], queryFn: getProfile, retry: 1 });
  const { data: s, isLoading: setLoading } = useQuery({ queryKey: ["settings"], queryFn: getSettings, retry: 1 });

  const [fullName, setFullName] = useState("");
  const [title, setTitle] = useState("");
  const [city, setCity] = useState("");
  const [phone, setPhone] = useState("");

  useEffect(() => {
    if (profile) {
      setFullName(profile.full_name || "");
      setTitle(profile.title || "");
      setCity(profile.city || "");
      setPhone(profile.phone || "");
    }
  }, [profile]);

  const profMut = useMutation({
    mutationFn: () => updateProfile({ full_name: fullName, title, city, phone: phone || null }),
    onSuccess: () => {
      toast.success("Profile saved");
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
    onError: (e: Error) => toast.error("Failed to update profile", { description: e.message }),
  });

  const setMut = useMutation({
    mutationFn: (patch: Partial<UserSettings>) => updateSettings(patch),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["settings"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (e: Error) => toast.error("Failed to update settings", { description: e.message }),
  });

  if (profLoading || setLoading || !s || !profile) {
    return (
      <>
        <PageHeader title="Settings" description="Loading your workspace settings…" />
        <div className="grid gap-4 lg:grid-cols-2"><SkeletonBlock className="h-64" /><SkeletonBlock className="h-64" /></div>
      </>
    );
  }

  const lpa = Math.round(s.min_salary / 100000);

  return (
    <>
      <PageHeader title="Settings" description="Persisted in your Supabase / CareerPilot backend profile." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Profile">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5"><Label htmlFor="p-name">Full name</Label><Input id="p-name" value={fullName} onChange={(e) => setFullName(e.target.value)} /></div>
            <div className="space-y-1.5"><Label htmlFor="p-email">Email</Label><Input id="p-email" value={profile.email} disabled /></div>
            <div className="space-y-1.5"><Label htmlFor="p-title">Target title</Label><Input id="p-title" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
            <div className="space-y-1.5"><Label htmlFor="p-city">City</Label><Input id="p-city" value={city} onChange={(e) => setCity(e.target.value)} /></div>
            <div className="space-y-1.5 sm:col-span-2"><Label htmlFor="p-phone">Phone (optional)</Label><Input id="p-phone" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
          </div>
          <Button size="sm" className="mt-3" onClick={() => profMut.mutate()} disabled={profMut.isPending}>Save profile</Button>
        </Panel>

        <Panel title="Job preferences">
          <div className="space-y-4">
            <TagEditor label="Preferred job titles" values={s.preferred_titles} onChange={(v) => setMut.mutate({ preferred_titles: v })} />
            <TagEditor label="Preferred locations" values={s.preferred_locations} onChange={(v) => setMut.mutate({ preferred_locations: v })} />
            <div>
              <div className="mb-1.5 text-sm font-medium">Work arrangement</div>
              <div className="flex gap-4">
                {(["Remote", "Hybrid", "On-site"] as WorkMode[]).map((m) => (
                  <label key={m} className="flex items-center gap-2 text-sm">
                    <Switch checked={s.work_modes.includes(m)} onCheckedChange={(c) => setMut.mutate({ work_modes: c ? [...s.work_modes, m] : s.work_modes.filter((x) => x !== m) })} />
                    {m}
                  </label>
                ))}
              </div>
            </div>
            <div>
              <div className="mb-2 flex justify-between text-sm"><span className="font-medium">Minimum salary ({s.salary_currency})</span><span className="tabular-nums text-muted-foreground">₹{lpa} LPA</span></div>
              <Slider aria-label="Minimum salary" min={3} max={80} step={1} value={[lpa]} onValueChange={([v]) => setMut.mutate({ min_salary: (v ?? lpa) * 100000 })} />
            </div>
          </div>
        </Panel>

        <Panel title="Email & notifications">
          <Row label="Email digest" hint="Summary of new matches and replies">
            <Select value={s.email_digest} onValueChange={(v) => setMut.mutate({ email_digest: v as UserSettings["email_digest"] })}>
              <SelectTrigger className="w-28" aria-label="Email digest"><SelectValue /></SelectTrigger>
              <SelectContent>{["Daily", "Weekly", "Off"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent>
            </Select>
          </Row>
          <div className="divide-y divide-border">
            {Object.entries(NOTIF_LABELS).map(([k, l]) => (
              <Row key={k} label={l}><Switch aria-label={l} checked={!!s.notifications[k]} onCheckedChange={(c) => setMut.mutate({ notifications: { ...s.notifications, [k]: c } })} /></Row>
            ))}
          </div>
        </Panel>

        <Panel title="AI behavior">
          <Row label="Default outreach tone">
            <Select value={s.ai_tone} onValueChange={(v) => setMut.mutate({ ai_tone: v as UserSettings["ai_tone"] })}>
              <SelectTrigger className="w-36" aria-label="Default tone"><SelectValue /></SelectTrigger>
              <SelectContent>{["Professional", "Concise", "Warm", "Confident"].map((x) => <SelectItem key={x} value={x}>{x}</SelectItem>)}</SelectContent>
            </Select>
          </Row>
          <div className="py-2.5">
            <div className="mb-2 flex justify-between text-sm"><span className="font-medium">Creativity</span><span className="text-muted-foreground">{s.ai_creativity < 34 ? "Conservative" : s.ai_creativity < 67 ? "Balanced" : "Expressive"}</span></div>
            <Slider aria-label="Creativity" value={[s.ai_creativity]} onValueChange={([v]) => setMut.mutate({ ai_creativity: v ?? s.ai_creativity })} />
          </div>
          <Row label="Require approval before sending" hint="Emails are never sent without your confirmation">
            <Switch aria-label="Require approval" checked={s.require_approval_before_send} onCheckedChange={(c) => setMut.mutate({ require_approval_before_send: c })} />
          </Row>
        </Panel>

        <Panel title="Connected integrations">
          <div className="space-y-3">
            <div className="flex items-center gap-3 rounded-lg border border-border p-3">
              <div className="grid size-9 place-items-center rounded-lg bg-muted"><Mail className="size-4" /></div>
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium">Gmail (Read-only OAuth)</div>
                <div className="text-xs text-muted-foreground">{s.integrations.gmail ? `Connected as ${s.integrations.gmail_email || "Google account"}` : "Read and classify job-related email"}</div>
              </div>
              <Chip className={s.integrations.gmail ? "bg-success-soft text-success" : ""}>{s.integrations.gmail ? "Connected" : "Not connected"}</Chip>
              {s.integrations.gmail ? (
                <Button size="sm" variant="outline" onClick={async () => { await disconnectGmail(); qc.invalidateQueries({ queryKey: ["settings"] }); toast("Gmail disconnected"); }}>Disconnect</Button>
              ) : (
                <Button size="sm" variant="outline" onClick={async () => { try { const r = await getGmailAuthUrl(); window.location.href = r.auth_url; } catch (e) { toast.error("Gmail OAuth unavailable", { description: (e as Error).message }); } }}>Connect</Button>
              )}
            </div>
          </div>
        </Panel>

        <Panel title="Privacy & data">
          <Row label="Share anonymized usage data" hint="Helps improve matching quality">
            <Switch aria-label="Share anonymized data" checked={s.share_anonymized_data} onCheckedChange={(c) => setMut.mutate({ share_anonymized_data: c })} />
          </Row>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={() => {
              const a = document.createElement("a");
              a.href = URL.createObjectURL(new Blob([JSON.stringify({ profile, settings: s }, null, 2)], { type: "application/json" }));
              a.download = "careerpilot-profile-export.json";
              a.click();
              toast.success("Downloaded profile & settings export");
            }}><Download /> Export profile &amp; settings</Button>
          </div>
        </Panel>
      </div>
    </>
  );
}
