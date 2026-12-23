import { useCallback, useEffect, useState } from "react";
import type { AppStatusResult, Event, JobEventsSnapshot } from "../../../contracts/ipc.generated.ts";
import { dataFolderFromEnvFile, errorMessageForCode, SETUP_TEXT } from "./setupText.ts";

type StepState = keyof typeof SETUP_TEXT.badges;

interface ImportResult {
  copied: string[];
  skipped: Array<{ item: string; reason: string }>;
  notes: string[];
}

interface PrepareResult {
  from_version: number;
  to_version: number;
  applied: string[];
  backup_path: string | null;
}

function isActive(job: JobEventsSnapshot | null): boolean {
  return job?.status === "queued" || job?.status === "running";
}

function errorCodeFromThrown(error: unknown): string | undefined {
  if (error instanceof Error) {
    const match = error.message.match(/\b(BUSY|NOT_FOUND|VALIDATION_FAILED|CONFLICT|INTERNAL)\b/);
    return match?.[1];
  }
  return undefined;
}

function badgeSymbol(state: StepState): string {
  if (state === "done") return "✓";
  if (state === "running") return "⟳";
  if (state === "blocked") return "⊘";
  if (state === "error") return "✕";
  return "○";
}

function StepBadge({ state }: { state: StepState }) {
  return (
    <span className={`step-badge step-${state}`} data-state={state}>
      <span aria-hidden="true">{badgeSymbol(state)}</span> {SETUP_TEXT.badges[state]}
    </span>
  );
}

function parseImportResult(result: unknown): ImportResult | null {
  if (!result || typeof result !== "object") return null;
  const record = result as Record<string, unknown>;
  const copied = Array.isArray(record.copied) ? record.copied.filter((item): item is string => typeof item === "string") : [];
  const skipped = Array.isArray(record.skipped)
    ? record.skipped.filter(
      (entry): entry is { item: string; reason: string } =>
        !!entry && typeof entry === "object"
        && typeof (entry as Record<string, unknown>).item === "string"
        && typeof (entry as Record<string, unknown>).reason === "string",
    )
    : [];
  const notes = Array.isArray(record.notes) ? record.notes.filter((item): item is string => typeof item === "string") : [];
  return { copied, skipped, notes };
}

function parsePrepareResult(result: unknown): PrepareResult | null {
  if (!result || typeof result !== "object") return null;
  const record = result as Record<string, unknown>;
  if (typeof record.from_version !== "number" || typeof record.to_version !== "number") return null;
  const applied = Array.isArray(record.applied) ? record.applied.filter((item): item is string => typeof item === "string") : [];
  const backup_path = typeof record.backup_path === "string" ? record.backup_path : null;
  return { from_version: record.from_version, to_version: record.to_version, applied, backup_path };
}

function stageText(job: JobEventsSnapshot | null): string {
  const stage = job?.progress && typeof job.progress.stage === "string" ? job.progress.stage : "";
  return stage || SETUP_TEXT.step1.stageFallback;
}

