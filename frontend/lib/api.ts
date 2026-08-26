import {
  buildMockCandidateDetail,
  mockCandidates,
  mockCandidatesForJob,
  mockConnectionStatus,
  mockDashboardOverview,
  mockDashboardQueue,
  mockJobFunnel,
  mockJobs,
  mockJobCandidateIds,
  mockSourcingRun,
  mockSourcingStatus,
  mockStatusForProgress,
  mockTalentCards,
  mockUsageSummary,
  simulateDelay,
} from "./mockData";
import type {
  Candidate,
  CandidateDetail,
  CandidateListResponse,
  ConnectionStatus,
  CreateJobRequest,
  DashboardOverview,
  DashboardQueue,
  Job,
  JobDetail,
  JobFunnel,
  JobListResponse,
  JobCandidate,
  ModelTestResult,
  OutreachChannel,
  OutreachEnrollment,
  OutreachEvent,
  OutreachReplyResult,
  OutreachStatus,
  PatchCandidateRequest,
  PipelineStage,
  ProviderQuotaUsage,
  SkillCard,
  SkillCardCandidatesResponse,
  SkillCardListResponse,
  SourcingRunListResponse,
  SourcingStatus,
  UsageSummary,
} from "./types";
import { getApiBaseUrl, isDemoModeEnabled } from "@/stores/settings";

export function resolveApiUrl(): string {
  return getApiBaseUrl().replace(/\/$/, "");
}

function isMockMode(): boolean {
  return isDemoModeEnabled();
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
  timeoutMs?: number;
}

/** An HTTP-level failure, carrying the status so callers can branch on it. */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  /** True when the server said the app has no password set yet. */
  readonly setupRequired: boolean;

  constructor(
    status: number,
    message: string,
    detail = "",
    setupRequired = false,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.setupRequired = setupRequired;
  }
}

/** 401/403 — the caller is not signed in, or is signed out mid-session. */
export function isAuthError(err: unknown): err is ApiError {
  return err instanceof ApiError && (err.status === 401 || err.status === 403);
}

type AuthErrorListener = (err: ApiError) => void;
const authErrorListeners = new Set<AuthErrorListener>();

/**
 * Register a callback for "you are not signed in" responses.
 *
 * The sign-in gate uses this so that a 401 arriving from *any* background query
 * puts the sign-in screen back up, instead of that one panel failing quietly.
 */
export function onAuthError(listener: AuthErrorListener): () => void {
  authErrorListeners.add(listener);
  return () => authErrorListeners.delete(listener);
}

