"""`schedule.status`: read-only health of the two Windows scheduled tasks (issue #23).

No real scheduled task is needed: the recorded `schtasks` output below is what the command
prints on Windows. The tests also check that only a read-only query runs, with an argument
list, a hidden window and no shell.
"""

import json
import os
import subprocess
import sys

from backend.ipc_contracts import schema, valid
from services import schedule_status

LAST_RUN = "12/14/2026 9:00:01 AM"
RESULT_ZERO = "Last Result:                          0"

RECORDED = f"""Folder: \\
HostName:                             WORKSTATION
TaskName:                             \\Polyspan-Refresh
Next Run Time:                        12/14/2026 9:15:00 AM
Status:                               Ready
Logon Mode:                           Interactive/Background
Last Run Time:                        {LAST_RUN}
Last Result:                          0
Author:                               WORKSTATION\\owner
Task To Run:                          C:\\Polyspan\\python.exe run.py refresh
Run As User:                          WORKSTATION\\owner
"""


class FakeRunner:
    """Stands in for subprocess.run and records every call."""

    def __init__(self, outputs):
        self.outputs = outputs
        self.calls = []

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs))
        name = command[command.index("/tn") + 1]
        output = self.outputs.get(name)
        if isinstance(output, Exception):
            raise output
        if output is None:
            return subprocess.CompletedProcess(
                command, 1, stdout="ERROR: The system cannot find the file specified.", stderr=""
            )
        return subprocess.CompletedProcess(command, 0, stdout=output, stderr="")


def _status(outputs, **kwargs):
    runner = FakeRunner(outputs)
    return schedule_status.status(platform="win32", runner=runner, **kwargs), runner


def _task(result, task_id):
    return next(task for task in result["tasks"] if task["id"] == task_id)


def test_both_tasks_found_with_their_last_run_and_result():
    result, _ = _status(
        {
            schedule_status.REFRESH_TASK: RECORDED,
            schedule_status.TRACKER_TASK: RECORDED.replace(RESULT_ZERO, "Last Result:                          1"),
        }
    )

    assert result["available"] is True
    assert result["reason"] is None
    refresh = _task(result, "refresh")
    assert refresh == {
        "id": "refresh",
        "name": "Polyspan-Refresh",
        "found": True,
        "last_run": LAST_RUN,
        "last_result": 0,
    }
    assert _task(result, "tracker")["last_result"] == 1


def test_a_failed_task_result_is_reported_as_found():
    result, _ = _status(
        {
            schedule_status.REFRESH_TASK: RECORDED.replace(
                RESULT_ZERO, "Last Result:                          267009"
            ),
            schedule_status.TRACKER_TASK: RECORDED,
        }
    )

    assert _task(result, "refresh")["found"] is True
    assert _task(result, "refresh")["last_result"] == 267009


def test_a_missing_task_is_not_found_and_does_not_raise():
    result, _ = _status({schedule_status.REFRESH_TASK: RECORDED})

    missing = _task(result, "tracker")
    assert missing["found"] is False
    assert missing["last_run"] is None
    assert missing["last_result"] is None
    assert result["available"] is True


def test_unexpected_output_keeps_the_task_found_with_empty_fields():
    result, _ = _status(
        {
            schedule_status.REFRESH_TASK: "something else entirely\nno labels here",
            schedule_status.TRACKER_TASK: RECORDED,
        }
    )

    refresh = _task(result, "refresh")
    assert refresh["found"] is True
    assert refresh["last_run"] is None
    assert refresh["last_result"] is None
    assert valid(result, schema("schedule.status", "result"))


def test_malformed_fields_are_not_guessed():
    output = RECORDED.replace(LAST_RUN, "N/A").replace(RESULT_ZERO, "Last Result:                          nope")
    result, _ = _status({schedule_status.REFRESH_TASK: output, schedule_status.TRACKER_TASK: output})

    assert _task(result, "refresh")["last_run"] is None
    assert _task(result, "refresh")["last_result"] is None
    assert valid(result, schema("schedule.status", "result"))


def test_hex_result_code_is_parsed():
    output = RECORDED.replace(RESULT_ZERO, "Last Result:                          0x80070002")
    result, _ = _status({schedule_status.REFRESH_TASK: output, schedule_status.TRACKER_TASK: output})

    assert _task(result, "refresh")["last_result"] == 0x80070002


