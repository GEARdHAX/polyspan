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


def run(job_id: int) -> int:
    from backend.application import runner, setup
    from backend.application.context import AppContext
    from backend.application.db import open_db
    from backend.application.errors import AppError
    from backend.jobs import store
    from backend.infrastructure.database.connection import connect
    from services.refresh import sanitize
    from services.run_lock import RunLock

    ctx = AppContext.load()
    lock = RunLock(store.job_lock_path(ctx.home, job_id))
    if not lock.acquire(0):
        return 3   # another worker already owns this job
    conn = open_db(ctx.db_path, write=True)
    try:
        job = store.get(conn, job_id)
        if not store.set_running(conn, job_id, os.getpid()):
            return 4   # not queued (cancelled before it started, or already handled)
        params = json.loads(job['params'] or '{}')

        def progress(data: dict) -> None:
            store.set_progress(conn, job_id, data)

        def cancelled() -> bool:   # may be called from another thread: use its own connection
            c = connect(ctx.db_path, read_only=True)
            try:
                return bool(c.execute('SELECT cancel_requested FROM jobs WHERE id=?', (job_id,)).fetchone()[0])
            finally:
                c.close()

        try:
            kind = job['kind']
            if kind == 'auth.sign_in':
                result = setup.sign_in(ctx)
            elif kind == 'sheets.inspect':
                result = setup.inspect_sheet(ctx, conn, params['url'], params.get('worksheet'),
                                             params.get('template_id'))
            elif kind == 'campaign.plan':
                result = runner.plan_campaign(ctx, conn, job['campaign_id'], progress)
            elif kind == 'campaign.send':
                result = runner.send_campaign(ctx, conn, job['campaign_id'], params['plan_job_id'],
                                              params['confirm_count'], job_id, progress, cancelled)
            else:
                raise AppError(f'unknown job kind {kind!r}')
        except AppError as exc:
            store.finish(conn, job_id, 'failed', code=exc.code, message=exc.message, result=exc.data or None)
            return 1
        except BaseException as exc:   # noqa: BLE001 - a job must always end with a recorded state
            traceback.print_exc()
            store.finish(conn, job_id, 'failed', code='INTERNAL',
                         message=f'{type(exc).__name__}: {sanitize(exc, limit=300)}')
            return 1
        store.finish(conn, job_id, 'cancelled' if isinstance(result, dict) and result.get('cancelled') else 'succeeded',
                     result=result)
        return 0
    finally:
        conn.close()
        lock.release()


def main(argv: list[str]) -> int:
    _quiet_stdout()
    if len(argv) != 2 or not argv[1].isdigit():
        print('usage: python -m backend.jobs.worker <job id>', file=sys.stderr)
        return 2
    return run(int(argv[1]))


if __name__ == '__main__':
    sys.exit(main(sys.argv))
