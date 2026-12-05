# Security Policy

## Supported versions

Polyspan has no tagged releases yet. Security fixes are made on the default branch; please report issues against
the latest commit.

## Reporting a vulnerability

**Please do not open a public issue** for a security problem.

> **Maintainer: complete this section before publishing the repository.** Enable GitHub's *private vulnerability
> reporting* (Settings → Code security → Private vulnerability reporting) and then replace this note with
> "Use the **Report a vulnerability** button on the Security tab", or add a security contact address here.
> Until that is done, no private reporting channel exists. **[SECURITY CONTACT - not yet configured]**

If no private channel is listed above when you read this, do **not** post details anywhere public. Open an issue
titled "Security contact request" that contains no technical details, and wait for the maintainer to give you a
private way to send the report.

### What counts as a security problem

Examples (not a complete list):

- any way to send email while `DRY_RUN=true` or `ENABLE_EMAIL_SENDING=false`, or to send the same message twice;
- a way to leak OAuth tokens, client secrets or the contents of `.env` (in logs, errors or output);
- header injection or address validation bypasses in outgoing messages;
- template input that executes code or reads files;
- the tracking server exposing data or accepting writes it should not;
- tests or tools that can reach real Google services or real recipients.

When you report, please include a description, the affected file or command, steps to reproduce, and the impact
you see. We aim to acknowledge reports within a few days and to fix confirmed issues as soon as we reasonably can,
but this is a volunteer project and we cannot promise a fixed timeline.

## What not to share publicly

Never post any of these in an issue, pull request, log excerpt or screenshot:

- `.env`, `credentials.json`, `token.json` or any OAuth client secret or token;
- the contents of `data/` (the tracking database holds recipient addresses and event history) or `logs/`;
- your real email templates, spreadsheet IDs, recipient addresses or tracking URLs.

If you find that a secret was committed to this repository, report it privately so it can be rotated.

## Responsible disclosure

Please give us reasonable time to fix a problem before you disclose it, and do not access, modify or delete data
that is not yours while testing. Testing should use fake services or your own throw-away accounts.