async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { method = "GET", body, headers = {}, timeoutMs = 8000 } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${resolveApiUrl()}${path}`, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...headers,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
      // The session lives in an httponly cookie, so it is never readable by
      // this code — the browser has to be told to attach it.
      credentials: "include",
    });
    if (!res.ok) {
      const detail = await readDetail(res);
      const err = new ApiError(
        res.status,
        `API ${method} ${path} failed with ${res.status}`,
        detail,
        res.headers.get("X-Synergyscout-Setup-Required") === "1",
      );
      if (isAuthError(err)) {
        for (const listener of authErrorListeners) listener(err);
      }
      throw err;
    }
    const text = await res.text();
    return (text ? JSON.parse(text) : undefined) as T;
  } finally {
    clearTimeout(timer);
  }
}

async function readDetail(res: Response): Promise<string> {
  try {
    const text = await res.text();
    if (!text) return "";
    const parsed = JSON.parse(text) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
    return text;
  } catch {
    return "";
  }
}

async function withMockFallback<T>(
  path: string,
  options: RequestOptions,
  mock: () => T | Promise<T>,
): Promise<T> {
  if (isMockMode()) {
    await simulateDelay();
    return mock();
  }
  try {
    return await request<T>(path, options);
  } catch (err) {
    // Never paper over "not signed in" with demo data: it would look like the
    // app is working while every write is being rejected.
    if (isAuthError(err)) throw err;
    console.warn(
      `[SynergyScout] API unreachable at ${resolveApiUrl()}, using demo data: ${path}`,
      err,
    );
    await simulateDelay();
    return mock();
  }
}

// ---- Authentication ----

export interface AuthStatus {
  configured: boolean;
  authenticated: boolean;
  auth_disabled: boolean;
  expires_at: string | null;
  can_setup: boolean;
  min_password_length: number;
}

export function fetchAuthStatus(): Promise<AuthStatus> {
  return request<AuthStatus>("/auth/status", { method: "GET", timeoutMs: 5000 });
}

export function setupPassword(password: string): Promise<AuthStatus> {
  return request<AuthStatus>("/auth/setup", {
    method: "POST",
    body: { password },
    timeoutMs: 15000,
  });
}

export function login(password: string): Promise<AuthStatus & { token: string }> {
  return request<AuthStatus & { token: string }>("/auth/login", {
    method: "POST",
    body: { password },
    timeoutMs: 15000,
  });
}

export function logout(): Promise<void> {
  return request<void>("/auth/logout", { method: "POST", timeoutMs: 5000 });
}

export function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<AuthStatus> {
  return request<AuthStatus>("/auth/change-password", {
    method: "POST",
    body: { current_password: currentPassword, new_password: newPassword },
    timeoutMs: 15000,
  });
}

// ---- Jobs ----

export function fetchJobs(limit = 50, offset = 0): Promise<JobListResponse> {
  return withMockFallback(
    `/jobs?limit=${limit}&offset=${offset}`,
    { method: "GET" },
    async () => {
      const items = mockJobs.slice(offset, offset + limit).map(withCounts);
      return { items, total: mockJobs.length };
    },
  );
}

export function fetchJob(id: string): Promise<JobDetail> {
  return withMockFallback(
    `/jobs/${id}`,
    { method: "GET" },
    async () => {
      const job = mockJobs.find((j) => j.id === id);
      if (!job) throw new Error(`Job ${id} not found`);
      const detail: JobDetail = {
        ...job,
        raw_text: job.raw_text ?? "",
        candidate_count: mockCandidatesForJob(id).length,
      };
      return detail;
    },
  );
}

function withCounts(job: Job): Job {
  return { ...job, candidate_count: mockCandidatesForJob(job.id).length };
}

export function createJob(payload: CreateJobRequest): Promise<Job> {
  return withMockFallback(
    "/jobs",
    { method: "POST", body: payload },
    async () => {
      await simulateDelay(600);
      const job: Job = {
        id: `job_${Date.now()}`,
        title: payload.title || "Untitled Role",
        location_constraints: payload.location_constraints ?? null,
        status: "QUEUED",
        progress: 0,
        parsed_skills: ["Python", "FastAPI", "PostgreSQL"],
        inferred_skills: [],
        generated_xray_queries: [
          `site:linkedin.com/in "${payload.title}"`,
          'site:github.com "python" "backend"',
        ],
        error_message: null,
        created_at: new Date().toISOString(),
        raw_text: payload.raw_text,
        candidate_count: 0,
      };
      mockJobs.unshift(job);
      return job;
    },
  );
}

// Replace the AI-inferred skills for a job (recruiter removed one the AI got
// wrong) and get back the job with its Boolean search rebuilt to match.
export function updateJobSkills(
  jobId: string,
  inferredSkills: Record<string, string[]>,
): Promise<JobDetail> {
  return withMockFallback(
    `/jobs/${jobId}/skills`,
    { method: "PATCH", body: { inferred_skills: inferredSkills } },
    async () => {
      await simulateDelay(300);
      const job = mockJobs.find((j) => j.id === jobId);
      if (!job) throw new Error(`Job ${jobId} not found`);
      job.inferred_skills = inferredSkills;
      return {
        ...job,
        raw_text: job.raw_text ?? "",
        candidate_count: mockCandidatesForJob(jobId).length,
      };
    },
  );
}

// ---- Sourcing ----

export function runSourcing(jobId: string): Promise<SourcingStatus> {
  return withMockFallback(
    `/sourcing/jobs/${jobId}/run`,
    { method: "POST" },
    async () => {
      await simulateDelay(400);
      const status = mockSourcingRun(jobId, { status: "PARSING" });
      mockSourcingStatus[jobId] = status;
      const job = mockJobs.find((j) => j.id === jobId);
      if (job) {
        job.status = "PARSING";
        job.progress = 1;
      }
      return status;
    },
  );
}

export function fetchSourcingStatus(jobId: string): Promise<SourcingStatus> {
  return withMockFallback(
    `/sourcing/jobs/${jobId}/status`,
    { method: "GET" },
    async () => {
      await simulateDelay(250);
      const cached = mockSourcingStatus[jobId];
      const target = mockCandidatesForJob(jobId).length;
      if (cached && cached.status !== "COMPLETE") {
        const next = Math.min(100, cached.progress + 16);
        const status: SourcingStatus = {
          job_id: jobId,
          status: mockStatusForProgress(next),
          progress: next,
          candidates_found: Math.min(target, Math.round((next / 100) * target)),
          error_message: null,
          stalled: false,
        };
        if (next >= 100) {
          status.status = "COMPLETE";
          status.candidates_found = target;
        }
        mockSourcingStatus[jobId] = status;
        const job = mockJobs.find((j) => j.id === jobId);
        if (job) {
          job.status = status.status;
          job.progress = next;
          job.candidate_count = status.candidates_found;
        }
        return status;
      }
      if (cached?.status === "COMPLETE") {
        const job = mockJobs.find((j) => j.id === jobId);
        return {
          job_id: jobId,
          status: "COMPLETE",
          progress: 100,
          candidates_found: job?.candidate_count ?? target,
          error_message: null,
          stalled: false,
        };
      }
      return {
        job_id: jobId,
        status: "DRAFT",
        progress: 0,
        candidates_found: 0,
        error_message: null,
        stalled: false,
      };
    },
  );
}

// ---- Sourcing runs (history) ----

export function fetchSourcingRuns(limit = 50): Promise<SourcingRunListResponse> {
  return withMockFallback(
    `/runs?limit=${limit}`,
    { method: "GET" },
    async () => ({ items: [], total: 0 }),
  );
}

// ---- Candidates ----

export function fetchCandidates(params: {
  search?: string;
  min_fit_score?: number;
  has_contact?: boolean;
  has_verified_email?: boolean;
  sort?: "fit" | "priority";
  limit?: number;
  offset?: number;
}): Promise<CandidateListResponse> {
  const qs = new URLSearchParams();
  if (params.search) qs.set("search", params.search);
  if (params.min_fit_score !== undefined)
    qs.set("min_fit_score", String(params.min_fit_score));
  if (params.has_contact !== undefined)
    qs.set("has_contact", String(params.has_contact));
  if (params.has_verified_email !== undefined)
    qs.set("has_verified_email", String(params.has_verified_email));
  if (params.sort) qs.set("sort", params.sort);
  qs.set("limit", String(params.limit ?? 50));
  qs.set("offset", String(params.offset ?? 0));

  return withMockFallback(
    `/candidates?${qs.toString()}`,
    { method: "GET" },
    async () => {
      let items = mockCandidates;
      if (params.search) {
        const s = params.search.toLowerCase();
        items = items.filter(
          (c) =>
            c.full_name.toLowerCase().includes(s) ||
            (c.headline ?? "").toLowerCase().includes(s) ||
            (c.current_company ?? "").toLowerCase().includes(s) ||
            (c.location ?? "").toLowerCase().includes(s) ||
            c.ai_summary.toLowerCase().includes(s),
        );
      }
      if (params.min_fit_score !== undefined) {
        items = items.filter((c) => c.fit_score >= params.min_fit_score!);
      }
      if (params.has_contact) {
        items = items.filter((c) =>
          buildMockCandidateDetail(c).contacts.some((ct) => ct.is_verified),
        );
      }
      if (params.has_verified_email) {
        items = items.filter((c) =>
          buildMockCandidateDetail(c).contacts.some(
            (ct) => ct.is_verified && !!ct.email,
          ),
        );
      }
      const offset = params.offset ?? 0;
      const limit = params.limit ?? 50;
      if (params.sort === "priority") {
        items = [...items].sort(
          (a, b) =>
            (b.outreach_priority?.score ?? -1) -
            (a.outreach_priority?.score ?? -1),
        );
      }
      return { items: items.slice(offset, offset + limit), total: items.length };
    },
  );
}

export function fetchCandidateDetail(id: string): Promise<CandidateDetail> {
  return withMockFallback(
    `/candidates/${id}`,
    { method: "GET" },
    async () => {
      const candidate = mockCandidates.find((c) => c.id === id);
      if (!candidate) throw new Error(`Candidate ${id} not found`);
      return buildMockCandidateDetail(candidate);
    },
  );
}

export function fetchJobCandidates(jobId: string): Promise<JobCandidate[]> {
  return withMockFallback(
    `/jobs/${jobId}/candidates`,
    { method: "GET" },
    async () => mockCandidatesForJob(jobId),
  );
}

export interface JobCandidateStagePatch {
  stage?: PipelineStage;
  outreach_status?: OutreachStatus;
  outreach_channel?: OutreachChannel | null;
  outreach_message?: string | null;
  shortlist_note?: string | null;
}

export function patchJobCandidate(
  jobId: string,
  candidateId: string,
  payload: JobCandidateStagePatch,
): Promise<JobCandidate> {
  return withMockFallback(
    `/jobs/${jobId}/candidates/${candidateId}`,
    { method: "PATCH", body: payload },
    async () => {
      await simulateDelay(300);
      const candidates = mockCandidatesForJob(jobId);
      const target = candidates.find((c) => c.id === candidateId);
      if (!target) throw new Error(`Candidate ${candidateId} not found in job`);
      if (payload.stage !== undefined) target.stage = payload.stage;
      if (payload.outreach_status !== undefined) {
        target.outreach_status = payload.outreach_status;
        if (payload.outreach_status === "NOT_CONTACTED") target.outreach_channel = null;
      }
      if (payload.outreach_channel !== undefined)
        target.outreach_channel = payload.outreach_channel;
      if (payload.outreach_message !== undefined)
        target.outreach_message = payload.outreach_message;
      if (payload.shortlist_note !== undefined)
        target.shortlist_note = payload.shortlist_note;
      return target;
    },
  );
}

export function fetchJobFunnel(jobId: string): Promise<JobFunnel> {
  return withMockFallback(
    `/jobs/${jobId}/funnel`,
    { method: "GET" },
    async () => mockJobFunnel(jobId),
  );
}

export function draftOutreachMessage(
  jobId: string,
  candidateId: string,
  variant: "message" | "connect" = "message",
): Promise<{ candidate_id: string; message: string }> {
  return withMockFallback(
    `/jobs/${jobId}/candidates/${candidateId}/outreach-draft?variant=${variant}`,
    { method: "POST", timeoutMs: 30000 },
    async () => {
      await simulateDelay(900);
      const candidate = mockCandidates.find((c) => c.id === candidateId);
      const job = mockJobs.find((j) => j.id === jobId);
      const name = candidate?.full_name.split(" ")[0] ?? "there";
      const company = candidate?.current_company ? ` at ${candidate.current_company}` : "";
      if (variant === "connect") {
        // A connection-request note is capped at 200 characters.
        const note = `Hi ${name}, your background looks like a strong fit for the ${job?.title ?? "role"} I'm hiring for. Open to a quick chat?`;
        return { candidate_id: candidateId, message: note.slice(0, 200) };
      }
      return {
        candidate_id: candidateId,
        message: `Hi ${name}, I came across your profile${company} while looking for ${job?.title ?? "this role"} candidates — your background looks like a strong fit. Would you be open to a quick chat about the role?`,
      };
    },
  );
}

