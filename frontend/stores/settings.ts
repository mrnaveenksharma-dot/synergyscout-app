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

const DEFAULT_SETTINGS: AppSettings = {
  apiBaseUrl: "http://localhost:8000/api/v1",
  demoMode: false,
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
    { name: "synergyscout:settings" },
  ),
);

export function isDemoModeEnabled(): boolean {
  return useSettingsStore.getState().demoMode;
}

export function getApiBaseUrl(): string {
  return useSettingsStore.getState().apiBaseUrl;
}
