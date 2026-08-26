/* ------------------------------------------------------------------ */
/*  Meridian Talent — mock data for the design prototype              */
/* ------------------------------------------------------------------ */

export type StageId = "applied" | "screening" | "interview" | "offer" | "hired";

export interface Stage {
  id: StageId;
  label: string;
  dot: string;
  badge: string;
  hint: string;
}

export const STAGES: Stage[] = [
  {
    id: "applied",
    label: "Applied",
    dot: "bg-stone-400",
    badge: "bg-stone-100 text-stone-600 border-stone-200",
    hint: "New applications awaiting review",
  },
  {
    id: "screening",
    label: "Screening",
    dot: "bg-amber-500",
    badge: "bg-amber-50 text-amber-700 border-amber-200",
    hint: "Phone screens & recruiter reviews",
  },
  {
    id: "interview",
    label: "Interview",
    dot: "bg-sky-500",
    badge: "bg-sky-50 text-sky-700 border-sky-200",
    hint: "In active interview rounds",
  },
  {
    id: "offer",
    label: "Offer",
    dot: "bg-violet-500",
    badge: "bg-violet-50 text-violet-700 border-violet-200",
    hint: "Offers sent, awaiting signature",
  },
  {
    id: "hired",
    label: "Hired",
    dot: "bg-emerald-500",
    badge: "bg-emerald-50 text-emerald-700 border-emerald-200",
    hint: "Signed & onboarding",
  },
];

export const stageById = (id: StageId): Stage =>
  STAGES.find((s) => s.id === id) ?? STAGES[0];

/* ----------------------------- team ------------------------------ */

export interface TeamMember {
  name: string;
  initials: string;
  color: string;
  role: string;
  email: string;
  status: "Active" | "In meetings" | "Away" | "In an interview";
  tz: string;
}

export const AVATAR_COLORS: Record<string, string> = {
  clay: "bg-[#f4e2d4] text-[#9a4b2a]",
  sage: "bg-[#dfe9e1] text-[#2a5a4b]",
  slate: "bg-[#e0e5ec] text-[#3e5370]",
  mauve: "bg-[#eae1ec] text-[#6e4a7b]",
  sand: "bg-[#efe8d4] text-[#8a6a2c]",
  teal: "bg-[#daebe8] text-[#24635b]",
  rose: "bg-[#f2dfe3] text-[#94425b]",
  ochre: "bg-[#f0e3cd] text-[#8a5a24]",
};

export const TEAM: TeamMember[] = [
  { name: "Olivia Chen", initials: "OC", color: "mauve", role: "Head of Talent", email: "olivia@meridian.io", status: "Active", tz: "GMT+1 · London" },
  { name: "Marcus Webb", initials: "MW", color: "slate", role: "Senior Recruiter", email: "marcus@meridian.io", status: "In an interview", tz: "GMT+1 · London" },
  { name: "Elena Rossi", initials: "ER", color: "sand", role: "Recruiting Ops", email: "elena@meridian.io", status: "Active", tz: "CET · Milan" },
  { name: "David Park", initials: "DP", color: "teal", role: "Engineering Manager", email: "david@meridian.io", status: "In meetings", tz: "PST · Seattle" },
  { name: "Sofia Almeida", initials: "SA", color: "clay", role: "Design Director", email: "sofia@meridian.io", status: "Active", tz: "WET · Lisbon" },
  { name: "James O'Connor", initials: "JO", color: "sage", role: "VP Product", email: "james@meridian.io", status: "Away", tz: "GMT · Dublin" },
  { name: "Nina Kowalski", initials: "NK", color: "rose", role: "People Ops", email: "nina@meridian.io", status: "Active", tz: "CET · Warsaw" },
  { name: "Tom Fischer", initials: "TF", color: "ochre", role: "Talent Sourcer", email: "tom@meridian.io", status: "In meetings", tz: "CET · Berlin" },
];

/* --------------------------- candidates -------------------------- */

export interface Note {
  author: string;
  initials: string;
  color: string;
  time: string;
  body: string;
}

export interface ActivityItem {
  icon: "plus" | "mail" | "note" | "stage" | "star" | "calendar";
  text: string;
  time: string;
}

export interface ExperienceItem {
  company: string;
  title: string;
  period: string;
  description: string;
}

export interface InterviewSlot {
  date: string;
  time: string;
  type: string;
  interviewer: string;
  location: string;
}

export interface Candidate {
  id: string;
  name: string;
  initials: string;
  color: string;
  role: string;
  title: string;
  company: string;
  location: string;
  email: string;
  phone: string;
  linkedin: string;
  stage: StageId;
  source: string;
  appliedDaysAgo: number;
  experienceYears: number;
  notice: string;
  salary: string;
  skills: string[];
  interviewers: { name: string; initials: string; color: string }[];
  interviewDate?: string;
  offerAmount?: string;
  score: number;
  summary: string;
  experience: ExperienceItem[];
  education: { school: string; degree: string; period: string };
  notes: Note[];
  activity: ActivityItem[];
  interviews?: InterviewSlot[];
}

