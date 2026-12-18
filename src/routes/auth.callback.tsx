import { useEffect, useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { supabase } from "@/lib/supabase";
import { formatAuthError } from "@/lib/auth-errors";
import { Logo } from "@/components/app/Logo";

export const Route = createFileRoute("/auth/callback")({
  validateSearch: (s: Record<string, unknown>) => ({
    code: typeof s["code"] === "string" ? s["code"] : undefined,
    token_hash: typeof s["token_hash"] === "string" ? s["token_hash"] : undefined,
    type: typeof s["type"] === "string" ? s["type"] : undefined,
    next: typeof s["next"] === "string" ? s["next"] : undefined,
    error_description: typeof s["error_description"] === "string" ? s["error_description"] : undefined,
  }),
  component: AuthCallbackPage,
});

function AuthCallbackPage() {
  const search = Route.useSearch();
  const navigate = useNavigate();
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("Verifying your session…");

  useEffect(() => {
    let active = true;
    const run = async () => {
      try {
        if (search.error_description) {
          throw new Error(search.error_description);
        }
        if (search.code) {
          const { error } = await supabase.auth.exchangeCodeForSession(search.code);
          if (error) throw error;
        } else if (search.token_hash && search.type) {
          const { error } = await supabase.auth.verifyOtp({
            token_hash: search.token_hash,
            type: search.type as "signup" | "recovery" | "email",
          });
          if (error) throw error;
        }
        if (!active) return;
        setStatus("success");
        setMessage("Authentication verified! Redirecting…");
        const dest = search.type === "recovery" || search.next === "/reset-password" ? "/reset-password" : "/app";
        setTimeout(() => navigate({ to: dest, replace: true }), 500);
      } catch (err) {
        if (!active) return;
        const parsed = formatAuthError(err, "Verification failed");
        setStatus("error");
        setMessage(parsed.message);
      }
    };
    run();
    return () => {
      active = false;
    };
  }, [navigate, search.code, search.error_description, search.next, search.token_hash, search.type]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4">
      <div className="surface w-full max-w-md space-y-4 p-8 text-center shadow-elevated">
        <div className="flex justify-center"><Logo /></div>
        {status === "loading" && <Loader2 className="mx-auto size-8 animate-spin text-primary" />}
        {status === "success" && <CheckCircle2 className="mx-auto size-8 text-success" />}
        {status === "error" && <AlertCircle className="mx-auto size-8 text-destructive" />}
        <h1 className="text-lg font-semibold">
          {status === "loading" ? "Completing authentication" : status === "success" ? "Verified" : "Authentication error"}
        </h1>
        <p className="text-sm text-muted-foreground">{message}</p>
        {status === "error" && (
          <div className="pt-2">
            <Button asChild><Link to="/login">Return to Sign in</Link></Button>
          </div>
        )}
      </div>
    </div>
  );
}
