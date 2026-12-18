import { createFileRoute, Navigate } from "@tanstack/react-router";
import { AuthForm } from "@/components/app/AuthForm";
import { useAuth } from "@/lib/auth";
import { AuthLoading } from "@/components/app/AuthLoading";

export const Route = createFileRoute("/login")({
  head: () => ({ meta: [{ title: "Sign in — CareerPilot AI" }, { name: "description", content: "Sign in to your CareerPilot AI workspace." }, { property: "og:title", content: "Sign in — CareerPilot AI" }, { property: "og:description", content: "Sign in to your CareerPilot AI workspace." }] }),
  component: LoginRouteComponent,
});

function LoginRouteComponent() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return <AuthLoading />;
  }

  if (user) {
    return <Navigate to="/app" replace />;
  }

  return <AuthForm mode="login" />;
}
