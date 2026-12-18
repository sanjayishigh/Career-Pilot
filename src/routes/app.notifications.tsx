import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, CalendarClock, CheckCheck, Clock, MailOpen, RefreshCw, Settings2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState, PageHeader, SkeletonBlock, formatTime } from "@/components/app/shared";
import { getNotifications, markAllNotifications, markNotification } from "@/lib/api";
import type { NotificationType } from "@/lib/types";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/app/notifications")({
  head: () => ({ meta: [{ title: "Notifications — CareerPilot AI" }, { name: "description", content: "Replies, interviews, deadlines and reminders." }] }),
  component: NotificationsPage,
});

const TYPES: NotificationType[] = ["Recruiter reply", "Interview", "Deadline", "Follow-up", "Status change", "System"];
const ICON: Record<string, typeof Bell> = {
  "Recruiter reply": MailOpen,
  Interview: CalendarClock,
  Deadline: Clock,
  "Follow-up": Bell,
  "Status change": RefreshCw,
  System: Settings2,
};

function NotificationsPage() {
  const qc = useQueryClient();
  const { data: list = [], isLoading } = useQuery({ queryKey: ["notifications"], queryFn: getNotifications, retry: 1 });
  const [type, setType] = useState<NotificationType | "all">("all");

  const markMut = useMutation({
    mutationFn: ({ id, read }: { id: string; read: boolean }) => markNotification(id, read),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const markAllMut = useMutation({
    mutationFn: markAllNotifications,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    },
  });

  const shown = list.filter((n) => type === "all" || n.type === type);

  return (
    <>
      <PageHeader
        title="Notifications"
        description={`${list.filter((n) => !n.read).length} unread`}
        actions={<Button variant="outline" size="sm" onClick={() => markAllMut.mutate()} disabled={markAllMut.isPending}><CheckCheck /> Mark all as read</Button>}
      />
      <div className="mb-4 flex flex-wrap gap-1.5">
        {(["all", ...TYPES] as const).map((t) => (
          <button key={t} aria-pressed={type === t} onClick={() => setType(t)} className={cn("rounded-full border px-3 py-1 text-xs font-medium", type === t ? "border-primary/30 bg-accent text-accent-foreground" : "border-border bg-card hover:bg-muted")}>
            {t === "all" ? "All" : t}
          </button>
        ))}
      </div>
      {isLoading ? (
        <SkeletonBlock className="h-64" />
      ) : shown.length ? (
        <ul className="surface divide-y divide-border">
          {shown.map((n) => {
            const Icon = ICON[n.type] ?? Bell;
            return (
              <li key={n.id} className={cn("flex items-start gap-3 p-4", !n.read && "bg-accent/40")}>
                <div className="grid size-9 shrink-0 place-items-center rounded-lg bg-muted"><Icon className="size-4 text-primary" /></div>
                <Link to={n.link} onClick={() => markMut.mutate({ id: n.id, read: true })} className="min-w-0 flex-1">
                  <div className={cn("text-sm", !n.read && "font-semibold")}>{n.title}</div>
                  <div className="text-xs text-muted-foreground">{n.description} · {formatTime(n.created_at)}</div>
                </Link>
                <Button variant="ghost" size="sm" onClick={() => markMut.mutate({ id: n.id, read: !n.read })}>{n.read ? "Mark unread" : "Mark read"}</Button>
              </li>
            );
          })}
        </ul>
      ) : <EmptyState icon={BellOff} title="No notifications" description="Alerts for urgent recruiter replies and interviews will appear here." />}
    </>
  );
}
