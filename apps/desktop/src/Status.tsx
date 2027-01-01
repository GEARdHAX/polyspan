import { useEffect, useState } from "react";
import type { AppStatusResult } from "../../../contracts/ipc.generated.ts";
import { DEFAULT_PREFERENCES, type AppPreferences } from "./bridge.ts";
import { Query } from "./Query.tsx";

type CheckId = AppStatusResult["checks"][number]["id"];

const labels: Record<CheckId, string> = {
  database: "Database", google_client: "Google client", google_sign_in: "Google sign-in", tracking: "Tracking",
};
const read = () => window.polyspan.status();

function CheckIcon({ id }: { id: CheckId }) {
  return <svg className="check-icon" data-icon={id} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {id === "database" && <>
      <ellipse cx="12" cy="5" rx="7" ry="3" />
      <path d="M5 5v14c0 1.66 3.13 3 7 3s7-1.34 7-3V5" />
      <path d="M5 12c0 1.66 3.13 3 7 3s7-1.34 7-3" />
    </>}
    {id === "google_client" && <>
      <circle cx="8" cy="15" r="4" />
      <path d="M11 12l8-8m-3 3l2 2m-4-1l2 2" />
    </>}
    {id === "google_sign_in" && <>
      <circle cx="12" cy="8" r="4" />
      <path d="M5 20a7 7 0 0 1 14 0" />
    </>}
    {id === "tracking" && <path d="M3 12h4l3-7 4 14 3-7h4" />}
  </svg>;
}

function StartupSettings({ ready }: { ready: boolean }) {
  const [prefs, setPrefs] = useState<AppPreferences>({ ...DEFAULT_PREFERENCES });
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const bridge = window.polyspan;
    if (typeof bridge?.getPreferences === "function") {
      bridge.getPreferences().then(
        value => {
          if (active) {
            setPrefs(value);
            setLoaded(true);
          }
        },
        () => {
          if (active) setLoaded(true);
        },
      );
    }
    const unsubscribe = typeof bridge?.onPreferencesChanged === "function"
      ? bridge.onPreferencesChanged(next => { if (active) setPrefs(next); })
      : () => {};
    return () => {
      active = false;
      unsubscribe();
    };
  }, []);

  async function toggle(enabled: boolean) {
    setSaving(true);
    setError(null);
    try {
      const updated = await window.polyspan.setStartWithWindows(enabled);
      setPrefs(updated);
    } catch {
      setError("Could not update Start with Windows. Try again.");
    } finally {
      setSaving(false);
    }
  }

  async function dismiss() {
    setSaving(true);
    setError(null);
    try {
      const updated = await window.polyspan.dismissStartupPrompt();
      setPrefs(updated);
    } catch {
      setError("Could not save preference. Try again.");
    } finally {
      setSaving(false);
    }
  }

  if (!loaded) return null;

  return <>
    {ready && !prefs.startupPromptShown && <div className="banner startup-prompt" role="status">
      <p>Start Polyspan quietly in the system tray when you sign in to Windows?</p>
      <div className="setup-actions">
        <button type="button" disabled={saving} onClick={() => void toggle(true)}>Turn on</button>
        <button type="button" disabled={saving} onClick={() => void dismiss()}>Not now</button>
      </div>
    </div>}
    <section>
      <h2>Application</h2>
      <div className="row">
        <label className="toggle-label" htmlFor="start-with-windows">
          <input
            id="start-with-windows"
            type="checkbox"
            checked={prefs.startWithWindows}
            disabled={saving}
            onChange={event => void toggle(event.target.checked)}
          />
          <b>Start with Windows</b>
        </label>
        <span>Starts in the system tray without opening a window or Python.</span>
        <span className={prefs.startWithWindows ? "good" : "attention"}>
          {prefs.startWithWindows ? "On" : "Off"}
        </span>
      </div>
      {error && <p role="alert">{error}</p>}
      <p>Stored separately from your settings file. Safety locks are never changed.</p>
    </section>
  </>;
}

export default function Status() {
  return <Query read={read}>{({ ready, busy, checks, safety, env_file }) => <>
    {busy && <div className="banner" role="status">
      Another Polyspan job is running. This is normal during the scheduled refresh.
    </div>}
    <StartupSettings ready={ready} />
    <section>
      <h2>{ready ? "Workspace ready" : "Setup required"}</h2>
      {!checks.length && <p>No checks available.</p>}
      {checks.map(check => <div className="row" key={check.id}>
        <span className="check-label"><CheckIcon id={check.id} /><b>{labels[check.id]}</b></span>
        <span>{check.message}</span>
        <span className={check.ok ? "good" : "attention"}>{check.ok ? "Passed" : "Review"}</span>
      </div>)}
    </section>
    <section>
      <h2>Safety locks</h2>
      <div className="row"><b>Dry run</b>{safety.dry_run ? "On" : "Off"}</div>
      <div className="row"><b>Email sending</b>{safety.sending_enabled ? "On" : "Off"}</div>
      <p>These can only be changed in the settings file.</p><code>{env_file}</code>
    </section>
  </>}</Query>;
}