def test_a_timeout_is_reported_as_not_found():
    result, _ = _status(
        {
            schedule_status.REFRESH_TASK: subprocess.TimeoutExpired("schtasks", schedule_status.TIMEOUT_SECONDS),
            schedule_status.TRACKER_TASK: RECORDED,
        }
    )

    assert _task(result, "refresh")["found"] is False
    assert result["available"] is True


def test_missing_schtasks_is_a_clear_state():
    result, _ = _status(
        {
            schedule_status.REFRESH_TASK: FileNotFoundError("schtasks"),
            schedule_status.TRACKER_TASK: FileNotFoundError("schtasks"),
        }
    )

    assert result["available"] is False
    assert result["reason"] == "schtasks_missing"
    assert all(task["found"] is False for task in result["tasks"])
    assert valid(result, schema("schedule.status", "result"))


def test_a_non_windows_machine_is_a_clear_state_and_runs_nothing():
    def runner(*args, **kwargs):
        raise AssertionError("schtasks must not run on a non-Windows machine")

    result = schedule_status.status(platform="linux", runner=runner)

    assert result["available"] is False
    assert result["reason"] == "not_windows"
    assert [task["id"] for task in result["tasks"]] == ["refresh", "tracker"]
    assert valid(result, schema("schedule.status", "result"))


def test_only_a_read_only_query_is_run():
    _, runner = _status(
        {schedule_status.REFRESH_TASK: RECORDED, schedule_status.TRACKER_TASK: RECORDED}
    )

    assert len(runner.calls) == 2
    for command, _ in runner.calls:
        assert command[0] == "schtasks"
        assert command[1] == "/query"
        assert command[2] == "/tn"
        assert "/create" not in command
        assert "/change" not in command
        assert "/delete" not in command
        assert "/run" not in command
        assert "/end" not in command
        assert not any(option.lower() in ("/create", "/change", "/delete", "/run", "/end") for option in command)


def test_the_command_is_an_argument_array_that_never_uses_a_shell():
    _, runner = _status(
        {schedule_status.REFRESH_TASK: RECORDED, schedule_status.TRACKER_TASK: RECORDED}
    )

    for command, kwargs in runner.calls:
        assert isinstance(command, list)
        assert kwargs["shell"] is False
        assert "|" not in " ".join(command)
        assert "&" not in " ".join(command)


def test_the_child_process_starts_hidden():
    _, runner = _status(
        {schedule_status.REFRESH_TASK: RECORDED, schedule_status.TRACKER_TASK: RECORDED}
    )

    for _, kwargs in runner.calls:
        assert kwargs["creationflags"] & 0x08000000 == 0x08000000


def test_task_definitions_do_not_leak_paths_or_accounts():
    result, _ = _status(
        {schedule_status.REFRESH_TASK: RECORDED, schedule_status.TRACKER_TASK: RECORDED}
    )

    rendered = json.dumps(result)
    assert "C:\\\\Polyspan" not in rendered
    assert "owner" not in rendered
    assert "WORKSTATION" not in rendered
    assert "Author" not in rendered
    assert "Task To Run" not in rendered


def _run_ipc(stdin_data: str):
    env = dict(os.environ)
    return subprocess.run(
        [sys.executable, "-m", "backend.ipc", "--read-only"],
        input=stdin_data,
        text=True,
        capture_output=True,
        env=env,
        timeout=60,
    )


def test_ipc_returns_a_schema_valid_schedule_status():
    hello = json.dumps({"protocol_version": 1, "request_id": "r-1", "method": "hello", "params": {}}) + "\n"
    request = json.dumps({"protocol_version": 1, "request_id": "r-2", "method": "schedule.status", "params": {}}) + "\n"

    proc = _run_ipc(hello + request)

    assert proc.returncode == 0
    response = json.loads(proc.stdout.strip().splitlines()[-1])
    assert response["ok"] is True
    assert [task["id"] for task in response["result"]["tasks"]] == ["refresh", "tracker"]
    assert valid(response["result"], schema("schedule.status", "result"))


def test_ipc_rejects_unknown_params_for_schedule_status():
    hello = json.dumps({"protocol_version": 1, "request_id": "r-1", "method": "hello", "params": {}}) + "\n"
    request = json.dumps(
        {"protocol_version": 1, "request_id": "r-2", "method": "schedule.status", "params": {"delete": True}}
    ) + "\n"

    proc = _run_ipc(hello + request)

    response = json.loads(proc.stdout.strip().splitlines()[-1])
    assert response["ok"] is False
    assert response["error"]["code"] == "VALIDATION_FAILED"
