import { createFileRoute, Navigate } from "@tanstack/react-router";
import { AuthForm } from "@/components/app/AuthForm";
import { useAuth } from "@/lib/auth";
import { AuthLoading } from "@/components/app/AuthLoading";

export const Route = createFileRoute("/signup")({
  head: () => ({ meta: [{ title: "Create account — CareerPilot AI" }, { name: "description", content: "Create your CareerPilot AI account." }, { property: "og:title", content: "Create account — CareerPilot AI" }, { property: "og:description", content: "Create your CareerPilot AI account." }] }),
  component: SignupRouteComponent,
});

function SignupRouteComponent() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return <AuthLoading />;
  }

  if (user) {
    return <Navigate to="/app" replace />;
  }

  return <AuthForm mode="signup" />;
}
