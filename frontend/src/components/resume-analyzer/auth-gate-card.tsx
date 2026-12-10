"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, Loader2, Lock, ShieldCheck, UserPlus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiClientError } from "@/lib/api-client";
import { cn } from "cn";
import type { LoginPayload, RegisterPayload, UserPublic } from "@/types/auth";

interface AuthGateCardProps {
  sessionMessage: string | null;
  onLogin: (payload: LoginPayload) => Promise<UserPublic>;
  onRegister: (payload: RegisterPayload) => Promise<UserPublic>;
}

const INPUT_CLASS =
  "h-10 w-full rounded-lg border border-border bg-background px-3 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary/60 focus:outline-none focus:ring-2 focus:ring-primary/20";

export function AuthGateCard({
  sessionMessage,
  onLogin,
  onRegister,
}: AuthGateCardProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const switchMode = (nextMode: "login" | "register") => {
    setMode(nextMode);
    setError(null);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }

    if (mode === "register") {
      if (password.length < 8 || password.length > 128) {
        setError("Password must be between 8 and 128 characters.");
        return;
      }
      if (!password.trim()) {
        setError("Password cannot be blank.");
        return;
      }
    } else if (!password) {
      setError("Please enter your password.");
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "login") {
        await onLogin({ email: trimmedEmail, password });
      } else {
        await onRegister({
          email: trimmedEmail,
          password,
          full_name: fullName.trim() || null,
        });
      }
      setPassword("");
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Authentication request failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg rounded-xl border border-border bg-card p-6 sm:p-8">
      <div className="space-y-2">
        <div className="inline-flex items-center gap-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
          <Lock className="size-3.5" />
          Protected Resume Workspace
        </div>
        <h2 className="text-xl font-semibold tracking-tight text-foreground">
          {mode === "login"
            ? "Sign in to analyze resumes"
            : "Create your CareerLens AI account"}
        </h2>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Uploaded resumes and structured analyses are stored privately per user account in PostgreSQL via FastAPI JWT authentication.
        </p>
      </div>

      {/* Mode tabs */}
      <div
        role="tablist"
        aria-label="Authentication mode"
        className="mt-6 grid grid-cols-2 gap-1 rounded-lg border border-border bg-muted/40 p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={mode === "login"}
          onClick={() => switchMode("login")}
          className={cn(
            "rounded-md py-2 text-xs font-medium transition-colors",
            mode === "login"
              ? "bg-card text-foreground shadow-xs"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          Sign In
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === "register"}
          onClick={() => switchMode("register")}
          className={cn(
            "rounded-md py-2 text-xs font-medium transition-colors",
            mode === "register"
              ? "bg-card text-foreground shadow-xs"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          Create Account
        </button>
      </div>

      {sessionMessage && !error && (
        <div
          role="status"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-700 dark:text-amber-300"
        >
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <span>{sessionMessage}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive"
        >
          <AlertCircle className="mt-0.5 size-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        {mode === "register" && (
          <div className="space-y-1.5">
            <label
              htmlFor="auth-full-name"
              className="text-xs font-medium text-muted-foreground"
            >
              Full Name (optional)
            </label>
            <input
              id="auth-full-name"
              type="text"
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Alex Rivera"
              className={INPUT_CLASS}
            />
          </div>
        )}

        <div className="space-y-1.5">
          <label
            htmlFor="auth-email"
            className="text-xs font-medium text-muted-foreground"
          >
            Email Address
          </label>
          <input
            id="auth-email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className={INPUT_CLASS}
          />
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="auth-password"
            className="text-xs font-medium text-muted-foreground"
          >
            Password{mode === "register" ? " (8–128 characters)" : ""}
          </label>
          <input
            id="auth-password"
            type="password"
            required
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter password"
            className={INPUT_CLASS}
          />
        </div>

        <Button
          type="submit"
          size="lg"
          disabled={submitting}
          className="h-10 w-full gap-2"
        >
          {submitting ? (
            <>
              <Loader2 className="size-4 animate-spin" />
              {mode === "login" ? "Signing in..." : "Creating account..."}
            </>
          ) : mode === "login" ? (
            <>
              <ShieldCheck className="size-4" />
              Sign In
            </>
          ) : (
            <>
              <UserPlus className="size-4" />
              Create Account &amp; Continue
            </>
          )}
        </Button>
      </form>

      <p className="mt-4 text-[11px] leading-relaxed text-muted-foreground">
        Development session tokens are stored in browser <code className="text-foreground">sessionStorage</code> and validated against <code className="text-foreground">GET /api/auth/me</code>. HttpOnly cookie storage is planned for production hardening.
      </p>
    </div>
  );
}
