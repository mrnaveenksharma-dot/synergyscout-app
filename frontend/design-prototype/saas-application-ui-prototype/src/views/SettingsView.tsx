import { AlertTriangle, Globe2, Save } from "lucide-react";
import { Field, inputCls, PageTitle, Select, Toggle } from "../components/ui";

function Section({
  title,
  desc,
  children,
}: {
  title: string;
  desc: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-line bg-surface p-6 shadow-card">
      <h2 className="text-[14px] font-semibold text-ink">{title}</h2>
      <p className="mt-0.5 text-[12px] text-ink-3">{desc}</p>
      <div className="mt-5">{children}</div>
    </section>
  );
}

function SettingRow({
  title,
  desc,
  children,
}: {
  title: string;
  desc: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-6 border-t border-line-2 py-4 first:border-0 first:pt-0">
      <div className="min-w-0">
        <p className="text-[13px] font-medium text-ink">{title}</p>
        <p className="mt-0.5 text-[11.5px] leading-relaxed text-ink-3">{desc}</p>
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}

export function SettingsView() {
  return (
    <div className="mx-auto max-w-[860px] px-7 py-7">
      <PageTitle
        kicker="Workspace preferences"
        title="Settings"
        subtitle="Manage Meridian for Northstar Inc."
      />

      <div className="mt-6 space-y-5">
        <Section title="Workspace" desc="Your organisation's identity inside Meridian.">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Workspace name">
              <input className={inputCls} defaultValue="Northstar Inc." />
            </Field>
            <Field label="Workspace URL">
              <div className="flex">
                <span className="flex items-center rounded-l-[10px] border border-r-0 border-line bg-canvas px-3 text-[12px] text-ink-3">
                  meridian.io/
                </span>
                <input
                  className="rounded-l-none rounded-r-[10px] border border-line bg-white px-3.5 py-2.5 text-[13.5px] outline-none transition-all duration-150 focus:border-accent focus:ring-[3px] focus:ring-accent/10"
                  defaultValue="northstar"
                />
              </div>
            </Field>
            <Field label="Default timezone">
              <Select
                value="london"
                options={[
                  { value: "london", label: "Europe/London (GMT+1)" },
                  { value: "berlin", label: "Europe/Berlin (CET)" },
                  { value: "nyc", label: "America/New_York (EST)" },
                  { value: "sf", label: "America/Los_Angeles (PST)" },
                ]}
              />
            </Field>
            <Field label="Language">
              <Select
                value="en"
                options={[
                  { value: "en", label: "English (UK)" },
                  { value: "en-us", label: "English (US)" },
                  { value: "de", label: "Deutsch" },
                  { value: "es", label: "Español" },
                ]}
              />
            </Field>
          </div>
        </Section>

        <Section title="Pipeline" desc="How candidates move through your hiring stages.">
          <div className="space-y-0">
            <SettingRow title="AI fit scoring" desc="Score candidates automatically against job requirements as they apply.">
              <Toggle on />
            </SettingRow>
            <SettingRow title="Auto-advance after screening" desc="Move screened candidates to Interview automatically once a round is booked.">
              <Toggle on={false} />
            </SettingRow>
            <SettingRow title="Weekly pipeline digest" desc="Email the team a summary every Monday at 09:00.">
              <Toggle on />
            </SettingRow>
            <SettingRow title="Candidate anonymisation" desc="Hide names and photos from reviewers until the screen is passed.">
              <Toggle on={false} />
            </SettingRow>
          </div>
        </Section>

        <Section title="Notifications" desc="Choose what Meridian tells you and how.">
          <div className="space-y-0">
            <SettingRow title="Email notifications" desc="New applications, interview reminders and offer updates.">
              <Select
                value="digest"
                options={[
                  { value: "all", label: "Everything" },
                  { value: "digest", label: "Daily digest" },
                  { value: "off", label: "Off" },
                ]}
              />
            </SettingRow>
            <SettingRow title="Slack integration" desc="Post pipeline updates to #hiring in your workspace.">
              <Toggle on />
            </SettingRow>
          </div>
        </Section>

        <section className="rounded-xl border border-rose-200/70 bg-rose-50/40 p-6">
          <div className="flex items-start gap-3">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-rose-100 text-rose-600">
              <AlertTriangle className="h-4 w-4" />
            </span>
            <div>
              <h2 className="text-[14px] font-semibold text-rose-800">Danger zone</h2>
              <p className="mt-0.5 text-[12px] text-rose-700/80">
                Deleting the workspace removes all candidates, roles and history. This cannot be
                undone.
              </p>
              <button className="mt-4 rounded-[10px] border border-rose-300 bg-white px-4 py-2 text-[12.5px] font-semibold text-rose-600 shadow-card transition-all duration-150 hover:border-rose-400 hover:bg-rose-100">
                Delete workspace
              </button>
            </div>
          </div>
        </section>

        {/* save bar */}
        <div className="flex items-center justify-end gap-3 pb-4">
          <span className="mr-auto flex items-center gap-1.5 text-[11.5px] text-ink-4">
            <Globe2 className="h-3.5 w-3.5" />
            All changes are workspace-wide
          </span>
          <button className="rounded-[10px] px-4 py-2.5 text-[13px] font-semibold text-ink-2 transition-colors duration-150 hover:bg-canvas hover:text-ink">
            Discard
          </button>
          <button className="flex items-center gap-2 rounded-[10px] bg-accent px-5 py-2.5 text-[13px] font-semibold text-white shadow-sm transition-all duration-150 hover:bg-accent-2 hover:shadow-md active:scale-[0.98]">
            <Save className="h-3.5 w-3.5" />
            Save changes
          </button>
        </div>
      </div>
    </div>
  );
}
