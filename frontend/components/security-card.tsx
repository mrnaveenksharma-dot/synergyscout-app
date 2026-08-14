"use client";

/**
 * Password and sign-out controls for the settings page.
 *
 * Changing the password re-keys session signing on the server, so every other
 * signed-in browser is logged out; the one doing the change is issued a fresh
 * cookie and stays in. That is worth saying out loud in the UI, because it is
 * the only way to kick out a device you no longer have.
 */

import * as React from "react";
import { KeyRound, Loader2, LogOut } from "lucide-react";

import { ApiError, changePassword, fetchAuthStatus, logout } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToastStore } from "@/stores/toast";

export function SecurityCard() {
  const push = useToastStore((s) => s.push);
  const [current, setCurrent] = React.useState("");
  const [next, setNext] = React.useState("");
  const [confirm, setConfirm] = React.useState("");
  const [minLength, setMinLength] = React.useState(10);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState("");

  React.useEffect(() => {
    fetchAuthStatus()
      .then((s) => setMinLength(s.min_password_length))
      .catch(() => {
        // Not fatal: the server enforces the real minimum anyway.
      });
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (next.length < minLength) {
      setError(`The new password needs at least ${minLength} characters.`);
      return;
    }
    if (next !== confirm) {
      setError("The two new passwords don't match.");
      return;
    }
    setBusy(true);
    try {
      await changePassword(current, next);
      setCurrent("");
      setNext("");
      setConfirm("");
      push({
        title: "Password changed",
        description: "Any other signed-in device has been logged out.",
        tone: "success",
      });
    } catch (err) {
      setError(describe(err));
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    try {
      await logout();
    } finally {
      // Reload so the sign-in wall re-checks with the server rather than
      // trusting anything held in memory here.
      window.location.reload();
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-brand dark:text-brand-light" />
            Password and sign-in
          </span>
          <Badge tone="emerald" className="text-[10px]">
            Protecting your API keys
          </Badge>
        </CardTitle>
        <CardDescription>
          Your password is what stops anyone else on your network from reading
          the API keys stored here or deleting your jobs. Changing it signs out
          every other device.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form onSubmit={submit} className="space-y-3">
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
              Current password
            </span>
            <Input
              type="password"
              autoComplete="current-password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              disabled={busy}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                New password
              </span>
              <Input
                type="password"
                autoComplete="new-password"
                value={next}
                onChange={(e) => setNext(e.target.value)}
                disabled={busy}
              />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                Confirm new password
              </span>
              <Input
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                disabled={busy}
              />
            </label>
          </div>
          <p className="text-[11px] text-slate-400 dark:text-slate-500">
            At least {minLength} characters. There is no reset link — if you lose
            it, the password has to be cleared from the server by hand.
          </p>
          {error && (
            <p
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300"
            >
              {error}
            </p>
          )}
          <div className="flex items-center gap-2">
            <Button
              type="submit"
              size="sm"
              disabled={busy || !current || !next || !confirm}
            >
              {busy && <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />}
              Change password
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => void signOut()}
            >
              <LogOut className="mr-2 h-3.5 w-3.5" />
              Sign out
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function describe(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401)
      return err.detail || "Your current password wasn't right.";
    if (err.status === 400)
      return err.detail || "That new password can't be used.";
    if (err.status === 429)
      return err.detail || "Too many attempts. Wait a few minutes.";
    return err.detail || err.message;
  }
  if (err instanceof Error) return err.message;
  return "Something went wrong.";
}
