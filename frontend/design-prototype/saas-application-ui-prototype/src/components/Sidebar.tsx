import {
  BarChart3,
  Briefcase,
  CalendarDays,
  HeartHandshake,
  LayoutDashboard,
  LifeBuoy,
  Plus,
  Settings,
  Sparkles,
  Users,
} from "lucide-react";
import { cn } from "../utils/cn";
import { Avatar } from "./ui";

export type ViewId =
  | "dashboard"
  | "candidates"
  | "jobs"
  | "interviews"
  | "reports"
  | "team"
  | "settings";

interface NavItem {
  id: ViewId;
  label: string;
  icon: React.ElementType;
  badge?: string;
}

const NAV: { section: string; items: NavItem[] }[] = [
  {
    section: "Overview",
    items: [
      { id: "dashboard", label: "Pipeline", icon: LayoutDashboard },
      { id: "reports", label: "Reports", icon: BarChart3 },
    ],
  },
  {
    section: "Talent",
    items: [
      { id: "candidates", label: "Candidates", icon: Users, badge: "14" },
      { id: "jobs", label: "Jobs", icon: Briefcase, badge: "6" },
      { id: "interviews", label: "Interviews", icon: CalendarDays, badge: "4" },
    ],
  },
  {
    section: "Organisation",
    items: [
      { id: "team", label: "Team", icon: HeartHandshake },
      { id: "settings", label: "Settings", icon: Settings },
    ],
  },
];

export function Sidebar({
  view,
  onNavigate,
  onCreate,
}: {
  view: ViewId;
  onNavigate: (v: ViewId) => void;
  onCreate: () => void;
}) {
  return (
    <aside className="flex h-full w-[248px] shrink-0 flex-col border-r border-line bg-surface">
      {/* Brand */}
      <div className="flex items-center gap-3 px-5 pb-5 pt-6">
        <div className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-accent font-serif text-lg font-semibold text-white shadow-sm">
          M
        </div>
        <div className="leading-tight">
          <p className="font-serif text-[17px] font-semibold tracking-tight text-ink">
            Meridian
          </p>
          <p className="text-[10.5px] font-medium uppercase tracking-[0.14em] text-ink-3">
            Talent workspace
          </p>
        </div>
      </div>

      {/* Workspace switcher */}
      <div className="mx-4 mb-5 flex cursor-pointer items-center justify-between rounded-[10px] border border-line bg-paper px-3 py-2.5 transition-colors duration-150 hover:border-ink-4/60 hover:bg-canvas">
        <div className="flex items-center gap-2.5">
          <div className="flex h-6 w-6 items-center justify-center rounded-md bg-accent-3 text-[10px] font-bold text-accent">
            NA
          </div>
          <div className="leading-tight">
            <p className="text-[12.5px] font-semibold text-ink">Northstar Inc.</p>
            <p className="text-[10.5px] text-ink-3">Pro workspace</p>
          </div>
        </div>
        <Sparkles className="h-3.5 w-3.5 text-ink-3" />
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3">
        {NAV.map((group) => (
          <div key={group.section} className="mb-6">
            <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-4">
              {group.section}
            </p>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active = view === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => onNavigate(item.id)}
                    className={cn(
                      "group relative flex w-full items-center gap-3 rounded-[10px] px-3 py-[9px] text-[13px] font-medium transition-all duration-150",
                      active
                        ? "bg-accent-3 text-accent"
                        : "text-ink-2 hover:bg-canvas hover:text-ink"
                    )}
                  >
                    {active && (
                      <span className="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-accent" />
                    )}
                    <item.icon
                      className={cn(
                        "h-[17px] w-[17px] transition-colors",
                        active ? "text-accent" : "text-ink-3 group-hover:text-ink-2"
                      )}
                    />
                    <span className="flex-1 text-left">{item.label}</span>
                    {item.badge && (
                      <span
                        className={cn(
                          "rounded-full px-1.5 py-0.5 text-[10px] font-semibold leading-3",
                          active ? "bg-accent-4 text-accent" : "bg-canvas text-ink-3 group-hover:bg-stone-200/70"
                        )}
                      >
                        {item.badge}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* New candidate quick action */}
      <div className="px-4 pb-3">
        <button
          onClick={onCreate}
          className="group flex w-full items-center justify-center gap-2 rounded-[10px] bg-accent px-4 py-2.5 text-[13px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]"
        >
          <Plus className="h-4 w-4 transition-transform duration-200 group-hover:rotate-90" />
          Add candidate
        </button>
      </div>

      {/* Help + user */}
      <div className="border-t border-line-2 px-4 py-3">
        <button className="mb-2 flex w-full items-center gap-2.5 rounded-[10px] px-2.5 py-2 text-[12.5px] font-medium text-ink-2 transition-colors duration-150 hover:bg-canvas hover:text-ink">
          <LifeBuoy className="h-4 w-4 text-ink-3" />
          Help & documentation
        </button>
        <div className="flex cursor-pointer items-center gap-2.5 rounded-[10px] px-2.5 py-2 transition-colors duration-150 hover:bg-canvas">
          <Avatar initials="OC" color="mauve" size="sm" />
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate text-[12.5px] font-semibold text-ink">Olivia Chen</p>
            <p className="truncate text-[10.5px] text-ink-3">Head of Talent</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
