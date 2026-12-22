export const SETUP_TEXT = {
  intro: "Complete these steps to set up Polyspan without using a terminal.",
  loading: "Loading set-up status…",
  loadErrorTitle: "Couldn’t load set-up",
  loadErrorBody: "Check that Python is available and try again.",
  tryAgain: "Try again",
  refresh: "Refresh",
  busyBanner: "Another Polyspan job is running. Wait for it to finish before starting a set-up step.",
  runningInBackground: "This import keeps running in the background if you close this window. Reopen Set-up to check its progress.",
  safetyNote: "Sending is off until you change the settings file yourself.",

  badges: {
    done: "Done",
    todo: "To do",
    running: "Running",
    blocked: "Blocked",
    error: "Error",
  },

  step1: {
    title: "1. Data folder",
    description: "Polyspan keeps your database, templates, and logs in one folder.",
    folderLabel: "Folder in use",
    startEmpty: "Start empty",
    importButton: "Import an existing Polyspan folder",
    emptyChosen: "Starting with an empty data folder. Continue to step 2 to prepare the database.",
    blockedBusy: "Blocked while another Polyspan job holds the lock.",
    runningTitle: "Importing existing data…",
    stageFallback: "Working…",
    resultTitle: "Import summary",
    copiedHeading: "Copied",
    copiedEmpty: "No files were copied.",
    skippedHeading: "Skipped",
    skippedEmpty: "No files were skipped.",
    notesHeading: "Notes",
    safetyGuarantee: "The original folder was not changed and the .env file was not copied.",
    errorMissing: "That folder could not be found.",
    errorInvalid: "That folder could not be imported. Choose a different Polyspan folder.",
    errorBusy: "Another Polyspan job is running. Wait for it to finish and try again.",
    errorGeneric: "The import could not be completed. Try again.",
  },

  step2: {
    title: "2. Prepare the database",
    description: "Create a new tracking database or upgrade an existing one. Existing databases are backed up first.",
    button: "Prepare database",
    readyMessage: "The database is ready to use.",
    blockedBusy: "Blocked while another Polyspan job holds the lock.",
    blockedImport: "Wait for the import in step 1 to finish first.",
    runningTitle: "Preparing the database…",
    versionBeforeLabel: "Schema version before",
    versionAfterLabel: "Schema version after",
    migrationsLabel: "Migrations applied",
    migrationsNone: "None (already up to date)",
    backupLabel: "Backup saved at",
    backupNone: "No backup needed (new or already up-to-date database)",
    errorBusy: "Another Polyspan job is running. Wait for it to finish and try again.",
    errorGeneric: "The database could not be prepared. Try again.",
  },
} as const;

export function errorMessageForCode(
  code: string | undefined,
  messages: { busy: string; missing?: string; invalid?: string; generic: string },
): string {
  if (code === "BUSY") return messages.busy;
  if (code === "NOT_FOUND" && messages.missing) return messages.missing;
  if (code === "VALIDATION_FAILED" && messages.invalid) return messages.invalid;
  return messages.generic;
}

export function dataFolderFromEnvFile(envFile: string): string {
  const slash = Math.max(envFile.lastIndexOf("/"), envFile.lastIndexOf("\\"));
  if (slash <= 0) return envFile;
  return envFile.slice(0, slash);
}