export const CANDIDATES: Candidate[] = [
  {
    id: "amelia-hart",
    name: "Amelia Hart",
    initials: "AH",
    color: "clay",
    role: "Senior Product Designer",
    title: "Product Designer",
    company: "Fieldnote",
    location: "Remote · US",
    email: "amelia.hart@example.com",
    phone: "+1 (415) 555-0184",
    linkedin: "linkedin.com/in/ameliahart",
    stage: "applied",
    source: "Referral · Sofia Almeida",
    appliedDaysAgo: 3,
    experienceYears: 7,
    notice: "4 weeks",
    salary: "$135k–$155k",
    skills: ["Figma", "Design systems", "Prototyping", "Motion"],
    interviewers: [
      { name: "Sofia Almeida", initials: "SA", color: "clay" },
      { name: "David Park", initials: "DP", color: "teal" },
    ],
    score: 92,
    summary:
      "Product designer with seven years of experience crafting design systems and end-to-end product flows for collaboration tools. Led the Fieldnote mobile redesign that lifted activation by 31% and built a token-based system used by 40+ engineers and designers.",
    experience: [
      {
        company: "Fieldnote",
        title: "Product Designer",
        period: "2021 — Present",
        description: "Own the design system and core editor experience. Shipped a mobile-first redesign that lifted activation 31% and cut support tickets by 18%.",
      },
      {
        company: "Arc Studio",
        title: "Product Designer",
        period: "2018 — 2021",
        description: "Designed collaboration features for a creative suite used by 2M+ users. Introduced usability testing practice across three squads.",
      },
    ],
    education: { school: "Rhode Island School of Design", degree: "BFA, Graphic Design", period: "2014 — 2018" },
    notes: [
      { author: "Sofia Almeida", initials: "SA", color: "clay", time: "2h ago", body: "Strong portfolio — her Fieldnote editor work is exactly the craft level we need. Booked a screen for Thursday if she replies by EOD." },
      { author: "Tom Fischer", initials: "TF", color: "ochre", time: "1d ago", body: "Referred by Sofia. Came through warm with a short intro note and a Figma link. Zero follow-up needed." },
    ],
    activity: [
      { icon: "plus", text: "Application received via referral", time: "3 days ago" },
      { icon: "note", text: "Sofia Almeida added an internal note", time: "2 days ago" },
      { icon: "star", text: "AI fit score computed — 92%", time: "2 days ago" },
      { icon: "mail", text: "Recruiter screen invitation sent", time: "2 hours ago" },
    ],
  },
  {
    id: "marcus-chen",
    name: "Marcus Chen",
    initials: "MC",
    color: "slate",
    role: "Frontend Engineer",
    title: "Frontend Engineer",
    company: "Lattice",
    location: "Berlin · Hybrid",
    email: "marcus.chen@example.com",
    phone: "+49 170 555 0122",
    linkedin: "linkedin.com/in/marcuschen",
    stage: "screening",
    source: "LinkedIn",
    appliedDaysAgo: 5,
    experienceYears: 5,
    notice: "2 months",
    salary: "$110k–$130k",
    skills: ["React", "TypeScript", "Next.js", "Design systems"],
    interviewers: [{ name: "Marcus Webb", initials: "MW", color: "slate" }],
    score: 86,
    summary:
      "Frontend engineer focused on performance and design engineering. Maintains a component library consumed by eight product teams at Lattice, and writes about React rendering patterns.",
    experience: [
      {
        company: "Lattice",
        title: "Frontend Engineer",
        period: "2021 — Present",
        description: "Maintains the internal component library, drove Core Web Vitals from amber to green across the marketing site.",
      },
      {
        company: "Kite",
        title: "Web Developer",
        period: "2018 — 2021",
        description: "Built customer dashboards and billing flows in React for a fintech startup.",
      },
    ],
    education: { school: "TU Berlin", degree: "BSc, Computer Science", period: "2014 — 2018" },
    notes: [
      { author: "Marcus Webb", initials: "MW", color: "slate", time: "1d ago", body: "Screen went well — articulate on rendering performance and clean component APIs. Moving to take-home." },
    ],
    activity: [
      { icon: "plus", text: "Application received via LinkedIn", time: "5 days ago" },
      { icon: "stage", text: "Moved to Screening", time: "3 days ago" },
      { icon: "calendar", text: "Phone screen completed with Marcus Webb", time: "1 day ago" },
    ],
  },
  {
    id: "sofia-reyes",
    name: "Sofia Reyes",
    initials: "SR",
    color: "mauve",
    role: "Growth Marketing Lead",
    title: "Growth Marketing Manager",
    company: "Osprey",
    location: "Madrid · Hybrid",
    email: "sofia.reyes@example.com",
    phone: "+34 612 555 018",
    linkedin: "linkedin.com/in/sofiareyes",
    stage: "interview",
    source: "Inbound · Careers site",
    appliedDaysAgo: 9,
    experienceYears: 6,
    notice: "6 weeks",
    salary: "$95k–$115k",
    skills: ["SEO", "Paid social", "Lifecycle", "Attribution"],
    interviewers: [
      { name: "James O'Connor", initials: "JO", color: "sage" },
      { name: "Elena Rossi", initials: "ER", color: "sand" },
    ],
    interviewDate: "Thu, 10:30",
    score: 88,
    summary:
      "Growth marketer who scaled Osprey's organic acquisition 3.4x in two years and rebuilt their lifecycle engine. Comfortable across SEO, paid social, and analytics.",
    experience: [
      {
        company: "Osprey",
        title: "Growth Marketing Manager",
        period: "2021 — Present",
        description: "Scaled organic acquisition 3.4x, rebuilt lifecycle flows, and own the growth budget end-to-end.",
      },
      {
        company: "Canopy",
        title: "Performance Marketing Specialist",
        period: "2018 — 2021",
        description: "Ran paid social and search for a B2B SaaS with €2M annual spend.",
      },
    ],
    education: { school: "IE Business School", degree: "MSc, Marketing Management", period: "2016 — 2018" },
    notes: [
      { author: "James O'Connor", initials: "JO", color: "sage", time: "3h ago", body: "Her take-home was the best of this batch — sharp channel mix logic. Panel tomorrow should focus on team leadership." },
      { author: "Elena Rossi", initials: "ER", color: "sand", time: "1d ago", body: "Aligned on salary band. No relocation needed, she's Madrid-based already." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "9 days ago" },
      { icon: "stage", text: "Moved to Screening", time: "7 days ago" },
      { icon: "stage", text: "Moved to Interview", time: "3 days ago" },
      { icon: "calendar", text: "Panel interview scheduled — Thu 10:30", time: "3 hours ago" },
    ],
    interviews: [
      { date: "Thu 12 Jun", time: "10:30", type: "Panel interview", interviewer: "James O'Connor", location: "Google Meet" },
      { date: "Mon 16 Jun", time: "15:00", type: "Hiring manager", interviewer: "Elena Rossi", location: "Office · Room 3" },
    ],
  },
  {
    id: "daniel-okafor",
    name: "Daniel Okafor",
    initials: "DO",
    color: "teal",
    role: "Data Analyst",
    title: "Data Analyst",
    company: "Nimbus Bank",
    location: "Lagos · Remote",
    email: "daniel.okafor@example.com",
    phone: "+234 803 555 010",
    linkedin: "linkedin.com/in/danielokafor",
    stage: "applied",
    source: "Careers site",
    appliedDaysAgo: 1,
    experienceYears: 4,
    notice: "4 weeks",
    salary: "$85k–$100k",
    skills: ["SQL", "Python", "Looker", "dbt"],
    interviewers: [{ name: "Elena Rossi", initials: "ER", color: "sand" }],
    score: 78,
    summary:
      "Analyst with deep SQL and dbt experience in banking. Built the churn model that Nimbus uses weekly to prioritise retention campaigns.",
    experience: [
      {
        company: "Nimbus Bank",
        title: "Data Analyst",
        period: "2021 — Present",
        description: "Owned churn modelling and executive dashboards. Migrated reporting to Looker with a 40% cost saving.",
      },
    ],
    education: { school: "University of Lagos", degree: "BSc, Statistics", period: "2015 — 2019" },
    notes: [
      { author: "Elena Rossi", initials: "ER", color: "sand", time: "5h ago", body: "CV reads strong on SQL depth. Flagging for screen next week." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "1 day ago" },
      { icon: "star", text: "AI fit score computed — 78%", time: "1 day ago" },
    ],
  },
  {
    id: "priya-sharma",
    name: "Priya Sharma",
    initials: "PS",
    color: "rose",
    role: "Product Manager",
    title: "Senior Product Manager",
    company: "Cobalt",
    location: "London · Hybrid",
    email: "priya.sharma@example.com",
    phone: "+44 7700 555 212",
    linkedin: "linkedin.com/in/priyasharma",
    stage: "offer",
    source: "Referral · James O'Connor",
    appliedDaysAgo: 18,
    experienceYears: 8,
    notice: "6 weeks",
    salary: "$120k–$140k",
    skills: ["Roadmaps", "Analytics", "A/B testing", "B2B SaaS"],
    interviewers: [
      { name: "James O'Connor", initials: "JO", color: "sage" },
      { name: "David Park", initials: "DP", color: "teal" },
    ],
    interviewDate: "Offer sent",
    offerAmount: "$132,000 / yr",
    score: 94,
    summary:
      "Senior PM with eight years in B2B SaaS. Led Cobalt's pricing and packaging overhaul, growing ACV 22% in three quarters. References checked, offer drafted.",
    experience: [
      {
        company: "Cobalt",
        title: "Senior Product Manager",
        period: "2020 — Present",
        description: "Own pricing & packaging and the admin experience. Grew ACV 22% in three quarters after a pricing overhaul.",
      },
      {
        company: "Driftline",
        title: "Product Manager",
        period: "2017 — 2020",
        description: "Shipped onboarding revamp that improved week-1 retention by 14 points.",
      },
    ],
    education: { school: "University of Cambridge", degree: "MA, Economics", period: "2013 — 2016" },
    notes: [
      { author: "James O'Connor", initials: "JO", color: "sage", time: "4h ago", body: "Offer signed on Friday's call? She asked for one weekend to review. References came back glowing." },
      { author: "Nina Kowalski", initials: "NK", color: "rose", time: "2d ago", body: "Background check cleared. Visa not required — right to work confirmed." },
    ],
    activity: [
      { icon: "plus", text: "Application received via referral", time: "18 days ago" },
      { icon: "stage", text: "Moved to Interview", time: "12 days ago" },
      { icon: "stage", text: "Moved to Offer", time: "4 days ago" },
      { icon: "mail", text: "Offer letter sent — $132,000 / yr", time: "4 hours ago" },
    ],
    interviews: [
      { date: "Tue 3 Jun", time: "09:00", type: "Hiring manager", interviewer: "James O'Connor", location: "Google Meet" },
      { date: "Fri 6 Jun", time: "11:30", type: "Panel + case", interviewer: "David Park", location: "Office · Room 2" },
    ],
  },
  {
    id: "jonas-weber",
    name: "Jonas Weber",
    initials: "JW",
    color: "sage",
    role: "Backend Engineer",
    title: "Backend Engineer",
    company: "Klipp",
    location: "Munich · Remote",
    email: "jonas.weber@example.com",
    phone: "+49 151 555 0190",
    linkedin: "linkedin.com/in/jonasweber",
    stage: "interview",
    source: "LinkedIn",
    appliedDaysAgo: 7,
    experienceYears: 6,
    notice: "2 months",
    salary: "$115k–$135k",
    skills: ["Go", "Postgres", "Kubernetes", "Event streaming"],
    interviewers: [
      { name: "David Park", initials: "DP", color: "teal" },
      { name: "Marcus Webb", initials: "MW", color: "slate" },
    ],
    interviewDate: "Fri, 14:00",
    score: 84,
    summary:
      "Backend engineer specialising in event-driven systems. Designed the ingestion pipeline at Klipp handling 1.2M events per minute at peak.",
    experience: [
      {
        company: "Klipp",
        title: "Backend Engineer",
        period: "2020 — Present",
        description: "Designed and operated an event ingestion pipeline handling 1.2M events/min. Led the move from monolith to services.",
      },
    ],
    education: { school: "LMU Munich", degree: "MSc, Computer Science", period: "2015 — 2019" },
    notes: [
      { author: "David Park", initials: "DP", color: "teal", time: "6h ago", body: "System design round confirmed — calm under pressure and pragmatic on trade-offs. Final interview Friday." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "7 days ago" },
      { icon: "stage", text: "Moved to Interview", time: "2 days ago" },
      { icon: "calendar", text: "Final interview scheduled — Fri 14:00", time: "6 hours ago" },
    ],
    interviews: [
      { date: "Fri 13 Jun", time: "14:00", type: "Final round", interviewer: "David Park", location: "Google Meet" },
    ],
  },
  {
    id: "elena-petrova",
    name: "Elena Petrova",
    initials: "EP",
    color: "sand",
    role: "UX Researcher",
    title: "UX Researcher",
    company: "Halo Health",
    location: "Amsterdam · Remote",
    email: "elena.petrova@example.com",
    phone: "+31 6 5550 1912",
    linkedin: "linkedin.com/in/elenapetrova",
    stage: "screening",
    source: "Inbound",
    appliedDaysAgo: 6,
    experienceYears: 5,
    notice: "4 weeks",
    salary: "$95k–$110k",
    skills: ["User interviews", "Synthesis", "Surveys", "Usability testing"],
    interviewers: [{ name: "Sofia Almeida", initials: "SA", color: "clay" }],
    score: 81,
    summary:
      "Mixed-methods researcher who built Halo Health's research operations from scratch, including a 1,200-person participant panel.",
    experience: [
      {
        company: "Halo Health",
        title: "UX Researcher",
        period: "2020 — Present",
        description: "Built research ops from scratch — participant panel, templates, and a research repository now used company-wide.",
      },
    ],
    education: { school: "TU Delft", degree: "MSc, Design for Interaction", period: "2016 — 2019" },
    notes: [
      { author: "Sofia Almeida", initials: "SA", color: "clay", time: "1d ago", body: "Screen booked for Tuesday. Ask about how she'd research an internal tool with no direct users yet." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "6 days ago" },
      { icon: "stage", text: "Moved to Screening", time: "4 days ago" },
      { icon: "calendar", text: "Phone screen scheduled — Tue 09:00", time: "1 day ago" },
    ],
  },
  {
    id: "tom-bradley",
    name: "Tom Bradley",
    initials: "TB",
    color: "slate",
    role: "Account Executive",
    title: "Account Executive",
    company: "Vector",
    location: "Austin · Hybrid",
    email: "tom.bradley@example.com",
    phone: "+1 (512) 555-0130",
    linkedin: "linkedin.com/in/tombradley",
    stage: "applied",
    source: "Sourced · Tom Fischer",
    appliedDaysAgo: 2,
    experienceYears: 6,
    notice: "3 weeks",
    salary: "$90k–$110k OTE",
    skills: ["SaaS sales", "MEDDIC", "Forecasting", "Enterprise"],
    interviewers: [{ name: "Tom Fischer", initials: "TF", color: "ochre" }],
    score: 74,
    summary:
      "Enterprise AE consistently over 110% of quota at Vector. Two President's Club trips and a reputation for clean forecasting.",
    experience: [
      {
        company: "Vector",
        title: "Account Executive",
        period: "2021 — Present",
        description: "Enterprise AE, 112% average attainment, President's Club 2023 and 2024.",
      },
    ],
    education: { school: "University of Texas, Austin", degree: "BA, Communications", period: "2014 — 2018" },
    notes: [],
    activity: [
      { icon: "plus", text: "Sourced by Tom Fischer", time: "2 days ago" },
      { icon: "mail", text: "Outreach sequence started", time: "2 days ago" },
    ],
  },
  {
    id: "lila-fontaine",
    name: "Lila Fontaine",
    initials: "LF",
    color: "mauve",
    role: "Content Strategist",
    title: "Content Strategist",
    company: "Papier",
    location: "Paris · Remote",
    email: "lila.fontaine@example.com",
    phone: "+33 6 55 50 19 14",
    linkedin: "linkedin.com/in/lilafontaine",
    stage: "offer",
    source: "Referral · Olivia Chen",
    appliedDaysAgo: 21,
    experienceYears: 7,
    notice: "1 month",
    salary: "$80k–$95k",
    skills: ["Editorial", "SEO", "Brand voice", "Editorial ops"],
    interviewers: [
      { name: "Olivia Chen", initials: "OC", color: "mauve" },
      { name: "Sofia Almeida", initials: "SA", color: "clay" },
    ],
    interviewDate: "Offer sent",
    offerAmount: "$88,000 / yr",
    score: 90,
    summary:
      "Content strategist and editor who grew Papier's organic traffic 5x and built a freelance editorial network of 40+ writers.",
    experience: [
      {
        company: "Papier",
        title: "Content Strategist",
        period: "2019 — Present",
        description: "Grew organic traffic 5x, launched a magazine-grade blog, and built a 40-writer freelance network.",
      },
    ],
    education: { school: "Sorbonne Université", degree: "MA, Comparative Literature", period: "2012 — 2015" },
    notes: [
      { author: "Olivia Chen", initials: "OC", color: "mauve", time: "1d ago", body: "Offer out — she negotiated PTO from 25 to 28 days. Likely signing tomorrow." },
    ],
    activity: [
      { icon: "plus", text: "Application received via referral", time: "21 days ago" },
      { icon: "stage", text: "Moved to Offer", time: "3 days ago" },
      { icon: "mail", text: "Offer letter sent — $88,000 / yr", time: "1 day ago" },
    ],
  },
  {
    id: "kenji-nakamura",
    name: "Kenji Nakamura",
    initials: "KN",
    color: "teal",
    role: "DevOps Engineer",
    title: "DevOps Engineer",
    company: "Sora Cloud",
    location: "Tokyo · Remote",
    email: "kenji.nakamura@example.com",
    phone: "+81 90 5550 1916",
    linkedin: "linkedin.com/in/kenjinakamura",
    stage: "applied",
    source: "LinkedIn",
    appliedDaysAgo: 4,
    experienceYears: 7,
    notice: "2 months",
    salary: "$120k–$145k",
    skills: ["AWS", "Terraform", "CI/CD", "Observability"],
    interviewers: [{ name: "David Park", initials: "DP", color: "teal" }],
    score: 79,
    summary:
      "Platform engineer who standardised Sora Cloud's AWS estate with Terraform and cut deploy times from 45 to 9 minutes.",
    experience: [
      {
        company: "Sora Cloud",
        title: "DevOps Engineer",
        period: "2020 — Present",
        description: "Standardised AWS estate with Terraform, cut deploy times from 45 to 9 minutes, introduced SLOs.",
      },
    ],
    education: { school: "University of Tokyo", degree: "BEng, Information Engineering", period: "2012 — 2016" },
    notes: [],
    activity: [
      { icon: "plus", text: "Application received", time: "4 days ago" },
      { icon: "star", text: "AI fit score computed — 79%", time: "4 days ago" },
    ],
  },
  {
    id: "aisha-bello",
    name: "Aisha Bello",
    initials: "AB",
    color: "clay",
    role: "HR Business Partner",
    title: "HR Business Partner",
    company: "Union Group",
    location: "Cape Town · Hybrid",
    email: "aisha.bello@example.com",
    phone: "+27 82 555 0118",
    linkedin: "linkedin.com/in/aishabello",
    stage: "screening",
    source: "Careers site",
    appliedDaysAgo: 8,
    experienceYears: 6,
    notice: "4 weeks",
    salary: "$75k–$90k",
    skills: ["Employee relations", "HRIS", "Onboarding", "ER coaching"],
    interviewers: [{ name: "Nina Kowalski", initials: "NK", color: "rose" }],
    score: 82,
    summary:
      "HRBP for a 600-person division at Union Group. Partnered through two acquisitions and designed their manager coaching program.",
    experience: [
      {
        company: "Union Group",
        title: "HR Business Partner",
        period: "2020 — Present",
        description: "Partner to a 600-person division through two acquisitions. Designed and run the manager coaching program.",
      },
    ],
    education: { school: "University of Cape Town", degree: "BCom, Organisational Psychology", period: "2013 — 2017" },
    notes: [
      { author: "Nina Kowalski", initials: "NK", color: "rose", time: "2d ago", body: "Screen completed — warm, process-driven, and fluent in change management. Recommend moving forward." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "8 days ago" },
      { icon: "stage", text: "Moved to Screening", time: "6 days ago" },
      { icon: "calendar", text: "Phone screen completed with Nina Kowalski", time: "2 days ago" },
    ],
  },
  {
    id: "noah-kim",
    name: "Noah Kim",
    initials: "NK",
    color: "sage",
    role: "Full-stack Engineer",
    title: "Full-stack Engineer",
    company: "Arcade",
    location: "Seoul · Remote",
    email: "noah.kim@example.com",
    phone: "+82 10 5550 1920",
    linkedin: "linkedin.com/in/noahkim",
    stage: "hired",
    source: "Sourced · Tom Fischer",
    appliedDaysAgo: 26,
    experienceYears: 5,
    notice: "Served",
    salary: "$105k–$125k",
    skills: ["Node.js", "React", "GraphQL", "Postgres"],
    interviewers: [
      { name: "David Park", initials: "DP", color: "teal" },
      { name: "Marcus Webb", initials: "MW", color: "slate" },
    ],
    interviewDate: "Signed",
    offerAmount: "$118,000 / yr",
    score: 89,
    summary:
      "Full-stack engineer hired for the Core team. Built realtime collaboration features at Arcade. Starts September 2nd.",
    experience: [
      {
        company: "Arcade",
        title: "Full-stack Engineer",
        period: "2020 — 2025",
        description: "Built realtime collaboration features used by 500k teams. Led GraphQL federation adoption.",
      },
    ],
    education: { school: "KAIST", degree: "BSc, Computer Science", period: "2015 — 2019" },
    notes: [
      { author: "David Park", initials: "DP", color: "teal", time: "1w ago", body: "Signed! Equipment order sent to IT, onboarding doc shared. Excited to have him on Core." },
    ],
    activity: [
      { icon: "plus", text: "Sourced by Tom Fischer", time: "26 days ago" },
      { icon: "stage", text: "Moved to Offer", time: "9 days ago" },
      { icon: "stage", text: "Moved to Hired", time: "1 week ago" },
      { icon: "calendar", text: "Start date confirmed — Sep 2", time: "1 week ago" },
    ],
  },
  {
    id: "grace-liu",
    name: "Grace Liu",
    initials: "GL",
    color: "rose",
    role: "Recruiting Coordinator",
    title: "Recruiting Coordinator",
    company: "Bloom & Co",
    location: "Toronto · Hybrid",
    email: "grace.liu@example.com",
    phone: "+1 (647) 555-0124",
    linkedin: "linkedin.com/in/graceliu",
    stage: "interview",
    source: "Inbound",
    appliedDaysAgo: 5,
    experienceYears: 3,
    notice: "3 weeks",
    salary: "$65k–$75k",
    skills: ["Scheduling", "Candidate experience", "ATS admin", "Events"],
    interviewers: [
      { name: "Olivia Chen", initials: "OC", color: "mauve" },
      { name: "Elena Rossi", initials: "ER", color: "sand" },
    ],
    interviewDate: "Wed, 16:15",
    score: 76,
    summary:
      "Coordinator at Bloom & Co managing 30+ open roles of scheduling. Known for zero-miss interview logistics and a hospitality-first candidate experience.",
    experience: [
      {
        company: "Bloom & Co",
        title: "Recruiting Coordinator",
        period: "2022 — Present",
        description: "Own scheduling for 30+ open roles. Built the candidate FAQ hub and interview-day logistics playbook.",
      },
    ],
    education: { school: "University of Toronto", degree: "BA, Psychology", period: "2017 — 2021" },
    notes: [
      { author: "Elena Rossi", initials: "ER", color: "sand", time: "1d ago", body: "First round done — organised, fast, and asks great questions. Team interview Wednesday." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "5 days ago" },
      { icon: "stage", text: "Moved to Interview", time: "1 day ago" },
      { icon: "calendar", text: "Team interview scheduled — Wed 16:15", time: "1 day ago" },
    ],
    interviews: [
      { date: "Wed 11 Jun", time: "16:15", type: "Team interview", interviewer: "Olivia Chen", location: "Google Meet" },
    ],
  },
  {
    id: "oliver-bennett",
    name: "Oliver Bennett",
    initials: "OB",
    color: "slate",
    role: "Engineering Manager",
    title: "Engineering Manager",
    company: "Hexa",
    location: "London · Hybrid",
    email: "oliver.bennett@example.com",
    phone: "+44 7700 555 126",
    linkedin: "linkedin.com/in/oliverbennett",
    stage: "applied",
    source: "LinkedIn",
    appliedDaysAgo: 2,
    experienceYears: 10,
    notice: "3 months",
    salary: "$150k–$170k",
    skills: ["Team leadership", "Cloud architecture", "Hiring", "Delivery"],
    interviewers: [{ name: "David Park", initials: "DP", color: "teal" }],
    score: 85,
    summary:
      "Engineering manager leading two squads at Hexa. Doubled team size with zero regrettable attrition in three years of hiring.",
    experience: [
      {
        company: "Hexa",
        title: "Engineering Manager",
        period: "2021 — Present",
        description: "Leads two squads (14 engineers). Doubled team size in three years with zero regrettable attrition.",
      },
      {
        company: "Bramble",
        title: "Staff Engineer → EM",
        period: "2016 — 2021",
        description: "Built and scaled the payments platform before moving into management.",
      },
    ],
    education: { school: "University of Bristol", degree: "MEng, Computer Science", period: "2009 — 2013" },
    notes: [
      { author: "David Park", initials: "DP", color: "teal", time: "4h ago", body: "Strong referral-level profile. Screen him against the EM role even though it's not public yet." },
    ],
    activity: [
      { icon: "plus", text: "Application received", time: "2 days ago" },
      { icon: "star", text: "AI fit score computed — 85%", time: "2 days ago" },
    ],
  },
];

