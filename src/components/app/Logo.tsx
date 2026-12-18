import { cn } from "@/lib/utils";

export function Logo({ compact, className }: { compact?: boolean; className?: string }) {
  return (
    <span className={cn("flex items-center gap-2", className)}>
      <span className="grid size-7 place-items-center rounded-lg bg-gradient-ai shadow-glow">
        <svg viewBox="0 0 24 24" className="size-4 text-primary-foreground" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M4 17 12 4l8 13" /><path d="M8 13h8" />
        </svg>
      </span>
      {!compact && <span className="text-[15px] font-semibold tracking-tight">CareerPilot <span className="text-primary">AI</span></span>}
    </span>
  );
}
