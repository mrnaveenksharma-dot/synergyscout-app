"use client";

import * as React from "react";
import { Check, CheckCircle2, ChevronsUpDown, Loader2, PlugZap, Search, X, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { testApiKey, testChatModel } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface ModelPickerProps {
  baseUrl: string;
  apiKey: string;
  value: string;
  onChange: (model: string) => void;
}

type VerifyState = "idle" | "checking" | "ok" | "fail";

export function ModelPicker({ baseUrl, apiKey, value, onChange }: ModelPickerProps) {
  const [models, setModels] = React.useState<string[]>([]);
  const [loading, setLoading] = React.useState(false);
  const [open, setOpen] = React.useState(false);
  const [query, setQuery] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [lastUrl, setLastUrl] = React.useState<string | null>(null);
  const [verifyState, setVerifyState] = React.useState<VerifyState>("idle");
  const [verifyMsg, setVerifyMsg] = React.useState<string | null>(null);
  const rootRef = React.useRef<HTMLDivElement>(null);

  const effectiveBase = baseUrl.trim();

  const verifyModel = async (model: string) => {
    const trimmed = model.trim();
    if (!trimmed) {
      setVerifyState("idle");
      setVerifyMsg(null);
      return;
    }
    setVerifyState("checking");
    setVerifyMsg(null);
    try {
      const result = await testChatModel({
        base_url: effectiveBase || undefined,
        api_key: apiKey.trim() || undefined,
        model: trimmed,
      });
      setVerifyState(result.ok ? "ok" : "fail");
      setVerifyMsg(result.message);
    } catch (err) {
      setVerifyState("fail");
      setVerifyMsg(err instanceof Error ? err.message : "Failed to reach the model");
    }
  };

  const fetchModels = async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await testApiKey(
        "openai",
        apiKey.trim(),
        effectiveBase || undefined,
      );
      if (result.ok && result.detail.models?.length) {
        setModels(result.detail.models);
        setLastUrl(effectiveBase || "default");
        setOpen(true);
        setQuery("");
      } else {
        setModels([]);
        setError(result.message || "No models returned");
      }
    } catch (err) {
      setModels([]);
      setError(err instanceof Error ? err.message : "Failed to fetch models");
    } finally {
      setLoading(false);
    }
  };

  const selectModel = (m: string) => {
    onChange(m);
    setOpen(false);
    setQuery("");
    void verifyModel(m);
  };

  const onTyped = (m: string) => {
    onChange(m);
    if (verifyState !== "idle") {
      setVerifyState("idle");
      setVerifyMsg(null);
    }
  };

  React.useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const filtered = React.useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return models;
    return models.filter((m) => m.toLowerCase().includes(q));
  }, [models, query]);

  const urlChanged = (effectiveBase || "default") !== lastUrl;

  return (
    <div ref={rootRef} className="space-y-2">
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Input
            value={value}
            onChange={(e) => onTyped(e.target.value)}
            placeholder="gpt-4o-mini"
            className="pr-9 font-mono text-sm"
            spellCheck={false}
          />
          {value ? (
            <button
              type="button"
              onClick={() => onChange("")}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={fetchModels}
          disabled={loading}
          className="shrink-0"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <PlugZap className="h-4 w-4" />
          )}
          Fetch models
        </Button>
      </div>

      {verifyState !== "idle" && (
        <div
          className={cn(
            "flex items-center gap-2 rounded-md border px-2.5 py-1.5 text-xs",
            verifyState === "checking" &&
              "border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400",
            verifyState === "ok" &&
              "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
            verifyState === "fail" &&
              "border-red-200 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-400",
          )}
        >
          {verifyState === "checking" && (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Testing model connection…</span>
            </>
          )}
          {verifyState === "ok" && (
            <>
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              <span className="font-medium">Connected — {verifyMsg}</span>
            </>
          )}
          {verifyState === "fail" && (
            <>
              <XCircle className="h-3.5 w-3.5 shrink-0" />
              <span className="font-medium">Not working — {verifyMsg}</span>
            </>
          )}
        </div>
      )}

      {error && (
        <p className="text-xs text-red-600 dark:text-red-400">{error}</p>
      )}

      {models.length > 0 && !urlChanged && (
        <div className="relative">
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            className="flex w-full items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <span className="truncate">
              {models.length} model{models.length === 1 ? "" : "s"} available
            </span>
            <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 opacity-60" />
          </button>

          {open && (
            <div className="absolute z-50 mt-1 w-full overflow-hidden rounded-md border border-slate-200 bg-white shadow-lg dark:border-slate-700 dark:bg-slate-900">
              <div className="flex items-center gap-2 border-b border-slate-100 px-2.5 dark:border-slate-800">
                <Search className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                <input
                  autoFocus
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={`Search ${models.length} models…`}
                  className="h-9 w-full bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400 dark:text-slate-100"
                />
              </div>
              <ul className="max-h-56 overflow-y-auto p-1">
                {filtered.length === 0 ? (
                  <li className="px-2 py-2 text-xs text-slate-400">
                    No models match &quot;{query}&quot;
                  </li>
                ) : (
                  filtered.map((m) => (
                    <li key={m}>
                      <button
                        type="button"
                        onClick={() => selectModel(m)}
                        className={cn(
                          "flex w-full items-center gap-2 rounded px-2 py-1.5 text-left font-mono text-xs text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800",
                          m === value && "bg-slate-100 dark:bg-slate-800",
                        )}
                      >
                        {m === value && (
                          <Check className="h-3 w-3 shrink-0 text-brand dark:text-brand-light" />
                        )}
                        <span className="truncate">{m}</span>
                      </button>
                    </li>
                  ))
                )}
              </ul>
            </div>
          )}
        </div>
      )}

      {models.length > 0 && urlChanged && (
        <p className="text-xs text-amber-600 dark:text-amber-400">
          Base URL changed — click Fetch models to reload the list.
        </p>
      )}
    </div>
  );
}
