#!/usr/bin/env python3
import argparse
import csv
import os
import json
import sys
from config import (GOOGLE_SHEET_ID, GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, RESUME_PATH, DRY_RUN,
                    ENABLE_EMAIL_SENDING, SEND_TIMEZONE, SEND_WINDOW, TEMPLATES_DIR)
from services.logger import get_logger
from services.tracking_service import TrackingService
from services.email_template_service import EmailTemplateService
from services.duplicate_prevention_service import DuplicatePreventionService
from services.paths import resolve
from services.send_window import load_window, utc_now

logger = get_logger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Every file below lives in the Polyspan home (POLYSPAN_HOME, default: this folder); see services/paths.py.
LOCK_PATH = resolve(os.path.join('data', 'polyspan.lock'))   # one Gmail/Sheet/DB job at a time
REFRESH_LOG = resolve(os.path.join('logs', 'refresh.log'))
DAILY_LOG = resolve(os.path.join('logs', 'daily.log'))

def validate_configs():
    """Validate required configuration files."""
    errors = []

    if not GOOGLE_SHEET_ID:
        errors.append("GOOGLE_SHEET_ID not set in .env")

    if not os.path.exists(GOOGLE_CREDENTIALS_FILE):
        errors.append(f"Credentials file not found: {GOOGLE_CREDENTIALS_FILE}")

    if not os.path.exists(GMAIL_TOKEN_FILE):
        errors.append(f"Token file not found: {GMAIL_TOKEN_FILE}")

    if not os.path.exists(RESUME_PATH):
        errors.append(f"Resume file not found: {RESUME_PATH}")

    return errors

def build_store(settings=None):
    from services.tracking_settings import load_settings
    from services.tracking_store import TrackingStore
    settings = settings or load_settings()
    store = TrackingStore(settings.db_path, min_delay=settings.open_min_delay_seconds)
    store.init()
    store.import_legacy(resolve('logs/tracking.json'))  # idempotent: keeps pre-existing sends covered
    return store, settings

def guard_templates(templates, send, names=()):
    """Real sends refuse to start while a mapped template is missing or a template still contains sample text."""
    problems = templates.send_problems(names) if send else []
    if problems:
        raise SystemExit(f"NOT SENDING: {'; '.join(problems)}. Fix them in {templates.templates_dir}/ first "
                         f"(the samples are in templates/examples/). Nothing was sent.")


def configured_window():
    """The sending window from the settings (None = no restriction). A bad value stops every command at start-up."""
    try:
        return load_window(SEND_WINDOW, SEND_TIMEZONE)
    except ValueError as e:
        raise SystemExit(f"Invalid sending window: {e}. Fix it in .env.")


def guard_window(window, ignore):
    """Real sends refuse to start outside the sending window, unless --ignore-window was given for this run."""
    if window and ignore:
        print(f"Sending window {window} is IGNORED for this run (--ignore-window).")
        return
    refusal = window.refusal(utc_now()) if window else None
    if refusal:
        raise SystemExit(f"NOT SENDING: {refusal} Nothing was sent. Use --ignore-window to send anyway.")


def template_names(cfg):
    """The template name of every tab in tab_mapping.json, in order."""
    return [tcfg.get('template', '') for tcfg in cfg['tabs'].values()]


def build_outreach(send, need_read=False, guard=None):
    """Build the outreach pipeline. `guard` runs the send-time template checks; it defaults to `send`.

    `daily --send` builds a non-sending outreach (it plans first and switches sending on later), so it passes
    guard=True when the locks are open. The check runs before sign-in, the database or any Google call.
    """
    from services.gmail_service import GmailService
    from services.google_sheets_service import GoogleSheetsService
    from services.outreach_service import OutreachService, load_mapping
    from services.status_sync import SheetStatusWriter
    from services.gmail_service import SCOPES_WITH_READ
    templates = EmailTemplateService(TEMPLATES_DIR)
    cfg = load_mapping()
    guard_templates(templates, send if guard is None else guard, template_names(cfg))
    store, settings = build_store()
    # real sends also read Gmail (refresh-before-send), so they use the wider scope set
    gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, scopes=SCOPES_WITH_READ if (send or need_read) else None)
    sheets = GoogleSheetsService(gmail.creds)
    writer = SheetStatusWriter(sheets, cfg, GOOGLE_SHEET_ID)
    return sheets, OutreachService(
        sheets, gmail, templates, DuplicatePreventionService(), TrackingService(),
        cfg, GOOGLE_SHEET_ID, RESUME_PATH, send_enabled=send, store=store, writer=writer, track=settings,
        revalidate=send)

