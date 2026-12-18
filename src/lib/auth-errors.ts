import { supabaseUrl } from "./supabase";

export interface FormattedAuthError {
  title: string;
  message: string;
  isNetworkError: boolean;
  needsEmailConfirmation: boolean;
}

export function formatAuthError(error: unknown, fallbackTitle = "Authentication error"): FormattedAuthError {
  const errObj = error as { name?: string; message?: string; code?: string; status?: number } | null;
  const rawMessage = errObj?.message || (error instanceof Error ? error.message : String(error ?? ""));
  const code = (errObj?.code || "").toLowerCase();
  const name = (errObj?.name || "").toLowerCase();
  const low = rawMessage.toLowerCase();

  const isNetwork =
    name.includes("retryablefetch") ||
    errObj?.status === 0 ||
    low.includes("failed to fetch") ||
    low.includes("networkerror") ||
    low.includes("load failed") ||
    low.includes("err_name_not_resolved") ||
    low.includes("fetch");

  if (isNetwork) {
    return {
      title: "Cannot reach Supabase Auth",
      message:
        `Network or DNS failure contacting ${supabaseUrl}. ` +
        `Ensure VITE_SUPABASE_URL in .env.local points to an active Supabase project and enable DNS-over-HTTPS (1.1.1.1 / 8.8.8.8) if your ISP blocks *.supabase.co.`,
      isNetworkError: true,
      needsEmailConfirmation: false,
    };
  }

  if (code === "email_not_confirmed" || low.includes("email not confirmed")) {
    return {
      title: "Email verification required",
      message: "Please confirm your email address using the link sent to your inbox before signing in.",
      isNetworkError: false,
      needsEmailConfirmation: true,
    };
  }

  if (code === "user_already_exists" || low.includes("already registered")) {
    return {
      title: "Account already exists",
      message: "An account with this email is already registered. Sign in or reset your password instead.",
      isNetworkError: false,
      needsEmailConfirmation: false,
    };
  }

  if (code === "over_email_send_rate_limit" || errObj?.status === 429 || low.includes("rate limit")) {
    return {
      title: "Email rate limit reached",
      message:
        "Supabase's built-in email limit was exceeded. Wait a few minutes, configure custom SMTP, or disable 'Confirm email' in Supabase Auth → Providers → Email for local dev.",
      isNetworkError: false,
      needsEmailConfirmation: false,
    };
  }

  if (low.includes("database error saving new user")) {
    return {
      title: "Profile provisioning error",
      message:
        "Supabase Auth created the user transaction, but the database trigger public.handle_new_user() failed. Apply migrations 001–004 in Supabase SQL Editor.",
      isNetworkError: false,
      needsEmailConfirmation: false,
    };
  }

  if (code === "invalid_credentials" || low.includes("invalid login credentials")) {
    return {
      title: "Invalid credentials",
      message: "The email or password you entered is incorrect.",
      isNetworkError: false,
      needsEmailConfirmation: false,
    };
  }

  return {
    title: fallbackTitle,
    message: rawMessage || "An unexpected authentication error occurred.",
    isNetworkError: false,
    needsEmailConfirmation: false,
  };
}
