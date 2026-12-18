import type { ReactNode } from "react";
import { motion } from "framer-motion";
import { Counter } from "./motion";
import { Sparkles, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ApplicationStatus, Priority } from "@/lib/types";

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="font-display text-4xl leading-none sm:text-[44px]">{title}</h1>
        {description && <p className="mt-2 max-w-xl text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Sparkline({ data, className }: { data: number[]; className?: string }) {
  const max = Math.max(...data, 1), min = Math.min(...data, 0);
  const pts = data.map((d, i) => `${(i / (data.length - 1)) * 100},${28 - ((d - min) / (max - min || 1)) * 24}`).join(" ");
  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className={cn("h-8 w-full", className)} aria-hidden>
      <defs><linearGradient id="spk" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--primary)" stopOpacity="0.25" /><stop offset="1" stopColor="var(--primary)" stopOpacity="0" /></linearGradient></defs>
      <polygon points={`0,30 ${pts} 100,30`} fill="url(#spk)" />
      <motion.polyline points={pts} fill="none" stroke="var(--primary)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.9, ease: "easeOut" }} />
    </svg>
  );
}

export function MetricCard({ label, value, hint, icon: Icon, delay = 0, spark }: { label: string; value: ReactNode; hint?: string; icon: LucideIcon; delay?: number; spark?: number[] }) {
  return (
    <motion.div className="surface surface-hover flex flex-col p-5" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: delay / 1000, ease: [0.22, 1, 0.36, 1] }}>
      <div className="flex items-center justify-between text-muted-foreground">
        <span className="text-xs font-medium">{label}</span>
        <span className="grid size-7 place-items-center rounded-lg border border-border bg-background"><Icon className="size-3.5" /></span>
      </div>
      <div className="mt-3 text-3xl font-semibold tracking-tight tabular-nums">{typeof value === "number" ? <Counter to={value} /> : value}</div>
      {hint && <div className="mt-1 text-xs text-muted-foreground">{hint}</div>}
      {spark && <Sparkline data={spark} className="mt-3" />}
    </motion.div>
  );
}

export function Panel({ title, action, children, className }: { title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("surface animate-enter p-6", className)}>
      {(title || action) && (
        <div className="mb-4 flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold tracking-tight">{title}</h2>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function AIPanel({ title, badge = "AI output", children, className }: { title: string; badge?: string; children: ReactNode; className?: string }) {
  return (
    <section className={cn("shimmer-border animate-enter rounded-[calc(var(--radius)+2px)] bg-gradient-ai-soft p-6 shadow-card", className)}>
      <div className="mb-3 flex items-center gap-2 text-sm font-semibold">
        <span className="grid size-6 place-items-center rounded-md bg-gradient-ai text-primary-foreground">
          <Sparkles className="size-3.5" />
        </span>
        {title}
        <span className="ml-auto text-[10px] font-medium uppercase tracking-wider text-muted-foreground">{badge}</span>
      </div>
      {children}
    </section>
  );
}

const priorityStyles: Record<Priority, string> = {
  P1: "bg-danger-soft text-destructive [--dot:var(--destructive)]",
  P2: "bg-warning-soft text-foreground [--dot:var(--warning)]",
  P3: "bg-info-soft text-info [--dot:var(--info)]",
  P4: "bg-muted text-muted-foreground [--dot:var(--muted-foreground)]",
  P5: "bg-muted text-muted-foreground/70 [--dot:var(--border)]",
};
export const priorityLabel: Record<Priority, string> = {
  P1: "Reply Now",
  P2: "Reply Soon",
  P3: "Review",
  P4: "Informational",
  P5: "Archive / Ignore",
};
export function PriorityBadge({ p, full }: { p: Priority; full?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-md px-1.5 py-0.5 text-[11px] font-semibold", priorityStyles[p])}>
      <span className="size-1.5 rounded-full bg-[var(--dot)]" />{p}
      {full && <span className="ml-1 font-medium">· {priorityLabel[p]}</span>}
    </span>
  );
}

const statusStyles: Record<ApplicationStatus, string> = {
  Saved: "bg-muted text-muted-foreground [--dot:var(--muted-foreground)]",
  Applied: "bg-info-soft text-info [--dot:var(--info)]",
  Assessment: "bg-warning-soft text-foreground [--dot:var(--warning)]",
  Interviewing: "bg-accent text-accent-foreground [--dot:var(--primary)]",
  Offer: "bg-success-soft text-success [--dot:var(--success)]",
  Rejected: "bg-danger-soft text-destructive [--dot:var(--destructive)]",
};
export function StatusBadge({ s }: { s: ApplicationStatus }) {
  return <span className={cn("inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[11px] font-medium", statusStyles[s])}><span className="size-1.5 rounded-full bg-[var(--dot)]" />{s}</span>;
}

export function Chip({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cn("inline-flex items-center gap-1 rounded-md border border-border/80 bg-background px-1.5 py-0.5 text-[11px] font-medium text-secondary-foreground", className)}>{children}</span>;
}

const LOGO_HUES = [274, 300, 158, 40, 20, 220, 340];
export function CompanyLogo({ name, size = "md" }: { name: string; size?: "sm" | "md" | "lg" }) {
  const initials = name.split(" ").map((w) => w[0]).slice(0, 2).join("");
  const h = LOGO_HUES[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % LOGO_HUES.length]!;
  return (
    <div
      className={cn("grid shrink-0 place-items-center font-semibold tracking-tight text-primary-foreground shadow-[inset_0_1px_0_oklch(1_0_0/0.3),0_1px_2px_oklch(0.2_0.02_275/0.15)]", size === "sm" ? "size-8 rounded-lg text-[11px]" : size === "lg" ? "size-14 rounded-2xl text-lg" : "size-10 rounded-xl text-sm")}
      style={{ backgroundImage: `linear-gradient(140deg, oklch(0.68 0.15 ${h}), oklch(0.48 0.17 ${h + 25}))` }}
      aria-hidden
    >
      {initials}
    </div>
  );
}

export function MatchScore({ value, label = "Match", size = 40 }: { value: number; label?: string; size?: number }) {
  const r = (size - 5) / 2, c = 2 * Math.PI * r;
  const tone = value >= 85 ? "var(--success)" : value >= 75 ? "var(--primary)" : "var(--muted-foreground)";
  return (
    <div className="flex items-center gap-2" title={`Resume–Job Compatibility (estimate): ${value}%`}>
      <div className="relative shrink-0" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90" aria-hidden>
          <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--border)" strokeWidth="3" />
          <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={tone} strokeWidth="3" strokeLinecap="round" strokeDasharray={c} initial={{ strokeDashoffset: c }} whileInView={{ strokeDashoffset: c * (1 - value / 100) }} viewport={{ once: true }} transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }} />
        </svg>
        <span className="absolute inset-0 grid place-items-center text-[11px] font-semibold tabular-nums">{value}</span>
      </div>
      <span className="sr-only">{label} {value}%</span>
    </div>
  );
}