def handle_track(args, only=None):
    """`track` sub-commands: init | serve | ingest | sync | report | uncertain | resolve."""
    from services.reports import build_report, format_report, to_csv_rows
    sub = args.sub
    if sub not in ('init', 'serve', 'ingest', 'sync', 'report', 'uncertain', 'resolve', 'test-email'):
        print("usage: run.py track {init|serve|ingest|sync|report|uncertain|resolve|test-email} [options]")
        sys.exit(2)
    store, settings = build_store()
    if sub == 'init':
        rows = store.message_rows()
        print(f"tracking DB ready at {settings.db_path}: {len(rows)} messages "
              f"({sum(1 for r in rows if r['legacy'])} imported from logs/tracking.json)")
        print(f"open/click tracking in outgoing mail: {'ENABLED' if settings.enabled else 'disabled (default)'}")
    elif sub == 'serve':
        from services.tracking_server import serve
        serve(store, settings)
    elif sub == 'report':
        table, notes = build_report(store, by=args.by, campaign=args.campaign, tab=args.tab,
                                    recipient=args.recipient, since=args.since, until=args.until)
        print(format_report(table, notes))
        if args.csv:
            try:
                with open(args.csv, 'w' if args.force else 'x', newline='', encoding='utf-8') as f:
                    csv.writer(f).writerows(to_csv_rows(table))
            except FileExistsError:
                print(f"{args.csv} already exists. Add --force to overwrite it.")
                sys.exit(1)
            except OSError as e:
                print(f"Could not write {args.csv}: {e.strerror}")
                sys.exit(1)
            print(f"Saved to {args.csv}")
    elif sub == 'uncertain':
        rows = store.uncertain_messages()
        for r in rows:
            print(f"{r['state']:9} key={r['send_key']}  tab={r['tab']} row={r['row_no']}  created={r['created_at']}")
        print(f"{len(rows)} unresolved. If you checked Gmail Sent: `track resolve --key KEY --resolve-as sent|unsent`")
    elif sub == 'resolve':
        if not args.key or args.resolve_as not in ('sent', 'unsent'):
            print('usage: run.py track resolve --key "TAB|email" --resolve-as sent|unsent')
            sys.exit(2)
        print('resolved' if store.resolve(args.key, args.resolve_as) else 'nothing to resolve for that key')
    elif sub == 'test-email':
        # Sends one tracked test message to --to (preview unless --apply). Not tied to the spreadsheet.
        from services.gmail_service import GmailService
        from services.test_email import send_test_email
        if not args.to:
            print('usage: run.py track test-email --to ADDRESS [--apply]')
            sys.exit(2)
        if args.apply and (DRY_RUN or not ENABLE_EMAIL_SENDING):
            # same safety lock as `send`: --apply alone is not enough to put a real email on the wire
            logger.warning("Safety lock active: DRY_RUN=True or ENABLE_EMAIL_SENDING=False. No email will be sent.")
            print("Sending disabled in config (DRY_RUN / ENABLE_EMAIL_SENDING). Nothing sent.")
            sys.exit(1)
        gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE) if args.apply else None
        try:
            r = send_test_email(store, gmail, settings, args.to, apply=args.apply)
        except ValueError as e:
            print(f"cannot run: {e}")
            sys.exit(1)
        print(f"{r['status']}: to={r['to']} subject={r['subject']!r}" + (f" ({r.get('detail')})" if r.get('detail') else ""))
        if r['status'] == 'PREVIEW':
            print(r['body'])
            print("[preview only - add --apply to send this one email]")
    elif sub == 'ingest':
        # Reads Gmail only. Preview by default; --apply records events in the LOCAL tracking DB.
        # Neither mode writes to Google Sheets: that is `track sync --apply`.
        from services.gmail_service import GmailService, SCOPES_WITH_READ
        from services.google_sheets_service import GoogleSheetsService
        from services.event_ingest import CATEGORIES, ingest_all
        from services.outreach_service import load_mapping
        from services.status_sync import SheetStatusWriter, sync_statuses
        gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, scopes=SCOPES_WITH_READ)
        summary = ingest_all(store, gmail, args.days, apply=args.apply)
        for d in summary['detections']:
            if d['category'] in ('reply', 'bounce_permanent', 'bounce_temporary'):
                state = 'recorded' if d['applied_now'] else ('already recorded' if d['recorded'] else 'NEW')
                print(f"[{d['tab']}] row {d['row']}: {d['category']:17} {d['to']}  at {d['at']}  ({state})")
        print()
        print("Events detected by category (this run):" + ("" if args.apply else "  [PREVIEW - nothing recorded]"))
        for cat in CATEGORIES:
            n, new = summary['counts'].get(cat, 0), summary['new'].get(cat, 0)
            extra = f"  ({new} not yet recorded)" if cat in ('reply', 'bounce_permanent', 'bounce_temporary') and n else ""
            print(f"  {cat:20} {n}{extra}")
        un = summary['unresolved']
        print(f"Unresolved: {un.get('no_thread', 0)} message(s) without a findable Gmail thread, "
              f"{un.get('thread_error', 0)} thread fetch error(s)")
        if args.apply:
            print(f"Backfilled Gmail thread/send time for {summary['backfilled']} older message(s)")
        sheets = GoogleSheetsService(gmail.creds)
        writer = SheetStatusWriter(sheets, load_mapping(), GOOGLE_SHEET_ID)
        proposed = [r for r in sync_statuses(store, writer, settings, apply=False, overlay=summary['overlay'])
                    if r['result'] not in ('ALREADY_SET',)]
        print()
        print("Proposed Merge status changes (NOTHING written to the sheet):")
        for r in proposed:
            tag = '  [from detected-but-unrecorded events]' if r.get('from_pending_evidence') else ''
            print(f"  [{r['tab']}] row {r['row']}: {r['current'] or 'blank'} -> {r['desired']}  {r['result']}  {r['to']}{tag}")
        if not proposed:
            print("  none")
        print()
        print("" + ("Events recorded locally. Review above, then run `track sync` (preview) and `track sync --apply`."
                      if args.apply else "[preview only - add --apply to record events locally; the sheet is only changed by `track sync --apply`]"))
    elif sub == 'sync':
        from services.gmail_service import GmailService
        from services.google_sheets_service import GoogleSheetsService
        from services.outreach_service import load_mapping
        from services.status_sync import SheetStatusWriter, sync_statuses
        sheets = GoogleSheetsService(GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE).creds)
        writer = SheetStatusWriter(sheets, load_mapping(), GOOGLE_SHEET_ID)
        results = sync_statuses(store, writer, settings, apply=args.apply)
        shown = [r for r in results if r['result'] != 'ALREADY_SET']
        for r in shown:
            print(f"[{r['tab']}] row {r['row']}: {r['result']} {r['to']} ({r['current'] or 'blank'} -> {r['desired']})")
        print(f"{len(shown)} change(s) needing attention, {len(results) - len(shown)} already in sync" + ("" if args.apply else "  [preview only - add --apply to write]"))

