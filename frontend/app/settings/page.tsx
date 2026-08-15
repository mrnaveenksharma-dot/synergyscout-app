"use client";

import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Info,
  KeyRound,
  Loader2,
  Mail,
  PlugZap,
  RefreshCcw,
  Settings2,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  resolveApiUrl,
  testApiKey,
  fetchRuntimeSettings,
  saveRuntimeSettings,
  fetchConnectionStatus,
  fetchProviderUsage,
  type ProviderUsageResponse,
} from "@/lib/api";
import {
  useSettingsStore,
  API_KEY_TO_FIELD,
  FIELD_TO_API_KEY,
  type ApiKeys,
  type ServiceToggles,
} from "@/stores/settings";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { InfoTooltip } from "@/components/ui/info-tooltip";
import { ModelPicker } from "@/components/ui/model-picker";
import { API_KEY_INFO, SERVICE_INFO } from "@/lib/provider-info";
import { SecurityCard } from "@/components/security-card";
import type { ConnectionStatus, ProviderName, UsageSummary } from "@/lib/types";
import { PROVIDER_STATUS_META } from "@/lib/types";

const CONNECTION_ORDER: ProviderName[] = [
  "openai",
  "serper",
  "exa",
  "hunter",
  "resend",
  "apollo",
  "github",
  "pdl",
  "coresignal",
  "zerobounce",
  "billionverify",
  "brightdata",
  "quickemailverify",
  "myemailverifier",
];

const API_KEY_FIELDS: { key: keyof ApiKeys; label: string; placeholder: string }[] = [
  { key: "exa", label: "Exa API key", placeholder: "exa_…" },
  { key: "serper", label: "Serper API key", placeholder: "serper_…" },
  { key: "hunter", label: "Hunter API key", placeholder: "hunter_…" },
  { key: "resend", label: "Resend API key (sends the outreach email)", placeholder: "re_…" },
  { key: "github", label: "GitHub token", placeholder: "ghp_…" },
  { key: "openai", label: "OpenAI API key", placeholder: "sk-…" },
  { key: "apollo", label: "Apollo API key", placeholder: "apollo_…" },
  { key: "pdl", label: "People Data Labs key", placeholder: "pdl_…" },
  { key: "coresignal", label: "Coresignal API key", placeholder: "coresignal_…" },
  { key: "quickemailverify", label: "QuickEmailVerify key", placeholder: "qev_…" },
  { key: "myemailverifier", label: "MyEmailVerifier key", placeholder: "mev_…" },
  { key: "zerobounce", label: "ZeroBounce key", placeholder: "zerobounce_…" },
  { key: "billionverify", label: "BillionVerify key", placeholder: "billionverify_…" },
  { key: "brightdata", label: "Bright Data API key", placeholder: "brightdata_…" },
];

const SERVICES: { key: keyof ServiceToggles; label: string; description: string }[] = [
  {
    key: "xraySearch",
    label: "X-Ray search",
    description: "Generate and run site-scoped X-Ray queries (site:linkedin.com/in, site:github.com).",
  },
  {
    key: "githubSourcing",
    label: "GitHub sourcing",
    description: "Mine GitHub profiles and commit history for engineering candidates.",
  },
  {
    key: "linkedinViaExa",
    label: "LinkedIn via Exa",
    description: "Resolve and enrich LinkedIn profiles with Exa semantic search.",
  },
  {
    key: "crawl4ai",
    label: "crawl4ai",
    description: "Deep-crawl company and personal pages with AI-assisted extraction.",
  },
  {
    key: "camoufox",
    label: "Camoufox browser",
    description: "Headless browser for JS-heavy profile pages and CAPTCHA resistance.",
  },
  {
    key: "emailVerification",
    label: "Email verification",
    description: "Verify discovered emails via SMTP / MX checks before surfacing them.",
  },
  {
    key: "premiumFallback",
    label: "Premium fallback",
    description: "Fall back to paid data sources when free sources run dry.",
  },
];

type TestState = "idle" | "testing" | "ok" | "fail";

interface KeyTestResultUi {
  status: TestState;
  message?: string;
  models?: string[];
  credits?: number;
}

