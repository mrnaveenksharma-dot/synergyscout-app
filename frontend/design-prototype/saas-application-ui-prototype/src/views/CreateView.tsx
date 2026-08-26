import { useRef, useState } from "react";
import {
  ArrowLeft,
  Bold,
  CloudUpload,
  Code2,
  Eraser,
  Image,
  Italic,
  Link2,
  List,
  ListOrdered,
  Minus,
  Plus,
  Quote,
  Save,
  Sparkles,
  Underline,
  Upload,
  UserRound,
  X,
} from "lucide-react";
import { cn } from "../utils/cn";
import { JOBS, STAGES, type StageId } from "../data/mock";
import { Avatar, Field, inputCls, Kicker, Select } from "../components/ui";

/* --------------------------- rich editor --------------------------- */

function RichEditor({ placeholder }: { placeholder: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState<Record<string, boolean>>({});

  const exec = (cmd: string, key: string, val?: string) => {
    document.execCommand(cmd, false, val);
    setActive((a) => ({ ...a, [key]: !a[key] }));
    ref.current?.focus();
  };

  const tools = [
    { key: "bold", icon: Bold, title: "Bold", run: () => exec("bold", "bold") },
    { key: "italic", icon: Italic, title: "Italic", run: () => exec("italic", "italic") },
    { key: "underline", icon: Underline, title: "Underline", run: () => exec("underline", "underline") },
    null,
    { key: "ul", icon: List, title: "Bullet list", run: () => exec("insertUnorderedList", "ul") },
    { key: "ol", icon: ListOrdered, title: "Numbered list", run: () => exec("insertOrderedList", "ol") },
    { key: "quote", icon: Quote, title: "Blockquote", run: () => exec("formatBlock", "quote", "blockquote") },
    null,
    { key: "link", icon: Link2, title: "Insert link", run: () => exec("createLink", "link", "https://") },
    { key: "image", icon: Image, title: "Insert image", run: () => exec("insertImage", "image", "") },
    { key: "code", icon: Code2, title: "Code block", run: () => exec("formatBlock", "code", "pre") },
    null,
    { key: "clear", icon: Eraser, title: "Clear formatting", run: () => exec("removeFormat", "clear") },
  ];

  return (
    <div className="overflow-hidden rounded-[10px] border border-line bg-white transition-all duration-150 focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10">
      {/* toolbar */}
      <div className="flex flex-wrap items-center gap-0.5 border-b border-line-2 bg-paper/70 px-2 py-1.5">
        {tools.map((t, i) =>
          t === null ? (
            <span key={i} className="mx-1 h-4 w-px bg-line" />
          ) : (
            <button
              key={t.key}
              title={t.title}
              onMouseDown={(e) => {
                e.preventDefault();
                t.run();
              }}
              className={cn(
                "flex h-7 w-7 items-center justify-center rounded-md text-ink-3 transition-colors duration-150 hover:bg-white hover:text-ink hover:shadow-sm",
                active[t.key] && "bg-accent-3 text-accent hover:bg-accent-3 hover:text-accent"
              )}
            >
              <t.icon className="h-3.5 w-3.5" />
            </button>
          )
        )}
        <span className="ml-auto hidden items-center gap-1.5 text-[10px] font-medium text-ink-4 sm:flex">
          <Sparkles className="h-3 w-3 text-amber-500" />
          AI assist ready
        </span>
      </div>

      {/* editable area */}
      <div
        ref={ref}
        contentEditable
        data-placeholder={placeholder}
        className="rich-editor min-h-[130px] px-4 py-3.5 text-[13.5px] leading-relaxed text-ink"
      />
      <div className="flex items-center justify-between border-t border-line-2 px-3.5 py-1.5 text-[10px] text-ink-4">
        <span>Markdown supported · ⌘/Ctrl + B to bold</span>
        <span>0 words</span>
      </div>
    </div>
  );
}

/* ---------------------------- drop zones --------------------------- */

function UploadCard({
  title,
  hint,
  icon,
}: {
  title: string;
  hint: string;
  icon: React.ReactNode;
}) {
  const [hover, setHover] = useState(false);
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setHover(true);
      }}
      onDragLeave={() => setHover(false)}
      className={cn(
        "flex cursor-pointer items-center gap-3 rounded-[10px] border border-dashed px-4 py-3.5 transition-all duration-150",
        hover
          ? "border-accent bg-accent-3/60"
          : "border-ink-4/50 bg-paper hover:border-accent/50 hover:bg-accent-3/40"
      )}
    >
      <span
        className={cn(
          "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition-colors duration-150",
          hover ? "bg-accent text-white" : "bg-surface text-ink-3 ring-1 ring-line"
        )}
      >
        {icon}
      </span>
      <div className="min-w-0">
        <p className="text-[12.5px] font-semibold text-ink">{title}</p>
        <p className="truncate text-[11px] text-ink-3">{hint}</p>
      </div>
      <CloudUpload
        className={cn(
          "ml-auto h-4 w-4 shrink-0 transition-colors",
          hover ? "text-accent" : "text-ink-4"
        )}
      />
    </div>
  );
}

