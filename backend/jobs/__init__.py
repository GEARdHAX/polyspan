"""Background jobs for the desktop app.

A job is a row in the `jobs` table plus one worker process (`python -m backend.jobs.worker <id>`). The worker holds an
OS file lock for its job while it runs (released by the OS if it crashes), so any process can tell a live job from a
dead one. Only one job runs at a time; jobs that send or refresh also take the shared Polyspan run lock.
"""

JOB_KINDS = ('auth.sign_in', 'sheets.inspect', 'campaign.plan', 'campaign.send')
# Jobs that may be stopped by ending their process: they never send. A send is only stopped between two emails.
KILLABLE = ('auth.sign_in', 'sheets.inspect', 'campaign.plan')
ACTIVE = ('queued', 'running')
TERMINAL = ('succeeded', 'failed', 'cancelled', 'interrupted')
