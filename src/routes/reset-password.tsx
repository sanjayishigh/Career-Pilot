import { useState } from "react";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Logo } from "@/components/app/Logo";
import { useAuth } from "@/lib/auth";
import { formatAuthError } from "@/lib/auth-errors";

export const Route = createFileRoute("/reset-password")({
  head: () => ({ meta: [{ title: "Reset password — CareerPilot AI" }] }),
  component: ResetPasswordPage,
});

function ResetPasswordPage() {
  const { updatePassword } = useAuth();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    if (password.length < 8 || !/\d/.test(password)) {
      setErr("Password must be at least 8 characters and include at least one number.");
      return;
    }
    if (password !== confirm) {
      setErr("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      await updatePassword(password);
      toast.success("Password updated", { description: "You can now use your new password." });
      navigate({ to: "/app" });
    } catch (error) {
      const parsed = formatAuthError(error, "Password update failed");
      setErr(parsed.message);
      toast.error(parsed.title, { description: parsed.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4">
      <div className="surface w-full max-w-md space-y-5 p-8 shadow-elevated">
        <Link to="/" aria-label="Home"><Logo /></Link>
        <div>
          <h1 className="font-display text-4xl leading-none">Set a new <em>password</em></h1>
          <p className="mt-1 text-sm text-muted-foreground">Choose a strong password for your CareerPilot AI account.</p>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="new-pw">New password</Label>
            <Input id="new-pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="confirm-pw">Confirm password</Label>
            <Input id="confirm-pw" type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </div>
          {err && <p className="text-xs text-destructive" role="alert">{err}</p>}
          <Button type="submit" className="w-full" disabled={loading}>
            {loading && <Loader2 className="animate-spin" />}
            Update password
          </Button>
        </form>
      </div>
    </div>
  );
}
