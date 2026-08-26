import { useEffect, useRef, useState } from "react";
import {
  Award,
  Bell,
  CalendarClock,
  ChevronDown,
  Command,
  LogOut,
  Plus,
  Search,
  Settings,
  StickyNote,
  User,
  UserPlus,
  X,
} from "lucide-react";
import { cn } from "../utils/cn";
import { CANDIDATES, NOTIFICATIONS, stageById } from "../data/mock";
import { Avatar, IconBtn } from "./ui";
import type { ViewId } from "./Sidebar";

const TITLES: Record<ViewId, { title: string; kicker: string }> = {
  dashboard: { title: "Hiring pipeline", kicker: "Northstar Inc. · Summer '26" },
  candidates: { title: "Candidates", kicker: "All applicants across roles" },
  jobs: { title: "Open positions", kicker: "Requisitions & sourcing" },
  interviews: { title: "Interviews", kicker: "This week at a glance" },
  reports: { title: "Reports", kicker: "Hiring analytics" },
  team: { title: "Team", kicker: "The people behind hiring" },
  settings: { title: "Settings", kicker: "Workspace preferences" },
};

export function Topbar({
  view,
  onCreate,
  onOpenCandidate,
}: {
  view: ViewId;
  onCreate: () => void;
  onOpenCandidate: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [userOpen, setUserOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);
  const notifRef = useRef<HTMLDivElement>(null);
  const userRef = useRef<HTMLDivElement>(null);

  const results = query.trim()
    ? CANDIDATES.filter((c) =>
        (c.name + " " + c.role + " " + c.company).toLowerCase().includes(query.toLowerCase())
      ).slice(0, 6)
    : [];

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) setSearchOpen(false);
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false);
      if (userRef.current && !userRef.current.contains(e.target as Node)) setUserOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  return (
    <header className="sticky top-0 z-40 flex h-[64px] shrink-0 items-center gap-4 border-b border-line bg-surface/90 px-7 backdrop-blur-md">
      {/* Context */}
      <div className="hidden min-w-[190px] lg:block">
        <p className="truncate font-serif text-[16.5px] font-medium leading-tight tracking-tight text-ink">
          {TITLES[view].title}
        </p>
        <p className="truncate text-[11px] text-ink-3">{TITLES[view].kicker}</p>
      </div>

      {/* Global search */}
      <div ref={searchRef} className="relative mx-auto w-full max-w-[440px]">
        <div
          className={cn(
            "flex items-center gap-2.5 rounded-[10px] border bg-paper px-3.5 py-2 transition-all duration-150",
            searchOpen
              ? "border-accent bg-white shadow-sm ring-[3px] ring-accent/10"
              : "border-line hover:border-ink-4/60 hover:bg-white"
          )}
        >
          <Search className="h-4 w-4 shrink-0 text-ink-3" />
          <input
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSearchOpen(true);
            }}
            onFocus={() => setSearchOpen(true)}
            placeholder="Search candidates, roles, tags…"
            className="w-full bg-transparent text-[13px] text-ink outline-none placeholder:text-ink-4"
          />
          {query ? (
            <button onClick={() => setQuery("")} className="text-ink-3 hover:text-ink">
              <X className="h-3.5 w-3.5" />
            </button>
          ) : (
            <kbd className="hidden items-center gap-0.5 rounded-md border border-line bg-surface px-1.5 py-0.5 text-[10px] font-medium text-ink-3 md:flex">
              <Command className="h-2.5 w-2.5" />K
            </kbd>
          )}
        </div>

        {/* Search results */}
        {searchOpen && query.trim() && (
          <div className="fade-in absolute left-0 right-0 top-[calc(100%+8px)] overflow-hidden rounded-xl border border-line bg-white shadow-pop">
            {results.length === 0 ? (
              <p className="px-4 py-6 text-center text-[12.5px] text-ink-3">
                No candidates match “{query}”
              </p>
            ) : (
              <>
                <p className="border-b border-line-2 px-4 py-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-4">
                  Candidates
                </p>
                {results.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => {
                      setSearchOpen(false);
                      setQuery("");
                      onOpenCandidate(c.id);
                    }}
                    className="flex w-full items-center gap-3 px-4 py-2.5 text-left transition-colors duration-100 hover:bg-paper"
                  >
                    <Avatar initials={c.initials} color={c.color} size="sm" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[13px] font-medium text-ink">
                        {c.name}
                      </span>
                      <span className="block truncate text-[11px] text-ink-3">
                        {c.role} · {c.company}
                      </span>
                    </span>
                    <span
                      className={cn(
                        "rounded-full border px-2 py-0.5 text-[10px] font-medium",
                        stageById(c.stage).badge
                      )}
                    >
                      {stageById(c.stage).label}
                    </span>
                  </button>
                ))}
              </>
            )}
          </div>
        )}
      </div>

      {/* Right cluster */}
      <div className="ml-auto flex items-center gap-1.5">
        <button
          onClick={onCreate}
          className="hidden items-center gap-2 rounded-[10px] bg-accent px-3.5 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98] sm:flex"
        >
          <Plus className="h-4 w-4" />
          Add candidate
        </button>

        {/* Notifications */}
        <div ref={notifRef} className="relative">
          <IconBtn title="Notifications" onClick={() => setNotifOpen((v) => !v)} active={notifOpen}>
            <Bell className="h-[17px] w-[17px]" />
          </IconBtn>
          <span className="absolute right-[7px] top-[6px] h-2 w-2 rounded-full border-2 border-surface bg-rose-400" />
          {notifOpen && (
            <div className="fade-in absolute right-0 top-[calc(100%+10px)] w-[340px] overflow-hidden rounded-xl border border-line bg-white shadow-pop">
              <div className="flex items-center justify-between border-b border-line-2 px-4 py-3">
                <p className="text-[13px] font-semibold text-ink">Notifications</p>
                <button className="text-[11.5px] font-medium text-accent transition-colors hover:text-accent-2">
                  Mark all read
                </button>
              </div>
              <div className="max-h-[340px] overflow-y-auto">
                {NOTIFICATIONS.map((n) => (
                  <button
                    key={n.id}
                    className="flex w-full gap-3 px-4 py-3 text-left transition-colors duration-100 hover:bg-paper"
                  >
                    <span
                      className={cn(
                        "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
                        n.unread ? "bg-accent-3 text-accent" : "bg-canvas text-ink-3"
                      )}
                    >
                      {n.icon === "user" && <UserPlus className="h-4 w-4" />}
                      {n.icon === "calendar" && <CalendarClock className="h-4 w-4" />}
                      {n.icon === "note" && <StickyNote className="h-4 w-4" />}
                      {n.icon === "award" && <Award className="h-4 w-4" />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2">
                        <span className="truncate text-[12.5px] font-semibold text-ink">
                          {n.title}
                        </span>
                        {n.unread && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />}
                      </span>
                      <span className="block truncate text-[11.5px] text-ink-3">{n.detail}</span>
                      <span className="mt-0.5 block text-[10.5px] text-ink-4">{n.time}</span>
                    </span>
                  </button>
                ))}
              </div>
              <button className="w-full border-t border-line-2 py-2.5 text-center text-[12px] font-medium text-ink-3 transition-colors hover:bg-paper hover:text-ink">
                View all activity
              </button>
            </div>
          )}
        </div>

        {/* User menu */}
        <div ref={userRef} className="relative">
          <button
            onClick={() => setUserOpen((v) => !v)}
            className={cn(
              "flex items-center gap-2.5 rounded-[10px] py-1.5 pl-1.5 pr-2 transition-colors duration-150 hover:bg-canvas",
              userOpen && "bg-canvas"
            )}
          >
            <Avatar initials="OC" color="mauve" size="sm" />
            <span className="hidden text-left leading-tight xl:block">
              <span className="block text-[12px] font-semibold text-ink">Olivia Chen</span>
              <span className="block text-[10px] text-ink-3">Head of Talent</span>
            </span>
            <ChevronDown
              className={cn(
                "h-3.5 w-3.5 text-ink-3 transition-transform duration-200",
                userOpen && "rotate-180"
              )}
            />
          </button>
          {userOpen && (
            <div className="fade-in absolute right-0 top-[calc(100%+10px)] w-[220px] overflow-hidden rounded-xl border border-line bg-white py-1.5 shadow-pop">
              <div className="border-b border-line-2 px-4 py-2.5">
                <p className="text-[12.5px] font-semibold text-ink">olivia@meridian.io</p>
                <p className="text-[10.5px] text-ink-3">Workspace admin</p>
              </div>
              {[
                { icon: User, label: "My profile" },
                { icon: Settings, label: "Preferences" },
              ].map((i) => (
                <button
                  key={i.label}
                  onClick={() => setUserOpen(false)}
                  className="flex w-full items-center gap-2.5 px-4 py-2 text-[12.5px] font-medium text-ink-2 transition-colors hover:bg-paper hover:text-ink"
                >
                  <i.icon className="h-3.5 w-3.5 text-ink-3" />
                  {i.label}
                </button>
              ))}
              <div className="my-1 border-t border-line-2" />
              <button className="flex w-full items-center gap-2.5 px-4 py-2 text-[12.5px] font-medium text-rose-600 transition-colors hover:bg-rose-50">
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
