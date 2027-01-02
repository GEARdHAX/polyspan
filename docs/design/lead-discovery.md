# Lead discovery: design note and threat model

Status: **proposal, awaiting the maintainer's approval. Nothing described here is built.** Facts about the current code
were checked on 2027-01-01 at commit `24a8dd1` of `desktop-app`. Provider facts were checked on the same day against the
pages in section 14. This is issue #66, part of #65. Issues #67 to #77 build on it.

Decisions are numbered **L-1** to **L-9**. These are this note's own numbers, separate from D-1 to D-8 in
[desktop-architecture.md](desktop-architecture.md).

## 1. Goal and limits

A user describes the companies they look for. Polyspan searches the public web, extracts leads with a source for every
fact, and shows them for review. Approved leads are added to the user's Google Sheet. The existing campaign workflow
takes over from there.

Limits from #65:

- The user brings two keys, one for search and one for the model. Polyspan hosts nothing and holds no keys for anyone.
- No generated outreach text, no guessed or purchased email addresses, and no scraping around site protections.
- Discovery, model calls and import never send email. Sending rules do not change.
- The command line and the Sheets workflow keep working with no search or model set up.

Facts in today's code that the design must respect:

| Fact in the code | Consequence for discovery |
|---|---|
| A row with a blank `Merge status` can be emailed; an unknown status is skipped (`services/outreach_service.py`) | An imported row is not harmless. Where it lands matters (section 9). |
| The duplicate key is `tab\|email`. Across tabs, only replies, bounces and blocking statuses stop a send (`services/outreach_service.py`, `services/tracking_store.py`) | Someone already emailed from one tab can be emailed again from a new tab. The import preview must show this. |
| `GoogleSheetsService` passes `num_retries=5` on every call (`services/google_sheets_service.py`) | Safe for writing a fixed cell, unsafe for adding rows (section 8). |
| `clients()` always builds Gmail and Sheets together (`backend/integrations/google.py`) | Import needs a Sheets-only way in, or it would hold a Gmail client it must not have. |
| Every desktop job holds the shared `RunLock` until it ends (`backend/jobs/worker.py`) | A long search would block sends and make the scheduled refresh skip (section 10). |
| Job parameters and results are stored in SQLite (`backend/infrastructure/migrations/0003_jobs.sql`) | Keys and page text must never be job parameters or results. |
| Sign-in asks for `gmail.send`, `spreadsheets` and `gmail.readonly` (`services/google_scopes.py`) | Import can use a permission the user has already given (section 7). |

## 2. Data flow

Search and model are separate providers. Each has its own key, its own interface and its own errors, so a search failure
is never reported as a model failure.

```mermaid
flowchart TD
    P["1. Saved profile"] --> J["2. Search job"]
    J -- "search words" --> S["Search provider<br/>search key"]
    S -- "URLs" --> J
    J -- "chosen URLs" --> S
    S -- "page text" --> T["3. Retrieved text<br/>URL + retrieval time"]
    T -- "instructions, schema, page text" --> M["Model provider<br/>model key"]
    M -- "JSON" --> V["4. Python validation<br/>schema + evidence check"]
    V --> DB[(SQLite leads)]
    DB --> R["5. Review by a person"]
    R -- "approved only" --> I["6. Import preview"]
    I -- "confirmed rows" --> G["7. Google Sheets append"]
    G -. "separate step, started by the user" .-> C["8. Existing campaign workflow"]
    C --> GM["Gmail"]
```

What crosses each border:

| Border | Sent out | Comes back | Never sent |
|---|---|---|---|
| Search provider | Search words from the profile, chosen URLs, search key | URLs, titles, page text | Sheet rows, Gmail data, send history, model key |
| Model provider | Fixed instructions, lead schema, retrieved page text, model key | JSON that claims to match the schema | Sheet rows, Gmail data, the profile, search key |
| Google Sheets | The rows the user confirmed | The range written, and the lead id column on a check | Page text, keys |
| Renderer (IPC) | Leads, evidence, progress, key status as "saved" or "missing" | Edits and approvals | Keys, raw provider errors |