export default function SettingsPage() {
  const apiBaseUrl = useSettingsStore((s) => s.apiBaseUrl);
  const setApiBaseUrl = useSettingsStore((s) => s.setApiBaseUrl);
  const demoMode = useSettingsStore((s) => s.demoMode);
  const setDemoMode = useSettingsStore((s) => s.setDemoMode);
  const openaiBaseUrl = useSettingsStore((s) => s.openaiBaseUrl);
  const setOpenaiBaseUrl = useSettingsStore((s) => s.setOpenaiBaseUrl);
  const openaiChatModel = useSettingsStore((s) => s.openaiChatModel);
  const setOpenaiChatModel = useSettingsStore((s) => s.setOpenaiChatModel);
  const resendFromEmail = useSettingsStore((s) => s.resendFromEmail);
  const setResendFromEmail = useSettingsStore((s) => s.setResendFromEmail);
  const resendReplyTo = useSettingsStore((s) => s.resendReplyTo);
  const setResendReplyTo = useSettingsStore((s) => s.setResendReplyTo);
  const apiKeys = useSettingsStore((s) => s.apiKeys);
  const setApiKey = useSettingsStore((s) => s.setApiKey);
  const services = useSettingsStore((s) => s.services);
  const setService = useSettingsStore((s) => s.setService);
  const resetSettings = useSettingsStore((s) => s.resetSettings);

  const [testState, setTestState] = React.useState<TestState>("idle");
  const [keyTests, setKeyTests] = React.useState<Record<string, KeyTestResultUi>>({});
  const [saved, setSaved] = React.useState(false);
  const savedTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const [dirty, setDirty] = React.useState(false);
  const [backendSecrets, setBackendSecrets] = React.useState<Record<string, { set: boolean; masked: string }>>({});
  const [backendPlain, setBackendPlain] = React.useState<{
    openai_base_url: string;
    openai_chat_model: string;
    resend_from_email: string;
    resend_reply_to: string;
  }>({
    openai_base_url: "",
    openai_chat_model: "",
    resend_from_email: "",
    resend_reply_to: "",
  });
  const [backendSync, setBackendSync] = React.useState<"idle" | "syncing" | "ok" | "fail">("idle");
  const [connStatus, setConnStatus] = React.useState<ConnectionStatus | null>(null);
  const [connLoading, setConnLoading] = React.useState(false);
  const [connError, setConnError] = React.useState<string | null>(null);
  const [providerUsage, setProviderUsage] = React.useState<ProviderUsageResponse | null>(null);
  const [usageLoading, setUsageLoading] = React.useState(false);

  const loadConnectionStatus = React.useCallback(async () => {
    setConnLoading(true);
    setConnError(null);
    try {
      const data = await fetchConnectionStatus();
      setConnStatus(data);
    } catch (err) {
      setConnError(err instanceof Error ? err.message : "Failed to check connections");
    } finally {
      setConnLoading(false);
    }
  }, []);

  const loadProviderUsage = React.useCallback(async () => {
    setUsageLoading(true);
    try {
      const data = await fetchProviderUsage();
      setProviderUsage(data);
    } catch {
      // usage card just stays hidden if it can't load
    } finally {
      setUsageLoading(false);
    }
  }, []);

  React.useEffect(() => {
    loadConnectionStatus();
    loadProviderUsage();
  }, [loadConnectionStatus, loadProviderUsage]);

  const loadBackend = React.useCallback(async () => {
    try {
      const data = await fetchRuntimeSettings();
      setBackendSecrets(data.secrets);
      setBackendPlain(data.plain);
      return data;
    } catch {
      return null;
    }
  }, []);

  const syncToBackend = React.useCallback(async () => {
    if (demoMode) return;
    setBackendSync("syncing");
    try {
      const values: Record<string, string> = {};
      for (const field of Object.keys(API_KEY_TO_FIELD) as (keyof ApiKeys)[]) {
        values[API_KEY_TO_FIELD[field]] = apiKeys[field].trim();
      }
      values.openai_base_url = openaiBaseUrl.trim();
      values.openai_chat_model = openaiChatModel.trim();
      values.resend_from_email = resendFromEmail.trim();
      values.resend_reply_to = resendReplyTo.trim();
      const data = await saveRuntimeSettings(values);
      setBackendSecrets(data.secrets);
      setBackendPlain(data.plain);
      setBackendSync("ok");
      setDirty(false);
      setSaved(true);
      if (savedTimer.current) clearTimeout(savedTimer.current);
      savedTimer.current = setTimeout(() => setSaved(false), 2000);
    } catch (err) {
      console.error("settings sync failed", err);
      setBackendSync("fail");
    }
  }, [demoMode, apiKeys, openaiBaseUrl, openaiChatModel, resendFromEmail, resendReplyTo]);

  // Auto-sync local edits to the backend whenever they change (debounced),
  // so keys saved in the UI are never stranded in the browser again.
  const autoSyncTimer = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  React.useEffect(() => {
    if (demoMode) return;
    if (autoSyncTimer.current) clearTimeout(autoSyncTimer.current);
    autoSyncTimer.current = setTimeout(() => {
      syncToBackend();
    }, 1200);
    return () => {
      if (autoSyncTimer.current) clearTimeout(autoSyncTimer.current);
    };
  }, [
    demoMode,
    apiKeys,
    openaiBaseUrl,
    openaiChatModel,
    resendFromEmail,
    resendReplyTo,
    syncToBackend,
  ]);

  React.useEffect(() => {
    if (demoMode) return;
    loadBackend().then((data) => {
      if (data) {
        if (!openaiBaseUrl.trim()) setOpenaiBaseUrl(data.plain.openai_base_url);
        if (!openaiChatModel.trim()) setOpenaiChatModel(data.plain.openai_chat_model);
        if (!resendFromEmail.trim()) setResendFromEmail(data.plain.resend_from_email || "");
        if (!resendReplyTo.trim()) setResendReplyTo(data.plain.resend_reply_to || "");
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  React.useEffect(() => {
    const unsub = useSettingsStore.subscribe((state, prev) => {
      const changed =
        state.apiBaseUrl !== prev.apiBaseUrl ||
        state.demoMode !== prev.demoMode ||
        state.openaiBaseUrl !== prev.openaiBaseUrl ||
        state.openaiChatModel !== prev.openaiChatModel ||
        state.resendFromEmail !== prev.resendFromEmail ||
        state.resendReplyTo !== prev.resendReplyTo ||
        state.apiKeys !== prev.apiKeys ||
        state.services !== prev.services;
      if (changed) {
        setDirty(true);
      }
    });
    return () => {
      unsub();
    };
  }, []);

  const testConnection = async () => {
    setTestState("testing");
    try {
      // /health sits at the server root, not under the /api/v1 prefix, so the
      // prefix has to come off the configured base URL.
      const root = resolveApiUrl().replace(/\/api\/v\d+$/, "");
      const res = await fetch(`${root}/health`, {
        signal: AbortSignal.timeout(6000),
        credentials: "include",
      });
      setTestState(res.ok ? "ok" : "fail");
    } catch {
      setTestState("fail");
    }
  };

  const handleReset = () => {
    resetSettings();
    setTestState("idle");
    setKeyTests({});
  };

  const runKeyTest = async (key: keyof ApiKeys) => {
    const value = apiKeys[key];
    if (!value.trim()) {
      setKeyTests((prev) => ({
        ...prev,
        [key]: { status: "fail", message: "Enter a key first" },
      }));
      return;
    }
    setKeyTests((prev) => ({ ...prev, [key]: { status: "testing" } }));
    try {
      const result = await testApiKey(
        key,
        value.trim(),
        key === "openai" && openaiBaseUrl.trim() ? openaiBaseUrl.trim() : undefined,
      );
      setKeyTests((prev) => ({
        ...prev,
        [key]: {
          status: result.ok ? "ok" : "fail",
          message: result.message,
          models: result.detail.models,
          credits: result.detail.credits_remaining,
        },
      }));
    } catch (err) {
      const msg =
        err instanceof Error && /unreachable|Failed to fetch|aborted/i.test(err.message)
          ? "Backend unreachable — is the API running?"
          : err instanceof Error
            ? err.message
            : "Test failed";
      setKeyTests((prev) => ({ ...prev, [key]: { status: "fail", message: msg } }));
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-6 py-8">
      <div className="mb-6 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Settings
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Configure the backend connection, API keys and sourcing pipeline.
          </p>
        </div>
        <span
          className={
            saved
              ? "inline-flex items-center gap-1.5 rounded-md bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400"
              : dirty
                ? "inline-flex items-center gap-1.5 rounded-md bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-400"
                : "invisible inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium text-emerald-700"
          }
        >
          {saved ? (
            <>
              <CheckCircle2 className="h-3.5 w-3.5" />
              Synced
            </>
          ) : dirty ? (
            <>
              <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
              Unsaved changes
            </>
          ) : (
            <>
              <CheckCircle2 className="h-3.5 w-3.5" />
              Synced
            </>
          )}
        </span>
      </div>

      <div className="space-y-6">
        {/* Connection */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <PlugZap className="h-4 w-4 text-brand dark:text-brand-light" />
              Connection
            </CardTitle>
            <CardDescription>
              Base URL for the Synergy Scout backend API. Changes apply to every
              request immediately.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
                API base URL
              </label>
              <Input
                value={apiBaseUrl}
                onChange={(e) => setApiBaseUrl(e.target.value)}
                placeholder="http://localhost:8000/api/v1"
                className="font-mono text-sm"
                spellCheck={false}
              />
            </div>

            <div className="flex items-center justify-between gap-4 rounded-lg border border-slate-200 px-4 py-3 dark:border-slate-800">
              <div>
                <div className="text-sm font-medium text-slate-800 dark:text-slate-100">
                  Demo mode
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  Use bundled sample data instead of the live backend.
                </div>
              </div>
              <Switch checked={demoMode} onCheckedChange={setDemoMode} />
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button
                variant="outline"
                onClick={testConnection}
                disabled={testState === "testing"}
              >
                {testState === "testing" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <PlugZap className="h-4 w-4" />
                )}
                Test connection
              </Button>
              <Button variant="outline" onClick={handleReset}>
                <RefreshCcw className="h-4 w-4" />
                Reset
              </Button>
              {testState === "ok" && (
                <span className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  Connected — {resolveApiUrl()} responds OK.
                </span>
              )}
              {testState === "fail" && (
                <span className="inline-flex items-center gap-1.5 text-sm font-medium text-red-600 dark:text-red-400">
                  <XCircle className="h-4 w-4" />
                  Failed — backend unreachable at {resolveApiUrl()}.
                </span>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Provider status */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-brand dark:text-brand-light" />
                Provider status
              </span>
              <Button
                variant="outline"
                size="sm"
                onClick={loadConnectionStatus}
                disabled={connLoading}
              >
                {connLoading ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCcw className="h-3.5 w-3.5" />
                )}
                Check all
              </Button>
            </CardTitle>
            <CardDescription>
              Live probe of every configured provider. Green = connected, red =
              key accepted but provider failing, amber = not configured yet.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {connError && (
              <p className="mb-3 text-xs text-red-600 dark:text-red-400">{connError}</p>
            )}
            {connStatus && !connLoading ? (
              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {CONNECTION_ORDER.map((name) => {
                  const check = connStatus.checks[name];
                  if (!check) return null;
                  const status = !check.configured
                    ? "idle"
                    : check.ok === true
                      ? "ok"
                      : "fail";
                  const meta = PROVIDER_STATUS_META[status];
                  return (
                    <div
                      key={name}
                      className="flex items-start justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-800"
                      title={check.message}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${meta.dot}`} />
                          <span className="truncate text-xs font-medium capitalize text-slate-700 dark:text-slate-300">
                            {name}
                          </span>
                        </div>
                        <p className="mt-0.5 truncate text-[11px] text-slate-400 dark:text-slate-500">
                          {check.message}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 rounded border px-1.5 py-px text-[10px] font-medium ${meta.chip}`}
                      >
                        {meta.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="flex items-center gap-2 py-4 text-sm text-slate-500 dark:text-slate-400">
                {connLoading && <Loader2 className="h-4 w-4 animate-spin" />}
                {connLoading ? "Checking providers…" : "No status yet — click Check all."}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Resource usage */}
        {providerUsage && !usageLoading && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Settings2 className="h-4 w-4 text-brand dark:text-brand-light" />
                Resource usage
              </CardTitle>
              <CardDescription>
                How much of each provider&apos;s quota has been consumed this
                period, plus LLM tokens used by the pipeline.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {Object.entries(providerUsage.providers).length === 0 &&
                providerUsage.usage.items.length === 0 && (
                  <p className="text-sm text-slate-500 dark:text-slate-400">
                    No usage recorded yet — run a sourcing job to start consuming
                    quota.
                  </p>
                )}
              {Object.entries(providerUsage.providers).map(([category, entries]) => (
                <div key={category}>
                  <div className="mb-1.5 text-xs font-medium uppercase tracking-wide text-slate-400 dark:text-slate-500">
                    {category}
                  </div>
                  <div className="space-y-2">
                    {entries.map((entry) => {
                      if (typeof entry.usage?.limit !== "number") {
                        return (
                          <div
                            key={entry.name}
                            className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                          >
                            <span className="font-medium text-slate-500 dark:text-slate-400">
                              {entry.name}
                            </span>
                            <span className="text-slate-400 dark:text-slate-500">
                              {entry.enabled ? "No quota data" : "Disabled"}
                            </span>
                          </div>
                        );
                      }
                      const pct =
                        entry.usage.limit > 0
                          ? Math.min(100, (entry.usage.used / entry.usage.limit) * 100)
                          : 0;
                      const tone =
                        pct >= 80
                          ? "bg-red-500"
                          : pct >= 50
                            ? "bg-amber-400"
                            : "bg-emerald-500";
                      return (
                        <div key={entry.name}>
                          <div className="mb-1 flex items-center justify-between text-xs">
                            <span className="font-medium text-slate-700 dark:text-slate-300">
                              {entry.name}
                            </span>
                            <span className="text-slate-400 dark:text-slate-500">
                              {entry.usage.used} / {entry.usage.limit} this{" "}
                              {entry.usage.period}
                              {!entry.enabled && " · disabled"}
                            </span>
                          </div>
                          <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                            <div
                              className={`h-full rounded-full ${tone}`}
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
              {providerUsage.usage.items.length > 0 && (
                <div>
                  <div className="mb-1.5 text-xs font-medium uppercase tracking-wide text-slate-400 dark:text-slate-500">
                    LLM & search usage
                  </div>
                  <div className="space-y-2">
                    {providerUsage.usage.items.map((item) => (
                      <div
                        key={item.name}
                        className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                      >
                        <span className="font-mono text-slate-600 dark:text-slate-400">
                          {item.name}
                        </span>
                        <span className="text-slate-400 dark:text-slate-500">
                          {item.day_calls} today · {item.month_calls} this month
                          {item.month_tokens > 0 && (
                            <span className="ml-1.5">
                              · {item.month_tokens.toLocaleString()} tokens
                            </span>
                          )}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {/* AI / LLM provider */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-brand dark:text-brand-light" />
              AI / LLM provider
            </CardTitle>
            <CardDescription>
              Optional OpenAI-compatible endpoint for AI summaries, scoring and
              extraction. Leave the base URL empty to use the backend default
              (api.openai.com). Otherwise point it at any OpenAI-compatible
              provider you have a key for — a gateway (OmniRouter, LiteLLM) or
              a hosted one (Groq, SambaNova, Together, …). The OpenAI API key
              below is validated against this URL.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
                OpenAI-compatible base URL{" "}
                <span className="font-normal text-slate-400 dark:text-slate-500">
                  (optional)
                </span>
              </label>
              <Input
                value={openaiBaseUrl}
                onChange={(e) => setOpenaiBaseUrl(e.target.value)}
                placeholder="https://api.openai.com/v1"
                className="font-mono text-sm"
                spellCheck={false}
              />
              <p className="text-[11px] text-slate-400 dark:text-slate-500">
                Examples: <span className="font-mono">http://localhost:20128/v1</span>{" "}
                (OmniRouter) · <span className="font-mono">https://api.groq.com/openai/v1</span>{" "}
                · <span className="font-mono">https://api.sambanova.ai/v1</span>
              </p>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Chat model{" "}
                <span className="font-normal text-slate-400 dark:text-slate-500">
                  (optional)
                </span>
              </label>
              <ModelPicker
                baseUrl={openaiBaseUrl}
                apiKey={apiKeys.openai}
                value={openaiChatModel}
                onChange={setOpenaiChatModel}
              />
              <p className="text-[11px] text-slate-400 dark:text-slate-500">
                Type a model name, or click{" "}
                <span className="font-medium">Fetch models</span> to list every
                model the endpoint exposes and pick one (with search). Left
                empty, the backend uses its default model.
              </p>
            </div>
          </CardContent>
        </Card>

        {/* API keys */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-brand dark:text-brand-light" />
              API keys
            </CardTitle>
            <CardDescription>
              Keys are saved to the backend and used by the sourcing pipeline
              immediately — no restart needed. A masked value means a key is
              configured server-side. Use{" "}
              <span className="font-medium">Test</span> to validate a key
              against its provider — for OpenAI it also lists the models your key
              can access. Hover the{" "}
              <Info className="inline h-3 w-3 align-[-2px] text-slate-400" /> icon
              next to any provider to see what it does, where to get a key and
              how it is billed.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-800 dark:bg-slate-900">
              <div className="min-w-0">
                <div className="text-sm font-medium text-slate-800 dark:text-slate-100">
                  Save keys to backend
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  Push these keys to the server so the sourcing pipeline uses
                  them on the next run.
                </div>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={syncToBackend}
                disabled={demoMode || backendSync === "syncing"}
                title={demoMode ? "Disable demo mode to sync keys to the backend" : undefined}
              >
                {backendSync === "syncing" ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <KeyRound className="h-3.5 w-3.5" />
                )}
                {backendSync === "ok" ? "Synced" : "Save to backend"}
              </Button>
            </div>
            {demoMode && (
              <p className="text-xs text-amber-600 dark:text-amber-500">
                Demo mode is on — keys stay in the browser and live sourcing is
                mocked. Turn demo mode off in the Connection card to sync keys
                to the backend.
              </p>
            )}
            {backendSync === "fail" && (
              <p className="text-xs text-red-600 dark:text-red-500">
                Sync failed — is the backend reachable at {resolveApiUrl()}?
              </p>
            )}
            {API_KEY_FIELDS.map((field) => {
              const value = apiKeys[field.key];
              const backend = backendSecrets[API_KEY_TO_FIELD[field.key]];
              const configured = value.trim().length > 0 || backend?.set;
              const test = keyTests[field.key];
              const isTesting = test?.status === "testing";
              const info = API_KEY_INFO[field.key];
              return (
                <div key={field.key} className="space-y-1.5">
                  <label className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400">
                    {field.label}
                    <span
                      className={
                        configured
                          ? "rounded border border-emerald-200 bg-emerald-50 px-1.5 py-px text-[10px] font-medium text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400"
                          : "rounded border border-slate-200 bg-slate-50 px-1.5 py-px text-[10px] font-medium text-slate-400 dark:border-slate-700 dark:bg-slate-800"
                      }
                    >
                      {configured ? "configured" : "not set"}                    </span>
                    {info && <InfoTooltip content={info} />}
                    {field.key === "openai" && (
                      <span className="text-[10px] font-normal italic text-slate-400 dark:text-slate-500">
                        Test pulls the models your key can access
                      </span>
                    )}
                  </label>
                  <div className="flex gap-2">
                    <Input
                      type="password"
                      value={value}
                      onChange={(e) => setApiKey(field.key, e.target.value)}
                      placeholder={
                        !value.trim() && backend?.set
                          ? backend.masked || "••••••••••••"
                          : field.placeholder
                      }
                      className="font-mono text-sm"
                      autoComplete="off"
                      spellCheck={false}
                    />
                    <Button
                      variant="outline"
                      size="sm"
                      className="shrink-0"
                      onClick={() => runKeyTest(field.key)}
                      disabled={isTesting || !configured}
                    >
                      {isTesting ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <PlugZap className="h-3.5 w-3.5" />
                      )}
                      Test
                    </Button>
                  </div>
                  {test && test.status !== "testing" && (
                    <div className="flex items-start gap-2 text-xs">
                      {test.status === "ok" ? (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                      ) : (
                        <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600 dark:text-red-400" />
                      )}
                      <div className="min-w-0">
                        <span
                          className={
                            test.status === "ok"
                              ? "text-emerald-700 dark:text-emerald-400"
                              : "text-red-600 dark:text-red-400"
                          }
                        >
                          {test.message}
                        </span>
                        {test.credits !== undefined && (
                          <span className="ml-2 text-slate-500 dark:text-slate-400">
                            · {test.credits} credits remaining
                          </span>
                        )}
                        {test.models && test.models.length > 0 && (
                          <div className="mt-2">
                            <details className="group">
                              <summary className="cursor-pointer font-medium text-slate-500 underline decoration-dotted hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200">
                                {test.models.length} accessible models
                              </summary>
                              <ul className="mt-1 grid max-h-40 grid-cols-2 gap-x-4 gap-y-0.5 overflow-y-auto font-mono text-[11px] text-slate-500 dark:text-slate-400">
                                {test.models.map((m) => (
                                  <li key={m}>{m}</li>
                                ))}
                              </ul>
                            </details>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}

            <details className="group rounded-lg border border-blue-200 bg-blue-50/50 px-4 py-3 dark:border-blue-500/30 dark:bg-blue-500/10">
              <summary className="flex cursor-pointer items-center gap-2 text-sm font-medium text-blue-800 dark:text-blue-300">
                <Info className="h-4 w-4 shrink-0" />
                How provider pooling works
                <ChevronDown className="ml-auto h-4 w-4 shrink-0 text-blue-600 transition-transform group-open:rotate-180 dark:text-blue-400" />
              </summary>
              <p className="mt-2 text-xs leading-relaxed text-blue-800/80 dark:text-blue-300/80">
                To maximize your free usage, the pipeline automatically rotates
                between the free-tier providers — Apollo, PDL, Coresignal and the
                email verifiers. When one hits its daily limit, the system
                seamlessly switches to the next available provider. You do not
                need to manage this manually: configure keys for as many
                providers as you can and the pipeline handles the failover.
                Bright Data is only consumed when{" "}
                <span className="font-medium">Premium fallback</span> is enabled
                and every free source is exhausted.
              </p>
            </details>
          </CardContent>
        </Card>

        {/* Outreach email */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Mail className="h-4 w-4 text-brand dark:text-brand-light" />
              Outreach email
            </CardTitle>
            <CardDescription>
              Where candidate emails are sent from. Resend needs a domain you own
              and have verified in its dashboard — it will not send from a
              personal Gmail address. Add your Resend API key in the card above,
              then fill in the two addresses here and press{" "}
              <span className="font-medium">Test</span> next to Resend to check
              that a verified domain is ready.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Send from
              </label>
              <Input
                value={resendFromEmail}
                onChange={(e) => setResendFromEmail(e.target.value)}
                placeholder="Naveen Sharma <naveen@your-domain.com>"
                className="font-mono text-sm"
                autoComplete="off"
                spellCheck={false}
              />
              <p className="text-[11px] text-slate-400 dark:text-slate-500">
                Must be on a domain verified in Resend. A name in front of the
                address is optional but makes the email look less automated.
              </p>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
                Replies go to{" "}
                <span className="font-normal text-slate-400 dark:text-slate-500">
                  (optional)
                </span>
              </label>
              <Input
                value={resendReplyTo}
                onChange={(e) => setResendReplyTo(e.target.value)}
                placeholder="you@your-company.com"
                className="font-mono text-sm"
                autoComplete="off"
                spellCheck={false}
              />
              <p className="text-[11px] text-slate-400 dark:text-slate-500">
                Leave empty to receive replies at the send-from address. Set it if
                you want to send from something like careers@ but read replies in
                your own inbox.
              </p>
            </div>
          </CardContent>
        </Card>

        {/* Pipeline services */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Settings2 className="h-4 w-4 text-brand dark:text-brand-light" />
              Pipeline services
            </CardTitle>
            <CardDescription>
              Toggle which sourcing and enrichment services the pipeline uses.
              Hover the{" "}
              <Info className="inline h-3 w-3 align-[-2px] text-slate-400" />{" "}
              icon to see each service&apos;s dependencies and what happens if
              you switch it off.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-1">
            {SERVICES.map((service) => {
              const info = SERVICE_INFO[service.key];
              const disabled = !services[service.key];
              const critical = info?.critical === true;
              return (
                <div
                  key={service.key}
                  className="flex items-center justify-between gap-4 rounded-lg px-2 py-3 transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/40"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <div className="text-sm font-medium text-slate-800 dark:text-slate-100">
                        {service.label}
                      </div>
                      {info && <InfoTooltip content={info.content} />}
                      {disabled && critical && (
                        <Badge tone="amber" className="gap-1 text-[10px]">
                          <AlertTriangle className="h-3 w-3" />
                          May break the pipeline
                        </Badge>
                      )}
                    </div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {service.description}
                    </div>
                  </div>
                  <Switch
                    checked={services[service.key]}
                    onCheckedChange={(enabled) => setService(service.key, enabled)}
                  />
                </div>
              );
            })}
          </CardContent>
        </Card>

        <SecurityCard />
      </div>
    </div>
  );
}
