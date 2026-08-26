import type {
  Candidate,
  CandidateDetail,
  ConnectionStatus,
  DashboardAttentionItem,
  DashboardOverview,
  DashboardQueue,
  DiscoveryStatus,
  Job,
  JobCandidate,
  JobFunnel,
  JobStatus,
  OutreachChannel,
  OutreachStatus,
  PipelineStage,
  ProviderName,
  SourcingStatus,
  UsageSummary,
} from "./types";

const now = Date.now();
const hoursAgo = (h: number) => new Date(now - h * 3600_000).toISOString();

export const mockJobs: Job[] = [
  {
    id: "job_py_bangalore",
    title: "Senior Python Backend Engineer",
    location_constraints: "Bangalore, India (Hybrid)",
    status: "COMPLETE",
    progress: 100,
    parsed_skills: [
      "Python",
      "FastAPI",
      "PostgreSQL",
      "Redis",
      "Kubernetes",
      "Distributed Systems",
    ],
    generated_xray_queries: [
      'site:linkedin.com/in "Senior Python" Bangalore',
      'site:github.com Bangalore Python FastAPI',
    ],
    error_message: null,
    created_at: hoursAgo(26),
    raw_text:
      "We are looking for a Senior Python Backend Engineer with 6+ years of experience building high-throughput services. Core stack: Python, FastAPI, PostgreSQL, Redis, Kubernetes. Location: Bangalore (hybrid). Strong experience with distributed systems and API design required.",
  },
  {
    id: "job_ml_remote",
    title: "ML Engineer",
    location_constraints: "Remote (US)",
    status: "SOURCING",
    progress: 62,
    parsed_skills: [
      "Python",
      "PyTorch",
      "Transformers",
      "LLM Fine-tuning",
      "MLOps",
    ],
    inferred_skills: ["CUDA", "Distributed Training"],
    generated_xray_queries: [
      'site:linkedin.com/in "ML Engineer" PyTorch Remote',
      'site:github.com transformers "machine learning"',
    ],
    error_message: null,
    created_at: hoursAgo(3),
    raw_text:
      "We are looking for an ML Engineer with hands-on PyTorch and LLM fine-tuning experience. Responsibilities include training and serving transformer models in production. Remote (US timezones). MLOps experience a strong plus.",
  },
  {
    id: "job_react_pune",
    title: "React/Next.js Frontend Engineer",
    location_constraints: "Pune, India (Hybrid)",
    status: "QUEUED",
    progress: 0,
    parsed_skills: ["React", "Next.js", "TypeScript", "Tailwind CSS", "GraphQL"],
    generated_xray_queries: [
      'site:linkedin.com/in "React Engineer" Pune',
      'site:github.com Next.js TypeScript Pune',
    ],
    error_message: null,
    created_at: hoursAgo(1),
    raw_text:
      "We are looking for a Frontend Engineer with deep React and Next.js experience. You will build customer-facing SaaS interfaces with TypeScript and Tailwind. Pune (hybrid). GraphQL experience preferred.",
  },
];

export const mockCandidateSkills: Record<string, string[]> = {
  cand_1: ["Python", "FastAPI", "Distributed Systems", "API Design"],
  cand_2: ["PyTorch", "LLM Fine-tuning", "Transformers", "MLOps"],
  cand_3: ["Python", "Go", "PostgreSQL", "Payment Systems"],
  cand_4: ["Next.js", "React", "TypeScript", "RSC"],
  cand_5: ["React", "GraphQL", "Design Systems", "TypeScript"],
  cand_6: ["Spark", "Airflow", "SQL", "Python"],
  cand_7: ["Ruby", "Rails", "SQL"],
  cand_8: ["Python", "asyncio", "Redis", "PostgreSQL"],
  cand_9: ["Kafka", "Java", "Spring", "PostgreSQL"],
  cand_10: ["React", "Node.js", "AWS", "Terraform"],
  cand_11: ["Django", "Python", "Celery", "MySQL"],
  cand_12: ["Go", "gRPC", "Kubernetes", "Redis"],
  cand_13: ["Rust", "Systems Programming", "Linux", "Docker"],
  cand_14: ["Pandas", "dbt", "BigQuery", "Airflow"],
  cand_15: ["Team Leadership", "CI/CD", "TypeScript", "Roadmapping"],
};

export function hasVerifiedContact(candidate: Candidate): boolean {
  return mockContacts[candidate.id]?.some((c) => c.is_verified) ?? false;
}