Only step 8 can reach Gmail, and it is the code that exists today. Steps 1 to 7 must not import or receive a Gmail
client. #76 proves this with a test.

## 3. Decision L-1: first search provider

| Option | For | Against |
|---|---|---|
| **Tavily** | 1,000 free credits a month without a card, then $0.008 each. Its help pages allow finding businesses for prospecting, citing URLs, short quotes, exporting records, and sending results to a model | Its marketing rules are a risk for an outreach tool (below). Its terms give it a broad, perpetual licence over what is sent in |
| Brave Search API | $5 per 1,000 requests with $5 free credit a month; 50 requests a second | Its terms forbid storing results beyond transient use, but #70 must keep URLs. They also exclude use with unsolicited mass email |
| Exa | $10 free credit a month without a payment method; search from $4 per 1,000 | Section 4.2(a) of its terms restricts copying and derivative works unless allowed elsewhere or in writing. Lead records could fall under that |
| Google Custom Search JSON API | Known product | Ruled out: closed to new customers, and existing customers had until 2027-01-01 to move |
| No provider, the user pastes URLs | No search key, no search terms to accept | Not discovery: the user does the searching. Something must still fetch the pages (section 4) |

**The Tavily risk.** Two Tavily pages say different things:

- The [help page](https://help.tavily.com/articles/3530930992-lead-generation-marketing) allows prospecting research.
  It excludes products used *primarily* for unsolicited marketing, and its example is contacting businesses
  individually and manually.
- The [acceptable use policy](https://www.tavily.com/acceptable-use-policy) is wider. It bans using results to
  *facilitate* unsolicited marketing, and commercial messages that break the law, such as those with no working
  unsubscribe.

Polyspan sends personalised email from templates to people who may not have asked for it. Whether that is allowed is
Tavily's answer to give, not ours.

**Recommendation: Tavily, after asking Tavily in writing** whether an open-source tool like this, where each user has
their own key, is allowed. Once this note is approved, #67 and #68 can go ahead meanwhile, because they do not depend on
the provider. If the answer is no, #70 should not start with Tavily, and another provider has to be agreed for both
search and page text.

Rules for the adapter:

- Generated answers stay off. Tavily's terms treat them differently from plain search results.
- The setup guide tells the user to turn off "Allow use of query data" and turn on "PII Restrictions" in their account.
- Search words must not contain personal data. The profile screen says so.
- The free plan allows 100 requests a minute. On a 429, wait for `Retry-After`, then retry a limited number of times.

## 4. Decision L-2: who fetches the page text

| Option | For | Against |
|---|---|---|
| **The search provider's extract endpoint** | Polyspan never opens an unknown URL, so a page cannot steer it to an address on the user's network. Up to 20 URLs per request; failed pages are not charged | One more paid call (basic: 1 credit per 5 pages). Some pages will fail |
| Polyspan fetches pages itself | No extra credits, full control | Needs protection against private addresses, redirects and huge files, plus robots rules. Could turn into the scraper #65 rules out |
| Search snippets only | Cheapest | Too little text for reliable evidence |

**Recommendation: the extract endpoint, basic depth.** A page that cannot be read is listed as failed. Polyspan does
not try another way in. Tavily can serve a cached copy, so "retrieved at" means when Polyspan received the text, not
when the page was last changed.

## 5. Decision L-3: first model provider

| Option | For | Against |
|---|---|---|
| **OpenAI** | API data is not used for training by default. Output can be held to a JSON Schema | Abuse logs are kept up to 30 days. The Responses API also stores responses for 30 days unless `store` is `false` |
| Anthropic | Output can follow a schema. Retained data is not used for training without permission | Inputs and outputs are deleted within 30 days, with listed exceptions. Some models require 30-day retention |
| Gemini, free tier | No cost | Google uses the content to improve products, people may read it, and personal information must not be submitted. Terms differ in the EEA, Switzerland and the UK. Leads can hold names, so this does not fit |
| Gemini, paid tier | Prompts are not used to improve products | Users could use a free-tier key by mistake, and Polyspan may not be able to tell |
| Local model, for example Ollama | With a model that runs locally, page text stays on the computer and no key is needed. Accepts a JSON schema | Needs strong hardware, and quality varies. Ollama also offers cloud models, which do send text out |

**Recommendation: OpenAI first, with `store: false` on every request.** Anthropic would fit almost equally well, so
this is a choice of where to start, not a judgement between them. The interface in #67 must contain nothing specific to
OpenAI.

- The user picks the model id. Polyspan has no default and never switches model or provider by itself (#69).
- The provider and model id are recorded and shown for each run.
- The model gets no tools, no web access and no memory of other pages.
- Schema-bound output can still be wrong, refused or cut short. Python validates it every time (section 6).

## 6. Decision L-9: lead fields and source evidence

The main choice is who checks that a fact really comes from its source:

| Option | For | Against |
|---|---|---|
| Trust the model's own citation | Least code | The model can invent a quote or name the wrong page, and nobody would notice |
| **Python checks that the excerpt is in the retrieved text** | Same answer every time, free, and testable offline | Drops a true fact if the model rewords the quote. Does not show that the excerpt supports the value |
| A second model call verifies each fact | Could notice an excerpt that does not support the value | More cost and time, and the checker can be wrong or misled by the same page |

**Recommendation: Python checks the excerpt**, and a person reviews the result, with the fields and rules below.

These are the fields and limits proposed to #67, which writes the exact JSON Schema. Sizes are in characters and are
starting points, not measured values.

| Field | Type and limit | Required | Evidence needed |
|---|---|---|---|
| `schema_version` | integer | yes | no, set by Python |
| `lead_id` | UUID, 36 | yes | no, set by Python once and never changed |
| `company_name` | text, 200 | yes | yes |
| `company_domain` | host name, 253 | no | yes |
| `company_summary` | text, 500 | no | yes |
| `location` | text, 200 | no | yes |
| `role_title` | text, 200 | no | yes |
| `role_url` | http(s) URL, 2,048 | no | yes |
| `contact_name` | text, 200 | no | yes |
| `contact_title` | text, 200 | no | yes |
| `contact_email` | email, 254 | no | yes, and the address itself must be in the excerpt |
| `provider`, `model`, `run_id` | text, 100 each | yes | no, set by Python |

Each fact is either `unknown` or holds one or more values, and every value has its own evidence:

| Evidence part | Limit | Who sets it |
|---|---|---|
| `source_url` | 2,048 | Python, from the page it sent to the model |
| `excerpt` | 300 | The model proposes it, Python checks it |
| `retrieved_at` | UTC time | Python |

Rules:

- **Python checks the evidence.** The excerpt must appear in the retrieved text of that page after spaces and Unicode
  form are made equal. If it does not, the value is dropped and the field becomes `unknown`.
- **A matching excerpt is not proof.** It shows the page says it, not that it is true. That is why a person reviews.
- **Contradictions are kept.** If two sources disagree, both values are stored and shown, and the person chooses.
- **Email addresses are never guessed**, built from a pattern or completed. No address in the text means `unknown`.
- **Unknown field names and oversized values are rejected**, not trimmed.
- A value the person edits is marked as edited by hand, so it never looks like it came from the source.

## 7. Decision L-4: Google permissions

| Option | For | Against |
|---|---|---|
| **No new scope: use `spreadsheets`, already granted** | No new consent screen. A pasted sheet address keeps working | Broad: it covers all the user's spreadsheets |
| `drive.file` with the Google Picker | Narrow, and Google's recommended, non-sensitive choice | Reaches only files opened or created with the app, so a pasted address is not enough. Google's desktop Picker flow does not allow this scope to be combined with others, so it needs a second sign-in |
| `drive` | Could list files | Restricted scope, and #75 rules out broad Drive access |

**Recommendation: no new scope.** Import uses `spreadsheets`. Search and extraction use no Google permission at all.

[campaign-engine.md](campaign-engine.md) proposed `spreadsheets.readonly` unless write-back is on. Today's code asks for
the full scope at sign-in. If that proposal is built later, import counts as a write and has to ask for `spreadsheets`.

## 8. Decision L-5: adding rows, and retries

Updating a fixed cell twice gives the same result. Adding rows twice gives duplicates. If Google saves the rows but the
reply is lost, an automatic retry adds them again.

| Option | For | Against |
|---|---|---|
| `values.append` with today's 5 retries | Least code | Can add the same rows twice without anyone noticing |
| `values.update` on the next empty rows | Repeating it writes the same cells | Can overwrite a row someone added in between. #75 rules out changing existing cells |
| **`values.append`, no automatic retry, lead id column, read back by a later job when unclear** | Never overwrites. Duplicates can be detected | Needs one extra column in the sheet |

**Recommendation: the third option.**

1. The target tab must have a `Polyspan lead ID` header. The user adds it; the preview explains how if it is missing.
2. Before writing, read that column and leave out ids that are already there.
3. Save the leads as "importing", so a crash from here on counts as unclear.
4. Append with `RAW` and `INSERT_ROWS`. `RAW` stores `=1+2` as text. `INSERT_ROWS` adds rows instead of writing over
   cells. The search range is the header row's table, and the returned range is checked, because Google decides where a
   "table" ends.
5. After a clear success, mark each lead as imported.
6. After an unclear result (timeout, dropped connection, 5xx), mark the leads as **unclear**, end the job and free the
   run lock. Nothing is written again in that job.
7. The user starts a separate **check import** job later. Google can work on one request for up to 180 seconds, so this
   job is available only after a longer wait than that. It reads the id column back, marks the ids it finds as imported,
   and adds only the missing ones, following steps 3 to 6.
8. If the column cannot be read, the leads stay unclear and the screen says so. Nothing is written.

Turning off `num_retries` may not be enough. The `httplib2` library under the Google client can send a request again by
itself when a connection was closed. This was seen in the source of version 0.20.4; Polyspan does not pin this library.
#75 must check the installed version and test that one append produces one request.

Write in batches. The limit is 60 write requests a minute per user and 300 per project. A 429 is a clear refusal, so
waiting and trying again is safe there.

## 9. Decision L-6: no accidental email after an import

An imported row has a blank `Merge status`, which means "can be emailed". The two ways of sending differ:

- **Command line:** it goes through every tab in `tab_mapping.json`. Once the safety locks are open, rows imported into
  one of those tabs are eligible on the next send.
- **Desktop app:** a send needs a dry run less than 10 minutes old, the confirmed number of emails, and an unchanged
  plan. New rows cannot slip into a confirmed send.

| Option | For | Against |
|---|---|---|
| **Separate tab; refuse tabs in `tab_mapping.json`** | The command line ignores unmapped tabs, so no sending code changes | The user needs a new tab. Duplicate protection is per tab (below) |
| Allow any tab, with a warning | Flexible | One missed warning can lead to real emails |
| Write a marker such as `REVIEW` in `Merge status` | Skipped today as `SKIP_UNKNOWN_STATUS` | Relies on a side effect of unknown values. Someone must clear every cell by hand |

**Recommendation: a separate tab, and refuse mapped tabs.**

- Import refuses a tab that `tab_mapping.json` lists for the configured spreadsheet. If the file exists but cannot be
  read, import refuses too.
- If a saved campaign already uses the tab, the preview says so. A new dry run is still needed before any send.
- Import never writes to the `Merge status` column.
- The preview flags every address **already in the send history**, from any tab, and leaves those rows unticked. This
  warns the person. It does not change a sending rule.

## 10. Decision L-7: the run lock during a long search

`RunLock` lets only one Polyspan job run at a time. Today every desktop job holds it until it ends. Searching and
extracting can take minutes, and during that time a command-line send waits and the scheduled refresh skips its turn.

| Option | For | Against |
|---|---|---|
| Hold the lock for the whole job, as today | No change to the worker | Replies and bounces are recorded late. Sends are held up |
| **No lock while talking to the providers; take it only to save leads** | Refresh and command-line sends carry on | The worker needs a second kind of job. Saving may have to wait |
| Never take the lock | Simplest for discovery | Could write while the database is being upgraded or replaced |
| Split the search into many short jobs | Lock is free between parts | More states to cancel and recover |

**Recommendation: the second option, for discovery jobs only.** The network part touches no Gmail, no sheet and no send
history. If the lock is busy when saving, the job shows "waiting to save" and keeps trying until it gets the lock or the
user cancels. Send, refresh and database jobs hold the lock for their whole run, exactly as now. Import and "check
import" (section 8) do the same, but neither holds it during the wait after an unclear result.

Desktop jobs also run one at a time (`backend/jobs/store.py`), and this does not change. While a search is queued or
running, a new desktop job such as a send is refused as busy. The user starts it again after the search ends or is
cancelled.

## 11. Decision L-8: keys, storage and how long data is kept

**Keys.** Both keys go into the operating system's credential store (#68, building on #8), as two separate entries.
They are read by the worker just before a call. They are never in SQLite, config files, logs, job parameters or IPC
replies. To change a key, the user replaces it; the app never shows it again. If the store is missing or locked, the
job stops with a clear error and there is no fallback to a file.

**Page text**, the largest and least trusted data:

| Option | For | Against |
|---|---|---|
| **Keep in memory for the job only** | Least personal data on disk | After a crash, pages must be fetched and paid for again |
| Keep until the lead is reviewed | The reviewer could read more context | Whole pages in the database, with other people's data |
| Keep for good | Can extract again later | Hard to justify, and grows without limit |

**Recommendation: memory only.** What stays is the lead, its short excerpts, URLs and retrieval times.

| Data | Where | How long |
|---|---|---|
| Profiles | SQLite | Until the user deletes them |
| Leads and evidence | SQLite | Until the user deletes them; #73 should include a delete action |
| Import record: lead id, target tab, state | SQLite | As long as the lead |
| Imported rows | The user's Google Sheet | Up to the user |
| Search words and page text at the providers | Their systems | Their terms (sections 3 and 5) |

Logs hold counts, states and error categories. They hold no keys, search words, page text or email addresses.

`PRIVACY.md` says all processing happens on the user's computer. With discovery turned on, that is no longer the whole
story: search words and public page text go to the two providers the user chose. #77 must update it. Google user data
still goes to neither.

## 12. Threats and mitigations

| Threat | Mitigation | Built and tested in |
|---|---|---|
| A web page contains instructions for the model | Page text is passed as data. The model has no tools. Output must match the schema and evidence is checked in Python. A person reviews | #69, #72, #74 |
| Made-up facts or email addresses | Excerpt must be in the retrieved text; the address must be in the excerpt; otherwise `unknown` | #67, #72 |
| A page states something false | Source and excerpt are shown next to each fact; contradictions are kept | #72, #74 |
| A key leaks through logs, errors, IPC or the screen | Credential store only; fixed error categories, never the provider's raw message; tests search all output for a fake key | #68, #69, #70 |
| Personal data goes to a provider | Only retrieved public text goes to the model. No sheet, Gmail or history data goes to either provider. The user is told before the first run | #71, #72, #77 |
| A formula ends up in a cell | `RAW` on every append; test with values that start with `=`, `+`, `-` and `@` | #75 |
| Duplicate rows after a lost reply | No automatic retry, lead id column, separate check job that reads back before adding | #75 |
| An import leads to an unwanted email | Separate unmapped tab; no Gmail client in discovery or import; existing locks and dry run | #75, #76 |
| Someone already contacted is emailed again from a new tab | Import preview flags addresses in the send history and leaves them unticked | #75 |
| Provider terms or prices change | Neutral interfaces; terms and check date recorded here; recheck before #69 and #70 start | #67, #69, #70 |
| Runaway cost or rate limits | Limits on searches, pages and model calls per run, shown before it starts; limited retries; honour `Retry-After` | #69, #70, #71, #72 |
| A hostile link in the review screen | Accept only `http` and `https`. Show the address as plain text with a copy button. The window already blocks navigation and new windows | #67, #74 |
| A job is cancelled or crashes | Check for cancel between calls; save whole leads only; a crash in the middle of an import leaves **unclear**, never an automatic retry | #72, #73, #75 |
| A long search delays replies, bounces or sends | No run lock during provider calls (L-7) | #72 |

Example of cost with Tavily's basic search and extract: 10 searches and 50 readable pages use 10 + 10 = 20 credits, so
the free 1,000 credits cover about 50 such runs a month. Model cost comes on top and depends on the chosen model.

## 13. Decisions needed from the maintainer

Please answer like "L-1 yes", or say what to change.

1. **L-1** Search provider: Tavily, after asking Tavily in writing about outreach use (section 3).
2. **L-2** Page text: the search provider's extract endpoint; Polyspan opens no page itself (section 4).
3. **L-3** Model provider: OpenAI first with `store: false`, behind a neutral interface, no default model (section 5).
4. **L-4** Google permissions: no new scope (section 7).
5. **L-5** Adding rows: `RAW`, `INSERT_ROWS`, no automatic retry, a lead id column, and a separate check job the user
   starts when a result is unclear (section 8).
6. **L-6** Import target: a separate tab; refuse mapped tabs; flag addresses already in the send history (section 9).
7. **L-7** Run lock: not held during provider calls; held to save leads, and for each whole import or check job, but not
   during the wait between them (section 10).
8. **L-8** Storage: page text in memory only; leads and short excerpts until the user deletes them (section 11).
9. **L-9** Evidence checked by Python, with the lead fields, limits and rules as the starting point for #67 (section 6).

## 14. Sources

All opened and checked on 2027-01-01. Terms and prices change, so check again before building on them.

| Topic | Pages |
|---|---|
| Google Custom Search | [Overview](https://developers.google.com/custom-search/v1/overview) |
| Brave | [Pricing](https://api-dashboard.search.brave.com/documentation/pricing), [terms](https://api-dashboard.search.brave.com/documentation/resources/terms-of-service) |
| Exa | [Pricing](https://exa.ai/blog/exa-api-pricing), [terms (PDF)](https://exa.ai/assets/Exa_Labs_Terms_of_Service.pdf) |
| Tavily API | [Credits](https://docs.tavily.com/documentation/api-credits), [rate limits](https://docs.tavily.com/documentation/rate-limits), [extract](https://docs.tavily.com/documentation/api-reference/endpoint/extract) |
| Tavily rules | [Acceptable use](https://www.tavily.com/acceptable-use-policy), [terms](https://tavily.com/terms), [lead generation](https://help.tavily.com/articles/3530930992-lead-generation-marketing), [publishing output](https://help.tavily.com/articles/4025347510-displaying-publishing-output), [AI processing](https://help.tavily.com/articles/9218880805-ai-processing-training-data), [restricted uses](https://help.tavily.com/articles/5154685404-restricted-uses-ai-functionality), [query data setting](https://help.tavily.com/articles/4205958832-understanding-the-allow-use-of-query-data-setting) |
| OpenAI | [Your data](https://developers.openai.com/api/docs/guides/your-data), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) |
| Anthropic | [API data retention](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention), [standard retention period](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), [structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) |
| Gemini | [API terms](https://ai.google.dev/gemini-api/terms) |
| Ollama | [Authentication and cloud models](https://docs.ollama.com/api/authentication), [structured outputs](https://docs.ollama.com/capabilities/structured-outputs), [FAQ](https://docs.ollama.com/faq) |
| Google permissions | [Sheets scopes](https://developers.google.com/workspace/sheets/api/scopes), [Drive scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth), [Picker for desktop apps](https://developers.google.com/workspace/drive/picker/guides/desktop-mobile-picker) |
| Google Sheets | [values.append](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/append), [reading and writing values](https://developers.google.com/workspace/sheets/api/guides/values), [limits](https://developers.google.com/workspace/sheets/api/limits) |
| httplib2 | [Source of 0.20.4](https://github.com/httplib2/httplib2/blob/v0.20.4/python3/httplib2/__init__.py) |
