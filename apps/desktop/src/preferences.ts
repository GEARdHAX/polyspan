import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { DEFAULT_PREFERENCES, type AppPreferences } from "./bridge.ts";

export { DEFAULT_PREFERENCES, type AppPreferences };

export function normalizePreferences(raw: unknown): AppPreferences {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return { ...DEFAULT_PREFERENCES };
  }
  const record = raw as Record<string, unknown>;
  return {
    startWithWindows: record.startWithWindows === true,
    startupPromptShown: record.startupPromptShown === true,
  };
}

export async function loadPreferences(filePath: string): Promise<AppPreferences> {
  try {
    const text = await readFile(filePath, "utf8");
    return normalizePreferences(JSON.parse(text));
  } catch {
    return { ...DEFAULT_PREFERENCES };
  }
}

export async function savePreferences(filePath: string, prefs: AppPreferences): Promise<AppPreferences> {
  const normalized = normalizePreferences(prefs);
  await mkdir(dirname(filePath), { recursive: true });
  const tempPath = `${filePath}.tmp`;
  try {
    await writeFile(tempPath, JSON.stringify(normalized, null, 2) + "\n", "utf8");
    await rename(tempPath, filePath);
  } catch (error) {
    await rm(tempPath, { force: true }).catch(() => {});
    throw error;
  }
  return normalized;
}

export async function removePreferences(filePath: string): Promise<void> {
  await rm(filePath, { force: true });
}