def parse_rows(spec):
    """'46-87' or '46,50,60-70' -> {46, ..., 87}. Raises ValueError on anything else."""
    rows = set()
    for part in str(spec).replace(' ', '').split(','):
        lo, dash, hi = part.partition('-')
        a, b = int(lo), int(hi if dash else lo)
        if a < 2 or b < a or b - a > 5000:
            raise ValueError(f"bad row range {part!r}")
        rows.update(range(a, b + 1))
    return rows


def resolve_tab(name, tabs):
    """Exact tab name, or its leading number ('02'), or a unique part of the name."""
    if name in tabs:
        return name
    hits = [t for t in tabs if t.split(' ')[0] == name or name.casefold() in t.casefold()]
    return hits[0] if len(hits) == 1 else None


def print_results(results, full=0):
    shown = {}
    for r in results:
        print(f"[{r['tab']}] row {r.get('row', '-')}: {r['status']} {r.get('to', '')} {r.get('missing', '') or r.get('detail', '')}")
        if r['status'] == 'PREVIEW':
            print(f"    Subject: {r['subject']}")
            if shown.get(r['tab'], 0) < full:
                shown[r['tab']] = shown.get(r['tab'], 0) + 1
                print(f"    To: {r['to']}   Attachment: {r['attach'] or 'none'}")
                print("    Placeholders: " + json.dumps(r['placeholders'], ensure_ascii=False))
                print("    ---- body ----")
                print(r['body'])
                print("    --------------")

