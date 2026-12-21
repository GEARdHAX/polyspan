export type QuitChoice = "background" | "stop" | "cancel";

export interface QuitDecision {
  quit: boolean;
  cancelJobs: boolean;
}

export async function resolveQuit(
  hasActiveJob: boolean,
  ask: () => Promise<QuitChoice>,
): Promise<QuitDecision> {
  if (!hasActiveJob) return { quit: true, cancelJobs: false };
  const choice = await ask();
  if (choice === "cancel") return { quit: false, cancelJobs: false };
  return { quit: true, cancelJobs: choice === "stop" };
}

export function windowCloseAction(hasActiveJob: boolean): "keep-alive" | "quit" {
  return hasActiveJob ? "keep-alive" : "quit";
}
