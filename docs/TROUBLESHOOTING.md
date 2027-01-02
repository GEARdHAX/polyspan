
# Troubleshooting

This guide covers common Polyspan errors, why they happen, and what to do next. Commands below should be run from the project folder.

## 1. Google sign-in expired or revoked

**What you see**

Google OAuth may return:

```text
invalid_grant: Token has been expired or revoked
```

For unattended runs, Polyspan can also report:

```text
Google sign-in expired or missing a scope; run a command interactively once
```

**Why it happens**

The saved Google token has expired or been revoked, or the token does not include a scope Polyspan now needs. A scheduled refresh cannot open a browser to request consent.

**What to do**

If the grant expired, run `python run.py sign-out` first. Run `python run.py replies` in preview mode
as the scheduled task's Windows user and complete Google's sign-in and consent flow. Then retry the command
that failed. Do not share legacy token files or your Google credentials.

## 2. Gmail rate limit or incomplete Gmail lookup

**What you see**

A Gmail API rate-limit response can include:

```text
403 rateLimitExceeded
```

If one or more Gmail lookups still fail during ingestion, Polyspan raises:

```text
ingest incomplete: N Gmail lookup(s) failed
```

`N` is the number of failed Gmail lookups.

**Why it happens**

Gmail is temporarily limiting API requests. A lookup failure can prevent Polyspan from confirming replies or bounces.

**What to do**

Wait before trying again. Avoid repeatedly starting refresh or send commands while Gmail is rate-limiting requests. Retry the refresh after the limit clears. If it continues, check the Google API response and `logs/refresh.log`.

A failed or incomplete refresh blocks sending. Do not bypass that safety check.

## 3. Another Polyspan job is running

**What you see**

Depending on the command, the lock message has different wording:

```text
Another Polyspan job (the scheduled refresh?) is still running. Try again in a minute.
```

```text
another Polyspan job is running; not sending
```

```text
another Polyspan job is running (lock <lock-file-name>)
```

The send command wraps the refresh lock error as:

```text
NOT SENDING: another Polyspan job is running; not sending
```

The bounced-row cleanup command can also report:

```text
NOT CLEARING: another Polyspan job is running. Try again in a few minutes.
```

The desktop application has its own wording:

```text
Another Polyspan job is running (perhaps the scheduled refresh). Nothing was sent; try again in a minute.
```

**Why it happens**

Polyspan uses a shared operating-system file lock so that two jobs do not simultaneously modify tracking data or work with Gmail and Sheets.

**What to do**

Wait for the other job to finish, then retry. Check whether a scheduled refresh is running. Do not delete the lock file just because the message appears: the operating system releases the lock when its owning process exits.

## 4. Pre-send refresh could not complete

**What you see**

The send command can report:

```text
NOT SENDING: the pre-send refresh could not complete (<ErrorType>: <error details>). Nothing was sent.
```

The daily send path uses the same message without the space before `Nothing`:

```text
NOT SENDING: the pre-send refresh could not complete (<ErrorType>: <error details>). Nothing was sent.
```

The error type and details depend on the failure.

**Why it happens**

Polyspan refreshes Gmail replies and bounces and syncs status changes to the spreadsheet before sending. If that refresh fails or is incomplete, sending is stopped.

**What to do**

Read the error details printed before the final message. Fix the underlying Google sign-in, Gmail lookup, or spreadsheet problem, then retry. You can also inspect `logs/refresh.log`.

Do not try to work around this guard. Nothing was sent by this failed attempt.

See [Scheduled refresh and refresh-before-send](refresh-task.md).

## 5. Tracking address is not reachable

**What you see**

The daily report can show:

```text
tracking address: NOT REACHABLE
```

When click tracking is enabled and the address is unavailable, the send guard can report:

```text
the tracking address is not reachable (<detail>), so tracked links in the emails would be broken. Make sure the tracking server is running and TRACKING_BASE_URL answers over HTTPS (check your tunnel or host), or set TRACKING_CLICKS=false in .env
```

**Why it happens**

The tracking server, public HTTPS address, tunnel, or host behind `TRACKING_BASE_URL` is unavailable.

With click tracking enabled, Polyspan blocks sending because tracked links would be broken. With opens-only tracking, it warns that opens will not be recorded but does not block sending for this reason.

**What to do**

1. Check that the tracking server is running.
2. Open `TRACKING_BASE_URL/healthz` and confirm it responds with `ok`.
3. Check that your tunnel or hosting service is connected and that the URL uses HTTPS.

If you intentionally do not want click tracking, set `TRACKING_CLICKS=false` in `.env`.

See [Tracking setup](tracking-setup.md).

## 6. Template not found

**What you see**

The template service raises this message:

```text
Template not found: <templates-directory>/<template-name>.<kind>. Copy the sample from templates/examples/ into <templates-directory>/ and edit it with your own wording.
```

The actual path and filename depend on the missing template.

**Why it happens**

Polyspan cannot find the requested template file in the configured templates directory.

**What to do**

1. Check the template name configured in `tab_mapping.json`.
2. Check that the corresponding file exists in your templates directory.
3. If it is missing, copy the appropriate sample from `templates/examples/` into the templates directory.
4. Edit the copied file with your own wording.

For a real send, each mapped template needs both `<name>.txt` and `<name>_subject.txt`. Run a preview before sending.

## 7. Templates still contain sample text

**What you see**

The send guard reports:

```text
NOT SENDING: these templates still contain sample text ([Your ...): <template-files>. Fix them in <templates-directory>/ first (the samples are in templates/examples/). Nothing was sent.
```

**Why it happens**

One or more `.txt` template files still contain the sample marker `[Your `, such as `[Your Name]`. Polyspan blocks a real send so that example text is not emailed to recipients.

**What to do**

Open each listed template file and replace the sample text with your own wording and details. Check all listed files, including subject templates where applicable. Preview the emails again before attempting a real send.

## 8. Required templates are missing

**What you see**

The send guard can report:

```text
NOT SENDING: these templates are missing: <template-files>. Fix them in <templates-directory>/ first (the samples are in templates/examples/). Nothing was sent.
```

**Why it happens**

A template name in `tab_mapping.json` does not have both required files in the templates directory. Polyspan checks mapped templates before starting a real send.

**What to do**

Check the template names in `tab_mapping.json`. For each mapped name, make sure both files exist:

```text
<name>.txt
<name>_subject.txt
```

Copy missing examples from `templates/examples/`, then edit them and preview again.

## 9. Sending is disabled

**What you see**

The daily command can print:

```text
Sending disabled in config (DRY_RUN / ENABLE_EMAIL_SENDING). Nothing sent.
```

Another send path can print:

```text
Sending disabled in config.
```

**Why it happens**

Polyspan's safety settings do not allow real sending. This is expected when dry-run mode is on or email sending is disabled.

**What to do**

If you only intend to preview, no change is needed. If you intentionally want to send real emails, review the safety instructions in the README and change the settings yourself only when you are ready. Preview the messages first.

## 10. Uncertain send

**What you see**

A send may be recorded as `UNCERTAIN SEND`.

**Why it happens**

A timeout or server error can leave it unclear whether Gmail accepted the email. Automatically retrying could send the same email twice.

**What to do**

Check the Gmail Sent folder before taking action. Use Polyspan's tracking commands to inspect and resolve the uncertain record. Never resend blindly.
