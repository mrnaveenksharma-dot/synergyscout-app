import { CalendarRange, Download, TrendingUp } from "lucide-react";
import { cn } from "../utils/cn";
import { FUNNEL, REPORT_BARS, SOURCES } from "../data/mock";
import { Kicker, PageTitle } from "../components/ui";

export function ReportsView() {
  const maxBar = Math.max(...REPORT_BARS.map((b) => b.value));

  return (
    <div className="mx-auto max-w-[1400px] px-7 py-7">
      <PageTitle
        kicker="Hiring analytics · last 90 days"
        title="Reports"
        subtitle="How the pipeline is performing across Northstar Inc."
        actions={
          <>
            <button className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3.5 py-2 text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink">
              <CalendarRange className="h-3.5 w-3.5" />
              Last 90 days
            </button>
            <button className="flex items-center gap-2 rounded-[10px] border border-line bg-surface px-3.5 py-2 text-[12px] font-medium text-ink-2 shadow-card transition-all duration-150 hover:border-ink-4/60 hover:bg-canvas hover:text-ink">
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </button>
          </>
        }
      />

      {/* big numbers */}
      <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: "Total applicants", value: "342", delta: "+18% vs last quarter" },
          { label: "Interview rate", value: "18%", delta: "+3 pts" },
          { label: "Offer acceptance", value: "84%", delta: "+6 pts" },
          { label: "Hires this year", value: "18", delta: "11 of 12 joined on time" },
        ].map((s) => (
          <div
            key={s.label}
            className="group cursor-pointer rounded-xl border border-line bg-surface p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-ink-4/50 hover:shadow-lift"
          >
            <Kicker className="text-[12px]">{s.label}</Kicker>
            <p className="mt-2 font-serif text-[32px] font-medium leading-none tracking-tight text-ink">
              {s.value}
            </p>
            <p className="mt-2.5 flex items-center gap-1 text-[11px] font-medium text-emerald-600">
              <TrendingUp className="h-3 w-3" />
              {s.delta}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1.4fr_1fr]">
        {/* applications chart */}
        <div className="rounded-xl border border-line bg-surface p-6 shadow-card">
          <div className="mb-1 flex items-start justify-between">
            <div>
              <Kicker>Applications per week</Kicker>
              <h3 className="mt-1 font-serif text-[19px] font-medium tracking-tight text-ink">
                Inbound volume
              </h3>
            </div>
            <span className="rounded-full bg-accent-3 px-2.5 py-1 text-[11px] font-semibold text-accent">
              72 this week
            </span>
          </div>
          <div className="mt-6 flex h-[190px] items-end gap-3">
            {REPORT_BARS.map((b, i) => (
              <div key={b.week} className="group flex flex-1 flex-col items-center gap-2">
                <span className="text-[10px] font-semibold text-ink-2 opacity-0 transition-opacity duration-150 group-hover:opacity-100">
                  {b.value}
                </span>
                <div
                  className={cn(
                    "w-full rounded-t-md transition-all duration-300",
                    i === REPORT_BARS.length - 1
                      ? "bg-accent shadow-md"
                      : "bg-accent-4 group-hover:bg-accent/70"
                  )}
                  style={{ height: `${(b.value / maxBar) * 150}px` }}
                />
                <span className="text-[10px] font-medium text-ink-4">{b.week}</span>
              </div>
            ))}
          </div>
        </div>

        {/* funnel */}
        <div className="rounded-xl border border-line bg-surface p-6 shadow-card">
          <Kicker>Conversion funnel</Kicker>
          <h3 className="mt-1 font-serif text-[19px] font-medium tracking-tight text-ink">
            Stage progression
          </h3>
          <div className="mt-6 space-y-4">
            {FUNNEL.map((f) => (
              <div key={f.stage} className="group cursor-default">
                <div className="mb-1.5 flex items-baseline justify-between text-[11.5px]">
                  <span className="font-medium text-ink-2">{f.stage}</span>
                  <span className="tabular-nums text-ink-3">
                    <span className="font-semibold text-ink">{f.value}</span> · {f.pct}%
                  </span>
                </div>
                <div className="h-[22px] overflow-hidden rounded-md bg-canvas">
                  <div
                    className={cn(
                      "flex h-full items-center rounded-md pl-2.5 text-[9.5px] font-bold text-white transition-all duration-500 group-hover:brightness-110",
                      f.stage === "Hired" ? "bg-emerald-600" : "bg-accent"
                    )}
                    style={{ width: `${f.pct}%` }}
                  >
                    {f.value}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* sources */}
      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-[1fr_1.4fr]">
        <div className="rounded-xl border border-line bg-surface p-6 shadow-card">
          <Kicker>Where candidates come from</Kicker>
          <h3 className="mt-1 font-serif text-[19px] font-medium tracking-tight text-ink">
            Sources
          </h3>
          <div className="mt-6 space-y-4">
            {SOURCES.map((s) => (
              <div key={s.name} className="group flex items-center gap-3">
                <p className="w-24 shrink-0 text-[12px] font-medium text-ink-2">{s.name}</p>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-canvas">
                  <div
                    className={cn(
                      "h-full rounded-full transition-all duration-500 group-hover:brightness-110",
                      s.color
                    )}
                    style={{ width: `${(s.value / 40) * 100}%` }}
                  />
                </div>
                <p className="w-10 text-right text-[12px] font-semibold tabular-nums text-ink-2">
                  {s.value}%
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* insight card */}
        <div className="relative overflow-hidden rounded-xl border border-line bg-surface p-6 shadow-card">
          <div className="absolute -bottom-16 -right-10 h-56 w-56 rounded-full bg-accent-3/60 blur-3xl" />
          <Kicker className="relative">Insight of the month</Kicker>
          <h3 className="relative mt-1 font-serif text-[19px] font-medium tracking-tight text-ink">
            Referrals convert 2.1× better
          </h3>
          <p className="relative mt-3 max-w-md text-[13px] leading-relaxed text-ink-2">
            Candidates who arrive through a teammate's referral clear screening at a 41% rate,
            compared to 19% for inbound applications. James O'Connor's network alone has produced
            three of the last five hires.
          </p>
          <div className="relative mt-5 flex items-center gap-4">
            <div className="flex -space-x-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-accent-4 text-[10px] font-bold text-accent ring-2 ring-white">JO</div>
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#f4e2d4] text-[10px] font-bold text-[#9a4b2a] ring-2 ring-white">SA</div>
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#e0e5ec] text-[10px] font-bold text-[#3e5370] ring-2 ring-white">+6</div>
            </div>
            <p className="text-[11.5px] text-ink-3">
              Top referrers this quarter
              <br />
              <span className="font-semibold text-ink-2">Worth celebrating 🎉</span>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
