import { schemas } from "./ipc.generated.ts";
import type { Event, Method, Request, Response } from "./ipc.generated.ts";

type Schema = {
  readonly $ref?: string;
  readonly oneOf?: readonly Schema[];
  readonly const?: string | number | boolean;
  readonly enum?: readonly string[];
  readonly type?: "array" | "boolean" | "integer" | "null" | "object" | "string";
  readonly minimum?: number;
  readonly maximum?: number;
  readonly minLength?: number;
  readonly maxLength?: number;
  readonly pattern?: string;
  readonly items?: Schema;
  readonly maxItems?: number;
  readonly required?: readonly string[];
  readonly properties?: Readonly<Record<string, Schema>>;
  readonly additionalProperties?: boolean;
};

const documents: Readonly<Record<string, { readonly $defs: Readonly<Record<string, Schema>> }>> = schemas;

function schema(name: string, key: string): Schema | undefined {
  const file = name + ".schema.json";
  if (!Object.hasOwn(documents, file)) return undefined;
  return documents[file].$defs[key];
}

function object(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function valid(value: unknown, rule: Schema): boolean {
  if (rule.$ref) {
    const [file, key] = rule.$ref.split("#/$defs/");
    return valid(value, documents[file].$defs[key]);
  }
  if (rule.oneOf) return rule.oneOf.filter(option => valid(value, option)).length === 1;
  if ("const" in rule) return value === rule.const;
  if (rule.enum) return rule.enum.some(item => item === value);

  switch (rule.type) {
    case "null": return value === null;
    case "boolean": return typeof value === "boolean";
    case "integer":
      return typeof value === "number" && Number.isSafeInteger(value)
        && value >= rule.minimum! && value <= rule.maximum!;
    case "string": {
      if (typeof value !== "string") return false;
      const length = Array.from(value).length;
      return length >= (rule.minLength ?? 0) && length <= (rule.maxLength ?? length)
        && (!rule.pattern || new RegExp(rule.pattern, "u").test(value));
    }
    case "array":
      return Array.isArray(value) && value.length <= (rule.maxItems ?? value.length)
        && value.every(item => valid(item, rule.items!));
    case "object": {
      if (!object(value) || !rule.required!.every(key => Object.hasOwn(value, key))) return false;
      return Object.entries(value).every(([key, item]) =>
        Object.hasOwn(rule.properties!, key)
          ? valid(item, rule.properties![key])
          : rule.additionalProperties === true,
      );
    }
    default: throw new Error("Unsupported IPC schema rule");
  }
}

export function isRequest(value: unknown): value is Request {
  if (!valid(value, schema("protocol", "request")!) || !object(value)) return false;
  const params = schema(value.method as string, "params");
  return params !== undefined && valid(value.params, params);
}

export function isResponse<M extends Method>(method: M, value: unknown): value is Response<M> {
  if (valid(value, schema("protocol", "failure")!)) return true;
  const result = schema(method, "result");
  return result !== undefined && valid(value, schema("protocol", "success")!)
    && object(value) && valid(value.result, result);
}

export function isEvent(value: unknown): value is Event {
  return valid(value, schema("job-events", "event")!);
}