/* ------------------------------ view ------------------------------- */

export function CreateView({
  mode,
  onModeChange,
  onCancel,
  onCreated,
}: {
  mode: "candidate" | "job";
  onModeChange: (m: "candidate" | "job") => void;
  onCancel: () => void;
  onCreated: (name: string) => void;
}) {
  const [stage, setStage] = useState<StageId>("applied");
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [tags, setTags] = useState<string[]>(["figma", "design systems"]);
  const [tagInput, setTagInput] = useState("");

  const submit = () => {
    setSaving(true);
    setTimeout(() => {
      setSaving(false);
      onCreated(mode === "candidate" ? name.trim() || "New candidate" : "New position");
    }, 600);
  };

  return (
    <div className="mx-auto max-w-[1180px] px-7 py-6 pb-28">
      {/* header */}
      <div className="rise-in flex items-center gap-3">
        <button
          onClick={onCancel}
          className="group flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3 py-2 text-[12.5px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:text-ink"
        >
          <ArrowLeft className="h-3.5 w-3.5 transition-transform duration-200 group-hover:-translate-x-0.5" />
          Cancel
        </button>
        <span className="hidden text-[12px] text-ink-4 sm:block">/ New record</span>
      </div>

      <div className="mt-5">
        <Kicker className="mb-1">New record</Kicker>
        <div className="flex flex-wrap items-center gap-4">
          <h1 className="font-serif text-[28px] font-medium tracking-tight text-ink">
            {mode === "candidate" ? "Add a candidate" : "Open a new position"}
          </h1>
          {/* mode switch */}
          <div className="flex items-center gap-1 rounded-lg bg-canvas p-1 ring-1 ring-line">
            {(["candidate", "job"] as const).map((m) => (
              <button
                key={m}
                onClick={() => onModeChange(m)}
                className={cn(
                  "flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-[12px] font-semibold capitalize transition-all duration-150",
                  mode === m
                    ? "bg-surface text-ink shadow-sm ring-1 ring-line"
                    : "text-ink-3 hover:text-ink"
                )}
              >
                {m === "candidate" ? (
                  <UserRound className="h-3.5 w-3.5" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                {m}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-7 grid grid-cols-1 gap-6 lg:grid-cols-[1fr_300px]">
        {/* ------------------------- main column ------------------------- */}
        <div className="space-y-6">
          {/* personal / role section */}
          <section className="rounded-xl border border-line bg-surface p-6 shadow-card">
            <div className="mb-5 flex items-center gap-2.5">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent-3 font-serif text-[13px] font-semibold text-accent">
                1
              </span>
              <h2 className="text-[14px] font-semibold text-ink">
                {mode === "candidate" ? "Personal information" : "Position details"}
              </h2>
            </div>

            {mode === "candidate" ? (
              <>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Field label="First name" required>
                    <input
                      className={inputCls}
                      placeholder="Amelia"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                    />
                  </Field>
                  <Field label="Last name" required>
                    <input className={inputCls} placeholder="Hart" />
                  </Field>
                  <Field label="Email address" required>
                    <input className={inputCls} type="email" placeholder="amelia.hart@example.com" />
                  </Field>
                  <Field label="Phone number">
                    <input className={inputCls} placeholder="+1 (415) 555-0184" />
                  </Field>
                  <Field label="Location">
                    <input className={inputCls} placeholder="Remote · US" />
                  </Field>
                  <Field label="LinkedIn profile">
                    <div className="relative">
                      <Link2 className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-4" />
                      <input className={cn(inputCls, "pl-8")} placeholder="linkedin.com/in/…" />
                    </div>
                  </Field>
                </div>
                <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Field label="Current role">
                    <input className={inputCls} placeholder="Product Designer" />
                  </Field>
                  <Field label="Current company">
                    <input className={inputCls} placeholder="Fieldnote" />
                  </Field>
                </div>
              </>
            ) : (
              <>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <Field label="Position title" required className="sm:col-span-2">
                    <input className={inputCls} placeholder="e.g. Senior Product Designer" />
                  </Field>
                  <Field label="Department" required>
                    <Select
                      placeholder="Select department…"
                      options={[
                        { value: "design", label: "Design" },
                        { value: "engineering", label: "Engineering" },
                        { value: "marketing", label: "Marketing" },
                        { value: "people", label: "People" },
                        { value: "data", label: "Data" },
                      ]}
                    />
                  </Field>
                  <Field label="Employment type">
                    <Select
                      placeholder="Select type…"
                      options={[
                        { value: "ft", label: "Full-time" },
                        { value: "pt", label: "Part-time" },
                        { value: "ct", label: "Contract" },
                        { value: "in", label: "Internship" },
                      ]}
                    />
                  </Field>
                  <Field label="Location">
                    <input className={inputCls} placeholder="Remote · EMEA" />
                  </Field>
                  <Field label="Salary band">
                    <input className={inputCls} placeholder="$120k – $150k" />
                  </Field>
                </div>
              </>
            )}
          </section>

          {/* position / source section */}
          <section className="rounded-xl border border-line bg-surface p-6 shadow-card">
            <div className="mb-5 flex items-center gap-2.5">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent-3 font-serif text-[13px] font-semibold text-accent">
                2
              </span>
              <h2 className="text-[14px] font-semibold text-ink">
                {mode === "candidate" ? "Application" : "Hiring details"}
              </h2>
            </div>

            {mode === "candidate" ? (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field label="Position applied for" required>
                  <Select
                    placeholder="Select a position…"
                    options={JOBS.filter((j) => j.status !== "Draft").map((j) => ({
                      value: j.id,
                      label: `${j.title} — ${j.dept}`,
                    }))}
                  />
                </Field>
                <Field label="Source" required>
                  <Select
                    placeholder="How did they find us?"
                    options={[
                      { value: "linkedin", label: "LinkedIn" },
                      { value: "referral", label: "Referral" },
                      { value: "careers", label: "Careers site" },
                      { value: "sourced", label: "Sourced by team" },
                      { value: "other", label: "Other" },
                    ]}
                  />
                </Field>
                <Field label="Expected salary">
                  <input className={inputCls} placeholder="$135k – $155k" />
                </Field>
                <Field label="Notice period">
                  <Select
                    placeholder="Select notice…"
                    options={[
                      { value: "0", label: "Immediately available" },
                      { value: "2", label: "2 weeks" },
                      { value: "4", label: "4 weeks" },
                      { value: "8", label: "2 months" },
                      { value: "12", label: "3+ months" },
                    ]}
                  />
                </Field>
                <Field label="Skills & tags" className="sm:col-span-2">
                  <div className="flex min-h-[42px] flex-wrap items-center gap-1.5 rounded-[10px] border border-line bg-white px-2 py-1.5 transition-all duration-150 focus-within:border-accent focus-within:ring-[3px] focus-within:ring-accent/10">
                    {tags.map((t) => (
                      <span
                        key={t}
                        className="flex items-center gap-1 rounded-md bg-accent-3 px-2 py-1 text-[11.5px] font-medium text-accent"
                      >
                        {t}
                        <button
                          onClick={() => setTags(tags.filter((x) => x !== t))}
                          className="text-accent/60 transition-colors hover:text-accent"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                    <input
                      value={tagInput}
                      onChange={(e) => setTagInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && tagInput.trim()) {
                          e.preventDefault();
                          setTags([...tags, tagInput.trim().toLowerCase()]);
                          setTagInput("");
                        }
                      }}
                      placeholder={tags.length ? "Add skill…" : "Type skills and press Enter"}
                      className="min-w-[120px] flex-1 bg-transparent px-1 py-1 text-[12.5px] outline-none placeholder:text-ink-4"
                    />
                  </div>
                </Field>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field label="Hiring manager">
                  <Select
                    placeholder="Assign someone…"
                    options={[
                      { value: "oc", label: "Olivia Chen" },
                      { value: "dp", label: "David Park" },
                      { value: "jo", label: "James O'Connor" },
                    ]}
                  />
                </Field>
                <Field label="Target hire date">
                  <input className={inputCls} type="text" placeholder="Sep 2026" />
                </Field>
                <Field label="Openings">
                  <input className={inputCls} type="number" placeholder="1" />
                </Field>
                <Field label="Priority">
                  <Select
                    placeholder="Select priority…"
                    options={[
                      { value: "high", label: "High — hire this quarter" },
                      { value: "med", label: "Medium — next quarter" },
                      { value: "low", label: "Low — pipeline building" },
                    ]}
                  />
                </Field>
              </div>
            )}
          </section>

          {/* rich text */}
          <section className="rounded-xl border border-line bg-surface p-6 shadow-card">
            <div className="mb-5 flex items-center gap-2.5">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-accent-3 font-serif text-[13px] font-semibold text-accent">
                3
              </span>
              <h2 className="text-[14px] font-semibold text-ink">
                {mode === "candidate" ? "Initial notes" : "Job description"}
              </h2>
              <span className="ml-auto rounded-full bg-canvas px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-3">
                Optional
              </span>
            </div>
            <RichEditor
              placeholder={
                mode === "candidate"
                  ? "Capture first impressions — why are they interesting? What should the team ask about?"
                  : "Write the job description — responsibilities, requirements, and what makes this role special…"
              }
            />
          </section>
        </div>

        {/* ------------------------- side column ------------------------- */}
        <div className="space-y-4 lg:sticky lg:top-6 lg:self-start">
          {/* avatar / brand */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-card">
            {mode === "candidate" ? (
              <>
                <div className="flex items-center gap-4">
                  <button className="group relative">
                    <Avatar initials={name ? name[0].toUpperCase() : "·"} color="clay" size="xl" />
                    <span className="absolute -bottom-1 -right-1 flex h-6 w-6 items-center justify-center rounded-full bg-accent text-white ring-2 ring-surface transition-transform duration-150 group-hover:scale-110">
                      <Plus className="h-3 w-3" />
                    </span>
                  </button>
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
                      Profile photo
                    </p>
                    <p className="mt-1 text-[12px] leading-relaxed text-ink-3">
                      Auto-import from
                      <br />
                      LinkedIn or email.
                    </p>
                  </div>
                </div>
                <div className="my-4 h-px bg-line-2" />
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
                  Resume
                </p>
                <UploadCard
                  title="Drop resume here"
                  hint="PDF, DOCX · up to 10 MB"
                  icon={<Upload className="h-4 w-4" />}
                />
                <p className="mt-3 text-center text-[11px] text-ink-3">
                  Parsed by Meridian AI into a structured profile
                </p>
              </>
            ) : (
              <>
                <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
                  Brand assets
                </p>
                <div className="mt-3 space-y-2">
                  <UploadCard
                    title="Job header image"
                    hint="PNG or JPG · 1600 × 900"
                    icon={<Image className="h-4 w-4" />}
                  />
                  <UploadCard
                    title="Hiring brief (internal)"
                    hint="PDF · optional"
                    icon={<Upload className="h-4 w-4" />}
                  />
                </div>
              </>
            )}
          </div>

          {/* stage selector */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-card">
            <p className="mb-3 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
              {mode === "candidate" ? "Starting stage" : "Publish status"}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {(mode === "candidate" ? STAGES.slice(0, 4) : [
                { id: "active", label: "Active", dot: "bg-emerald-500" },
                { id: "draft", label: "Draft", dot: "bg-stone-400" },
                { id: "paused", label: "Paused", dot: "bg-amber-500" },
              ]).map((s) => {
                const activeStage = mode === "candidate" ? stage === (s.id as StageId) : s.id === "active";
                return (
                  <button
                    key={s.id}
                    onClick={() => mode === "candidate" && setStage(s.id as StageId)}
                    className={cn(
                      "flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11.5px] font-semibold transition-all duration-150",
                      activeStage
                        ? "border-accent bg-accent text-white shadow-sm"
                        : "border-line bg-white text-ink-2 hover:border-ink-4/60 hover:bg-canvas"
                    )}
                  >
                    <span className={cn("h-1.5 w-1.5 rounded-full", activeStage ? "bg-white" : s.dot)} />
                    {s.label}
                  </button>
                );
              })}
            </div>
            <p className="mt-3 text-[11px] leading-relaxed text-ink-3">
              {mode === "candidate"
                ? "You can move them across stages any time from the pipeline."
                : "Drafts are only visible to your team."}
            </p>
          </div>

          {/* checklist */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-card">
            <p className="mb-3 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
              Completion
            </p>
            <ul className="space-y-2.5">
              {[
                { label: mode === "candidate" ? "Personal information" : "Position details", done: mode === "job" },
                { label: mode === "candidate" ? "Application & source" : "Hiring details", done: false },
                { label: mode === "candidate" ? "Resume attached" : "Description written", done: false },
              ].map((c) => (
                <li key={c.label} className="flex items-center gap-2.5 text-[12px]">
                  <span
                    className={cn(
                      "flex h-[18px] w-[18px] items-center justify-center rounded-full border text-[9px] font-bold",
                      c.done
                        ? "border-accent bg-accent text-white"
                        : "border-line bg-white text-transparent"
                    )}
                  >
                    ✓
                  </span>
                  <span className={c.done ? "text-ink-3 line-through" : "text-ink-2"}>{c.label}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {/* ------------------------- action bar ------------------------- */}
      <div className="fixed bottom-0 left-[248px] right-0 z-30 border-t border-line bg-surface/95 px-7 py-4 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1180px] items-center justify-between gap-4">
          <p className="hidden text-[12px] text-ink-3 md:block">
            Autosaved just now <span className="text-emerald-500">●</span>
          </p>
          <div className="ml-auto flex items-center gap-2.5">
            <button
              onClick={onCancel}
              className="rounded-[10px] px-4 py-2.5 text-[13px] font-semibold text-ink-2 transition-colors duration-150 hover:bg-canvas hover:text-ink"
            >
              Cancel
            </button>
            <button className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-4 py-2.5 text-[13px] font-semibold text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas">
              <Save className="h-3.5 w-3.5" />
              Save draft
            </button>
            <button
              onClick={submit}
              disabled={saving}
              className={cn(
                "flex items-center gap-2 rounded-[10px] px-5 py-2.5 text-[13px] font-semibold text-white shadow-sm transition-all duration-150 active:scale-[0.98]",
                saving ? "bg-accent-4 text-accent" : "bg-accent hover:bg-accent-2 hover:shadow-md"
              )}
            >
              {saving ? (
                <>
                  <Minus className="h-3.5 w-3.5 animate-spin" />
                  Creating…
                </>
              ) : mode === "candidate" ? (
                <>
                  <UserRound className="h-3.5 w-3.5" />
                  Create candidate
                </>
              ) : (
                <>
                  <Sparkles className="h-3.5 w-3.5" />
                  Publish position
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
