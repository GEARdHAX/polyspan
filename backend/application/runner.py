"""Dry run (plan) and send for one campaign, composed from the existing, tested pieces.

Plan (dry run)
    Builds the campaign's `OutreachService` with sending OFF, exactly like `run.py preview`, and runs it against a
    read-only view of the sheet, so a dry run writes nothing to the sheet (the command-line preview may fix a
    `Merge status` cell for a row that was already sent; here that write is only reported). The result carries a
    plan token: a hash of the campaign/template version and of every email that would be sent.

Send
    Mirrors `services.refresh.send_campaign` (run lock -> tracking guard -> refresh-before-send -> send) with one more
    gate: after the refresh, under the lock, the plan is computed again and must produce the SAME token the user
    confirmed. Otherwise nothing is sent. The send limit is the number of emails the user confirmed.

Neither function decides whether a recipient may be emailed: `OutreachService` does, unchanged (reservation before
the Gmail call, `uncertain` never retried, duplicate keys `<tab>|<email>`, suppression, last-moment re-check).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

from backend.application import campaigns as campaign_repo
from backend.application.context import AppContext
from backend.application.db import loads, now_iso
from backend.application.errors import Busy, Conflict, RefreshFailed, SendingLocked, ValidationFailed
from backend.application.history import record_send_results

PLAN_TTL = timedelta(minutes=10)
MAX_ROWS_IN_RESULT = 500
MAX_BODIES_IN_RESULT = 50
LOCK_WAIT_SECONDS = 5

ProgressFn = Callable[[dict], None]
CancelledFn = Callable[[], bool]

# Statuses that mean "the sheet or the database already decided before this run": not worth a history entry.
DECIDED_BEFORE = {'SKIP_BLANK', 'SKIP_ALREADY_SENT', 'SKIP_ALREADY_OPENED', 'SKIP_RESPONDED', 'SKIP_UNSUBSCRIBED',
                  'SKIP_DO_NOT_TRACK', 'SKIP_NO_RECIPIENT', 'FLAG_BOUNCED', 'FLAG_BOUNCE_TEMPORARY',
                  'SKIP_UNKNOWN_STATUS', 'SKIP_INVALID_EMAIL', 'SKIP_MISSING_FIELDS'}
NEEDS_ATTENTION = {'TAB_CONFIG_ERROR', 'TAB_NOT_FOUND', 'SKIP_MISSING_FIELDS', 'SKIP_INVALID_EMAIL', 'FLAG_BOUNCED',
                   'FLAG_BOUNCE_TEMPORARY', 'SKIP_UNKNOWN_STATUS', 'SEND_FAILED', 'SKIP_UNCERTAIN_PREVIOUS_ATTEMPT',
                   'SENT_STATUS_UPDATE_FAILED'}


class ReadOnlySheets:
    """Wraps a Sheets client: reads pass through, writes are recorded and NOT performed."""

    def __init__(self, inner):
        self._inner = inner
        self.suppressed_writes: list[tuple] = []

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def update_cell(self, sheet_id, tab, column_index, row_number, value):
        self.suppressed_writes.append((tab, column_index, row_number, value))
        return None

    def update_cells(self, sheet_id, cells):
        self.suppressed_writes.extend(cells)

    def update_status(self, sheet_id, range_name, status):
        self.suppressed_writes.append((range_name, status))


class ProgressGmail:
    """Wraps the Gmail client to report each send attempt. It does not change what is sent."""

    def __init__(self, inner, on_attempt: Callable[[], None]):
        self._inner = inner
        self._on_attempt = on_attempt

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def send_email(self, *args, **kwargs):
        try:
            return self._inner.send_email(*args, **kwargs)
        finally:
            self._on_attempt()


# -- building blocks ----------------------------------------------------------------------------------------------------
def _store(ctx: AppContext, settings):
    from services.tracking_store import TrackingStore

    store = TrackingStore(ctx.db_path, min_delay=settings.open_min_delay_seconds)
    store.init()
    store.import_legacy(ctx.path('logs/tracking.json'))   # idempotent; keeps sends recorded by old versions blocking
    return store


def _outreach(ctx: AppContext, ec: dict, *, send: bool, gmail, sheets, store, settings):
    from services.duplicate_prevention_service import DuplicatePreventionService
    from services.outreach_service import OutreachService
    from services.status_sync import SheetStatusWriter
    from services.tracking_service import TrackingService

    sheet_id = ec['campaign']['spreadsheet_id']
    writer = SheetStatusWriter(sheets, ec['cfg'], sheet_id)
    return OutreachService(
        sheets, gmail, ec['templates'], DuplicatePreventionService(ctx.path('logs/tracking.json')),
        TrackingService(ctx.path('logs/execution_stats.json')), ec['cfg'], sheet_id, ctx.resume_path,
        send_enabled=send, store=store, writer=writer, track=settings, revalidate=send)


def plan_token(version: str, results: list[dict]) -> str:
    ready = sorted((r['row'], r['to'].casefold(), r.get('subject') or '', r.get('body') or '', r.get('attach') or '')
                   for r in results if r.get('status') == 'PREVIEW')
    digest = hashlib.sha256(json.dumps([version, ready], ensure_ascii=False).encode('utf-8'))
    return digest.hexdigest()


def summarize(results: list[dict], *, with_bodies: int = 0) -> dict[str, Any]:
    counts = Counter(r.get('status') for r in results if r.get('status') != 'SKIP_BLANK')
    ready_rows = [r for r in results if r.get('status') == 'PREVIEW']
    unique = {r['to'].casefold() for r in ready_rows}
    rows = []
    bodies = 0
    for r in results:
        if r.get('status') == 'SKIP_BLANK':
            continue
        item = {'row': r.get('row'), 'to': r.get('to', ''), 'status': r.get('status'),
                'detail': _detail(r)}
        if r.get('status') == 'PREVIEW' and bodies < with_bodies:
            item.update(subject=r.get('subject'), body=r.get('body'), attachment=bool(r.get('attach')))
            bodies += 1
        rows.append(item)
        if len(rows) >= MAX_ROWS_IN_RESULT:
            break
    return {
        'ready': len(unique),
        'duplicate_rows': len(ready_rows) - len(unique),
        'counts': dict(sorted(counts.items())),
        'attention': sum(v for k, v in counts.items() if k in NEEDS_ATTENTION),
        'rows': rows,
        'rows_truncated': len([r for r in results if r.get('status') != 'SKIP_BLANK']) > len(rows),
    }


def _detail(r: dict) -> str:
    from services.refresh import sanitize

    if r.get('missing'):
        return 'missing: ' + ', '.join(map(str, r['missing']))
    detail = r.get('detail')
    if not detail:
        return ''
    if r.get('status') in ('SEND_FAILED', 'SENT_STATUS_UPDATE_FAILED'):
        return sanitize(detail, limit=200)
    return str(detail)[:200]


def _config_errors(results: list[dict]) -> Optional[str]:
    for r in results:
        if r.get('status') == 'TAB_NOT_FOUND':
            return f"The worksheet {r['tab']!r} was not found in the spreadsheet."
        if r.get('status') == 'TAB_CONFIG_ERROR':
            return 'These columns are missing in the worksheet: ' + '; '.join(r.get('missing') or [])
    return None


# -- plan (dry run) -----------------------------------------------------------------------------------------------------
def plan_campaign(ctx: AppContext, conn: sqlite3.Connection, campaign_id: int, progress: ProgressFn) -> dict[str, Any]:
    from backend.integrations.google import clients

    ec = campaign_repo.engine_config(conn, campaign_id)
    progress({'stage': 'connecting'})
    gmail, sheets = clients(ctx, interactive=False)
    settings = ctx.tracking()
    store = _store(ctx, settings)
    progress({'stage': 'reading the sheet'})
    view = ReadOnlySheets(sheets)
    outreach = _outreach(ctx, ec, send=False, gmail=gmail, sheets=view, store=store, settings=settings)
    results = outreach.process_all()
    summary = summarize(results, with_bodies=MAX_BODIES_IN_RESULT)
    problem = _config_errors(results)
    created = datetime.now(timezone.utc)
    return {
        'campaign_id': campaign_id, 'campaign_name': ec['campaign']['name'],
        'token': plan_token(ec['version'], results) if not problem else None,
        'version': ec['version'],
        'created_at': created.isoformat(timespec='seconds'),
        'expires_at': (created + PLAN_TTL).isoformat(timespec='seconds'),
        'problem': problem,
        'sending_allowed': ctx.locks_open,
        'sample_text_in_template': bool(ec['templates'].find_unedited()),
        'demo': ctx.demo,
        **summary,
    }


# -- send ---------------------------------------------------------------------------------------------------------------
def _check_plan(conn: sqlite3.Connection, campaign_id: int, plan_job_id: int, confirm_count: int) -> dict:
    job = conn.execute('SELECT * FROM jobs WHERE id=?', (plan_job_id,)).fetchone()
    if job is None or job['kind'] != 'campaign.plan' or job['campaign_id'] != campaign_id:
        raise Conflict('That dry run does not belong to this campaign. Run a new dry run.')
    if job['status'] != 'succeeded':
        raise Conflict('That dry run did not finish. Run a new dry run.')
    plan = loads(job['result'], {})
    if not plan.get('token'):
        raise Conflict('That dry run found a problem with the campaign; fix it and run a new dry run.')
    expires = datetime.fromisoformat(plan['expires_at'])
    if datetime.now(timezone.utc) > expires:
        raise Conflict('That dry run is more than 10 minutes old. Run a new dry run.')
    if plan.get('ready', 0) <= 0:
        raise Conflict('The dry run found no email to send.')
    if confirm_count != plan['ready']:
        raise Conflict(f"You confirmed {confirm_count} email(s) but the dry run has {plan['ready']}.")
    return plan


def send_campaign(ctx: AppContext, conn: sqlite3.Connection, campaign_id: int, plan_job_id: int, confirm_count: int,
                  job_id: Optional[int], progress: ProgressFn, cancelled: CancelledFn) -> dict[str, Any]:
    from backend.integrations.google import clients
    from services.refresh import get_refresh_logger, refresh, sanitize
    from services.run_lock import RunLock
    from services.tracking_health import check_tracking_endpoint, guard_before_send

    # 1. the safety locks, read fresh from the env file: the desktop app never changes them
    if not ctx.locks_open:
        raise SendingLocked('Sending is switched off (DRY_RUN is not false or ENABLE_EMAIL_SENDING is not true in '
                            f'{ctx.env_file}). Nothing was sent.')
    # 2. the confirmed plan, and nothing about the campaign changed since
    plan = _check_plan(conn, campaign_id, plan_job_id, confirm_count)
    ec = campaign_repo.engine_config(conn, campaign_id)
    if plan.get('version') != ec['version']:
        raise Conflict('The campaign or its template was edited after the dry run. Run a new dry run.')
    if ec['templates'].find_unedited():
        raise ValidationFailed('The template still contains sample text such as "[Your Name]". Edit it first.')
    gmail, sheets = clients(ctx, interactive=False)
    settings = ctx.tracking()
    store = _store(ctx, settings)
    log = get_refresh_logger(ctx.path('logs/refresh.log'))

    # 3. one Polyspan job at a time (shared with the scheduled refresh and the command line)
    lock = RunLock(ctx.lock_path)
    if not lock.acquire(LOCK_WAIT_SECONDS):
        log.error('stage=pre-send status=BLOCKED reason=lock_busy source=desktop')
        raise Busy('Another Polyspan job is running (perhaps the scheduled refresh). Nothing was sent; '
                   'try again in a minute.')
    cancel_seen = threading.Event()
    stop_watch = threading.Event()
    try:
        # 4. refresh-before-send: fails closed
        progress({'stage': 'checking Gmail for replies and bounces'})
        started = time.monotonic()
        try:
            ok, detail = guard_before_send(settings, check_tracking_endpoint)
            if not ok:
                log.warning(f'stage=pre-send tracking_address=UNREACHABLE detail={detail}')
            refresh(store, gmail, campaign_repo_writer(ec, sheets), settings)
        except Exception as exc:   # RefreshError or anything else: do not send
            log.error(f'stage=pre-send status=FAILED_CLOSED error={type(exc).__name__}: {sanitize(exc)} '
                      'source=desktop')
            raise RefreshFailed(f'The check for new replies and bounces did not complete ({type(exc).__name__}). '
                                'Nothing was sent.') from exc
        log.info(f'stage=pre-send status=OK duration_s={time.monotonic() - started:.1f} source=desktop')
        if cancelled():
            return {'cancelled': True, 'sent': 0, 'counts': {}, 'rows': [], 'note': 'Stopped before sending.'}

        # 5. the plan must be exactly what the user confirmed
        progress({'stage': 'checking the plan again'})
        check = _outreach(ctx, ec, send=False, gmail=gmail, sheets=ReadOnlySheets(sheets), store=store,
                          settings=settings)
        if plan_token(ec['version'], check.process_all()) != plan['token']:
            raise Conflict('The sheet or the sending history changed since the dry run (for example a new reply, '
                           'a bounce or an edited row). Nothing was sent. Run a new dry run.')

        # 6. send through the unchanged engine, at most the confirmed number of emails
        attempted = {'n': 0}

        def on_attempt():
            attempted['n'] += 1
            progress({'stage': 'sending', 'attempted': attempted['n'], 'total': confirm_count})

        outreach = _outreach(ctx, ec, send=True, gmail=ProgressGmail(gmail, on_attempt), sheets=sheets, store=store,
                             settings=settings)
        outreach.send_limit = confirm_count

        def watch():
            while not stop_watch.wait(0.3):
                if cancelled():
                    cancel_seen.set()
                    outreach.send_limit = min(outreach.send_limit, outreach._attempted)   # stop at the next row
                    return

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        progress({'stage': 'sending', 'attempted': 0, 'total': confirm_count})
        results = outreach.process_all()
    finally:
        stop_watch.set()
        lock.release()

    if cancel_seen.is_set():
        for r in results:
            if r.get('status') == 'SKIP_DAILY_LIMIT':
                r['status'], r['detail'] = 'CANCELLED', 'stopped by the user before this email'
    counts = Counter(r.get('status') for r in results)
    log.info(f"stage=send status=DONE sent={counts.get('SENT', 0)} failed={counts.get('SEND_FAILED', 0)} "
             f'source=desktop')
    record_send_results(conn, campaign_id, job_id, ec['campaign']['worksheet'], results, DECIDED_BEFORE)
    summary = summarize([r for r in results if r.get('status') not in DECIDED_BEFORE])
    return {
        'cancelled': cancel_seen.is_set(),
        'sent': counts.get('SENT', 0) + counts.get('SENT_STATUS_UPDATE_FAILED', 0),
        'failed': sum(1 for r in results if r.get('status') == 'SEND_FAILED' and not r.get('uncertain')),
        'uncertain': sum(1 for r in results if r.get('status') == 'SEND_FAILED' and r.get('uncertain')),
        'finished_at': now_iso(), 'demo': ctx.demo,
        **{k: summary[k] for k in ('counts', 'rows', 'rows_truncated')},
    }


def campaign_repo_writer(ec: dict, sheets):
    from services.status_sync import SheetStatusWriter

    return SheetStatusWriter(sheets, ec['cfg'], ec['campaign']['spreadsheet_id'])
