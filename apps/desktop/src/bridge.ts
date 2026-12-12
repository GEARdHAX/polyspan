import type { AppStatusResult, TemplatesListParams, TemplatesListResult } from "../../../contracts/ipc.generated.ts";

export interface Desktop {
  status(): Promise<AppStatusResult>;
  listTemplates(params: TemplatesListParams): Promise<TemplatesListResult>;
}

declare global {
  interface Window { readonly polyspan: Desktop }
}

export function bridge(invoke: (channel: string, params: unknown) => Promise<unknown>): Desktop {
  return Object.freeze({
    status: () => invoke("app.status", {}) as Promise<AppStatusResult>,
    listTemplates: (params: TemplatesListParams) => invoke("templates.list", params) as Promise<TemplatesListResult>,
  });
}
