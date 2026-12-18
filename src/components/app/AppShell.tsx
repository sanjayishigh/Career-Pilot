import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import {
  Bell, Briefcase, Building2, ChevronsLeft, ChevronsRight, FileText, HelpCircle, Inbox, KanbanSquare,
  LayoutDashboard, LogOut, Menu, MessageSquareText, PenLine, Search, Settings as SettingsIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { AnimatePresence, motion } from "framer-motion";
import { actions, hydrateStore, useAppState } from "@/lib/store";
import { getCompanies, getNotifications, getProfile, searchJobs } from "@/lib/api";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { Logo } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";
import { useAuth } from "@/lib/auth";
import { toast } from "sonner";

export const NAV = [
  { to: "/app", label: "Overview", icon: LayoutDashboard },
  { to: "/app/resume", label: "Resume Intelligence", icon: FileText },
  { to: "/app/jobs", label: "Discover Jobs", icon: Briefcase },
  { to: "/app/companies", label: "Company Intelligence", icon: Building2 },
  { to: "/app/inbox", label: "Email Center", icon: Inbox },
  { to: "/app/outreach", label: "Outreach Composer", icon: PenLine },
  { to: "/app/applications", label: "Application Tracker", icon: KanbanSquare },
  { to: "/app/interview-prep", label: "Interview Prep", icon: MessageSquareText },
  { to: "/app/settings", label: "Settings", icon: SettingsIcon },
] as const;

function NavList({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const { pathname } = useLocation();
  return (
    <nav className="flex flex-col gap-0.5" aria-label="Main">
      {NAV.map(({ to, label, icon: Icon }) => {
        const active = to === "/app" ? pathname === "/app" || pathname === "/app/" : pathname.startsWith(to);
        return (
          <Link
            key={to}
            to={to}
            onClick={onNavigate}
            title={collapsed ? label : undefined}
            className={cn(
              "group relative flex h-9 items-center gap-3 rounded-xl px-3 text-[13.5px] font-medium transition-colors",
              active ? "text-sidebar-accent-foreground" : "text-sidebar-foreground/75 hover:text-foreground",
              collapsed && "justify-center px-0",
            )}
          >
            {active && <motion.span layoutId={onNavigate ? "nav-pill-m" : "nav-pill"} className="absolute inset-0 rounded-xl border border-sidebar-border bg-sidebar-accent shadow-card" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
            <Icon className={cn("relative size-4 shrink-0", active && "text-primary")} />
            {!collapsed && <span className="relative truncate">{label}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

function SidebarFooter({ collapsed, name, email, initials, plan }: { collapsed: boolean; name: string; email: string; initials: string; plan: string }) {
  return (
    <div className="mt-auto space-y-3">
      {!collapsed && (
        <div className="rounded-2xl border border-sidebar-border bg-card p-3.5 shadow-card">
          <div className="flex justify-between text-xs"><span className="text-muted-foreground">Workspace</span><span className="font-medium text-success">Live</span></div>
          <div className="mt-1.5 text-[11px] text-muted-foreground">{plan} · India-first ATS &amp; AI</div>
        </div>
      )}
      <Link to="/app/settings" className={cn("flex items-center gap-2.5 rounded-lg p-1.5 hover:bg-muted", collapsed && "justify-center")}>
        <span className="grid size-8 place-items-center rounded-full bg-gradient-ai text-xs font-semibold text-primary-foreground">{initials}</span>
        {!collapsed && <span className="min-w-0"><span className="block truncate text-sm font-medium">{name}</span><span className="block truncate text-xs text-muted-foreground">{email}</span></span>}
      </Link>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const collapsed = useAppState((s) => s.sidebarCollapsed);
  const { user, signOut } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const current = [...NAV].reverse().find((n) => (n.to === "/app" ? pathname === "/app" || pathname === "/app/" : pathname.startsWith(n.to)));
  const title = pathname.startsWith("/app/notifications") ? "Notifications" : current?.label ?? "Overview";

  const { data: profile } = useQuery({ queryKey: ["profile"], queryFn: getProfile, retry: 1 });
  const { data: notifications = [] } = useQuery({ queryKey: ["notifications"], queryFn: getNotifications, retry: 1 });
  const { data: jobs = [] } = useQuery({ queryKey: ["jobs-cmd"], queryFn: () => searchJobs({ sort: "match" }), enabled: searchOpen, retry: 1 });
  const { data: companies = [] } = useQuery({ queryKey: ["companies-cmd"], queryFn: getCompanies, enabled: searchOpen, retry: 1 });

  const unread = notifications.filter((n) => !n.read).length;
  const displayName = profile?.full_name || (user?.user_metadata?.["full_name"] as string | undefined) || user?.email?.split("@")[0] || "Account";
  const displayEmail = profile?.email || user?.email || "";
  const displayInitials = profile?.initials || displayName.slice(0, 2).toUpperCase() || "CP";
  const displayPlan = profile?.plan || "Free";

  useEffect(() => hydrateStore(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setSearchOpen((o) => !o); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const go = (to: string) => { setSearchOpen(false); navigate({ to }); };

  const handleSignOut = async () => {
    try {
      await signOut();
      toast.success("Signed out");
    } catch (err) {
      toast.error("Sign out error", {
        description: err instanceof Error ? err.message : "Failed to sign out.",
      });
    } finally {
      navigate({ to: "/" });
    }
  };

  return (
    <div className="flex min-h-screen bg-background">
      <aside className={cn("sticky top-0 hidden h-screen shrink-0 flex-col border-r border-sidebar-border bg-sidebar p-3 transition-[width] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] lg:flex", collapsed ? "w-[68px]" : "w-64")}>
        <div className={cn("mb-5 flex items-center justify-between px-1.5 pt-1", collapsed && "justify-center px-0")}>
          <Link to="/app" aria-label="CareerPilot AI home"><Logo compact={collapsed} /></Link>
        </div>
        <NavList collapsed={collapsed} />
        <div className="mt-auto pt-4">
          <SidebarFooter collapsed={collapsed} name={displayName} email={displayEmail} initials={displayInitials} plan={displayPlan} />
          <button onClick={actions.toggleSidebar} className={cn("mt-2 flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-xs text-muted-foreground hover:bg-muted", collapsed && "justify-center")} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
            {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" /> Collapse</>}
          </button>
        </div>
      </aside>

      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetContent side="left" className="flex w-72 flex-col bg-sidebar p-3">
          <SheetTitle className="mb-4 px-1.5 pt-1"><Logo /></SheetTitle>
          <NavList collapsed={false} onNavigate={() => setMobileOpen(false)} />
          <div className="mt-auto pt-4"><SidebarFooter collapsed={false} name={displayName} email={displayEmail} initials={displayInitials} plan={displayPlan} /></div>
        </SheetContent>
      </Sheet>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-border bg-background/75 px-4 backdrop-blur-xl sm:px-8">
          <button className="rounded-md p-2 hover:bg-muted lg:hidden" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu className="size-4" /></button>
          <div className="flex min-w-0 items-center gap-1.5 text-sm">
            <span className="hidden text-muted-foreground sm:inline">Workspace</span>
            <span className="hidden text-muted-foreground sm:inline">/</span>
            <span className="truncate font-medium">{title}</span>
          </div>
          <button onClick={() => setSearchOpen(true)} className="ml-auto flex h-9 items-center gap-2 rounded-xl border border-border bg-card px-3 text-sm text-muted-foreground shadow-card transition-colors hover:border-primary/25 sm:w-72" aria-label="Search">
            <Search className="size-4" /><span className="hidden sm:inline">Search…</span>
            <kbd className="ml-auto hidden rounded border border-border px-1.5 text-[10px] sm:inline">⌘K</kbd>
          </button>
          <ThemeToggle />
          <Link to="/app/notifications" className="relative rounded-md p-2 hover:bg-muted" aria-label={`Notifications, ${unread} unread`}>
            <Bell className="size-4" />
            {unread > 0 && <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-primary ring-2 ring-background" />}
          </Link>
          <DropdownMenu>
            <DropdownMenuTrigger className="hidden rounded-md p-2 hover:bg-muted sm:block" aria-label="Help"><HelpCircle className="size-4" /></DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-60">
              <DropdownMenuLabel>Help</DropdownMenuLabel>
              <DropdownMenuItem onSelect={() => setSearchOpen(true)}>Keyboard: ⌘K to search</DropdownMenuItem>
              <DropdownMenuItem onSelect={() => navigate({ to: "/app/settings" })}>Integrations &amp; privacy</DropdownMenuItem>
              <DropdownMenuSeparator />
              <div className="px-2 py-1.5 text-xs text-muted-foreground">Connected to FastAPI AI services &amp; Supabase persistence.</div>
            </DropdownMenuContent>
          </DropdownMenu>
          <DropdownMenu>
            <DropdownMenuTrigger className="rounded-full" aria-label="Account menu">
              <span className="grid size-8 place-items-center rounded-full bg-gradient-ai text-xs font-semibold text-primary-foreground">{displayInitials}</span>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              <DropdownMenuLabel><div className="text-sm">{displayName}</div><div className="text-xs font-normal text-muted-foreground">{displayEmail}</div></DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => navigate({ to: "/app/settings" })}><SettingsIcon /> Settings</DropdownMenuItem>
              <DropdownMenuItem onSelect={() => navigate({ to: "/app/notifications" })}><Bell /> Notifications</DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={handleSignOut}><LogOut /> Sign out</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>
        <AnimatePresence mode="wait" initial={false}>
          <motion.main key={pathname} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }} className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-8 lg:py-10">{children}</motion.main>
        </AnimatePresence>
      </div>

      <CommandDialog open={searchOpen} onOpenChange={setSearchOpen}>
        <CommandInput placeholder="Search pages, jobs, companies…" />
        <CommandList>
          <CommandEmpty>No results found.</CommandEmpty>
          <CommandGroup heading="Pages">
            {NAV.map((n) => <CommandItem key={n.to} onSelect={() => go(n.to)}><n.icon /> {n.label}</CommandItem>)}
          </CommandGroup>
          {jobs.length > 0 && (
            <CommandGroup heading="Jobs">
              {jobs.slice(0, 6).map((j) => <CommandItem key={j.id} value={`${j.title} ${j.company_name}`} onSelect={() => { setSearchOpen(false); navigate({ to: "/app/jobs", search: { job: j.id } }); }}><Briefcase /> {j.title} · {j.company_name}</CommandItem>)}
            </CommandGroup>
          )}
          {companies.length > 0 && (
            <CommandGroup heading="Companies">
              {companies.slice(0, 6).map((c) => <CommandItem key={c.id} value={c.name} onSelect={() => { setSearchOpen(false); navigate({ to: "/app/companies", search: { company: c.id } }); }}><Building2 /> {c.name}</CommandItem>)}
            </CommandGroup>
          )}
        </CommandList>
      </CommandDialog>
    </div>
  );
}
