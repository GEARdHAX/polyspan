// Run only under Electron. No test code is loaded by the production app.
const { app, BrowserWindow } = require("electron");
const assert = require("node:assert/strict");
const path = require("node:path");

app.enableSandbox();
app.disableHardwareAcceleration();
app.whenReady().then(async () => {
  const win = new BrowserWindow({ show: false, webPreferences: {
    sandbox: true, contextIsolation: true, nodeIntegration: false,
  } });
  const evaluate = code => win.webContents.executeJavaScript(code);
  const wait = async condition => {
    for (let i = 0; i < 150; i++) {
      if (await evaluate(condition)) return;
      await new Promise(resolve => setTimeout(resolve, 20));
    }
    throw Error("Timed out: " + condition + " " + await evaluate("document.body.textContent"));
  };
  await win.loadFile(path.resolve("dist/ui/index.html"));
  // Start with a missing bridge, then fake its responses and track focus subscriptions.
  await wait('!!document.querySelector("[role=alert]")');
  await evaluate(`
    window.focusHandlers = new Set();
    const add = window.addEventListener.bind(window);
    const remove = window.removeEventListener.bind(window);
    window.addEventListener = (name, fn, ...args) => {
      if (name === "focus") focusHandlers.add(fn);
      add(name, fn, ...args);
    };
    window.removeEventListener = (name, fn, ...args) => {
      if (name === "focus") focusHandlers.delete(fn);
      remove(name, fn, ...args);
    };
    window.calls = [];
    window.pending = [];
    const request = method => params => new Promise((resolve, reject) => {
      window.calls.push([method, params]);
      window.pending.push({ method, resolve, reject });
    });
    window.polyspan = Object.freeze({
      status: request("app.status"),
      listTemplates: request("templates.list"),
      getTemplate: request("templates.get"),
      prepareDatabase: () => Promise.resolve({ job_id: 2 }),
      importInstallation: () => Promise.resolve({ cancelled: false, job_id: 1 }),
      getJob: () => Promise.resolve({
        id: 1, kind: "setup.import_installation", status: "running", campaign_id: null,
        progress: { stage: "copying files" }, cancel_requested: false, error: null,
        created_at: "2026-01-01T00:00:00Z", started_at: "2026-01-01T00:00:00Z", finished_at: null, result: null,
      }),
      listJobs: () => Promise.resolve({ jobs: [], next_cursor: null }),
      onJobEvent: listener => {
        window.jobListeners = window.jobListeners || new Set();
        window.jobListeners.add(listener);
        return () => window.jobListeners.delete(listener);
      },
    });
    window.resolveCall = (method, value) => {
      const index = window.pending.findIndex(entry => entry.method === method);
      if (index < 0) throw Error("No pending " + method);
      window.pending.splice(index, 1)[0].resolve(value);
    };
    window.rejectCall = method => {
      const index = window.pending.findIndex(entry => entry.method === method);
      if (index < 0) throw Error("No pending " + method);
      window.pending.splice(index, 1)[0].reject(Error("private details"));
    };
    window.click = label => {
      const button = [...document.querySelectorAll("button")].find(b => b.textContent === label);
      if (!button) throw Error("No button " + label);
      button.click();
    };
    click("Try again");
  `);
  const press = (keyCode, modifiers = []) => {
    win.webContents.sendInputEvent({ type: "keyDown", keyCode, modifiers });
    if (keyCode === "Return") win.webContents.sendInputEvent({ type: "char", keyCode: "\r", modifiers });
    win.webContents.sendInputEvent({ type: "keyUp", keyCode, modifiers });
  };
  const resolveCall = (method, value) =>
    evaluate("resolveCall(" + JSON.stringify(method) + "," + JSON.stringify(value) + ")");
  const rejectCall = method => evaluate("rejectCall(" + JSON.stringify(method) + ")");
  const lastCall = method => evaluate(
    "window.calls.filter(call => call[0] === " + JSON.stringify(method) + ").at(-1)");
  const loading = 'document.querySelector("main [role=status]")?.textContent === "Loading…" && !!document.querySelector("main .skeleton [aria-hidden=true]") && focusHandlers.size === 1';
  const busyText = "Another Polyspan job is running. This is normal during the scheduled refresh.";
  const checks = [
    { id: "database", ok: true, message: "Database ready" },
    { id: "google_client", ok: true, message: "Google OAuth client found" },
    { id: "google_sign_in", ok: true, message: "Signed in to Google" },
    { id: "tracking", ok: false, message: "Check the tracking settings." },
  ];

  // Status screen: loading, error, retry, empty, busy/ready.
  await wait(loading);
  await rejectCall("app.status");
  await wait('!!document.querySelector("[role=alert]")');
  assert.equal(await evaluate('document.body.textContent.includes("private details")'), false);
  await evaluate('click("Try again")');
  await wait(loading);
  const emptyStatus = { ready: false, busy: false, safety: {}, checks: [] };
  await resolveCall("app.status", emptyStatus);
  await wait('document.body.textContent.includes("No checks available")');
  assert.equal(await evaluate('document.body.textContent.includes("Setup required")'), true);
  assert.equal(await evaluate('document.body.textContent.includes(' + JSON.stringify(busyText) + ')'), false);
  await evaluate('click("Refresh")');
  await wait(loading);
  await resolveCall("app.status", { ...emptyStatus, ready: true, busy: true, checks });
  await wait('document.body.textContent.includes("Database ready")');
  assert.equal(await evaluate('document.body.textContent.includes("Workspace ready")'), true);
  assert.equal(await evaluate('document.body.textContent.includes(' + JSON.stringify(busyText) + ')'), true);
  assert.equal(await evaluate('document.body.textContent.includes("Passed")'), true);
  assert.equal(await evaluate('document.body.textContent.includes("Review")'), true);
  for (const check of checks) {
    assert.equal(await evaluate('!!document.querySelector("[data-icon=' + check.id + ']")'), true);
  }

  // Switching to Templates removes the Status focus listener.
  await evaluate("window.previous = [...focusHandlers][0]; click(\"Templates\")");
  await wait('focusHandlers.size === 1 && !focusHandlers.has(previous)');
  await wait(loading);
  await rejectCall("templates.list");
  await wait('!!document.querySelector("[role=alert]")');
  assert.equal(await evaluate('document.body.textContent.includes("private details")'), false);
  await evaluate('click("Try again")');
  await wait(loading);
  await resolveCall("templates.list", { items: [], total: 0, next_cursor: null });
  const emptyText = "No templates yet. Templates are added in a later version; for now they are read from your templates folder.";
  await wait('document.body.textContent.includes(' + JSON.stringify(emptyText) + ')');

  const pageOne = [
    { id: 1, name: "Welcome", subject: "<b>Hi</b> {{ first_name }}", updated_at: "2026-01-01", variable_count: 1 },
    { id: 2, name: "Second", subject: "Plain subject", updated_at: "2026-01-02", variable_count: 0 },
  ];
  await evaluate('click("Refresh")');
  await wait(loading);
  await resolveCall("templates.list", { items: pageOne, total: 51, next_cursor: 50 });
  await wait('document.body.textContent.includes("1–2 of 51")');
  assert.equal(await evaluate('document.querySelector("tbody b") === null && document.body.textContent.includes("<b>Hi</b>")'), true);
  assert.equal(await evaluate('document.querySelector("footer button:first-of-type").disabled'), true);
  assert.equal(await evaluate('document.querySelector("footer button:last-child").disabled'), false);

  // Selecting a row opens a read-only detail panel with escaped plain text.
  await evaluate('document.querySelector("tbody tr").click()');
  await wait('!!document.querySelector(".detail-panel [role=status]")');
  assert.deepEqual(await lastCall("templates.get"), ["templates.get", { id: 1 }]);
  assert.equal(await evaluate('document.querySelector("tr.selected .selected-label")?.textContent'), "Selected");
  const longBody = Array.from({ length: 30 }, (_, n) => "line " + (n + 1)).join("\n")
    + "\n<script>window.pwned = true</script>\n<img src=x onerror=alert(1)>";
  await resolveCall("templates.get", {
    id: 1, name: "Welcome", description: "", subject: "<i>Sub</i> {{ first_name }}",
    body: longBody, variables: ["first_name", "company"], used_by: 0,
    updated_at: "2026-01-01", has_sample_text: false,
  });
  await wait('document.querySelector(".template-body")?.textContent.includes("<script>window.pwned = true</script>")');
  assert.equal(await evaluate('typeof window.pwned'), "undefined");
  assert.equal(await evaluate('document.querySelector(".template-body script, .template-body img, .detail-panel i") === null'), true);
  assert.equal(await evaluate('document.querySelector(".detail-panel").textContent.includes("first_name") && document.querySelector(".detail-panel").textContent.includes("company")'), true);
  assert.equal(await evaluate('document.querySelectorAll(".detail-panel input, .detail-panel textarea, .detail-panel [contenteditable]").length === 0'), true);
  const bodyStyle = await evaluate(`(() => {
    const el = document.querySelector(".template-body");
    const style = getComputedStyle(el);
    return { overflowY: style.overflowY, maxHeight: style.maxHeight, whiteSpace: style.whiteSpace,
      clientHeight: el.clientHeight, scrollHeight: el.scrollHeight };
  })()`);
  assert.equal(bodyStyle.overflowY, "auto");
  assert.equal(bodyStyle.maxHeight, "260px");
  assert.equal(bodyStyle.whiteSpace, "pre-wrap");
  assert.ok(bodyStyle.scrollHeight > bodyStyle.clientHeight);

  // The row name is a keyboard-operable button and selects the second template.
  await evaluate('document.querySelectorAll("tbody .row-select")[1].focus()');
  assert.equal(await evaluate('document.activeElement?.textContent'), "Second");
  press("Return");
  await wait('window.calls.filter(call => call[0] === "templates.get").length === 2');
  assert.deepEqual(await lastCall("templates.get"), ["templates.get", { id: 2 }]);
  await resolveCall("templates.get", {
    id: 2, name: "Second", description: "", subject: "Plain subject", body: "Second body",
    variables: [], used_by: 0, updated_at: "2026-01-02", has_sample_text: false,
  });
  await wait('document.body.textContent.includes("Second body") && document.body.textContent.includes("No variables")');
  assert.equal(await evaluate('document.querySelector("tr.selected .row-select")?.textContent'), "Second");

  // Detail failure is recoverable without exposing error details.
  await evaluate('document.querySelector("tbody tr").click()');
  await wait('window.calls.filter(call => call[0] === "templates.get").length === 3');
  await rejectCall("templates.get");
  await wait('document.querySelector(".detail-panel [role=alert]")?.textContent.includes("Couldn’t load this template")');
  assert.equal(await evaluate('document.body.textContent.includes("private details")'), false);
  await evaluate('click("Try again")');
  await wait('window.calls.filter(call => call[0] === "templates.get").length === 4');
  await resolveCall("templates.get", {
    id: 1, name: "Welcome", description: "", subject: "<i>Sub</i>", body: "Recovered body",
    variables: ["first_name"], used_by: 0, updated_at: "2026-01-01", has_sample_text: false,
  });
  await wait('document.body.textContent.includes("Recovered body")');
  await evaluate('click("Close")');
  await wait('!document.querySelector(".detail-panel") && !document.querySelector(".selected-label")');

  // Search filters through templates.list, never in the renderer.
  await evaluate('document.querySelector("input[type=search]").value = "welcome"; document.querySelector("form").requestSubmit()');
  await wait(loading);
  assert.deepEqual(await lastCall("templates.list"), ["templates.list", { limit: 50, cursor: 0, search: "welcome" }]);
  await resolveCall("templates.list", { items: [pageOne[0]], total: 1, next_cursor: null });
  await wait('document.body.textContent.includes("1–1 of 1")');
  await evaluate('document.querySelector("input[type=search]").value = "missing"; document.querySelector("form").requestSubmit()');
  await wait(loading);
  assert.deepEqual(await lastCall("templates.list"), ["templates.list", { limit: 50, cursor: 0, search: "missing" }]);
  await resolveCall("templates.list", { items: [], total: 0, next_cursor: null });
  await wait('document.body.textContent.includes("No matching templates")');
  assert.equal(await evaluate('document.body.textContent.includes("No templates yet")'), false);

  // Reset the search, then page forward and back with Previous / Next.
  await evaluate('document.querySelector("input[type=search]").value = ""; document.querySelector("form").requestSubmit()');
  await wait(loading);
  await resolveCall("templates.list", { items: pageOne, total: 51, next_cursor: 50 });
  await wait('document.body.textContent.includes("1–2 of 51")');
  await evaluate('click("Next")');
  await wait(loading);
  assert.deepEqual(await lastCall("templates.list"), ["templates.list", { limit: 50, cursor: 50, search: "" }]);
  const pageTwo = [{ id: 51, name: "Last", subject: "Last subject", updated_at: "2026-01-03", variable_count: 0 }];
  await resolveCall("templates.list", { items: pageTwo, total: 51, next_cursor: null });
  await wait('document.body.textContent.includes("51–51 of 51")');
  assert.equal(await evaluate('document.querySelector("footer button:last-child").disabled'), true);
  assert.equal(await evaluate('document.querySelector("footer button:first-of-type").disabled'), false);
  await evaluate('click("Previous")');
  await wait(loading);
  assert.deepEqual(await lastCall("templates.list"), ["templates.list", { limit: 50, cursor: 0, search: "" }]);
  await resolveCall("templates.list", { items: pageOne, total: 51, next_cursor: 50 });
  await wait('document.body.textContent.includes("1–2 of 51")');
  assert.equal(await evaluate('document.querySelector("footer button:first-of-type").disabled'), true);
  assert.equal(await evaluate('document.querySelector("footer button:last-child").disabled'), false);

  // Leaving Templates removes its focus listener.
  await evaluate("window.previous = [...focusHandlers][0]; click(\"Status\")");
  await wait('focusHandlers.size === 1 && !focusHandlers.has(previous)');
  await resolveCall("app.status", emptyStatus);
  await wait('document.body.textContent.includes("No checks available")');

  await evaluate('document.querySelector("nav button")?.focus()');
  assert.equal(await evaluate('document.activeElement?.textContent'), "Status");
  press("Tab");
  await wait('document.activeElement?.textContent === "Set-up"');
  press("Return");
  await wait('document.querySelector("h1")?.textContent === "Set-up"');
  assert.equal(await evaluate('document.querySelector("nav button[aria-current=page]")?.textContent'), "Set-up");
  await wait('!!document.querySelector("main [role=status]") && window.jobListeners?.size === 1');
  await resolveCall("app.status", {
    ready: false, busy: false, env_file: "/demo/Polyspan/.env",
    safety: { dry_run: true, sending_enabled: false },
    checks: [{ id: "database", ok: false, message: "No database yet" }],
  });
  await wait('document.body.textContent.includes("/demo/Polyspan") && document.body.textContent.includes("Start empty")');
  await evaluate('click("Import an existing Polyspan folder")');
  await wait('document.body.textContent.includes("copying files") && document.body.textContent.includes("Running")');
  await evaluate('for (const fn of jobListeners) fn(' + JSON.stringify({
    protocol_version: 1, event: "job.finished", job_id: 1, seq: 1, heartbeat: false,
    data: {
      id: 1, kind: "setup.import_installation", status: "succeeded", campaign_id: null,
      progress: { stage: "upgrading the copied database" }, cancel_requested: false, error: null,
      created_at: "2026-01-01T00:00:00Z", started_at: "2026-01-01T00:00:00Z", finished_at: "2026-01-01T00:00:02Z",
      result: {
        copied: ["data/tracking.db"],
        skipped: [{ item: "templates/intro.txt", reason: "already exists in the home" }],
        notes: ["Your .env file was NOT copied."],
      },
    },
  }) + ')');
  await wait('document.body.textContent.includes("data/tracking.db") && document.body.textContent.includes("already exists in the home") && document.body.textContent.includes("Your .env file was NOT copied.") && document.body.textContent.includes("The original folder was not changed and the .env file was not copied.")');
  await evaluate('click("Templates")');
  await wait('document.querySelector("h1")?.textContent === "Templates" && window.jobListeners.size === 0');
  await resolveCall("templates.list", { items: [], total: 0, next_cursor: null });
  await evaluate('click("Status")');
  await wait('document.querySelector("h1")?.textContent === "Status"');
  await resolveCall("app.status", emptyStatus);
  console.log("All routes passed loading, failure, retry, empty, busy/ready, paging, detail, search, set-up import, keyboard and listener cleanup checks");
  app.exit(0);
}).catch(error => { console.error(error); app.exit(1); });