export const mockCandidates: Candidate[] = [
  {
    id: "cand_1",
    full_name: "Priya Sharma",
    headline: "Staff Engineer",
    current_company: "Exa",
    location: "Bangalore, India",
    linkedin_url: "https://linkedin.com/in/priya-sharma-exa",
    github_url: "https://github.com/priyasharma",
    portfolio_url: null,
    ai_summary:
      "Staff engineer at Exa with 9+ years building high-throughput Python backends and leading API platform teams.",
    fit_score: 94,
    fit_rationale:
      "Deep Python/FastAPI expertise at an AI search startup matches the core stack; Bangalore-based and available within 30 days.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "exa_search" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: {
      overview:
        "Priya is a Staff Engineer at Exa with 9+ years in Python backend and API platform work, having led teams building high-throughput services. For this role she is a strong core-stack match — the depth is in backend systems rather than the ML side of the brief.",
      strengths: [
        "9+ years of Python and FastAPI in production, at senior/staff level",
        "Led an API platform team — architecture and mentoring, not just coding",
        "Backend at an AI-search startup, so familiar with LLM-adjacent systems",
      ],
      skills_to_verify: [
        "Hands-on Kubernetes ownership (profile mentions it but doesn't show depth)",
        "Direct model/ML experience vs. building the platform around it",
      ],
      screening_questions: [
        {
          question:
            "Walk me through the highest-throughput service you designed at Exa — what were the bottlenecks and how did you solve them?",
          why: "Confirms the scale claims are hers and tests real systems depth.",
        },
        {
          question:
            "How involved were you in the Kubernetes setup — did you own it or work alongside a platform team?",
          why: "Separates real K8s ownership from adjacent exposure.",
        },
        {
          question:
            "What's an API design decision you'd make differently in hindsight?",
          why: "A strong, specific answer signals genuine ownership and judgment.",
        },
      ],
      gap: "Strong backend match, but the profile shows platform work rather than direct ML — worth probing if the role needs hands-on modelling.",
    },
    created_at: hoursAgo(2),
  },
  {
    id: "cand_2",
    full_name: "Arjun Mehta",
    headline: "ML Engineer",
    current_company: "Google",
    location: "Berlin, Germany",
    linkedin_url: "https://linkedin.com/in/arjunmehta-ml",
    github_url: "https://github.com/arjunmehta",
    portfolio_url: "https://arjunmehta.dev",
    ai_summary:
      "ML Engineer at Google working on large-scale recommendation systems with PyTorch and production LLM serving.",
    fit_score: 91,
    fit_rationale:
      "PyTorch + LLM serving experience directly maps to the ML Engineering remit; strong GitHub footprint on transformer tooling.",
    status: "SHORTLISTED",
    shortlist_note: "Strong referral from Amit. Already validated LLM fine-tuning at scale.",
    raw_data: { source: "serper" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(5),
  },
  {
    id: "cand_3",
    full_name: "Sofia Rodriguez",
    headline: "Senior Backend Engineer",
    current_company: "Stripe",
    location: "Remote (US)",
    linkedin_url: "https://linkedin.com/in/sofia-rodriguez",
    github_url: null,
    portfolio_url: null,
    ai_summary:
      "Senior backend engineer at Stripe building payment infrastructure in Python and Go, PostgreSQL at petabyte scale.",
    fit_score: 87,
    fit_rationale:
      "Python + PostgreSQL + distributed systems match well; US remote availability fits the remote (US) constraint.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "hunter_pattern" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(8),
  },
  {
    id: "cand_4",
    full_name: "Daniel Kim",
    headline: "Frontend Engineer",
    current_company: "Vercel",
    location: "San Francisco, CA",
    linkedin_url: "https://linkedin.com/in/daniel-kim-vercel",
    github_url: "https://github.com/danielkim",
    portfolio_url: "https://danielkim.io",
    ai_summary:
      "Frontend engineer at Vercel shipping Next.js and React applications; deep expert in RSC, streaming, and performance.",
    fit_score: 89,
    fit_rationale:
      "Next.js/React/TypeScript stack is a direct match for the frontend role; maintains popular open-source UI libraries.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "exa_search" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(12),
  },
  {
    id: "cand_5",
    full_name: "Meera Nair",
    headline: "Staff Software Engineer",
    current_company: "Atlassian",
    location: "Pune, India",
    linkedin_url: "https://linkedin.com/in/meera-nair",
    github_url: "https://github.com/meeranair",
    portfolio_url: null,
    ai_summary:
      "Staff engineer at Atlassian with 10+ years across React, GraphQL and design systems; leads a platform guild of 8.",
    fit_score: 85,
    fit_rationale:
      "Pune-based (hybrid match) with strong React + GraphQL depth; leadership experience for a senior individual contributor role.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "serper" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(20),
  },
  {
    id: "cand_6",
    full_name: "Tom Weber",
    headline: "Data Engineer",
    current_company: "Databricks",
    location: "Berlin, Germany",
    linkedin_url: "https://linkedin.com/in/tom-weber-data",
    github_url: "https://github.com/tomweber",
    portfolio_url: null,
    ai_summary:
      "Data engineer at Databricks focused on real-time pipelines, Spark, and Airflow orchestration for ML feature stores.",
    fit_score: 63,
    fit_rationale:
      "Solid data engineering base but lighter on the Python service layer and API development the role demands.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "github_commit" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(30),
  },
  {
    id: "cand_7",
    full_name: "Laura Chen",
    headline: "Backend Engineer",
    current_company: "Shopify",
    location: "Toronto, Canada",
    linkedin_url: "https://linkedin.com/in/laura-chen",
    github_url: null,
    portfolio_url: null,
    ai_summary:
      "Backend engineer at Shopify building Ruby on Rails services; some Python scripting but no production FastAPI experience.",
    fit_score: 58,
    fit_rationale:
      "Engineering fundamentals are strong but the stack mismatch (Ruby vs Python) and location risk lower the score.",
    status: "REJECTED",
    shortlist_note: null,
    raw_data: { source: "hunter_pattern" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(40),
  },
  {
    id: "cand_8",
    full_name: "Ravi Patel",
    headline: "Senior Python Engineer",
    current_company: "Zerodha",
    location: "Bangalore, India",
    linkedin_url: "https://linkedin.com/in/ravi-patel-python",
    github_url: "https://github.com/ravipatel",
    portfolio_url: null,
    ai_summary:
      "Senior Python engineer at Zerodha building low-latency trading systems; expert in asyncio, Redis and PostgreSQL.",
    fit_score: 96,
    fit_rationale:
      "Exceptional match: Bangalore-based, senior Python with asyncio/Redis/PostgreSQL all in the required stack, and a public GitHub history of backend systems.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "exa_search" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(1),
  },
  {
    id: "cand_9",
    full_name: "Ishaan Verma",
    headline: "Staff Backend Engineer",
    current_company: "Razorpay",
    location: "Bangalore, India",
    linkedin_url: "https://linkedin.com/in/ishaan-verma-razorpay",
    github_url: "https://github.com/ishaanv",
    portfolio_url: null,
    ai_summary:
      "Staff backend engineer at Razorpay leading the payments ledger team; deep Kafka, Java and Spring expertise at massive transaction volume.",
    fit_score: 78,
    fit_rationale:
      "Strong backend fundamentals and Bangalore location, but Java-first — would need Python ramp-up for the core stack.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "serper" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(4),
    last_active_at: hoursAgo(2),
  },
  {
    id: "cand_10",
    full_name: "Emily Watson",
    headline: "Full-stack Engineer",
    current_company: "Airbnb",
    location: "Remote (US)",
    linkedin_url: "https://linkedin.com/in/emily-watson",
    github_url: "https://github.com/emilywatson",
    portfolio_url: "https://emilywatson.dev",
    ai_summary:
      "Full-stack engineer at Airbnb shipping product surfaces in React + Node; strong AWS and Terraform infrastructure skills.",
    fit_score: 82,
    fit_rationale:
      "React/TypeScript depth plus infra experience is a clean match for the frontend role; US-remote availability fits.",
    status: "SHORTLISTED",
    shortlist_note: "Moved fast — strong async communication, references verified.",
    raw_data: { source: "exa_search" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(9),
    last_active_at: hoursAgo(1),
  },
  {
    id: "cand_11",
    full_name: "David Osei",
    headline: "Backend Engineer",
    current_company: "Andela",
    location: "Lagos, Nigeria (Remote)",
    linkedin_url: "https://linkedin.com/in/david-osei",
    github_url: "https://github.com/davidosei",
    portfolio_url: null,
    ai_summary:
      "Backend engineer at Andela with 7 years building Django/Celery services and MySQL at scale for fintech clients.",
    fit_score: 74,
    fit_rationale:
      "Python + Celery maps well; remote-friendly. Slightly lighter on PostgreSQL/async patterns.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "github_commit" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(11),
    last_active_at: hoursAgo(3),
  },
  {
    id: "cand_12",
    full_name: "Hana Suzuki",
    headline: "Staff Engineer",
    current_company: "Mercari",
    location: "Tokyo, Japan (Remote)",
    linkedin_url: "https://linkedin.com/in/hana-suzuki",
    github_url: "https://github.com/hanasuzuki",
    portfolio_url: null,
    ai_summary:
      "Staff engineer at Mercari building Go + gRPC microservices and Kubernetes platforms serving 20M+ MAU.",
    fit_score: 88,
    fit_rationale:
      "Distributed systems depth and Go/Rust-grade performance focus are excellent for the platform layer.",
    status: "SHORTLISTED",
    shortlist_note: "Offer panel approved budget — strong cultural and technical match.",
    raw_data: { source: "serper" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(14),
    last_active_at: hoursAgo(5),
  },
  {
    id: "cand_13",
    full_name: "Oliver Bennett",
    headline: "Platform Engineer",
    current_company: "Monzo",
    location: "London, UK (Hybrid)",
    linkedin_url: "https://linkedin.com/in/oliver-bennett",
    github_url: "https://github.com/oliverbennett",
    portfolio_url: null,
    ai_summary:
      "Platform engineer at Monzo building Rust-based financial infrastructure with rigorous Linux systems work.",
    fit_score: 69,
    fit_rationale:
      "Systems/performance strength is unusual and valuable; slightly off-stack for the Python product work.",
    status: "NEW",
    shortlist_note: null,
    raw_data: { source: "github_commit" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(22),
    last_active_at: hoursAgo(8),
  },
  {
    id: "cand_14",
    full_name: "Zoe Martins",
    headline: "Data Engineer",
    current_company: "Nubank",
    location: "São Paulo, Brazil (Remote)",
    linkedin_url: "https://linkedin.com/in/zoe-martins",
    github_url: "https://github.com/zoemartins",
    portfolio_url: null,
    ai_summary:
      "Data engineer at Nubank building dbt + BigQuery pipelines; Python scripting but limited production service experience.",
    fit_score: 55,
    fit_rationale:
      "Data engineering base is solid but the Python service layer and API work the role needs are a gap.",
    status: "REJECTED",
    shortlist_note: null,
    raw_data: { source: "hunter_pattern" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(30),
    last_active_at: hoursAgo(12),
  },
  {
    id: "cand_15",
    full_name: "Nikolai Petrov",
    headline: "Engineering Manager",
    current_company: "Yandex",
    location: "Moscow, Russia (Remote)",
    linkedin_url: "https://linkedin.com/in/nikolai-petrov",
    github_url: "https://github.com/nikolaip",
    portfolio_url: null,
    ai_summary:
      "Engineering manager at Yandex leading 12-person platform teams; TypeScript and CI/CD expertise, hands-on and delivery-focused.",
    fit_score: 61,
    fit_rationale:
      "Leadership + delivery discipline is valuable but the IC backend depth is thin for a staff engineer role.",
    status: "SHORTLISTED",
    shortlist_note: "Considered for team-lead track.",
    raw_data: { source: "serper" },
    sourcing_trail: null,
    outreach_priority: null,
    ai_briefing: null,
    created_at: hoursAgo(40),
    last_active_at: hoursAgo(10),
  },
];

// Which candidates were found for each job — keeps counts coherent across UI.
export const mockJobCandidateIds: Record<string, string[]> = {
  job_py_bangalore: ["cand_1", "cand_8", "cand_3", "cand_6", "cand_7"],
  job_ml_remote: ["cand_2", "cand_3"],
  job_react_pune: ["cand_4", "cand_5"],
};

// Per-job pipeline stage for each candidate (demo mode).
export const mockJobStages: Record<string, Record<string, PipelineStage>> = {
  job_py_bangalore: {
    cand_1: "SCREENING",
    cand_8: "SCREENING",
    cand_3: "SCREENING",
    cand_6: "OUTREACH",
    cand_7: "OUTREACH",
  },
  job_ml_remote: {
    cand_2: "INTERVIEW",
    cand_3: "SOURCED",
  },
  job_react_pune: {
    cand_4: "HIRED",
    cand_5: "OFFER",
  },
};

// Outreach state per candidate (demo mode).
export const mockOutreachState: Record<
  string,
  { status: OutreachStatus; channel: OutreachChannel | null; message: string | null }
> = {
  cand_6: { status: "CONTACTED", channel: "LINKEDIN", message: null },
  cand_7: {
    status: "RESPONDED",
    channel: "LINKEDIN",
    message:
      "Hi Ishaan, your Kafka-heavy ledger work at Razorpay caught my eye — we need that at massive transaction volume.",
  },
  cand_2: { status: "INTERESTED", channel: "LINKEDIN", message: null },
  cand_4: { status: "INTERESTED", channel: "EMAIL", message: null },
  cand_5: { status: "CONTACTED", channel: "LINKEDIN", message: null },
};

function mockContactInfo(candidate: Candidate): { has_email: boolean; has_verified_email: boolean; has_phone: boolean } {
  const contacts = mockContacts[candidate.id] ?? [];
  return {
    has_email: contacts.some((c) => Boolean(c.email)),
    has_verified_email: contacts.some((c) => Boolean(c.email) && c.is_verified),
    has_phone: contacts.some((c) => Boolean(c.phone)),
  };
}

export function mockCandidatesForJob(jobId: string): JobCandidate[] {
  const ids = mockJobCandidateIds[jobId] ?? [];
  const byId = new Map(mockCandidates.map((c) => [c.id, c]));
  return ids
    .map((id) => byId.get(id))
    .filter((c): c is Candidate => Boolean(c))
    .sort((a, b) => b.fit_score - a.fit_score)
    .map((c) => {
      const stage = mockJobStages[jobId]?.[c.id] ?? "SOURCED";
      const outreach = mockOutreachState[c.id] ?? {
        status: "NOT_CONTACTED" as OutreachStatus,
        channel: null,
        message: null,
      };
      return {
        ...c,
        stage,
        outreach_status: outreach.status,
        outreach_channel: outreach.channel,
        outreach_message: outreach.message,
        shortlist_note: c.shortlist_note ?? null,
        ...mockContactInfo(c),
      } as JobCandidate;
    });
}

export function mockJobFunnel(jobId: string): JobFunnel {
  const candidates = mockCandidatesForJob(jobId);
  const stages: Record<PipelineStage, number> = {
    SOURCED: 0,
    SCREENING: 0,
    OUTREACH: 0,
    INTERVIEW: 0,
    OFFER: 0,
    HIRED: 0,
  };
  const outreach: Record<OutreachStatus, number> = {
    NOT_CONTACTED: 0,
    CONTACTED: 0,
    RESPONDED: 0,
    INTERESTED: 0,
    REJECTED: 0,
  };
  for (const c of candidates) {
    stages[c.stage] += 1;
    outreach[c.outreach_status] += 1;
  }
  const job = mockJobs.find((j) => j.id === jobId);
  return {
    job_id: jobId,
    job_title: job?.title ?? jobId,
    total: candidates.length,
    stages,
    outreach,
  };
}

export function mockDashboardOverview(): DashboardOverview {
  const jobs = mockJobs;
  const stages: Record<PipelineStage, number> = {
    SOURCED: 0,
    SCREENING: 0,
    OUTREACH: 0,
    INTERVIEW: 0,
    OFFER: 0,
    HIRED: 0,
  };
  const outreach: Record<OutreachStatus, number> = {
    NOT_CONTACTED: 0,
    CONTACTED: 0,
    RESPONDED: 0,
    INTERESTED: 0,
    REJECTED: 0,
  };
  const jobRows = jobs.map((job) => {
    const cands = mockCandidatesForJob(job.id);
    const jstages = { ...stages };
    for (const c of cands) {
      jstages[c.stage] += 1;
      outreach[c.outreach_status] += 1;
    }
    for (const k of Object.keys(jstages) as PipelineStage[]) stages[k] += jstages[k];
    return {
      id: job.id,
      title: job.title,
      status: job.status,
      progress: job.progress,
      candidate_count: cands.length,
      stages: jstages,
    };
  });
  const attention = jobs.flatMap((job) => {
    const cands = mockCandidatesForJob(job.id);
    const readyToScreen = cands.filter((c) => c.stage === "SOURCED").length;
    const readyToOutreach = cands.filter((c) => c.stage === "SCREENING").length;
    const items: DashboardAttentionItem[] = [];
    if (job.status === "FAILED") {
      items.push({ job_id: job.id, job_title: job.title, reason: "Sourcing failed", detail: job.error_message ?? "No error detail recorded.", tone: "red" });
    } else if (["QUEUED", "PARSING", "SOURCING"].includes(job.status)) {
      items.push({ job_id: job.id, job_title: job.title, reason: `Sourcing in progress (${job.progress}%)`, detail: "Pipeline is still running — check the Sourcing tab.", tone: "blue" });
    } else if (job.status === "COMPLETE" && readyToScreen > 0) {
      items.push({ job_id: job.id, job_title: job.title, reason: `${readyToScreen} candidate(s) ready to screen`, detail: "Move them into Screening to keep the funnel moving.", tone: "amber" });
    } else if (job.status === "COMPLETE" && readyToOutreach > 0) {
      items.push({ job_id: job.id, job_title: job.title, reason: `${readyToOutreach} candidate(s) ready for outreach`, detail: "Draft and send LinkedIn messages from the Outreach tab.", tone: "green" });
    }
    return items;
  });
  const verified = mockCandidates.reduce(
    (acc, c) => acc + (mockContacts[c.id]?.some((ct) => ct.is_verified && ct.email) ? 1 : 0),
    0,
  );
  // A small honest run feed for demo mode: one row per non-draft job, RUNNING
  // first, with plausible aggregate counters.
  const runs = jobs
    .filter((j) => j.status !== "DRAFT")
    .slice(0, 8)
    .map((j, i) => {
      const isLive = ["QUEUED", "PARSING", "SOURCING"].includes(j.status);
      const status = j.status === "FAILED"
        ? ("FAILED" as const)
        : isLive
          ? ("RUNNING" as const)
          : ("COMPLETE" as const);
      const found = mockCandidatesForJob(j.id).length;
      return {
        id: `run_${j.id}`,
        job_id: j.id,
        job_title: j.title,
        trigger: "MANUAL",
        status,
        started_at: new Date(Date.now() - (i + 1) * 3600_000).toISOString(),
        finished_at: isLive ? null : new Date(Date.now() - i * 3400_000).toISOString(),
        queries_issued: 6 + i * 2,
        urls_seen: 40 + i * 11,
        new_candidates: found,
        internal_pool_hits: Math.max(0, Math.round(found / 3)),
        api_cost_estimate: Math.round((found * 0.4 + i) * 10) / 10,
      };
    })
    .sort((a, b) => (b.status === "RUNNING" ? 1 : 0) - (a.status === "RUNNING" ? 1 : 0));
  return {
    generated_at: new Date().toISOString(),
    totals: {
      candidates: Object.values(stages).reduce((a, b) => a + b, 0),
      stages,
      outreach,
      verified_contacts: verified,
      active_runs: jobs.filter((j) => ["QUEUED", "PARSING", "SOURCING"].includes(j.status)).length,
      jobs: jobs.length,
      sourced_today: Math.min(stages.SOURCED ?? 0, 12),
      verified_today: Math.min(verified, 5),
    },
    jobs: jobRows,
    attention,
    runs,
  };
}

export function mockDashboardQueue(): DashboardQueue {
  const replies: DashboardQueue["replies"] = [];
  const followups: DashboardQueue["followups"] = [];
  const newCandidates: DashboardQueue["new_candidates"] = [];

  for (const job of mockJobs) {
    const cands = mockCandidatesForJob(job.id);
    for (const c of cands) {
      if (c.outreach_status === "RESPONDED" || c.outreach_status === "INTERESTED") {
        replies.push({
          job_id: job.id,
          job_title: job.title,
          candidate_id: c.id,
          candidate_name: c.full_name,
          headline: c.headline ?? null,
          outreach_status: c.outreach_status,
          outreach_channel: c.outreach_channel ?? null,
        });
      }
      if (c.stage === "SOURCED") {
        newCandidates.push({
          job_id: job.id,
          job_title: job.title,
          candidate_id: c.id,
          candidate_name: c.full_name,
          headline: c.headline ?? null,
          fit_score: c.fit_score,
          created_at: c.created_at ?? null,
        });
      }
      // Demo a follow-up that needs a hand for anyone already contacted on LinkedIn.
      if (c.outreach_status === "CONTACTED" && c.outreach_channel === "LINKEDIN") {
        followups.push({
          job_id: job.id,
          job_title: job.title,
          candidate_id: c.id,
          candidate_name: c.full_name,
          headline: c.headline ?? null,
          channel: "LINKEDIN",
          step_index: 1,
          state: "PAUSED",
          next_send_at: null,
          reason: "Send this LinkedIn follow-up by hand",
        });
      }
    }
  }

  return {
    generated_at: new Date().toISOString(),
    counts: {
      replies: replies.length,
      followups: followups.length,
      new_candidates: newCandidates.length,
    },
    replies,
    followups,
    new_candidates: newCandidates,
  };
}

const mockContacts: Record<string, CandidateDetail["contacts"]> = {
  cand_1: [
    {
      id: "ct_1a",
      email: "priya.sharma@exa.ai",
      phone: null,
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.94,
      gravatar_avatar_url: "https://gravatar.com/avatar/priya_sharma?d=mp",
    },
    {
      id: "ct_1b",
      email: "priya.sharma@gmail.com",
      phone: null,
      source_method: "GITHUB_COMMIT",
      is_verified: true,
      confidence_score: 0.88,
      gravatar_avatar_url: "https://gravatar.com/avatar/priya_github?d=mp",
    },
  ],
  cand_2: [
    {
      id: "ct_2a",
      email: "arjun.mehta@google.com",
      phone: "+49 30 5550 1241",
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.91,
      gravatar_avatar_url: "https://gravatar.com/avatar/arjun_mehta?d=mp",
    },
  ],
  cand_3: [
    {
      id: "ct_3a",
      email: "sofia.rodriguez@stripe.com",
      phone: null,
      source_method: "REGEX",
      is_verified: false,
      confidence_score: 0.62,
      gravatar_avatar_url: null,
    },
  ],
  cand_4: [
    {
      id: "ct_4a",
      email: "daniel@vercel.com",
      phone: null,
      source_method: "GITHUB_COMMIT",
      is_verified: true,
      confidence_score: 0.9,
      gravatar_avatar_url: "https://gravatar.com/avatar/daniel_kim?d=mp",
    },
    {
      id: "ct_4b",
      email: "d.kim@gmail.com",
      phone: "+1 415 555 0119",
      source_method: "HUNTER_PATTERN",
      is_verified: false,
      confidence_score: 0.71,
      gravatar_avatar_url: null,
    },
  ],
  cand_5: [
    {
      id: "ct_5a",
      email: "meera.nair@atlassian.com",
      phone: null,
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.89,
      gravatar_avatar_url: "https://gravatar.com/avatar/meera_nair?d=mp",
    },
  ],
  cand_6: [
    {
      id: "ct_6a",
      email: "tom.weber@databricks.com",
      phone: null,
      source_method: "GITHUB_COMMIT",
      is_verified: true,
      confidence_score: 0.86,
      gravatar_avatar_url: null,
    },
  ],
  cand_7: [
    {
      id: "ct_7a",
      email: "laura.chen@shopify.com",
      phone: null,
      source_method: "REGEX",
      is_verified: false,
      confidence_score: 0.55,
      gravatar_avatar_url: null,
    },
  ],
  cand_8: [
    {
      id: "ct_8a",
      email: "ravi.patel@zerodha.com",
      phone: "+91 80 5550 0142",
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.95,
      gravatar_avatar_url: "https://gravatar.com/avatar/ravi_patel?d=mp",
    },
    {
      id: "ct_8b",
      email: "ravi.patel@gmail.com",
      phone: null,
      source_method: "GITHUB_COMMIT",
      is_verified: true,
      confidence_score: 0.92,
      gravatar_avatar_url: null,
    },
  ],
  cand_9: [
    {
      id: "ct_9a",
      email: "ishaan.v@razorpay.com",
      phone: null,
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.9,
      gravatar_avatar_url: null,
    },
  ],
  cand_10: [
    {
      id: "ct_10a",
      email: "emily@airbnb.com",
      phone: null,
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.93,
      gravatar_avatar_url: null,
    },
  ],
  cand_11: [
    {
      id: "ct_11a",
      email: "david.osei@andela.com",
      phone: null,
      source_method: "GITHUB_COMMIT",
      is_verified: false,
      confidence_score: 0.68,
      gravatar_avatar_url: null,
    },
  ],
  cand_12: [
    {
      id: "ct_12a",
      email: "hana.suzuki@mercari.com",
      phone: "+81 3 5550 0192",
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.91,
      gravatar_avatar_url: null,
    },
  ],
  cand_13: [
    {
      id: "ct_13a",
      email: "oliver.bennett@monzo.com",
      phone: null,
      source_method: "REGEX",
      is_verified: false,
      confidence_score: 0.6,
      gravatar_avatar_url: null,
    },
  ],
  cand_14: [
    {
      id: "ct_14a",
      email: "zoe.martins@nubank.com.br",
      phone: null,
      source_method: "GITHUB_COMMIT",
      is_verified: false,
      confidence_score: 0.64,
      gravatar_avatar_url: null,
    },
  ],
  cand_15: [
    {
      id: "ct_15a",
      email: "nikolai.petrov@yandex.ru",
      phone: null,
      source_method: "HUNTER_PATTERN",
      is_verified: true,
      confidence_score: 0.87,
      gravatar_avatar_url: null,
    },
  ],
};

export function buildMockCandidateDetail(
  candidate: Candidate,
): CandidateDetail {
  // Which mock jobs this candidate is linked to, with their per-job outreach
  // state — so the profile page's "Reach out" panel has a job to draft under.
  const jobs = mockJobs
    .filter((j) => (mockJobCandidateIds[j.id] ?? []).includes(candidate.id))
    .map((j) => {
      const outreach = mockOutreachState[candidate.id] ?? {
        status: "NOT_CONTACTED" as OutreachStatus,
        channel: null,
        message: null,
      };
      return {
        job_id: j.id,
        job_title: j.title,
        stage: mockJobStages[j.id]?.[candidate.id] ?? "SOURCED",
        outreach_status: outreach.status,
        outreach_channel: outreach.channel,
        outreach_message: outreach.message,
      };
    });
  return {
    ...candidate,
    contacts: mockContacts[candidate.id] ?? [],
    raw_bio:
      `${candidate.full_name} — ${candidate.headline} at ${candidate.current_company ?? "n/a"}. ` +
      `Based in ${candidate.location ?? "n/a"}. ${candidate.ai_summary} ` +
      "Sourced via X-Ray search of public profiles and engineering artifacts.",
    jobs,
  };
}

export const mockSourcingStatus: Record<string, SourcingStatus> = {
  job_ml_remote: {
    job_id: "job_ml_remote",
    status: "SOURCING",
    progress: 62,
    candidates_found: 2,
    error_message: null,
    stalled: false,
  },
  job_react_pune: {
    job_id: "job_react_pune",
    status: "QUEUED",
    progress: 0,
    candidates_found: 0,
    error_message: null,
    stalled: false,
  },
};

export function mockSourcingRun(
  jobId: string,
  base: Pick<SourcingStatus, "status"> = { status: "QUEUED" },
): SourcingStatus {
  return {
    job_id: jobId,
    status: base.status,
    progress: 0,
    candidates_found: 0,
    error_message: null,
    stalled: false,
  };
}

export function simulateDelay(ms = 450): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export const mockStatusForProgress = (
  progress: number,
): JobStatus => {
  if (progress <= 0) return "QUEUED";
  if (progress < 25) return "PARSING";
  if (progress < 100) return "SOURCING";
  return "COMPLETE";
};

// Talent Pool skill cards for demo mode. Classified by the same keyword logic
// the backend uses: a profile lands in a card when its text mentions a
// matching keyword.
const CARD_DEFS = [
  {
    id: "card_ai_ml",
    name: "AI / Machine Learning",
    color: "purple",
    keywords: ["ml", "machine learning", "ai", "pytorch", "llm", "transformers"],
  },
  {
    id: "card_security",
    name: "Application Security",
    color: "red",
    keywords: ["security", "sast", "owasp", "threat modeling", "appsec"],
  },
  {
    id: "card_backend",
    name: "Backend Engineering",
    color: "blue",
    keywords: ["backend", "python", "api", "postgresql", "microservices", "go"],
  },
  {
    id: "card_frontend",
    name: "Frontend / UI",
    color: "emerald",
    keywords: ["frontend", "react", "next.js", "typescript", "tailwind"],
  },
  {
    id: "card_cloud",
    name: "Cloud & Infrastructure",
    color: "amber",
    keywords: ["aws", "gcp", "kubernetes", "docker", "terraform"],
  },
  {
    id: "card_devops",
    name: "DevOps / SRE",
    color: "orange",
    keywords: ["devops", "ci/cd", "sre", "observability", "jenkins"],
  },
] as const;

function textOf(c: Candidate): string {
  return `${c.headline} ${c.ai_summary} ${c.full_name} ${c.current_company ?? ""}`.toLowerCase();
}

export function mockConnectionStatus(): ConnectionStatus {
  return {
    checks: {
      openai: { configured: true, ok: true, message: "Connected — local server responding" },
      serper: { configured: true, ok: true, message: "Connected — search API reachable" },
      exa: { configured: true, ok: true, message: "Connected — search API reachable" },
      hunter: { configured: true, ok: true, message: "Connected — plan Free" },
      resend: { configured: false, ok: null, message: "Not configured" },
      apollo: { configured: true, ok: false, message: "Apollo responded HTTP 404" },
      github: { configured: true, ok: true, message: "Connected as mrnaveenksharma-dot" },
      pdl: { configured: false, ok: null, message: "Not configured" },
      coresignal: { configured: false, ok: null, message: "Not configured" },
      zerobounce: { configured: false, ok: null, message: "Not configured" },
      billionverify: { configured: false, ok: null, message: "Not configured" },
      brightdata: { configured: false, ok: null, message: "Not configured" },
      quickemailverify: { configured: true, ok: true, message: "Connected — 64 credits remaining" },
      myemailverifier: { configured: true, ok: false, message: "Key accepted but no credit data returned" },
    },
    generated_at: new Date().toISOString(),
  };
}

export function mockUsageSummary(): UsageSummary {
  return {
    today: new Date().toISOString().slice(0, 10),
    month: new Date().toISOString().slice(0, 7),
    items: [
      { name: "llm:gpt-4o-mini", day_calls: 12, month_calls: 212, day_tokens: 8450, month_tokens: 184320 },
      { name: "llm:text-embedding-3-small", day_calls: 8, month_calls: 96, day_tokens: 3200, month_tokens: 38400 },
      { name: "serper", day_calls: 6, month_calls: 141, day_tokens: 0, month_tokens: 0 },
      { name: "exa", day_calls: 4, month_calls: 88, day_tokens: 0, month_tokens: 0 },
    ],
  };
}

export function mockTalentCards() {
  return CARD_DEFS.map((def) => {
    const candidates = mockCandidates.filter((c) =>
      def.keywords.some((k) => textOf(c).includes(k)),
    );
    return {
      id: def.id,
      name: def.name,
      description: null as string | null,
      keywords: [...def.keywords],
      color: def.color,
      created_at: hoursAgo(24),
      candidate_count: candidates.length,
    };
  });
}
