"use client";

/**
 * The sign-in wall.
 *
 * Everything inside the app is wrapped by this, so nothing renders — and no
 * background query fires — until the server says this browser is signed in.
 * Three states:
 *
 *   - unclaimed  → "choose a password" (first run)
 *   - claimed    → "enter your password"
 *   - signed in  → the app
 *
 * Demo mode bypasses the wall entirely, because in demo mode nothing talks to
 * the backend at all.
 */

import * as React from "react";
import { Loader2, Lock, ShieldCheck } from "lucide-react";

import {
  ApiError,
  fetchAuthStatus,
  login,
  onAuthError,
  setupPassword,
  type AuthStatus,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useSettingsStore } from "@/stores/settings";

type Phase = "checking" | "unreachable" | "setup" | "signin" | "ready";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const demoMode = useSettingsStore((s) => s.demoMode);
  const apiBaseUrl = useSettingsStore((s) => s.apiBaseUrl);

  const [phase, setPhase] = React.useState<Phase>("checking");
  const [status, setStatus] = React.useState<AuthStatus | null>(null);
  const [error, setError] = React.useState("");

  const check = React.useCallback(async () => {
    setError("");
    setPhase("checking");
    try {
      const next = await fetchAuthStatus();
      setStatus(next);
      if (next.authenticated) setPhase("ready");
      else if (!next.configured) setPhase("setup");
      else setPhase("signin");
    } catch (err) {
      // /auth/status is itself unauthenticated, so a failure here means the
      // backend is not answering — a different problem from being signed out.
      setError(describe(err));
      setPhase("unreachable");
    }
  }, []);

  React.useEffect(() => {
    if (demoMode) return;
    void check();
  }, [check, demoMode, apiBaseUrl]);

  // A 401 from any query anywhere puts the wall back up.
  React.useEffect(() => {
    if (demoMode) return;
    return onAuthError(() => {
      setPhase((current) => (current === "ready" ? "signin" : current));
    });
  }, [demoMode]);

  if (demoMode) return <>{children}</>;
  if (phase === "ready") return <>{children}</>;

  if (phase === "checking") {
    return (
      <Centered>
        <Loader2 className="h-5 w-5 animate-spin text-slate-400" />
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Checking your sign-in…
        </p>
      </Centered>
    );
  }

  if (phase === "unreachable") {
    return (
      <Centered>
        <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
          Can&apos;t reach Synergy Scout
        </h1>
        <p className="max-w-sm text-center text-sm text-slate-500 dark:text-slate-400">
          The app tried <span className="font-mono text-xs">{apiBaseUrl}</span>{" "}
          and got no answer. Start the backend, then try again.
        </p>
        {error && <ErrorNote>{error}</ErrorNote>}
        <Button onClick={() => void check()}>Try again</Button>
      </Centered>
    );
  }

  return (
    <PasswordForm
      mode={phase === "setup" ? "setup" : "signin"}
      minLength={status?.min_password_length ?? 10}
      canSetup={status?.can_setup ?? false}
      onDone={() => void check()}
    />
  );
}

function PasswordForm({
  mode,
  minLength,
  canSetup,
  onDone,
}: {
  mode: "setup" | "signin";
  minLength: number;
  canSetup: boolean;
  onDone: () => void;
}) {
  const [password, setPassword] = React.useState("");
  const [confirm, setConfirm] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState("");

  const isSetup = mode === "setup";

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (isSetup) {
      if (password.length < minLength) {
        setError(`Use at least ${minLength} characters.`);
        return;
      }
      if (password !== confirm) {
        setError("The two passwords don't match.");
        return;
      }
    }
    setBusy(true);
    try {
      if (isSetup) await setupPassword(password);
      else await login(password);
      setPassword("");
      setConfirm("");
      onDone();
    } catch (err) {
      setError(describe(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Centered>
      <form
        onSubmit={submit}
        className="w-full max-w-sm rounded-lg border border-slate-200 bg-white p-6 shadow-card dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex flex-col items-center gap-2 text-center">
          {isSetup ? (
            <ShieldCheck className="h-6 w-6 text-brand dark:text-brand-light" />
          ) : (
            <Lock className="h-6 w-6 text-brand dark:text-brand-light" />
          )}
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
            {isSetup ? "Set your password" : "Sign in"}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {isSetup
              ? "This is the first time Synergy Scout has run. Choose a password — it's the only thing standing between anyone on your network and your API keys."
              : "Enter your Synergy Scout password to continue."}
          </p>
        </div>

        {isSetup && !canSetup && (
          <ErrorNote className="mt-4">
            For safety, the password can only be set from the same computer the
            backend is running on. Open Synergy Scout on that machine to finish
            setup.
          </ErrorNote>
        )}

        <div className="mt-5 flex flex-col gap-3">
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
              Password
            </span>
            <Input
              type="password"
              autoComplete={isSetup ? "new-password" : "current-password"}
              autoFocus
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={busy || (isSetup && !canSetup)}
            />
          </label>
          {isSetup && (
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                Confirm password
              </span>
              <Input
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                disabled={busy || !canSetup}
              />
            </label>
          )}
        </div>

        {isSetup && (
          <p className="mt-2 text-[11px] text-slate-400 dark:text-slate-500">
            At least {minLength} characters. There is no reset link — write it
            down somewhere safe.
          </p>
        )}

        {error && <ErrorNote className="mt-3">{error}</ErrorNote>}

        <Button
          type="submit"
          className="mt-5 w-full"
          disabled={busy || !password || (isSetup && !canSetup)}
        >
          {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          {isSetup ? "Set password and continue" : "Sign in"}
        </Button>
      </form>
    </Centered>
  );
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen w-full flex-col items-center justify-center gap-3 bg-slate-50 px-4 dark:bg-slate-950">
      {children}
    </div>
  );
}

function ErrorNote({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <p
      role="alert"
      className={`rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300 ${className}`}
    >
      {children}
    </p>
  );
}

/** Turn an error into something a person can act on. */
function describe(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) return err.detail || "That password wasn't right.";
    if (err.status === 429)
      return (
        err.detail ||
        "Too many attempts. Wait a few minutes before trying again."
      );
    if (err.status === 409)
      return "A password is already set on this installation.";
    if (err.status === 403)
      return err.detail || "This action isn't allowed from this computer.";
    return err.detail || err.message;
  }
  if (err instanceof Error) return err.message;
  return "Something went wrong.";
}