export function Bar({ value, className }: { value: number; className?: string }) {
  return (
    <div className={cn("h-1.5 w-full overflow-hidden rounded-full bg-muted", className)}>
      <div className="h-full rounded-full bg-gradient-ai transition-[width] duration-700 ease-out" style={{ width: `${value}%` }} />
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }: { icon: LucideIcon; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-border px-6 py-14 text-center">
      <div className="relative">
        <svg width="96" height="64" viewBox="0 0 96 64" aria-hidden className="text-border">
          <rect x="8" y="14" width="80" height="44" rx="10" fill="var(--muted)" stroke="currentColor" />
          <rect x="18" y="6" width="60" height="40" rx="9" fill="var(--card)" stroke="currentColor" />
          <rect x="28" y="18" width="28" height="4" rx="2" fill="var(--border)" /><rect x="28" y="27" width="40" height="4" rx="2" fill="var(--border)" />
          <circle cx="80" cy="12" r="5" fill="var(--tint)" opacity="0.8" />
        </svg>
        <div className="absolute -bottom-1 left-1/2 grid size-8 -translate-x-1/2 place-items-center rounded-lg border border-border bg-card text-primary shadow-card"><Icon className="size-4" /></div>
      </div>
      <h3 className="mt-5 text-sm font-semibold">{title}</h3>
      <p className="mt-1 max-w-sm text-sm text-muted-foreground">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function SkeletonBlock({ className }: { className?: string }) {
  return <div className={cn("skeleton-shimmer rounded-md", className)} />;
}

export function DemoBadge({ children = "Demo data" }: { children?: ReactNode }) {
  return <span className="inline-flex items-center rounded-full border border-dashed border-border px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">{children}</span>;
}

export function SourceLink({ title, source, date, url }: { title: string; source: string; date?: string; url: string }) {
  return (
    <a href={url} target="_blank" rel="noreferrer" className="block rounded-xl border border-border p-3 text-sm transition-colors hover:border-primary/25 hover:bg-background">
      <div className="font-medium">{title}</div>
      <div className="mt-0.5 text-xs text-muted-foreground">{source}{date && ` · ${date}`}</div>
    </a>
  );
}

export function formatDate(d: string) {
  if (!d || d === "—") return "—";
  return new Date(d + (d.length === 10 ? "T00:00:00" : "")).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}
export function formatTime(iso: string) {
  return new Date(iso).toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}
