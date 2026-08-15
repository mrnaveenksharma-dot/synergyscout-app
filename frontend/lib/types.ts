export type JobStatus =
  | "DRAFT"
  | "QUEUED"
  | "PARSING"
  | "SOURCING"
  | "COMPLETE"
  | "FAILED";

export type CandidateStatus = "NEW" | "SHORTLISTED" | "REJECTED";

export type PipelineStage =
  | "SOURCED"
  | "SCREENING"
  | "OUTREACH"
  | "INTERVIEW"
  | "OFFER"
  | "HIRED";

export type OutreachStatus =
  | "NOT_CONTACTED"
  | "CONTACTED"
  | "RESPONDED"
  | "INTERESTED"
  | "REJECTED";

export type OutreachChannel = "LINKEDIN" | "EMAIL" | "WHATSAPP";

export interface Job {
  id: string;
  title: string;
  location_constraints: string | null;
  status: JobStatus;
  progress: number;
  parsed_skills: string[];
  generated_xray_queries: string[];
  error_message: string | null;
  created_at: string;
  raw_text?: string;
  candidate_count?: number;
}

export interface JobDetail extends Job {
  raw_text: string;
}

export interface Candidate {
  id: string;
  full_name: string;
  headline: string;
  current_company: string | null;
  location: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  ai_summary: string;
  fit_score: number;
  fit_rationale: string;
  status: CandidateStatus;
  shortlist_note: string | null;
  raw_data: Record<string, unknown> | null;
  created_at: string;
  last_active_at?: string;
}

export interface Contact {
  id: string;
  email: string;
  phone: string | null;
  // HUNTER_FINDER was missing, and the backend has been able to return it since
  // Hunter's email finder was wired in — so the badge lookups below it fell
  // through to undefined and rendered blank for exactly the highest-quality
  // contacts the app produces.
  source_method:
    | "REGEX"
    | "GITHUB_COMMIT"
    | "HUNTER_FINDER"
    | "HUNTER_PATTERN";
  is_verified: boolean;
  confidence_score: number;
  gravatar_avatar_url: string | null;
}

export interface CandidateDetail extends Candidate {
  contacts: Contact[];
  raw_bio: string;
}

export interface JobCandidate extends Candidate {
  stage: PipelineStage;
  outreach_status: OutreachStatus;
  outreach_channel: OutreachChannel | null;
  outreach_message: string | null;
  shortlist_note: string | null;
  // How the candidate entered the job. "INTERNAL_POOL" means they were recycled
  // from candidates already found on a previous run, rather than freshly
  // discovered — shown with a badge so recycled profiles aren't mistaken for new.
  source_channel: string;
  has_email: boolean;
  has_verified_email: boolean;
  has_phone: boolean;
}