export const getCandidate = (id: string): Candidate | undefined =>
  CANDIDATES.find((c) => c.id === id);

/* ------------------------------ jobs ------------------------------ */

export interface Job {
  id: string;
  title: string;
  dept: string;
  location: string;
  type: string;
  salary: string;
  applicants: number;
  open: boolean;
  daysOpen: number;
  owner: string;
  ownerInitials: string;
  ownerColor: string;
  status: "Active" | "Paused" | "Draft";
}

export const JOBS: Job[] = [
  { id: "j1", title: "Senior Product Designer", dept: "Design", location: "Remote · EMEA", type: "Full-time", salary: "$120k–$150k", applicants: 48, open: true, daysOpen: 21, owner: "Sofia Almeida", ownerInitials: "SA", ownerColor: "clay", status: "Active" },
  { id: "j2", title: "Frontend Engineer", dept: "Engineering", location: "Berlin · Hybrid", type: "Full-time", salary: "$110k–$130k", applicants: 61, open: true, daysOpen: 14, owner: "David Park", ownerInitials: "DP", ownerColor: "teal", status: "Active" },
  { id: "j3", title: "Growth Marketing Lead", dept: "Marketing", location: "Madrid · Hybrid", type: "Full-time", salary: "$95k–$115k", applicants: 37, open: true, daysOpen: 9, owner: "James O'Connor", ownerInitials: "JO", ownerColor: "sage", status: "Active" },
  { id: "j4", title: "Backend Engineer", dept: "Engineering", location: "Munich · Remote", type: "Full-time", salary: "$115k–$135k", applicants: 52, open: true, daysOpen: 7, owner: "David Park", ownerInitials: "DP", ownerColor: "teal", status: "Active" },
  { id: "j5", title: "Data Analyst", dept: "Data", location: "Remote · Worldwide", type: "Contract", salary: "$85k–$100k", applicants: 24, open: false, daysOpen: 12, owner: "Elena Rossi", ownerInitials: "ER", ownerColor: "sand", status: "Paused" },
  { id: "j6", title: "HR Business Partner", dept: "People", location: "Cape Town · Hybrid", type: "Full-time", salary: "$75k–$90k", applicants: 12, open: false, daysOpen: 3, owner: "Nina Kowalski", ownerInitials: "NK", ownerColor: "rose", status: "Draft" },
];

