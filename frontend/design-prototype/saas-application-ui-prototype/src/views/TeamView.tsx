import { Mail, Plus } from "lucide-react";
import { cn } from "../utils/cn";
import { TEAM } from "../data/mock";
import { Avatar, PageTitle } from "../components/ui";

const STATUS_DOT: Record<string, string> = {
  Active: "bg-emerald-500",
  "In meetings": "bg-amber-500",
  Away: "bg-stone-400",
  "In an interview": "bg-sky-500",
};

export function TeamView() {
  return (
    <div className="mx-auto max-w-[1200px] px-7 py-7">
      <PageTitle
        kicker="The people behind hiring"
        title="Team"
        subtitle="8 members across Talent, Engineering and Product"
        actions={
          <button className="flex items-center gap-2 rounded-[10px] bg-accent px-4 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]">
            <Plus className="h-4 w-4" />
            Invite member
          </button>
        }
      />

      <div className="mt-7 grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {TEAM.map((m, i) => (
          <div
            key={m.email}
            style={{ animationDelay: `${i * 40}ms` }}
            className="rise-in group cursor-pointer rounded-xl border border-line bg-surface p-5 shadow-card transition-all duration-200 hover:-translate-y-[3px] hover:border-accent/40 hover:shadow-lift"
          >
            <div className="flex items-start gap-3.5">
              <div className="relative">
                <Avatar initials={m.initials} color={m.color} size="lg" />
                <span
                  className={cn(
                    "absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full ring-2 ring-white",
                    STATUS_DOT[m.status]
                  )}
                />
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[14px] font-semibold text-ink group-hover:text-accent-2 transition-colors">
                  {m.name}
                </p>
                <p className="truncate text-[12px] text-ink-2">{m.role}</p>
                <p className="mt-0.5 truncate text-[11px] text-ink-4">{m.tz}</p>
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between border-t border-line-2 pt-3.5">
              <button className="flex items-center gap-1.5 text-[11.5px] font-medium text-ink-3 transition-colors duration-150 hover:text-accent">
                <Mail className="h-3.5 w-3.5" />
                {m.email}
              </button>
              <span
                className={cn(
                  "rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold",
                  m.status === "Active"
                    ? "bg-emerald-50 text-emerald-700"
                    : m.status === "Away"
                      ? "bg-stone-100 text-stone-500"
                      : "bg-amber-50 text-amber-700"
                )}
              >
                {m.status}
              </span>
            </div>
          </div>
        ))}

        {/* invite tile */}
        <button className="group flex min-h-[160px] flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-ink-4/40 text-center transition-all duration-200 hover:border-accent/50 hover:bg-accent-3/30">
          <span className="flex h-10 w-10 items-center justify-center rounded-full border border-dashed border-ink-4/50 text-ink-3 transition-all duration-200 group-hover:border-accent group-hover:bg-accent group-hover:text-white">
            <Plus className="h-[18px] w-[18px] transition-transform duration-200 group-hover:rotate-90" />
          </span>
          <div>
            <p className="text-[13px] font-semibold text-ink-2 group-hover:text-accent-2 transition-colors">
              Invite a teammate
            </p>
            <p className="mt-0.5 text-[11.5px] text-ink-3">Add recruiters, hiring managers…</p>
          </div>
        </button>
      </div>
    </div>
  );
}
