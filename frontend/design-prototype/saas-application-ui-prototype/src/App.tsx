import { useCallback, useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { Sidebar, type ViewId } from "./components/Sidebar";
import { Topbar } from "./components/Topbar";
import { DashboardView } from "./views/DashboardView";
import { CandidatesView } from "./views/CandidatesView";
import { JobsView } from "./views/JobsView";
import { InterviewsView } from "./views/InterviewsView";
import { ReportsView } from "./views/ReportsView";
import { TeamView } from "./views/TeamView";
import { SettingsView } from "./views/SettingsView";
import { DetailView } from "./views/DetailView";
import { CreateView } from "./views/CreateView";
import { getCandidate } from "./data/mock";

export default function App() {
  const [view, setView] = useState<ViewId>("dashboard");
  const [detailId, setDetailId] = useState<string | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [createMode, setCreateMode] = useState<"candidate" | "job">("candidate");
  const [toast, setToast] = useState<string | null>(null);
  const [toastKey, setToastKey] = useState(0);

  const showToast = (msg: string) => {
    setToast(msg);
    setToastKey((k) => k + 1);
    window.setTimeout(() => setToast(null), 3200);
  };

  const navigate = useCallback((v: ViewId) => {
    setView(v);
    setDetailId(null);
    setCreateOpen(false);
  }, []);

  const openCandidate = useCallback((id: string) => {
    setDetailId(id);
    setCreateOpen(false);
  }, []);

  const openCreate = useCallback((mode: "candidate" | "job") => {
    setCreateMode(mode);
    setCreateOpen(true);
    setDetailId(null);
  }, []);

  const detailCandidate = detailId ? getCandidate(detailId) : undefined;

  const mainContent = createOpen ? (
    <CreateView
      mode={createMode}
      onModeChange={setCreateMode}
      onCancel={() => setCreateOpen(false)}
      onCreated={(name) => {
        setCreateOpen(false);
        showToast(
          createMode === "candidate"
            ? `${name} added to the pipeline — screen ready`
            : `${name} published to the careers site`
        );
      }}
    />
  ) : detailCandidate ? (
    <DetailView candidate={detailCandidate} onBack={() => setDetailId(null)} onOpen={openCandidate} />
  ) : (
    <>
      {view === "dashboard" && <DashboardView onOpen={openCandidate} />}
      {view === "candidates" && (
        <CandidatesView onOpen={openCandidate} onCreate={() => openCreate("candidate")} />
      )}
      {view === "jobs" && <JobsView onCreateJob={() => openCreate("job")} />}
      {view === "interviews" && <InterviewsView />}
      {view === "reports" && <ReportsView />}
      {view === "team" && <TeamView />}
      {view === "settings" && <SettingsView />}
    </>
  );

  return (
    <div className="flex h-screen overflow-hidden bg-paper text-ink">
      <Sidebar
        view={view}
        onNavigate={navigate}
        onCreate={() => openCreate("candidate")}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar view={view} onCreate={() => openCreate("candidate")} onOpenCandidate={openCandidate} />
        <main className="min-h-0 flex-1 overflow-y-auto">
          <div key={createOpen ? "create" : detailId ?? view} className="h-full">
            {mainContent}
          </div>
        </main>
      </div>

      {/* toast */}
      {toast && (
        <div
          key={toastKey}
          className="rise-in fixed bottom-6 right-6 z-50 flex items-center gap-3 rounded-xl border border-accent/20 bg-surface py-3 pl-4 pr-5 shadow-pop"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-accent-3 text-accent">
            <CheckCircle2 className="h-4 w-4" />
          </span>
          <div>
            <p className="text-[13px] font-semibold text-ink">Success</p>
            <p className="text-[11.5px] text-ink-2">{toast}</p>
          </div>
        </div>
      )}
    </div>
  );
}
