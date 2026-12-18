import { useState } from "react";
import { Link, useNavigate } from "@tanstack/react-router";
import { AlertCircle, CheckCircle2, Eye, EyeOff, Loader2, MailCheck } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useAuth } from "@/lib/auth";
import { formatAuthError } from "@/lib/auth-errors";
import { API_BASE_URL } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { Logo } from "./Logo";
import { MatchScore, CompanyLogo } from "./shared";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const navigate = useNavigate();
  const { signIn, signUp, resendConfirmation, requestPasswordReset } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [authBanner, setAuthBanner] = useState<{
    kind: "error" | "info";
    title: string;
    message: string;
    canResend?: boolean;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [resetEmail, setResetEmail] = useState("");
  const [resetBusy, setResetBusy] = useState(false);
  const signup = mode === "signup";

  const diagnoseNetworkIfPossible = async (): Promise<string | null> => {
    try {
      const resp = await fetch(`${API_BASE_URL}/api/v1/diagnostics/supabase`);
      if (!resp.ok) return null;
      const diag = (await resp.json()) as { diagnosis?: string; action_required?: string };
      return diag.diagnosis ? `${diag.diagnosis}${diag.action_required ? " " + diag.action_required : ""}` : null;
    } catch {
      return null;
    }
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthBanner(null);
    const next: typeof errors = {};
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) next.email = "Enter a valid email address.";
    if (password.length < 8) next.password = "Password must be at least 8 characters.";
    else if (signup && !/\d/.test(password)) next.password = "Include at least one number.";
    setErrors(next);
    if (Object.keys(next).length) return;

    setLoading(true);
    try {
      if (signup) {
        const res = await signUp(email.trim(), password, fullName.trim() || undefined);
        if (res.hasSession) {
          toast.success("Account created successfully", { description: "Signed in to your workspace." });
          navigate({ to: "/app" });
        } else {
          setAuthBanner({
            kind: "info",
            title: "Confirm your email",
            message: `We sent a confirmation link to ${email.trim()}. Open the link to activate your account, or resend below.`,
            canResend: true,
          });
          toast.success("Account created", {
            description: "Check your email to confirm your account before signing in.",
          });
        }
      } else {
        await signIn(email.trim(), password);
        toast.success("Signed in successfully");
        navigate({ to: "/app" });
      }
    } catch (err) {
      const parsed = formatAuthError(err, signup ? "Account creation failed" : "Sign in failed");
      let detail = parsed.message;
      if (parsed.isNetworkError) {
        const diag = await diagnoseNetworkIfPossible();
        if (diag) detail = diag;
      }
      setAuthBanner({
        kind: "error",
        title: parsed.title,
        message: detail,
        canResend: parsed.needsEmailConfirmation,
      });
      toast.error(parsed.title, { description: detail });
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    if (!email.trim()) return;
    try {
      await resendConfirmation(email.trim());
      toast.success("Confirmation email sent", { description: `Check ${email.trim()} (including spam).` });
    } catch (err) {
      const parsed = formatAuthError(err, "Resend failed");
      toast.error(parsed.title, { description: parsed.message });
    }
  };

  const handleResetPassword = async () => {
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(resetEmail.trim())) {
      toast.error("Enter a valid email address.");
      return;
    }
    setResetBusy(true);
    try {
      await requestPasswordReset(resetEmail.trim());
      toast.success("Password reset link sent", { description: `Check ${resetEmail.trim()} for recovery instructions.` });
      setResetOpen(false);
    } catch (err) {
      const parsed = formatAuthError(err, "Password reset failed");
      toast.error(parsed.title, { description: parsed.message });
    } finally {
      setResetBusy(false);
    }
  };

  const handleGoogleOAuth = async () => {
    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo: `${window.location.origin}/auth/callback` },
      });
      if (error) throw error;
    } catch (err) {
      const parsed = formatAuthError(err, "Google sign-in unavailable");
      toast.error(parsed.title, {
        description: parsed.message + " Enable Google OAuth in Supabase Dashboard → Authentication → Providers if needed.",
      });
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <Link to="/" aria-label="Home"><Logo /></Link>
        <div className="m-auto w-full max-w-sm animate-enter">
          <h1 className="font-display text-5xl leading-none">{signup ? <>Create your <em>account</em></> : <>Welcome <em>back</em></>}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{signup ? "Start organizing your job search in minutes." : "Sign in to continue your search."}</p>
          <Button variant="outline" className="mt-6 w-full" type="button" onClick={handleGoogleOAuth}>
            <svg viewBox="0 0 24 24" className="size-4" aria-hidden><path fill="currentColor" d="M21.35 11.1H12v2.98h5.35c-.23 1.4-1.66 4.1-5.35 4.1-3.22 0-5.85-2.67-5.85-5.96S8.78 6.26 12 6.26c1.84 0 3.07.78 3.77 1.45l2.57-2.48C16.7 3.7 14.56 2.7 12 2.7 6.9 2.7 2.75 6.85 2.75 12S6.9 21.3 12 21.3c5.34 0 8.88-3.75 8.88-9.04 0-.6-.07-1.06-.15-1.16z" /></svg>
            Continue with Google
          </Button>
          <div className="my-5 flex items-center gap-3 text-xs text-muted-foreground"><div className="h-px flex-1 bg-border" />or<div className="h-px flex-1 bg-border" /></div>

          {authBanner && (
            <div
              role="alert"
              className={`mb-4 rounded-xl border p-3 text-xs leading-relaxed ${
                authBanner.kind === "error"
                  ? "border-destructive/30 bg-danger-soft text-destructive"
                  : "border-primary/25 bg-accent text-foreground"
              }`}
            >
              <div className="flex items-start gap-2">
                {authBanner.kind === "error" ? (
                  <AlertCircle className="mt-0.5 size-4 shrink-0" />
                ) : (
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" />
                )}
                <div className="min-w-0 flex-1">
                  <div className="font-semibold">{authBanner.title}</div>
                  <p className="mt-0.5 opacity-90">{authBanner.message}</p>
                  {authBanner.canResend && (
                    <button
                      type="button"
                      onClick={handleResend}
                      className="mt-2 inline-flex items-center gap-1 font-medium underline underline-offset-2"
                    >
                      <MailCheck className="size-3.5" /> Resend confirmation email
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}

          <form onSubmit={submit} noValidate className="space-y-4">
            {signup && (
              <div className="space-y-1.5">
                <Label htmlFor="full-name">Full name</Label>
                <Input
                  id="full-name"
                  type="text"
                  autoComplete="name"
                  placeholder="Aarav Sharma"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={!!errors.email}
                aria-describedby="email-err"
              />
              {errors.email && <p id="email-err" className="text-xs text-destructive">{errors.email}</p>}
            </div>
            <div className="space-y-1.5">
              <div className="flex justify-between">
                <Label htmlFor="password">Password</Label>
                {!signup && (
                  <button
                    type="button"
                    className="text-xs text-primary hover:underline"
                    onClick={() => {
                      setResetEmail(email);
                      setResetOpen(true);
                    }}
                  >
                    Forgot password?
                  </button>
                )}
              </div>
              <div className="relative">
                <Input
                  id="password"
                  type={show ? "text" : "password"}
                  autoComplete={signup ? "new-password" : "current-password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  aria-invalid={!!errors.password}
                  aria-describedby="pw-err"
                  className="pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShow(!show)}
                  className="absolute inset-y-0 right-0 grid w-10 place-items-center text-muted-foreground hover:text-foreground"
                  aria-label={show ? "Hide password" : "Show password"}
                >
                  {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
              {errors.password && <p id="pw-err" className="text-xs text-destructive">{errors.password}</p>}
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading && <Loader2 className="animate-spin" />}
              {signup ? "Create account" : "Sign in"}
            </Button>
          </form>
          <p className="mt-4 text-center text-sm text-muted-foreground">
            {signup ? "Already have an account? " : "New to CareerPilot? "}
            <Link to={signup ? "/login" : "/signup"} className="font-medium text-primary hover:underline">
              {signup ? "Sign in" : "Create an account"}
            </Link>
          </p>
          <p className="mt-6 text-center text-xs text-muted-foreground">
            By continuing you agree to our <Link to="/privacy" className="underline">Terms</Link> and <Link to="/privacy" className="underline">Privacy Policy</Link>.
          </p>
        </div>
      </div>

      <div className="relative hidden overflow-hidden border-l border-border bg-muted/50 lg:block">
        <div className="absolute inset-0 bg-gradient-hero opacity-80" /><div className="absolute inset-0 bg-dots" />
        <div className="relative flex h-full flex-col justify-center p-12">
          <div className="surface max-w-md space-y-3 p-5 shadow-elevated">
            <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">CareerPilot AI capabilities</div>
            {[
              ["Resume ATS & Skill Parsing", "pdfminer + spaCy", 92],
              ["Semantic Job Matching", "BAAI/bge-small-en-v1.5", 89],
              ["Recruitment Email Triage", "Gemini + GRPO", 86],
            ].map(([t, c, m]) => (
              <div key={t as string} className="flex items-center gap-3 rounded-lg border border-border p-3">
                <CompanyLogo name={c as string} size="sm" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium">{t}</div>
                  <div className="text-xs text-muted-foreground">{c}</div>
                </div>
                <MatchScore value={m as number} />
              </div>
            ))}
          </div>
          <p className="mt-8 max-w-md font-display text-2xl leading-snug">
            Resume insights, job matches, recruiter email, and interview prep — in one calm workspace.
          </p>
        </div>
      </div>

      <Dialog open={resetOpen} onOpenChange={setResetOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Reset your password</DialogTitle>
            <DialogDescription>Enter your account email and we will send you a Supabase password recovery link.</DialogDescription>
          </DialogHeader>
          <div className="space-y-1.5">
            <Label htmlFor="reset-email">Account email</Label>
            <Input
              id="reset-email"
              type="email"
              placeholder="you@example.com"
              value={resetEmail}
              onChange={(e) => setResetEmail(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setResetOpen(false)}>Cancel</Button>
            <Button onClick={handleResetPassword} disabled={resetBusy}>
              {resetBusy && <Loader2 className="animate-spin" />}
              Send reset link
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