// Send an email (auto) or record a manual LinkedIn/WhatsApp send. Returns the
// resulting timeline event. In demo mode this fabricates a plausible SENT event.
export function sendOutreach(
  jobId: string,
  candidateId: string,
  payload: { channel: OutreachChannel; body: string; subject?: string | null },
): Promise<OutreachEvent> {
  return withMockFallback(
    `/jobs/${jobId}/candidates/${candidateId}/send`,
    { method: "POST", body: payload, timeoutMs: 30000 },
    async () => {
      await simulateDelay(600);
      const now = new Date().toISOString();
      return {
        id: `mock-${Date.now()}`,
        channel: payload.channel,
        direction: "OUTBOUND",
        status: "SENT",
        subject: payload.subject ?? null,
        body: payload.body,
        to_address: payload.channel === "EMAIL" ? "candidate@example.com" : null,
        provider: payload.channel === "EMAIL" ? "RESEND" : "MANUAL",
        provider_message_id: payload.channel === "EMAIL" ? "mock-msg" : null,
        error: null,
        sent_at: now,
        created_at: now,
      };
    },
  );
}

// The outreach timeline for one candidate in a job, newest first.
export function fetchOutreachEvents(
  jobId: string,
  candidateId: string,
): Promise<OutreachEvent[]> {
  return withMockFallback(
    `/jobs/${jobId}/candidates/${candidateId}/outreach`,
    { method: "GET" },
    async () => {
      await simulateDelay(200);
      return [];
    },
  );
}

