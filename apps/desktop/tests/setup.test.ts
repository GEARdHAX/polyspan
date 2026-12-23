import { test } from "node:test";
import assert from "node:assert/strict";
import { dataFolderFromEnvFile, errorMessageForCode, SETUP_TEXT } from "../src/setupText.ts";

test("dataFolderFromEnvFile handles POSIX and Windows paths", () => {
  assert.equal(dataFolderFromEnvFile("/Users/demo/Polyspan/.env"), "/Users/demo/Polyspan");
  assert.equal(dataFolderFromEnvFile("C:\\Users\\demo\\AppData\\Roaming\\Polyspan\\.env"), "C:\\Users\\demo\\AppData\\Roaming\\Polyspan");
  assert.equal(dataFolderFromEnvFile(".env"), ".env");
});

test("errorMessageForCode maps public codes to plain-English messages", () => {
  const step1 = {
    busy: SETUP_TEXT.step1.errorBusy,
    missing: SETUP_TEXT.step1.errorMissing,
    invalid: SETUP_TEXT.step1.errorInvalid,
    generic: SETUP_TEXT.step1.errorGeneric,
  };
  assert.equal(errorMessageForCode("BUSY", step1), SETUP_TEXT.step1.errorBusy);
  assert.equal(errorMessageForCode("NOT_FOUND", step1), SETUP_TEXT.step1.errorMissing);
  assert.equal(errorMessageForCode("VALIDATION_FAILED", step1), SETUP_TEXT.step1.errorInvalid);
  assert.equal(errorMessageForCode("INTERNAL", step1), SETUP_TEXT.step1.errorGeneric);
  assert.equal(errorMessageForCode(undefined, step1), SETUP_TEXT.step1.errorGeneric);
});