export default function Setup() {
  const [status, setStatus] = useState<AppStatusResult | null>(null);
  const [loadState, setLoadState] = useState<"loading" | "ready" | "error">("loading");
  const [startedEmpty, setStartedEmpty] = useState(false);
  const [importJob, setImportJob] = useState<JobEventsSnapshot | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const [prepareJob, setPrepareJob] = useState<JobEventsSnapshot | null>(null);
  const [prepareError, setPrepareError] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);

  const refresh = useCallback(() => setRevision(n => n + 1), []);

  const loadJobs = useCallback(async (isMounted: () => boolean) => {
    try {
      const page = await window.polyspan.listJobs({ limit: 20 });
      if (!isMounted()) return;
      const latestImport = page.jobs.find(job => job.kind === "setup.import_installation");
      const latestPrepare = page.jobs.find(job => job.kind === "setup.prepare_database");
      if (latestImport) {
        const snapshot = await window.polyspan.getJob({ job_id: latestImport.id });
        if (isMounted()) {
          setImportJob(snapshot);
          if (snapshot.status === "failed") {
            setImportError(errorMessageForCode(snapshot.error?.code, {
              busy: SETUP_TEXT.step1.errorBusy,
              missing: SETUP_TEXT.step1.errorMissing,
              invalid: SETUP_TEXT.step1.errorInvalid,
              generic: SETUP_TEXT.step1.errorGeneric,
            }));
          } else {
            setImportError(null);
          }
        }
      }
      if (latestPrepare) {
        const snapshot = await window.polyspan.getJob({ job_id: latestPrepare.id });
        if (isMounted()) {
          setPrepareJob(snapshot);
          if (snapshot.status === "failed") {
            setPrepareError(errorMessageForCode(snapshot.error?.code, {
              busy: SETUP_TEXT.step2.errorBusy,
              generic: SETUP_TEXT.step2.errorGeneric,
            }));
          } else {
            setPrepareError(null);
          }
        }
      }
    } catch {
      // Before the database exists, job history is unavailable; keep steps actionable.
    }
  }, []);

  const refreshStatus = useCallback(async (isMounted: () => boolean) => {
    const next = await window.polyspan.status();
    if (isMounted()) setStatus(next);
  }, []);

  useEffect(() => {
    let active = true;
    const isMounted = () => active;
    setLoadState("loading");
    Promise.resolve()
      .then(() => refreshStatus(isMounted))
      .then(async () => {
        if (!active) return;
        setLoadState("ready");
        await loadJobs(isMounted);
      })
      .catch(() => {
        if (active) setLoadState("error");
      });
    window.addEventListener("focus", refresh);
    return () => {
      active = false;
      window.removeEventListener("focus", refresh);
    };
  }, [revision, refresh, refreshStatus, loadJobs]);

  useEffect(() => {
    let active = true;
    const unsubscribe = window.polyspan.onJobEvent((event: Event) => {
      if (!active) return;
      const snapshot = event.data;
      if (snapshot.kind === "setup.import_installation") {
        setImportJob(snapshot);
        if (snapshot.status === "failed") {
          setImportError(errorMessageForCode(snapshot.error?.code, {
            busy: SETUP_TEXT.step1.errorBusy,
            missing: SETUP_TEXT.step1.errorMissing,
            invalid: SETUP_TEXT.step1.errorInvalid,
            generic: SETUP_TEXT.step1.errorGeneric,
          }));
        } else {
          setImportError(null);
        }
        if (event.event === "job.finished") {
          void refreshStatus(() => active).catch(() => {});
        }
      } else if (snapshot.kind === "setup.prepare_database") {
        setPrepareJob(snapshot);
        if (snapshot.status === "failed") {
          setPrepareError(errorMessageForCode(snapshot.error?.code, {
            busy: SETUP_TEXT.step2.errorBusy,
            generic: SETUP_TEXT.step2.errorGeneric,
          }));
        } else {
          setPrepareError(null);
        }
        if (event.event === "job.finished") {
          void refreshStatus(() => active).catch(() => {});
        }
      }
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, [refreshStatus]);

  async function handleImport() {
    setImportError(null);
    setStartedEmpty(false);
    try {
      const response = await window.polyspan.importInstallation();
      if (response.cancelled) return;
      const snapshot = await window.polyspan.getJob({ job_id: response.job_id });
      setImportJob(snapshot);
    } catch (error) {
      setImportError(errorMessageForCode(errorCodeFromThrown(error), {
        busy: SETUP_TEXT.step1.errorBusy,
        missing: SETUP_TEXT.step1.errorMissing,
        invalid: SETUP_TEXT.step1.errorInvalid,
        generic: SETUP_TEXT.step1.errorGeneric,
      }));
    }
  }

  async function handlePrepare() {
    setPrepareError(null);
    try {
      const started = await window.polyspan.prepareDatabase();
      const snapshot = await window.polyspan.getJob({ job_id: started.job_id });
      setPrepareJob(snapshot);
      if (snapshot.status === "succeeded") {
        void refreshStatus(() => true).catch(() => {});
      }
    } catch (error) {
      setPrepareError(errorMessageForCode(errorCodeFromThrown(error), {
        busy: SETUP_TEXT.step2.errorBusy,
        generic: SETUP_TEXT.step2.errorGeneric,
      }));
    }
  }

  if (loadState === "loading") {
    return (
      <div className="skeleton" role="status">
        <span className="sr-only">{SETUP_TEXT.loading}</span>
        <section aria-hidden="true">
          <div className="skeleton-line title" />
          <div className="skeleton-line" />
          <div className="skeleton-line short" />
        </section>
      </div>
    );
  }

  if (loadState === "error" || !status) {
    return (
      <section role="alert">
        <h2>{SETUP_TEXT.loadErrorTitle}</h2>
        <p>{SETUP_TEXT.loadErrorBody}</p>
        <button onClick={refresh}>{SETUP_TEXT.tryAgain}</button>
      </section>
    );
  }

  const dbCheck = status.checks.find(check => check.id === "database");
  const importRunning = isActive(importJob);
  const prepareRunning = isActive(prepareJob);
  const lockBusy = status.busy;
  const importResult = importJob?.status === "succeeded" ? parseImportResult(importJob.result) : null;
  const prepareResult = prepareJob?.status === "succeeded" ? parsePrepareResult(prepareJob.result) : null;

  const step1State: StepState = importRunning
    ? "running"
    : importError
      ? (importError === SETUP_TEXT.step1.errorBusy ? "blocked" : "error")
      : importResult || startedEmpty
        ? "done"
        : lockBusy
          ? "blocked"
          : "todo";

  const step2State: StepState = prepareRunning
    ? "running"
    : prepareError
      ? (prepareError === SETUP_TEXT.step2.errorBusy ? "blocked" : "error")
      : prepareResult || dbCheck?.ok
        ? "done"
        : importRunning || lockBusy
          ? "blocked"
          : "todo";

  const folder = dataFolderFromEnvFile(status.env_file);

  return (
    <>
      <button className="refresh" onClick={refresh}>{SETUP_TEXT.refresh}</button>
      <p>{SETUP_TEXT.intro}</p>

      {(lockBusy || importRunning || prepareRunning) && lockBusy && (
        <div className="banner" role="status">{SETUP_TEXT.busyBanner}</div>
      )}

      <ol className="setup-steps" aria-label="Set-up steps">
        <li className="setup-step">
          <section aria-labelledby="setup-step-1">
            <div className="step-header">
              <h2 id="setup-step-1">{SETUP_TEXT.step1.title}</h2>
              <StepBadge state={step1State} />
            </div>
            <p>{SETUP_TEXT.step1.description}</p>
            <div className="row">
              <b>{SETUP_TEXT.step1.folderLabel}</b>
              <code>{folder}</code>
            </div>

            {step1State === "blocked" && !importError && (
              <p className="step-reason" role="status">{SETUP_TEXT.step1.blockedBusy}</p>
            )}

            <div className="setup-actions">
              <button
                type="button"
                disabled={importRunning || prepareRunning}
                onClick={() => { setStartedEmpty(true); setImportError(null); }}
              >
                {SETUP_TEXT.step1.startEmpty}
              </button>
              <button
                type="button"
                disabled={importRunning || prepareRunning || lockBusy}
                onClick={() => void handleImport()}
              >
                {SETUP_TEXT.step1.importButton}
              </button>
            </div>

            {startedEmpty && !importResult && !importRunning && (
              <p className="step-note" role="status">{SETUP_TEXT.step1.emptyChosen}</p>
            )}

            {importRunning && (
              <div className="step-panel" role="status" aria-live="polite">
                <strong>{SETUP_TEXT.step1.runningTitle}</strong>
                <p>{stageText(importJob)}</p>
                <p>{SETUP_TEXT.runningInBackground}</p>
              </div>
            )}

            {importError && (
              <div className="step-panel step-panel-error" role="alert">
                <p>{importError}</p>
              </div>
            )}

            {importResult && (
              <div className="step-panel" aria-live="polite">
                <h3>{SETUP_TEXT.step1.resultTitle}</h3>
                <p><strong>{SETUP_TEXT.step1.safetyGuarantee}</strong></p>

                <h4>{SETUP_TEXT.step1.copiedHeading}</h4>
                {importResult.copied.length ? (
                  <ul>
                    {importResult.copied.map(item => <li key={item}><code>{item}</code></li>)}
                  </ul>
                ) : (
                  <p>{SETUP_TEXT.step1.copiedEmpty}</p>
                )}

                <h4>{SETUP_TEXT.step1.skippedHeading}</h4>
                {importResult.skipped.length ? (
                  <ul>
                    {importResult.skipped.map(entry => (
                      <li key={entry.item}><code>{entry.item}</code> — {entry.reason}</li>
                    ))}
                  </ul>
                ) : (
                  <p>{SETUP_TEXT.step1.skippedEmpty}</p>
                )}

                {importResult.notes.length > 0 && (
                  <>
                    <h4>{SETUP_TEXT.step1.notesHeading}</h4>
                    <ul>
                      {importResult.notes.map((note, index) => <li key={index}>{note}</li>)}
                    </ul>
                  </>
                )}
              </div>
            )}
          </section>
        </li>

        <li className="setup-step">
          <section aria-labelledby="setup-step-2">
            <div className="step-header">
              <h2 id="setup-step-2">{SETUP_TEXT.step2.title}</h2>
              <StepBadge state={step2State} />
            </div>
            <p>{SETUP_TEXT.step2.description}</p>

            {step2State === "blocked" && !prepareError && (
              <p className="step-reason" role="status">
                {importRunning ? SETUP_TEXT.step2.blockedImport : SETUP_TEXT.step2.blockedBusy}
              </p>
            )}

            <div className="setup-actions">
              <button
                type="button"
                disabled={prepareRunning || importRunning || lockBusy}
                onClick={() => void handlePrepare()}
              >
                {SETUP_TEXT.step2.button}
              </button>
            </div>

            {prepareRunning && (
              <div className="step-panel" role="status" aria-live="polite">
                <strong>{SETUP_TEXT.step2.runningTitle}</strong>
              </div>
            )}

            {prepareError && (
              <div className="step-panel step-panel-error" role="alert">
                <p>{prepareError}</p>
              </div>
            )}

            {prepareResult && (
              <div className="step-panel" aria-live="polite">
                <div className="row">
                  <b>{SETUP_TEXT.step2.versionBeforeLabel}</b>
                  <span>{prepareResult.from_version}</span>
                </div>
                <div className="row">
                  <b>{SETUP_TEXT.step2.versionAfterLabel}</b>
                  <span>{prepareResult.to_version}</span>
                </div>
                <div className="row">
                  <b>{SETUP_TEXT.step2.migrationsLabel}</b>
                  <span>
                    {prepareResult.applied.length
                      ? prepareResult.applied.join(", ")
                      : SETUP_TEXT.step2.migrationsNone}
                  </span>
                </div>
                <div className="row">
                  <b>{SETUP_TEXT.step2.backupLabel}</b>
                  {prepareResult.backup_path
                    ? <code>{prepareResult.backup_path}</code>
                    : <span>{SETUP_TEXT.step2.backupNone}</span>}
                </div>
              </div>
            )}

            {!prepareResult && !prepareRunning && !prepareError && dbCheck?.ok && (
              <p className="step-note" role="status">{SETUP_TEXT.step2.readyMessage}</p>
            )}
          </section>
        </li>
      </ol>

      <p className="safety-note">{SETUP_TEXT.safetyNote}</p>
    </>
  );
}