// Paste a candidate's reply; the AI classifies it, extracts facts, and drafts
// a response. Records an INBOUND event and stops the follow-up cadence.
export function captureReply(
  jobId: string,
  candidateId: string,
  payload: { text: string; channel?: OutreachChannel },
): Promise<OutreachReplyResult> {
  return withMockFallback(
    `/jobs/${jobId}/candidates/${candidateId}/reply`,
    { method: "POST", body: payload, timeoutMs: 30000 },
    async () => {
      await simulateDelay(500);
      const now = new Date().toISOString();
      const low = payload.text.toLowerCase();
      const declined = ["not interested", "no thanks", "remove me"].some((p) =>
        low.includes(p),
      );
      return {
        status: declined ? "REJECTED" : "RESPONDED",
        declined,
        notice_period: null,
        salary_expectation: null,
        email: null,
        phone: null,
        summary: "",
        suggested_reply: declined
          ? ""
          : "Thanks for getting back to me — when works for a quick chat?",
        event: {
          id: `mock-${Date.now()}`,
          channel: payload.channel ?? "EMAIL",
          direction: "INBOUND",
          status: "DELIVERED",
          subject: null,
          body: payload.text,
          to_address: null,
          provider: "MANUAL",
          provider_message_id: null,
          error: null,
          sent_at: now,
          created_at: now,
        },
      };
    },
  );
}