def handle_render(args, examples_dir=None):
    """Render a text-file template (or templates/examples/) offline without Gmail or Sheets."""
    if not args.template and not args.examples:
        print("error: pass --template NAME or --examples", file=sys.stderr)
        return 2

    templates_dir = examples_dir or os.path.join(BASE_DIR, 'templates', 'examples') if args.examples else TEMPLATES_DIR
    svc = EmailTemplateService(templates_dir)

    if args.data:
        try:
            values = EmailTemplateService.load_render_data(args.data)
        except (OSError, ValueError, csv.Error) as e:
            print(f"error: could not read data file {args.data}: {e}", file=sys.stderr)
            return 2
    else:
        values = {}

    if args.template:
        names = [args.template]
    else:
        names = svc.template_names()
        if not names:
            print(f"error: no templates found in {templates_dir}", file=sys.stderr)
            return 1

    rendered = []
    for name in names:
        try:
            result = svc.render_pair(name, values)
        except (FileNotFoundError, ValueError) as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        rendered.append(result)

    had_missing = False
    printed = 0
    for item in rendered:
        if item['missing']:
            had_missing = True
            print(
                f"[{item['template']}] missing or invalid placeholders: {', '.join(item['missing'])}",
                file=sys.stderr,
            )
            continue
        if printed > 0:
            print()
        print(f"Template: {item['template']}")
        print(f"Subject: {item['subject']}")
        print()
        print(item['body'])
        printed += 1

    return 1 if had_missing else 0


