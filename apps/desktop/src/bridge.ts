import type {
  AppStatusResult,
  Event,
  JobsGetParams,
  JobsGetResult,
  JobsListParams,
  JobsListResult,
  JobsStartResult,
  TemplatesGetParams,
  TemplatesGetResult,
  TemplatesListParams,
  TemplatesListResult,
} from "../../../contracts/ipc.generated.ts";

export interface AppPreferences {
  startWithWindows: boolean;
  startupPromptShown: boolean;
}

export const DEFAULT_PREFERENCES: Readonly<AppPreferences> = Object.freeze({
  startWithWindows: false,
  startupPromptShown: false,
});

export type ImportInstallationStartResult =
  | { cancelled: true }
  | { cancelled: false; job_id: number };

export interface Desktop {
  status(): Promise<AppStatusResult>;
  listTemplates(params: TemplatesListParams): Promise<TemplatesListResult>;
  getTemplate(params: TemplatesGetParams): Promise<TemplatesGetResult>;
  prepareDatabase(): Promise<JobsStartResult>;
  importInstallation(): Promise<ImportInstallationStartResult>;
  getJob(params: JobsGetParams): Promise<JobsGetResult>;
  listJobs(params?: JobsListParams): Promise<JobsListResult>;
  getPreferences(): Promise<AppPreferences>;
  setStartWithWindows(enabled: boolean): Promise<AppPreferences>;
  dismissStartupPrompt(): Promise<AppPreferences>;
  onJobEvent(listener: (event: Event) => void): () => void;
  onPreferencesChanged(listener: (prefs: AppPreferences) => void): () => void;
}

declare global {
  interface Window { readonly polyspan: Desktop }
}

export function bridge(
  invoke: (channel: string, params: unknown) => Promise<unknown>,
  subscribe: (channel: string, listener: (event: unknown) => void) => () => void = () => () => {},
): Desktop {
  return Object.freeze({
    status: () => invoke("app.status", {}) as Promise<AppStatusResult>,
    listTemplates: (params: TemplatesListParams) => invoke("templates.list", params) as Promise<TemplatesListResult>,
    getTemplate: (params: TemplatesGetParams) => invoke("templates.get", params) as Promise<TemplatesGetResult>,
    prepareDatabase: () => invoke("setup.prepare_database", {}) as Promise<JobsStartResult>,
    importInstallation: () => invoke("setup.import_installation", {}) as Promise<ImportInstallationStartResult>,
    getJob: (params: JobsGetParams) => invoke("jobs.get", params) as Promise<JobsGetResult>,
    listJobs: (params: JobsListParams = {}) => invoke("jobs.list", params) as Promise<JobsListResult>,
    getPreferences: () => invoke("prefs.get", {}) as Promise<AppPreferences>,
    setStartWithWindows: (enabled: boolean) =>
      invoke("prefs.set_start_with_windows", { enabled: Boolean(enabled) }) as Promise<AppPreferences>,
    dismissStartupPrompt: () => invoke("prefs.dismiss_startup_prompt", {}) as Promise<AppPreferences>,
    onJobEvent: (listener: (event: Event) => void) =>
      subscribe("job.event", event => listener(event as Event)),
    onPreferencesChanged: (listener: (prefs: AppPreferences) => void) =>
      subscribe("prefs.changed", prefs => listener(prefs as AppPreferences)),
  });
}
