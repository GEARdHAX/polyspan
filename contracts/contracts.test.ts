import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import type { Method } from "./ipc.generated.ts";
import { isEvent, isRequest, isResponse } from "./validate.ts";

type Example = {
  name: string;
  type: "request" | "response" | "event";
  method?: Method;
  value: unknown;
  valid: boolean;
};

const examples: Example[] = JSON.parse(readFileSync(new URL("./examples/messages.json", import.meta.url), "utf8"));

for (const example of examples) {
  test(example.name, () => {
    const actual = example.type === "request" ? isRequest(example.value)
      : example.type === "event" ? isEvent(example.value)
      : isResponse(example.method!, example.value);
    assert.equal(actual, example.valid);
  });
}
