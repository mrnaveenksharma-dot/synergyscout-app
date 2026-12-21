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
  resend: string;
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
  resend: "resend_api_key",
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
  resendFromEmail: string;
  resendReplyTo: string;
  apiKeys: ApiKeys;
  services: ServiceToggles;
}

// When the site is built for a host with no backend (e.g. the public Vercel
// preview), NEXT_PUBLIC_DEMO_MODE=true makes demo mode the default so the app
// runs entirely on sample data and never shows the sign-in wall. Locally the
// var is unset, so this stays false and the app talks to the real backend.
const DEMO_MODE_DEFAULT =
  process.env.NEXT_PUBLIC_DEMO_MODE === "true" ||
  process.env.NEXT_PUBLIC_DEMO_MODE === "1";

const DEFAULT_SETTINGS: AppSettings = {
  apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1",
  demoMode: DEMO_MODE_DEFAULT,
  openaiBaseUrl: "",
  openaiChatModel: "",
  resendFromEmail: "",
  resendReplyTo: "",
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
    resend: "",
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
  setResendFromEmail: (email: string) => void;
  setResendReplyTo: (email: string) => void;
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
      setResendFromEmail: (resendFromEmail) => set({ resendFromEmail }),
      setResendReplyTo: (resendReplyTo) => set({ resendReplyTo }),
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
      // Deep-merge persisted state onto defaults so newly added keys (e.g. a
      // new provider) are never `undefined` for users whose browser saved an
      // older shape. The default shallow merge would replace apiKeys/services
      // wholesale, dropping any keys added since that browser last saved.
      merge: (persisted, current) => {
        const saved = (persisted ?? {}) as Partial<AppSettings>;
        return {
          ...current,
          ...saved,
          apiKeys: { ...current.apiKeys, ...(saved.apiKeys ?? {}) },
          services: { ...current.services, ...(saved.services ?? {}) },
        };
      },
    },
  ),
);

export function isDemoModeEnabled(): boolean {
  return useSettingsStore.getState().demoMode;
}

export function getApiBaseUrl(): string {
  return useSettingsStore.getState().apiBaseUrl;
}
