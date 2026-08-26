import { ChevronDown } from "lucide-react";
import { cn } from "../utils/cn";
import { AVATAR_COLORS, stageById, type StageId } from "../data/mock";

/* ------------------------------ avatar ---------------------------- */

export function Avatar({
  initials,
  color,
  size = "md",
  ring = false,
}: {
  initials: string;
  color: string;
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  ring?: boolean;
}) {
  const sizes = {
    xs: "h-6 w-6 text-[9px]",
    sm: "h-8 w-8 text-[11px]",
    md: "h-10 w-10 text-xs",
    lg: "h-12 w-12 text-sm",
    xl: "h-16 w-16 text-lg",
  };
  return (
    <div
      className={cn(
        "flex shrink-0 items-center justify-center rounded-full font-semibold tracking-wide select-none",
        AVATAR_COLORS[color] ?? AVATAR_COLORS.sage,
        sizes[size],
        ring && "ring-2 ring-white"
      )}
    >
      {initials}
    </div>
  );
}

export function AvatarStack({
  people,
  max = 3,
  size = "xs",
}: {
  people: { initials: string; color: string }[];
  max?: number;
  size?: "xs" | "sm";
}) {
  const shown = people.slice(0, max);
  const extra = people.length - shown.length;
  return (
    <div className="flex items-center -space-x-1.5">
      {shown.map((p) => (
        <Avatar key={p.initials} initials={p.initials} color={p.color} size={size} ring />
      ))}
      {extra > 0 && (
        <div
          className={cn(
            "flex items-center justify-center rounded-full bg-stone-200 font-semibold text-stone-600 ring-2 ring-white",
            size === "xs" ? "h-6 w-6 text-[9px]" : "h-8 w-8 text-[11px]"
          )}
        >
          +{extra}
        </div>
      )}
    </div>
  );
}

/* ------------------------------ badge ----------------------------- */

export function StageBadge({ stage, className }: { stage: StageId; className?: string }) {
  const s = stageById(stage);
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
        s.badge,
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", s.dot)} />
      {s.label}
    </span>
  );
}

export function Pill({
  children,
  tone = "neutral",
  className,
}: {
  children: React.ReactNode;
  tone?: "neutral" | "accent" | "amber" | "sky" | "rose";
  className?: string;
}) {
  const tones = {
    neutral: "bg-stone-100 text-stone-600 hover:bg-stone-200/70",
    accent: "bg-accent-3 text-accent hover:bg-accent-4",
    amber: "bg-amber-50 text-amber-700 hover:bg-amber-100",
    sky: "bg-sky-50 text-sky-700 hover:bg-sky-100",
    rose: "bg-rose-50 text-rose-700 hover:bg-rose-100",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors duration-150",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

/* ------------------------------ kicker ---------------------------- */

export function Kicker({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <p className={cn("font-serif text-[13px] italic text-ink-3", className)}>{children}</p>
  );
}

export function PageTitle({
  kicker,
  title,
  subtitle,
  actions,
}: {
  kicker?: string;
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="rise-in flex flex-wrap items-end justify-between gap-4">
      <div>
        {kicker && <Kicker className="mb-1">{kicker}</Kicker>}
        <h1 className="font-serif text-[28px] font-medium leading-tight tracking-tight text-ink">
          {title}
        </h1>
        {subtitle && <p className="mt-1.5 text-[13.5px] text-ink-2">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2.5">{actions}</div>}
    </div>
  );
}

/* ---------------------------- form bits --------------------------- */

export function Field({
  label,
  hint,
  required,
  children,
  className,
}: {
  label: string;
  hint?: string;
  required?: boolean;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("block", className)}>
      <span className="mb-1.5 flex items-baseline gap-1 text-[12.5px] font-medium text-ink-2">
        {label}
        {required && <span className="text-rose-500">*</span>}
      </span>
      {children}
      {hint && <span className="mt-1.5 block text-[11.5px] text-ink-3">{hint}</span>}
    </label>
  );
}

export const inputCls =
  "w-full rounded-[10px] border border-line bg-white px-3.5 py-2.5 text-[13.5px] text-ink placeholder:text-ink-4 shadow-[0_1px_2px_rgba(34,30,25,0.03)] outline-none transition-all duration-150 hover:border-ink-4/60 focus:border-accent focus:ring-[3px] focus:ring-accent/10";

export function Select({
  options,
  value,
  placeholder,
  onChange,
}: {
  options: { value: string; label: string; meta?: string }[];
  value?: string;
  placeholder?: string;
  onChange?: (v: string) => void;
}) {
  return (
    <div className="relative">
      <select
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        className={cn(inputCls, "appearance-none pr-9", !value && "text-ink-4")}
        defaultValue={value ?? ""}
      >
        {placeholder && <option value="">{placeholder}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value} className="text-ink">
            {o.label}
          </option>
        ))}
      </select>
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" />
    </div>
  );
}

export function Chip({
  active,
  onClick,
  children,
  count,
}: {
  active?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
  count?: number;
}) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[12px] font-medium transition-all duration-150",
        active
          ? "border-accent bg-accent text-white shadow-sm hover:bg-accent-2"
          : "border-line bg-white text-ink-2 hover:border-ink-4/70 hover:bg-canvas hover:text-ink"
      )}
    >
      {children}
      {count !== undefined && (
        <span
          className={cn(
            "rounded-full px-1.5 text-[10.5px] leading-4",
            active ? "bg-white/20" : "bg-stone-100 text-ink-3"
          )}
        >
          {count}
        </span>
      )}
    </button>
  );
}

export function Toggle({ on = true }: { on?: boolean }) {
  return (
    <span
      className={cn(
        "relative inline-flex h-[22px] w-[38px] cursor-pointer items-center rounded-full transition-colors duration-200",
        on ? "bg-accent" : "bg-stone-200"
      )}
    >
      <span
        className={cn(
          "inline-block h-[16px] w-[16px] rounded-full bg-white shadow-sm transition-transform duration-200",
          on ? "translate-x-[19px]" : "translate-x-[3px]"
        )}
      />
    </span>
  );
}

/* --------------------------- icon button -------------------------- */

export function IconBtn({
  children,
  title,
  onClick,
  active,
  className,
}: {
  children: React.ReactNode;
  title?: string;
  onClick?: () => void;
  active?: boolean;
  className?: string;
}) {
  return (
    <button
      title={title}
      onClick={onClick}
      className={cn(
        "flex h-8 w-8 items-center justify-center rounded-lg text-ink-3 transition-colors duration-150 hover:bg-canvas hover:text-ink",
        active && "bg-accent-3 text-accent hover:bg-accent-3 hover:text-accent",
        className
      )}
    >
      {children}
    </button>
  );
}