// One entry in a candidate's outreach timeline for a job. EMAIL events are sent
// automatically through Resend (provider "RESEND"); LINKEDIN/WHATSAPP are sent
// by hand and logged as "I sent it" confirmations (provider "MANUAL").
export interface OutreachEvent {
  id: string;
  channel: OutreachChannel;
  direction: "OUTBOUND" | "INBOUND";
  status: "DRAFT" | "SENT" | "DELIVERED" | "FAILED";
  subject: string | null;
  body: string | null;
  to_address: string | null;
  provider: string | null;
  provider_message_id: string | null;
  error: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface OutreachEnrollment {
  id: string;
  state: "ACTIVE" | "PAUSED" | "STOPPED" | "COMPLETED";
  step_index: number;
  next_send_at: string | null;
  channel: OutreachChannel;
  stop_reason: string | null;
}

export interface OutreachReplyResult {
  status: string;
  declined: boolean;
  notice_period: string | null;
  salary_expectation: string | null;
  email: string | null;
  phone: string | null;
  summary: string;
  suggested_reply: string;
  event: OutreachEvent;
}

export interface JobFunnel {
  job_id: string;
  job_title: string;
  total: number;
  stages: Record<PipelineStage, number>;
  outreach: Record<OutreachStatus, number>;
}

export interface DashboardJobRow {
  id: string;
  title: string;
  status: JobStatus;
  progress: number;
  candidate_count: number;
  stages: Record<PipelineStage, number>;
}

export interface DashboardAttentionItem {
  job_id: string;
  job_title: string;
  reason: string;
  detail: string;
  tone: "red" | "blue" | "amber" | "green";
}

export interface DashboardOverview {
  generated_at: string;
  totals: {
    candidates: number;
    stages: Record<PipelineStage, number>;
    outreach: Record<OutreachStatus, number>;
    verified_contacts: number;
    active_runs: number;
    jobs: number;
  };
  jobs: DashboardJobRow[];
  attention: DashboardAttentionItem[];
}

// The "Today" worklist — which *person* needs something, in priority order.
export interface QueueReply {
  job_id: string;
  job_title: string;
  candidate_id: string;
  candidate_name: string;
  headline: string | null;
  outreach_status: OutreachStatus;
  outreach_channel: OutreachChannel | null;
}

export interface QueueFollowup {
  job_id: string;
  job_title: string;
  candidate_id: string;
  candidate_name: string;
  headline: string | null;
  channel: OutreachChannel;
  step_index: number;
  state: "ACTIVE" | "PAUSED" | "STOPPED" | "COMPLETED";
  next_send_at: string | null;
  reason: string;
}

export interface QueueNewCandidate {
  job_id: string;
  job_title: string;
  candidate_id: string;
  candidate_name: string;
  headline: string | null;
  fit_score: number;
  created_at: string | null;
}

export interface DashboardQueue {
  generated_at: string;
  counts: {
    replies: number;
    followups: number;
    new_candidates: number;
  };
  replies: QueueReply[];
  followups: QueueFollowup[];
  new_candidates: QueueNewCandidate[];
}

export const PIPELINE_STAGES: PipelineStage[] = [
  "SOURCED",
  "SCREENING",
  "OUTREACH",
  "INTERVIEW",
  "OFFER",
  "HIRED",
];

export const OUTREACH_STATUSES: OutreachStatus[] = [
  "NOT_CONTACTED",
  "CONTACTED",
  "RESPONDED",
  "INTERESTED",
  "REJECTED",
];

export const PIPELINE_STAGE_META: Record<
  PipelineStage,
  { label: string; dot: string; chip: string; bar: string }
> = {
  SOURCED: {
    label: "Sourced",
    dot: "bg-blue-500",
    chip: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400",
    bar: "bg-blue-500",
  },
  SCREENING: {
    label: "Screening",
    dot: "bg-violet-500",
    chip: "border-violet-200 bg-violet-50 text-violet-700 dark:border-violet-500/30 dark:bg-violet-500/10 dark:text-violet-400",
    bar: "bg-violet-500",
  },
  OUTREACH: {
    label: "Outreach",
    dot: "bg-amber-500",
    chip: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400",
    bar: "bg-amber-500",
  },
  INTERVIEW: {
    label: "Interview",
    dot: "bg-emerald-500",
    chip: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
    bar: "bg-emerald-500",
  },
  OFFER: {
    label: "Offer",
    dot: "bg-teal-500",
    chip: "border-teal-200 bg-teal-50 text-teal-700 dark:border-teal-500/30 dark:bg-teal-500/10 dark:text-teal-400",
    bar: "bg-teal-500",
  },
  HIRED: {
    label: "Hired",
    dot: "bg-slate-500",
    chip: "border-slate-300 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
    bar: "bg-slate-500",
  },
};

export const OUTREACH_STATUS_META: Record<
  OutreachStatus,
  { label: string; chip: string }
> = {
  NOT_CONTACTED: {
    label: "Not contacted",
    chip: "border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400",
  },
  CONTACTED: {
    label: "Contacted",
    chip: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400",
  },
  RESPONDED: {
    label: "Responded",
    chip: "border-violet-200 bg-violet-50 text-violet-700 dark:border-violet-500/30 dark:bg-violet-500/10 dark:text-violet-400",
  },
  INTERESTED: {
    label: "Interested",
    chip: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
  },
  REJECTED: {
    label: "Declined",
    chip: "border-red-200 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-400",
  },
};

// ---------------------------------------------------------------------------
// LinkedIn-style structured profile (parsed from Exa markdown)
// ---------------------------------------------------------------------------

export interface LinkedInExperience {
  role: string;
  company: string;
  company_url?: string;
  is_current?: boolean;
  period?: string;
  location?: string;
  description?: string;
}

export interface LinkedInEducation {
  degree: string;
  school: string;
  school_url?: string;
  period?: string;
}

export interface LinkedInProfile {
  name: string;
  headline: string;
  location: string;
  connections?: number;
  followers?: number;
  about: string;
  experience: LinkedInExperience[];
  education: LinkedInEducation[];
  skills: string[];
  publications: string[];
  research_topics: string[];
  courses: string[];
  certifications: string[];
}

export function getLinkedInProfile(rawData: Record<string, unknown> | null): LinkedInProfile | null {
  if (!rawData) return null;
  const lp = rawData["linkedin_profile"];
  if (!lp || typeof lp !== "object") return null;
  return lp as unknown as LinkedInProfile;
}

export interface JobListResponse {
  items: Job[];
  total: number;
}

export interface CandidateListResponse {
  items: Candidate[];
  total: number;
}

export interface SourcingStatus {
  job_id: string;
  status: JobStatus;
  progress: number;
  candidates_found: number;
  error_message: string | null;
  // True when the job still says it is running but the process driving it died.
  // Without this the progress bar just stops, with nothing telling the user that
  // pressing Run again is the fix.
  stalled: boolean;
}

export type SourcingRunStatus =
  | "RUNNING"
  | "COMPLETE"
  | "COMPLETE_UNDER_TARGET"
  | "FAILED";

export interface SourcingRun {
  id: string;
  job_id: string;
  job_title: string;
  trigger: "MANUAL" | "SCHEDULED";
  status: SourcingRunStatus;
  started_at: string | null;
  finished_at: string | null;
  queries_issued: number;
  urls_seen: number;
  new_candidates: number;
  internal_pool_hits: number;
}

export interface SourcingRunListResponse {
  items: SourcingRun[];
  total: number;
}

export interface SkillCard {
  id: string;
  name: string;
  description: string | null;
  keywords: string[];
  color: string | null;
  created_at: string;
  candidate_count: number;
}

export interface SkillCardListResponse {
  items: SkillCard[];
  total: number;
}

export interface SkillCardCandidatesResponse {
  card_id: string;
  card_name: string;
  items: Candidate[];
  total: number;
}

export interface CreateJobRequest {
  title: string;
  raw_text: string;
  location_constraints?: string;
}

export interface PatchCandidateRequest {
  status?: CandidateStatus;
  shortlist_note?: string;
  fit_score?: number;
}

export type ProviderName =
  | "openai"
  | "serper"
  | "exa"
  | "hunter"
  | "apollo"
  | "github"
  | "pdl"
  | "coresignal"
  | "zerobounce"
  | "billionverify"
  | "brightdata"
  | "quickemailverify"
  | "myemailverifier"
  | "resend";

export interface ProviderStatusCheck {
  configured: boolean;
  ok: boolean | null;
  message: string;
}

export interface ConnectionStatus {
  checks: Record<ProviderName, ProviderStatusCheck>;
  generated_at: string;
}

export interface ModelTestResult {
  ok: boolean;
  message: string;
  model: string;
}

export interface UsageItem {
  name: string;
  day_calls: number;
  month_calls: number;
  day_tokens: number;
  month_tokens: number;
}

export interface UsageSummary {
  today: string;
  month: string;
  items: UsageItem[];
}

export interface ProviderQuotaUsage {
  used: number;
  limit: number;
  period: "day" | "month";
  remaining: number;
}

export const PROVIDER_STATUS_META: Record<
  "ok" | "fail" | "idle",
  { label: string; dot: string; chip: string }
> = {
  ok: {
    label: "Connected",
    dot: "bg-emerald-500",
    chip: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
  },
  fail: {
    label: "Failing",
    dot: "bg-red-500",
    chip: "border-red-200 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-400",
  },
  idle: {
    label: "Not configured",
    dot: "bg-amber-400",
    chip: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400",
  },
};

export const SOURCING_STAGES = [
  "Parsing JD",
  "Generating X-Ray queries",
  "Searching Serper",
  "Fetching LinkedIn profiles via Exa",
  "Verifying emails",
  "Scoring fit",
] as const;

export const JOB_STATUS_META: Record<
  JobStatus,
  { label: string; color: string }
> = {
  DRAFT: { label: "Draft", color: "slate" },
  QUEUED: { label: "Queued", color: "slate" },
  PARSING: { label: "Parsing", color: "amber" },
  SOURCING: { label: "Sourcing", color: "blue" },
  COMPLETE: { label: "Complete", color: "emerald" },
  FAILED: { label: "Failed", color: "red" },
};

export const CANDIDATE_STATUS_META: Record<
  CandidateStatus,
  { label: string; color: string }
> = {
  NEW: { label: "New", color: "slate" },
  SHORTLISTED: { label: "Shortlisted", color: "emerald" },
  REJECTED: { label: "Rejected", color: "red" },
};

// Discovery statuses — a frontend-only sourcing view state (not the backend
// CandidateStatus). Tracks how far a candidate has moved through discovery:
// just sourced, emailed, email verified, shortlisted, or ignored.
export type DiscoveryStatus =
  | "NEW"
  | "CONTACTED"
  | "VERIFIED"
  | "SHORTLISTED"
  | "IGNORED";

export const DISCOVERY_STATUS_META: Record<
  DiscoveryStatus,
  { label: string; border: string; chip: string }
> = {
  NEW: {
    label: "New",
    border: "border-blue-400 dark:border-blue-500/70",
    chip: "border-blue-200 bg-blue-50 text-blue-700 dark:border-blue-500/30 dark:bg-blue-500/10 dark:text-blue-400",
  },
  CONTACTED: {
    label: "Contacted",
    border: "border-amber-400 dark:border-amber-500/70",
    chip: "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-400",
  },
  VERIFIED: {
    label: "Verified",
    border: "border-emerald-400 dark:border-emerald-500/70",
    chip: "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
  },
  SHORTLISTED: {
    label: "Shortlisted",
    border: "border-purple-400 dark:border-purple-500/70",
    chip: "border-purple-200 bg-purple-50 text-purple-700 dark:border-purple-500/30 dark:bg-purple-500/10 dark:text-purple-400",
  },
  IGNORED: {
    label: "Ignored",
    border: "border-slate-300 dark:border-slate-700",
    chip: "border-slate-200 bg-slate-100 text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400",
  },
};
