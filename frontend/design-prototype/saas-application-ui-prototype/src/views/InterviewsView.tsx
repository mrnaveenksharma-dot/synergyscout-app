import { CalendarClock, ChevronRight, MapPin, Video } from "lucide-react";
import { cn } from "../utils/cn";
import { INTERVIEW_AGENDA } from "../data/mock";
import { Avatar, Kicker, PageTitle } from "../components/ui";

export function InterviewsView() {
  return (
    <div className="mx-auto max-w-[1000px] px-7 py-7">
      <PageTitle
        kicker="This week at a glance"
        title="Interviews"
        subtitle="4 rounds scheduled · 2 candidates in active loops"
      />

      {/* today hero */}
      <div className="rise-in relative mt-6 overflow-hidden rounded-2xl border border-accent/20 bg-gradient-to-br from-accent-3 via-surface to-surface p-7 shadow-card">
        <div className="absolute -right-10 -top-16 h-56 w-56 rounded-full bg-accent-4/40 blur-3xl" />
        <Kicker className="mb-2">Next up</Kicker>
        <div className="relative flex flex-wrap items-center gap-5">
          <div className="flex h-14 w-14 flex-col items-center justify-center rounded-xl bg-accent text-white shadow-md">
            <p className="text-[9px] font-bold uppercase tracking-[0.1em] opacity-80">Tue</p>
            <p className="font-serif text-[22px] font-semibold leading-5">10</p>
          </div>
          <div className="min-w-0">
            <h2 className="font-serif text-[20px] font-medium tracking-tight text-ink">
              Sofia Reyes — Panel interview
            </h2>
            <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px] text-ink-2">
              <span className="flex items-center gap-1.5">
                <CalendarClock className="h-3.5 w-3.5 text-ink-3" /> Today, 14:00 – 15:00
              </span>
              <span className="flex items-center gap-1.5">
                <Video className="h-3.5 w-3.5 text-ink-3" /> Google Meet
              </span>
              <span className="flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5 text-ink-3" /> Growth Marketing Lead
              </span>
            </p>
          </div>
          <div className="ml-auto flex items-center gap-3">
            <div className="flex -space-x-1.5">
              <Avatar initials="JO" color="sage" size="sm" ring />
              <Avatar initials="ER" color="sand" size="sm" ring />
            </div>
            <button className="flex items-center gap-1.5 rounded-[10px] bg-accent px-4 py-2 text-[12.5px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]">
              Join room
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* agenda */}
      <div className="mt-7 space-y-6">
        {INTERVIEW_AGENDA.map((day) => (
          <div key={day.day} className="rise-in">
            <div className="mb-3 flex items-baseline gap-2.5">
              <h3 className="font-serif text-[17px] font-medium tracking-tight text-ink">
                {day.day}
              </h3>
              <span className="text-[11.5px] text-ink-3">{day.date}</span>
              <span className="h-px flex-1 bg-line-2" />
            </div>
            <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-card">
              {day.items.map((item, i) => (
                <button
                  key={item.title}
                  className={cn(
                    "group flex w-full items-center gap-4 px-5 py-4 text-left transition-colors duration-100 hover:bg-paper",
                    i > 0 && "border-t border-line-2"
                  )}
                >
                  <span className="w-12 shrink-0 text-[13px] font-semibold tabular-nums text-ink-2">
                    {item.time}
                  </span>
                  <span className="h-8 w-[3px] shrink-0 rounded-full bg-accent-4 transition-colors duration-150 group-hover:bg-accent" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] font-semibold text-ink group-hover:text-accent-2 transition-colors">
                      {item.title}
                    </span>
                    <span className="mt-0.5 block truncate text-[11.5px] text-ink-3">
                      {item.meta}
                    </span>
                  </span>
                  <span className="hidden rounded-full bg-canvas px-2.5 py-1 text-[10.5px] font-semibold text-ink-3 sm:block">
                    {item.meta.includes("Meet") ? "Video" : "In person"}
                  </span>
                  <ChevronRight className="h-4 w-4 shrink-0 text-ink-4 transition-all duration-150 group-hover:translate-x-0.5 group-hover:text-accent" />
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
