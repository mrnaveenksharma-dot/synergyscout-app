"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface ApiKeys {
  exa: string;
  serper: string;
  hunter: string;
  github: string;
  openai: string;
  apollo: string;
  pdl: string;
  coresignal: string;
  quickemailverify: string;
  myemailverifier: string;
  zerobounce: string;
  billionverify: string;
  brightdata: string;
}

export const API_KEY_TO_FIELD: Record<keyof ApiKeys, string> = {
  exa: "exa_api_key",
  serper: "serper_api_key",
  hunter: "hunter_api_key",
  github: "github_token",
  openai: "openai_api_key",
  apollo: "apollo_api_key",
  pdl: "pdl_api_key",
  coresignal: "coresignal_api_key",
  quickemailverify: "quickemailverify_api_key",
  myemailverifier: "myemailverifier_api_key",
  zerobounce: "zerobounce_api_key",
  billionverify: "billionverify_api_key",
  brightdata: "brightdata_api_key",
};

export const FIELD_TO_API_KEY: Record<string, keyof ApiKeys> = Object.fromEntries(
  Object.entries(API_KEY_TO_FIELD).map(([k, v]) => [v, k as keyof ApiKeys]),
) as Record<string, keyof ApiKeys>;

export interface ServiceToggles {
  xraySearch: boolean;
  githubSourcing: boolean;
  linkedinViaExa: boolean;
  crawl4ai: boolean;
  camoufox: boolean;
  emailVerification: boolean;
  premiumFallback: boolean;
}

export interface AppSettings {
  apiBaseUrl: string;
  demoMode: boolean;
  openaiBaseUrl: string;
  openaiChatModel: string;
  apiKeys: ApiKeys;
  services: ServiceToggles;
}

const DEFAULT_API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  (process.env.NODE_ENV === "production"
    ? "https://synergyscout-api-2-gglw.onrender.com/api/v1"
    : "http://localhost:8000/api/v1");

const DEFAULT_SETTINGS: AppSettings = {
  apiBaseUrl: DEFAULT_API_BASE_URL,
  demoMode: false,
  openaiBaseUrl: "",
  openaiChatModel: "",
  apiKeys: {
    exa: "",
    serper: "",
    hunter: "",
    github: "",
    openai: "",
    apollo: "",
    pdl: "",
    coresignal: "",
    quickemailverify: "",
    myemailverifier: "",
    zerobounce: "",
    billionverify: "",
    brightdata: "",
  },
  services: {
    xraySearch: true,
    githubSourcing: true,
    linkedinViaExa: true,
    crawl4ai: true,
    camoufox: false,
    emailVerification: true,
    premiumFallback: false,
  },
};

interface SettingsState extends AppSettings {
  setApiBaseUrl: (url: string) => void;
  setDemoMode: (enabled: boolean) => void;
  setOpenaiBaseUrl: (url: string) => void;
  setOpenaiChatModel: (model: string) => void;
  setApiKey: (service: keyof ApiKeys, value: string) => void;
  setService: (service: keyof ServiceToggles, enabled: boolean) => void;
  resetSettings: () => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      ...DEFAULT_SETTINGS,
      setApiBaseUrl: (apiBaseUrl) => set({ apiBaseUrl }),
      setDemoMode: (demoMode) => set({ demoMode }),
      setOpenaiBaseUrl: (openaiBaseUrl) => set({ openaiBaseUrl }),
      setOpenaiChatModel: (openaiChatModel) => set({ openaiChatModel }),
      setApiKey: (service, value) =>
        set((state) => ({
          apiKeys: { ...state.apiKeys, [service]: value },
        })),
      setService: (service, enabled) =>
        set((state) => ({
          services: { ...state.services, [service]: enabled },
        })),
      resetSettings: () => set({ ...DEFAULT_SETTINGS }),
    }),
    {
      name: "synergyscout:settings",
      // Older browser sessions persisted localhost and override new defaults.
      // Replace that stale production value during Zustand rehydration.
      merge: (persistedState, currentState) => {
        const persisted = (persistedState ?? {}) as Partial<SettingsState>;
        const persistedUrl = persisted.apiBaseUrl?.trim();
        const isLocalhost =
          !persistedUrl || /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(persistedUrl);
        return {
          ...currentState,
          ...persisted,
          apiBaseUrl:
            process.env.NODE_ENV === "production" && isLocalhost
              ? DEFAULT_API_BASE_URL
              : persistedUrl || DEFAULT_API_BASE_URL,
        };
      },
    },
  ),
);

export function isDemoModeEnabled(): boolean {
  // Production is always live-data-only. Demo fixtures remain available in local development.
  return process.env.NODE_ENV !== "production" && useSettingsStore.getState().demoMode;
}

export function getApiBaseUrl(): string {
  return useSettingsStore.getState().apiBaseUrl;
}