/* -------------------------- notifications ------------------------- */

export interface Notification {
  id: string;
  icon: "user" | "calendar" | "note" | "award";
  title: string;
  detail: string;
  time: string;
  unread: boolean;
}

export const NOTIFICATIONS: Notification[] = [
  { id: "n1", icon: "user", title: "New application — Amelia Hart", detail: "Applied for Senior Product Designer", time: "12 min ago", unread: true },
  { id: "n2", icon: "calendar", title: "Panel interview tomorrow", detail: "Sofia Reyes · 10:30 · Google Meet", time: "1 hr ago", unread: true },
  { id: "n3", icon: "note", title: "Note added on Priya Sharma", detail: "James O'Connor: “Offer signed on Friday's call?”", time: "4 hrs ago", unread: true },
  { id: "n4", icon: "award", title: "Offer accepted 🎉", detail: "Noah Kim signed — start date Sep 2", time: "1 week ago", unread: false },
  { id: "n5", icon: "calendar", title: "Screening completed", detail: "Aisha Bello · Nina Kowalski", time: "2 days ago", unread: false },
];

/* ------------------------------ stats ----------------------------- */

export const KPI = [
  { label: "Active candidates", value: "24", delta: "+6 this week", up: true },
  { label: "Interviews scheduled", value: "8", delta: "4 in the next 48h", up: true },
  { label: "Offers out", value: "2", delta: "1 awaiting signature", up: false },
  { label: "Time to hire", value: "23d", delta: "−4d vs last quarter", up: true },
];

