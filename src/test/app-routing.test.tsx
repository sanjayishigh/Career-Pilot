import { QueryClient } from "@tanstack/react-query";
import { createRouter, rootRouteId } from "@tanstack/react-router";
import { describe, expect, it } from "vitest";

import { routeTree } from "@/routeTree.gen";
import { formatAuthError } from "@/lib/auth-errors";

describe("App routing", () => {
  it("matches a page for / instead of falling back to not found", () => {
    const router = createRouter({ routeTree, context: { queryClient: new QueryClient() } });

    const matches = router.matchRoutes("/");

    expect(matches.at(-1)?.routeId).not.toBe(rootRouteId);
  });

  it("matches auth routes /login, /signup, /auth/callback, and /reset-password", () => {
    const router = createRouter({ routeTree, context: { queryClient: new QueryClient() } });

    expect(router.matchRoutes("/login").at(-1)?.routeId).toBe("/login");
    expect(router.matchRoutes("/signup").at(-1)?.routeId).toBe("/signup");
    expect(router.matchRoutes("/auth/callback").at(-1)?.routeId).toBe("/auth/callback");
    expect(router.matchRoutes("/reset-password").at(-1)?.routeId).toBe("/reset-password");
  });

  it("matches protected /app and nested /app/jobs routes", () => {
    const router = createRouter({ routeTree, context: { queryClient: new QueryClient() } });

    const appMatches = router.matchRoutes("/app");
    expect(appMatches.at(-1)?.routeId).toBe("/app/");

    const jobsMatches = router.matchRoutes("/app/jobs");
    expect(jobsMatches.at(-1)?.routeId).toBe("/app/jobs");
  });

  it("distinguishes DNS/network fetch errors from Supabase auth errors", () => {
    const netErr = formatAuthError({ name: "AuthRetryableFetchError", message: "Failed to fetch" });
    expect(netErr.isNetworkError).toBe(true);
    expect(netErr.title).toContain("Supabase Auth");

    const dbErr = formatAuthError({ message: "Database error saving new user" });
    expect(dbErr.isNetworkError).toBe(false);
    expect(dbErr.title).toContain("Profile provisioning");

    const confirmErr = formatAuthError({ code: "email_not_confirmed", message: "Email not confirmed" });
    expect(confirmErr.needsEmailConfirmation).toBe(true);
  });
});