def main():
    parser = argparse.ArgumentParser(description="Email Outreach Automation CLI")
    parser.add_argument('mode', choices=['preview', 'render', 'send', 'report', 'followups', 'validate', 'tabs', 'fix-headers', 'replies', 'bounces', 'track', 'colors', 'refresh', 'daily', 'resend', 'clear-bounced', 'db'], help="Execution mode")
    parser.add_argument('sub', nargs='?', help='track: init|serve|ingest|sync|report|uncertain|resolve')
    parser.add_argument('--template', help='render: template name (e.g. founder)')
    parser.add_argument('--data', metavar='PATH', help='render: JSON object or single-row CSV with placeholder values')
    parser.add_argument('--examples', action='store_true', help='render: use templates/examples/')
    parser.add_argument('--full', type=int, default=0, metavar='N',
                        help="preview: print complete rendered emails for the first N previewable rows per tab")
    parser.add_argument('--only', metavar='"TAB NAME:ROW"',
                        help='process just one sheet row, e.g. "01 - HR and Recruiter:58"')
    parser.add_argument('--apply', action='store_true',
                        help='replies: write RESPONDED to Merge status (default is preview only)')
    parser.add_argument('--days', type=int, default=None,
                        help='look back this many days (default: 45 for replies/bounces, 7 for followups)')
    parser.add_argument('--by', choices=['campaign', 'tab', 'day', 'recipient'], help='track report: group by')
    parser.add_argument('--campaign', help='track report: filter by campaign')
    parser.add_argument('--tab', help='track report: filter by tab name; resend: the tab to re-email (name or its number, e.g. 02)')
    parser.add_argument('--rows', help='resend: sheet rows to email again, e.g. 46-87 or 46,50,60-70')
    parser.add_argument('--round', type=int, default=2, help='resend: which round this is (default 2); each round can send to a person only once')
    parser.add_argument('--recipient', help='track report: filter by recipient address')
    parser.add_argument('--since', metavar='YYYY-MM-DD', help='track report: sent on/after (UTC)')
    parser.add_argument('--until', metavar='YYYY-MM-DD', help='track report: sent before (UTC)')
    parser.add_argument('--csv', metavar='PATH', help='track report: also save the table to this CSV file')
    parser.add_argument('--force', action='store_true', help='track report --csv: overwrite an existing file')
    parser.add_argument('--send', action='store_true', help='daily: after the report, send the ready emails (asks you to confirm)')
    parser.add_argument('--limit', type=int, default=None, metavar='N',
                        help='send/daily: stop after N send attempts this run (daily default 100)')
    parser.add_argument('--yes', action='store_true', help='daily --send: skip the typed confirmation')
    parser.add_argument('--ignore-window', action='store_true',
                        help='send/daily --send/resend --apply: send outside SEND_WINDOW, for this run only')
    parser.add_argument('--to', help='track test-email: recipient (your own address)')
    parser.add_argument('--key', help='track resolve: send key "TAB|email"')
    parser.add_argument('--resolve-as', dest='resolve_as', choices=['sent', 'unsent'], help='track resolve outcome')
    args = parser.parse_args()
    window = configured_window()
    if args.days is None:
        args.days = 7 if args.mode == 'followups' else 45
    only = None
    if args.only:
        tab_name, _, row_no = args.only.rpartition(':')
        only = (tab_name, int(row_no))

    if args.mode == 'render':
        sys.exit(handle_render(args))

    elif args.mode == 'validate':
        logger.info("Validating configurations...")
        errors = validate_configs()

        if errors:
            print("Configuration validation FAILED:")
            for error in errors:
                print(f"  - {error}")
            logger.error(f"Validation failed with {len(errors)} errors")
            sys.exit(1)
        else:
            print("✓ Configuration validation PASSED")
            logger.info("All configuration files are present")
            print(f"Sheet ID: {GOOGLE_SHEET_ID}")
            print(f"Dry Run: {DRY_RUN}")
            print(f"Enable Email Sending: {ENABLE_EMAIL_SENDING}")
            print("\nValidation complete!")

    elif args.mode == 'preview':
        if DRY_RUN or not ENABLE_EMAIL_SENDING:
            logger.warning("Safety lock active: DRY_RUN=True or ENABLE_EMAIL_SENDING=False. No emails will be sent.")

        logger.info("Running in PREVIEW mode. No emails will be sent.")
        print("Previewing outreach data...")
        _, outreach = build_outreach(send=False)
        outreach.only = only
        print_results(outreach.process_all(), args.full)

    elif args.mode == 'fix-headers':
        # Opt-in: adds missing header names (no data cells) to the follow-up tab only.
        _, outreach = build_outreach(send=False)
        tab = next(t for t, c in outreach.cfg['tabs'].items() if c['template'] == 'followup')
        added = outreach.ensure_headers(tab, [outreach.cfg['merge_status_header'], 'Your_Original_Subject_Line'])
        print(f"{tab!r}: added headers {added}" if added else f"{tab!r}: nothing to add")

    elif args.mode == 'replies':
        # Reads Gmail (needs the gmail.readonly scope: first run asks for consent again).
        from services.gmail_service import GmailService, SCOPES_WITH_READ
        from services.google_sheets_service import GoogleSheetsService
        from services.outreach_service import load_mapping
        from services.reply_service import ReplyService
        gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, scopes=SCOPES_WITH_READ)
        svc = ReplyService(GoogleSheetsService(gmail.creds), gmail, load_mapping(), GOOGLE_SHEET_ID, args.days)
        results = svc.check_all(apply=args.apply)
        for r in results:
            print(f"[{r['tab']}] row {r['row']}: {r['result']} {r['to']} (was {r['status']})")
        print(f"\nchecked {len(results)} rows; replied: {sum(r['result'].startswith('REPLIED') for r in results)}"
              + ("" if args.apply else "  [preview only - add --apply to write RESPONDED]"))

    elif args.mode == 'colors':
        # Colour-codes the Merge status column (formatting only; no cell values change). Preview unless --apply.
        from services.gmail_service import GmailService
        from services.google_sheets_service import GoogleSheetsService
        from services.outreach_service import load_mapping
        from services.sheet_colors import apply_status_colors
        sheets = GoogleSheetsService(GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE).creds)
        report = apply_status_colors(sheets.service, GOOGLE_SHEET_ID, sheets, load_mapping(), apply=args.apply)
        for r in report:
            print(f"[{r['tab']}] {r.get('status') or '-':17} {r.get('color', ''):7} {r['result']}")
        print("" if args.apply else "[preview only - add --apply to add the colour rules]")

    elif args.mode == 'track':
        handle_track(args)

    elif args.mode == 'bounces':
        # Reads Gmail bounce notices (needs gmail.readonly); preview unless --apply.
        from services.gmail_service import GmailService, SCOPES_WITH_READ
        from services.google_sheets_service import GoogleSheetsService
        from services.outreach_service import load_mapping
        from services.bounce_service import BounceService
        gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, scopes=SCOPES_WITH_READ)
        svc = BounceService(GoogleSheetsService(gmail.creds), gmail, load_mapping(), GOOGLE_SHEET_ID, args.days)
        results = svc.check_all(apply=args.apply)
        for r in results:
            print(f"[{r['tab']}] row {r['row']}: {r['result']} {r['to']} (was {r['status']})")
        print()
        print(f"{len({r['to'] for r in results})} bounced addresses across {len(results)} rows"
              + ("" if args.apply else "  [preview only - add --apply to write BOUNCED]"))

    elif args.mode == 'tabs':
        from services.gmail_service import GmailService
        from services.google_sheets_service import GoogleSheetsService
        sheets = GoogleSheetsService(GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE).creds)
        for tab in sheets.list_tabs(GOOGLE_SHEET_ID):
            rows = sheets.get_tab_values(GOOGLE_SHEET_ID, tab)
            print(f"TAB {tab!r}: headers (row 1) = {rows[0] if rows else None}")

    elif args.mode == 'send':
        if DRY_RUN or not ENABLE_EMAIL_SENDING:
            logger.warning("Safety lock active: DRY_RUN=True or ENABLE_EMAIL_SENDING=False. No emails will be sent.")
            print("Sending disabled in config.")
            return

        guard_window(window, args.ignore_window)
        logger.info("Processing outreach sending...")
        from services.refresh import send_campaign
        from services.run_lock import RunBusy
        _, outreach = build_outreach(send=True)
        outreach.only = only
        outreach.send_limit = args.limit
        try:
            # takes the run lock, refreshes replies/bounces + Sheet, re-checks each recipient, then sends
            results = send_campaign(outreach, LOCK_PATH, REFRESH_LOG, days=args.days)
        except RunBusy as e:
            print(f"NOT SENDING: {e}")
            sys.exit(1)
        except Exception as e:
            from services.refresh import sanitize
            print(f"NOT SENDING: the pre-send refresh could not complete ({type(e).__name__}: {sanitize(e)}). "
                  f"Nothing was sent.")
            logger.error(f"send aborted before any email: {type(e).__name__}")
            sys.exit(1)
        print_results(results)

    elif args.mode == 'daily':
        # The whole daily routine: refresh -> dashboard -> plan -> attention list -> (optional) send.
        from services.daily import DEFAULT_LIMIT, run_daily
        locks_open = (not DRY_RUN) and ENABLE_EMAIL_SENDING
        if args.send and locks_open:
            guard_window(window, args.ignore_window)
        # Same template checks as `send`, whenever this run may send (it switches sending on after the plan).
        _, outreach = build_outreach(send=False, need_read=True, guard=args.send and locks_open)
        result = run_daily(outreach, outreach.cfg, LOCK_PATH, DAILY_LOG, send=args.send,
                           limit=args.limit if args.limit else DEFAULT_LIMIT, assume_yes=args.yes,
                           locks_open=locks_open, interactive=sys.stdin.isatty(), days=args.days,
                           window=None if args.ignore_window else window)
        sys.exit(1 if result['status'] in ('REFRESH_FAILED', 'BUSY', 'WINDOW_CLOSED') else 0)

    elif args.mode == 'refresh':
        # Unattended job (Task Scheduler): ingest replies/bounces + sync the Sheet. NEVER sends email.
        from services.gmail_service import GmailService, SCOPES_WITH_READ
        from services.google_sheets_service import GoogleSheetsService
        from services.outreach_service import load_mapping
        from services.refresh import run_refresh_job
        from services.status_sync import SheetStatusWriter

        def build():
            gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, scopes=SCOPES_WITH_READ,
                                 interactive=False)   # an expired sign-in must fail, never open a browser
            store, settings = build_store()
            writer = SheetStatusWriter(GoogleSheetsService(gmail.creds), load_mapping(), GOOGLE_SHEET_ID)
            return store, gmail, writer, settings

        code, info = run_refresh_job(build, LOCK_PATH, REFRESH_LOG, days=args.days)
        print(f"refresh: {info['status']}" + (f" ({info['error']})" if info.get('error') else ""))
        sys.exit(code)

    elif args.mode == 'resend':
        # Email EARLIER recipients AGAIN (same template, current cell values). Preview unless --apply.
        # Merge status is never changed; each --round can reach a person only once.
        try:
            rows = parse_rows(args.rows)
        except (TypeError, ValueError):
            print("usage: run.py resend --tab \"02\" --rows 46-87 [--round 2] [--apply]")
            sys.exit(2)
        if args.apply and not DRY_RUN and ENABLE_EMAIL_SENDING:
            guard_window(window, args.ignore_window)
        _, outreach = build_outreach(send=False, need_read=True)
        tab = resolve_tab(args.tab or '', list(outreach.cfg['tabs']))
        if not tab:
            print(f"--tab must name one tab (or its number). Tabs: {list(outreach.cfg['tabs'])}")
            sys.exit(2)
        outreach.resend = (tab, args.round, rows)
        if not args.apply:
            results = outreach.process_all()
            from collections import Counter
            for k, v in sorted(Counter(r['status'] for r in results).items()):
                print(f"  {v:4} x {k}")
            print_results([r for r in results if r['status'] != 'PREVIEW'], 0)
            print_results([r for r in results if r['status'] == 'PREVIEW'], args.full)
            ready = sum(1 for r in results if r['status'] == 'PREVIEW')
            print()
            print(f"{ready} email(s) WOULD be sent again from [{tab}] rows {min(rows)}-{max(rows)} (round {args.round}). "
                  f"[preview only - add --apply to send]")
            return
        if DRY_RUN or not ENABLE_EMAIL_SENDING:
            print("Sending disabled in config (DRY_RUN / ENABLE_EMAIL_SENDING). Nothing sent.")
            return
        from services.refresh import send_campaign, sanitize
        from services.run_lock import RunBusy
        _, outreach = build_outreach(send=True)
        outreach.resend = (tab, args.round, rows)
        outreach.send_limit = args.limit
        try:
            results = send_campaign(outreach, LOCK_PATH, REFRESH_LOG, days=args.days)
        except RunBusy as e:
            print(f"NOT SENDING: {e}")
            sys.exit(1)
        except Exception as e:
            print(f"NOT SENDING: the pre-send refresh could not complete ({type(e).__name__}: {sanitize(e)}). Nothing was sent.")
            sys.exit(1)
        print_results(results)
        from collections import Counter
        print()
        print(", ".join(f"{v} {k}" for k, v in sorted(Counter(r['status'] for r in results).items())))

    elif args.mode == 'clear-bounced':
        # Clears Merge status cells that say BOUNCED (value AND formatting) in every mapped tab, but only where
        # the tracking DB holds a bounce for that address. Preview unless --apply. Only the status cell changes.
        import datetime
        from services.clear_bounced import apply_plan, plan
        from services.outreach_service import load_mapping
        from services.gmail_service import GmailService, SCOPES_WITH_READ
        from services.google_sheets_service import GoogleSheetsService
        from services.run_lock import RunLock
        store, _ = build_store()
        gmail = GmailService(GOOGLE_CREDENTIALS_FILE, GMAIL_TOKEN_FILE, scopes=SCOPES_WITH_READ)
        sheets = GoogleSheetsService(gmail.creds)
        cfg = load_mapping()
        planned = plan(sheets, GOOGLE_SHEET_ID, cfg, store)
        total_clear = total_keep = 0
        for tab, p in planned.items():
            total_clear += len(p['clear'])
            total_keep += len(p['keep'])
            print(f"[{tab}] will clear {len(p['clear'])} BOUNCED cell(s); keep {len(p['keep'])}")
            for item in p['keep']:
                print(f"    kept row {item['row']}: {item['to'] or '(no address)'}  - {item['reason']}")
        print(f"total: clear {total_clear}, keep {total_keep}")
        if not args.apply:
            print("[preview only - add --apply to clear the cells above]")
            return
        lock = RunLock(LOCK_PATH)
        if not lock.acquire(900):
            print("NOT CLEARING: another Polyspan job is running. Try again in a few minutes.")
            sys.exit(1)
        try:
            stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
            result = apply_plan(sheets.service, sheets, GOOGLE_SHEET_ID, cfg, store, planned,
                                resolve(os.path.join('data', f'backup-clear-bounced-{stamp}')))
        except Exception as e:
            print(f"NOT CLEARING: {type(e).__name__}: {e}")
            sys.exit(1)
        finally:
            lock.release()
        print(f"cleared {result['cleared']} cell(s); verified: {result['verified']}")
        print(f"backup of every tab: data/backup-clear-bounced-{stamp}/")
        if not result['verified']:
            sys.exit(1)

    elif args.mode == 'db':
        # Database schema: `db status` (read-only) or `db migrate [--apply]` (preview unless --apply). Never sends.
        from backend.cli import handle_db
        from services.tracking_settings import load_settings
        sys.exit(handle_db(args.sub, args.apply, load_settings().db_path))

    elif args.mode == 'followups':
        from services.reports import build_followups, format_followups
        from services.tracking_settings import load_settings
        from services.tracking_store import TrackingStore
        if args.days <= 0:
            print('error: --days must be a positive integer', file=sys.stderr)
            sys.exit(2)
        settings = load_settings()
        if not os.path.exists(settings.db_path):
            print(format_followups([], [f'tracking DB not found at {settings.db_path}']))
            return
        store = TrackingStore(settings.db_path, min_delay=settings.open_min_delay_seconds)
        items, notes = build_followups(store, days=args.days, tab=args.tab)
        print(format_followups(items, notes), end='')

    elif args.mode == 'report':
        from services.reports import build_report, format_report

        logger.info("Generating report...")
        store, _ = build_store()
        table, notes = build_report(store)
        print(format_report(table, notes), end='')

if __name__ == '__main__':
    main()
