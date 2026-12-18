import { Loader2 } from "lucide-react";
import { Logo } from "./Logo";

export function AuthLoading() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4">
      <Logo />
      <div className="mt-4 flex items-center gap-2 text-sm text-muted-foreground">
        <Loader2 className="size-4 animate-spin text-primary" />
        <span>Verifying session…</span>
      </div>
    </div>
  );
}