// The candidate's follow-up cadence state for this job, or null if not enrolled.
export function fetchEnrollment(
  jobId: string,
  candidateId: string,
): Promise<OutreachEnrollment | null> {
  return withMockFallback(
    `/jobs/${jobId}/candidates/${candidateId}/enrollment`,
    { method: "GET" },
    async () => {
      await simulateDelay(150);
      return null;
    },
  );
}

export function fetchDashboardOverview(): Promise<DashboardOverview> {
  return withMockFallback(
    "/dashboard/overview",
    { method: "GET" },
    async () => mockDashboardOverview(),
  );
}

// The "Today" worklist: replies to act on, follow-ups due, new candidates.
export function fetchDashboardQueue(): Promise<DashboardQueue> {
  return withMockFallback(
    "/dashboard/queue",
    { method: "GET" },
    async () => mockDashboardQueue(),
  );
}

export function patchCandidate(
  id: string,
  payload: PatchCandidateRequest,
): Promise<CandidateDetail> {
  return withMockFallback(
    `/candidates/${id}`,
    { method: "PATCH", body: payload },
    async () => {
      await simulateDelay(350);
      const candidate = mockCandidates.find((c) => c.id === id);
      if (!candidate) throw new Error(`Candidate ${id} not found`);
      if (payload.status) candidate.status = payload.status;
      if (payload.shortlist_note !== undefined)
        candidate.shortlist_note = payload.shortlist_note;
      if (payload.fit_score !== undefined) candidate.fit_score = payload.fit_score;
      return buildMockCandidateDetail(candidate);
    },
  );
}

// ---- Dashboard stats (aggregates, real from linked data) ----

export function fetchDashboardStats(): Promise<{
  activeJobs: number;
  totalCandidates: number;
  verifiedContacts: number;
  avgFitScore: number;
}> {
  return withMockFallback("/dashboard/stats", { method: "GET" }, async () => {
    const active = mockJobs.filter((j) =>
      ["QUEUED", "PARSING", "SOURCING"].includes(j.status),
    ).length;
    const total = mockCandidates.length;
    const verified = mockCandidates.filter((c) =>
      buildMockCandidateDetail(c).contacts.some((ct) => ct.is_verified),
    ).length;
    const avg =
      mockCandidates.reduce((acc, c) => acc + c.fit_score, 0) /
      Math.max(mockCandidates.length, 1);
    return {
      activeJobs: active,
      totalCandidates: total,
      verifiedContacts: verified,
      avgFitScore: Math.round(avg),
    };
  });
}

export interface KeyTestResult {
  ok: boolean;
  provider: string;
  message: string;
  detail: {
    models?: string[];
    credits_remaining?: number;
    plan?: string;
    zones?: number;
  };
}

