"""Run one job: `python -m backend.jobs.worker <job id>`.

Started by the desktop backend; reads its settings fresh (env file of the Polyspan home), so a safety lock closed
while the app is open is respected. Writes nothing to stdout: legacy code that prints is redirected to stderr.
"""

from __future__ import annotations

import json
import os
import sys
import traceback


def _quiet_stdout() -> None:
    try:
        sys.stdout.flush()
        os.dup2(sys.stderr.fileno(), 1)
    except (OSError, ValueError, AttributeError):
        pass
    sys.stdout = sys.stderr


def _restore_job_if_missing(conn, job_row: dict, last_progress: dict | None) -> None:
    """Re-insert the active job row if importing an older database replaced the empty destination DB."""
    if conn.execute('SELECT 1 FROM jobs WHERE id=?', (job_row['id'],)).fetchone() is not None:
        return
    progress_json = json.dumps(last_progress, ensure_ascii=False, sort_keys=True) if last_progress else job_row['progress']
    conn.execute(
        'INSERT INTO jobs(id, kind, campaign_id, status, pid, params, progress, cancel_requested, '
        'created_at, started_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
        (job_row['id'], job_row['kind'], job_row['campaign_id'], 'running', os.getpid(),
         job_row['params'], progress_json, job_row['cancel_requested'],
         job_row['created_at'], job_row['started_at'], job_row['updated_at']),
    )


def run(job_id: int) -> int:
    from backend.application import runner, setup
    from backend.application.context import AppContext
    from backend.application.db import open_db
    from backend.application.errors import AppError, Busy
    from backend.jobs import store
    from services.run_lock import RunLock

    ctx = AppContext.load()
    lock = RunLock(store.job_lock_path(ctx.home, job_id))
    if not lock.acquire(0):
        return 3   # another worker already owns this job
    run_lock = RunLock(ctx.lock_path, timeout=5)
    conn = None
    job_snapshot = None
    last_progress = None
    try:
        conn = open_db(ctx.db_path, write=True)
        job = store.get(conn, job_id)
        if not store.set_running(conn, job_id, os.getpid()):
            return 4   # not queued (cancelled before it started, or already handled)
        job_snapshot = dict(store.get(conn, job_id))
        params = json.loads(job['params'] or '{}')

        def progress(data: dict) -> None:
            nonlocal last_progress
            last_progress = data
            if conn is not None:
                store.set_progress(conn, job_id, data)

        def cancelled() -> bool:
            return bool(store.get(conn, job_id)['cancel_requested'])

        try:
            if not run_lock.acquire():
                raise Busy('Another Polyspan operation holds the run lock. Try again when it finishes.')
            ctx = AppContext.load()  # settings may have changed while waiting for the run lock
            if cancelled():
                store.finish(conn, job_id, 'cancelled')
                return 0
            kind = job['kind']
            if kind == 'auth.sign_in':
                result = setup.sign_in(ctx)
            elif kind == 'setup.prepare_database':
                result = (params['_prepared_result'] if '_prepared_result' in params
                          else setup.prepare_database(ctx, acquire_lock=False))
            elif kind == 'setup.import_client':
                result = setup.import_client(ctx, params['source'])
            elif kind == 'setup.import_installation':
                # Close the DB handle before import_installation can set an empty destination DB aside.
                conn.close()
                conn = None
                result = setup.import_installation(ctx, params['source'], progress, acquire_lock=False)
                conn = open_db(ctx.db_path, write=True)
                _restore_job_if_missing(conn, job_snapshot, last_progress)
                if last_progress is not None:
                    store.set_progress(conn, job_id, last_progress)
            elif kind == 'sheets.inspect':
                result = setup.inspect_sheet(ctx, conn, params['url'], params.get('worksheet'),
                                             params.get('template_id'))
            elif kind == 'campaign.plan':
                result = runner.plan_campaign(ctx, conn, job['campaign_id'], progress)
            elif kind == 'campaign.refresh':
                result = runner.refresh_campaign(ctx, conn, job['campaign_id'], progress)
            elif kind == 'campaign.send':
                result = runner.send_campaign(ctx, conn, job['campaign_id'], params['plan_job_id'],
                                              params['confirm_count'], job_id, progress, cancelled,
                                              confirmed_plan_token=params.get('plan_token'))
            else:
                raise AppError(f'unknown job kind {kind!r}')
        except AppError as exc:
            if conn is None:
                conn = open_db(ctx.db_path, write=True)
                if job_snapshot is not None:
                    _restore_job_if_missing(conn, job_snapshot, last_progress)
            store.finish(conn, job_id, 'failed', code=exc.code, message=exc.message, result=exc.data or None)
            return 1
        except BaseException:   # noqa: BLE001 - a job must always end with a recorded state
            traceback.print_exc()
            if conn is None:
                conn = open_db(ctx.db_path, write=True)
                if job_snapshot is not None:
                    _restore_job_if_missing(conn, job_snapshot, last_progress)
            store.finish(conn, job_id, 'failed', code='INTERNAL',
                         message='The job could not be completed.')
            return 1
        store.finish(conn, job_id, 'cancelled' if isinstance(result, dict) and result.get('cancelled') else 'succeeded',
                     result=result)
        return 0
    finally:
        if conn is not None:
            conn.close()
        run_lock.release()
        lock.release()


def main(argv: list[str]) -> int:
    _quiet_stdout()
    if len(argv) != 2 or not argv[1].isdigit():
        print('usage: python -m backend.jobs.worker <job id>', file=sys.stderr)
        return 2
    return run(int(argv[1]))


if __name__ == '__main__':
    sys.exit(main(sys.argv))
