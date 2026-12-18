import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import type { Session, User } from "@supabase/supabase-js";
import { supabase } from "@/lib/supabase";

interface SignUpResult {
  hasSession: boolean;
  needsConfirmation: boolean;
}

interface AuthContextType {
  user: User | null;
  session: Session | null;
  isLoading: boolean;
  signOut: () => Promise<void>;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, fullName?: string) => Promise<SignUpResult>;
  resendConfirmation: (email: string) => Promise<void>;
  requestPasswordReset: (email: string) => Promise<void>;
  updatePassword: (newPassword: string) => Promise<void>;
}

const AUTH_CTX_KEY = Symbol.for("careerpilot.auth.context");
const globalStore = globalThis as Record<symbol, ReturnType<typeof createContext<AuthContextType | undefined>> | undefined>;
const AuthContext = (globalStore[AUTH_CTX_KEY] ??= createContext<AuthContextType | undefined>(undefined));

function getOrigin(): string {
  return typeof window !== "undefined" ? window.location.origin : "http://localhost:5173";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let mounted = true;

    const initAuth = async () => {
      try {
        const {
          data: { session: initialSession },
          error: sessionError,
        } = await supabase.auth.getSession();

        if (sessionError) {
          console.error("Error retrieving Supabase session:", sessionError.message);
          if (mounted) {
            setSession(null);
            setUser(null);
            setIsLoading(false);
          }
          return;
        }

        if (initialSession) {
          const {
            data: { user: validatedUser },
            error: userError,
          } = await supabase.auth.getUser();

          const isRetryableNetwork =
            userError?.name === "AuthRetryableFetchError" ||
            (userError?.message || "").toLowerCase().includes("fetch");

          if (userError && !isRetryableNetwork) {
            console.warn("Invalid or expired session detected, clearing session.");
            if (mounted) {
              setSession(null);
              setUser(null);
              setIsLoading(false);
            }
            return;
          }

          if (mounted) {
            setSession(initialSession);
            setUser(validatedUser ?? initialSession.user ?? null);
            setIsLoading(false);
          }
        } else if (mounted) {
          setSession(null);
          setUser(null);
          setIsLoading(false);
        }
      } catch (err) {
        console.error("Unexpected error during auth initialization:", err);
        if (mounted) {
          setSession(null);
          setUser(null);
          setIsLoading(false);
        }
      }
    };

    initAuth();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, currentSession) => {
      if (!mounted) return;
      if (event === "SIGNED_OUT" || !currentSession) {
        setSession(null);
        setUser(null);
        setIsLoading(false);
      } else {
        setSession(currentSession);
        setUser(currentSession.user ?? null);
        setIsLoading(false);
      }
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, []);

  const signIn = async (email: string, password: string) => {
    const { data, error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) throw error;
    setSession(data.session);
    setUser(data.user);
  };

  const signUp = async (email: string, password: string, fullName?: string): Promise<SignUpResult> => {
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: {
        emailRedirectTo: `${getOrigin()}/auth/callback`,
        ...(fullName?.trim() ? { data: { full_name: fullName.trim() } } : {}),
      },
    });
    if (error) throw error;
    if (data.session) {
      setSession(data.session);
      setUser(data.user ?? data.session.user);
      return { hasSession: true, needsConfirmation: false };
    }
    return { hasSession: false, needsConfirmation: true };
  };

  const resendConfirmation = async (email: string) => {
    const { error } = await supabase.auth.resend({
      type: "signup",
      email,
      options: { emailRedirectTo: `${getOrigin()}/auth/callback` },
    });
    if (error) throw error;
  };

  const requestPasswordReset = async (email: string) => {
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${getOrigin()}/auth/callback?next=/reset-password`,
    });
    if (error) throw error;
  };

  const updatePassword = async (newPassword: string) => {
    const { error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) throw error;
  };

  const signOut = async () => {
    setUser(null);
    setSession(null);
    setIsLoading(false);
    const { error } = await supabase.auth.signOut();
    if (error) {
      console.error("Error during Supabase sign-out:", error.message);
      throw error;
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        session,
        isLoading,
        signOut,
        signIn,
        signUp,
        resendConfirmation,
        requestPasswordReset,
        updatePassword,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