export function testApiKey(
  provider: string,
  apiKey: string,
  baseUrl?: string,
): Promise<KeyTestResult> {
  return request<KeyTestResult>(
    `/settings/test-key`,
    {
      method: "POST",
      body: { provider, api_key: apiKey, base_url: baseUrl },
      timeoutMs: 20000,
    },
  );
}

export interface RuntimeSecrets {
  [field: string]: { set: boolean; masked: string };
}

export interface RuntimeSettings {
  secrets: RuntimeSecrets;
  plain: {
    openai_base_url: string;
    openai_chat_model: string;
    resend_from_email: string;
    resend_reply_to: string;
  };
}

export function fetchRuntimeSettings(): Promise<RuntimeSettings> {
  return request<RuntimeSettings>(`/settings`, { method: "GET" });
}

export function saveRuntimeSettings(values: Record<string, string>): Promise<RuntimeSettings> {
  return request<RuntimeSettings>(`/settings`, {
    method: "PUT",
    body: { values },
  });
}

export function fetchConnectionStatus(): Promise<ConnectionStatus> {
  return withMockFallback(
    "/settings/connection-status",
    { method: "GET", timeoutMs: 30000 },
    async () => mockConnectionStatus(),
  );
}

export function testChatModel(payload: {
  base_url?: string;
  api_key?: string;
  model: string;
}): Promise<ModelTestResult> {
  return withMockFallback(
    "/settings/test-model",
    { method: "POST", body: payload, timeoutMs: 30000 },
    async () => {
      await simulateDelay(900);
      const ok = payload.model.trim().length > 0;
      return {
        ok,
        message: ok
          ? `Model '${payload.model}' is connected and responding`
          : "Enter a model name first",
        model: payload.model,
      };
    },
  );
}

export function fetchProviderUsage(): Promise<ProviderUsageResponse> {
  return withMockFallback(
    "/providers/status",
    { method: "GET" },
    async () => ({
      usage: mockUsageSummary(),
      providers: {
        PEOPLE: [
          { name: "apollo", enabled: true, remaining: 100, usage: { used: 0, limit: 100, period: "day", remaining: 100 } },
        ],
        VERIFY: [
          { name: "hunter", enabled: true, remaining: 99, usage: { used: 1, limit: 100, period: "month", remaining: 99 } },
        ],
      },
    }),
  );
}

export interface ProviderUsageResponse {
  usage: UsageSummary;
  providers: Record<string, ProviderStatusEntry[]>;
}

export interface ProviderStatusEntry {
  name: string;
  enabled: boolean;
  remaining: number;
  usage: ProviderQuotaUsage;
}

export { mockJobCandidateIds };

// ---- Talent Pool ----

export function fetchTalentCards(): Promise<SkillCardListResponse> {
  return withMockFallback(
    "/talent-pool/cards",
    { method: "GET" },
    async () => ({ items: mockTalentCards(), total: mockTalentCards().length }),
  );
}

export function fetchCardCandidates(
  cardId: string,
): Promise<SkillCardCandidatesResponse> {
  return withMockFallback(
    `/talent-pool/cards/${cardId}/candidates`,
    { method: "GET" },
    async () => {
      const card = mockTalentCards().find((c) => c.id === cardId);
      if (!card) throw new Error(`Card ${cardId} not found`);
      return { card_id: cardId, card_name: card.name, items: [], total: 0 };
    },
  );
}

export function createTalentCard(payload: {
  name: string;
  description?: string;
  keywords?: string[];
  color?: string;
}): Promise<SkillCard> {
  return withMockFallback(
    "/talent-pool/cards",
    { method: "POST", body: payload },
    async () => {
      await simulateDelay(400);
      const card: SkillCard = {
        id: `card_${Date.now()}`,
        name: payload.name,
        description: payload.description ?? null,
        keywords: payload.keywords ?? [],
        color: payload.color ?? "slate",
        created_at: new Date().toISOString(),
        candidate_count: 0,
      };
      return card;
    },
  );
}

export function reclassifyTalentPool(): Promise<{ profiles_processed: number }> {
  return withMockFallback(
    "/talent-pool/reclassify",
    { method: "POST" },
    async () => {
      await simulateDelay(600);
      return { profiles_processed: mockCandidates.length };
    },
  );
}

export type { Candidate };