export const REPORT_BARS = [
  { week: "W1", value: 42 },
  { week: "W2", value: 55 },
  { week: "W3", value: 38 },
  { week: "W4", value: 61 },
  { week: "W5", value: 47 },
  { week: "W6", value: 66 },
  { week: "W7", value: 58 },
  { week: "W8", value: 72 },
];

export const FUNNEL = [
  { stage: "Applied", value: 342, pct: 100 },
  { stage: "Screening", value: 128, pct: 37 },
  { stage: "Interview", value: 62, pct: 18 },
  { stage: "Offer", value: 21, pct: 6 },
  { stage: "Hired", value: 18, pct: 5 },
];

export const SOURCES = [
  { name: "LinkedIn", value: 38, color: "bg-[#4b6d8c]" },
  { name: "Referrals", value: 24, color: "bg-[#2a5a4b]" },
  { name: "Careers site", value: 21, color: "bg-[#9a6b3d]" },
  { name: "Sourced", value: 12, color: "bg-[#7a5c86]" },
  { name: "Other", value: 5, color: "bg-[#b0a89a]" },
];

export const INTERVIEW_AGENDA = [
  { day: "Today", date: "Tue 10 Jun", items: [
    { time: "14:00", title: "Sofia Reyes — Panel interview", meta: "James O'Connor · Google Meet", done: false },
    { time: "16:30", title: "Candidate debrief", meta: "Design team · Room 3", done: false },
  ]},
  { day: "Tomorrow", date: "Wed 11 Jun", items: [
    { time: "09:00", title: "Elena Petrova — Phone screen", meta: "Sofia Almeida · Phone", done: false },
    { time: "16:15", title: "Grace Liu — Team interview", meta: "Olivia Chen · Google Meet", done: false },
  ]},
  { day: "Thursday", date: "Thu 12 Jun", items: [
    { time: "10:30", title: "Sofia Reyes — Hiring manager", meta: "Elena Rossi · Office · Room 2", done: false },
    { time: "15:00", title: "Amelia Hart — Recruiter screen", meta: "Marcus Webb · Phone", done: false },
  ]},
  { day: "Friday", date: "Fri 13 Jun", items: [
    { time: "14:00", title: "Jonas Weber — Final round", meta: "David Park · Google Meet", done: false },
  ]},
];
