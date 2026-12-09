"""The read-only JSON-lines sidecar (issue D2): protocol, errors and read-only guarantees.

Written with ``unittest`` so it runs on a bare interpreter as well as under the
project's pytest command. Nothing here touches the network, Google or a real
database outside a temporary directory.
"""

import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from backend import ipc


def _frame(**request):
    return (json.dumps(request) + "\n").encode("utf-8")


def _parse(response):
    """handle_line returns a dict; serve() serialises it. Accept either here."""
    return response if isinstance(response, dict) else json.loads(response)


class HandleLineTest(unittest.TestCase):
    def test_ping_returns_pong(self):
        response = _parse(ipc.handle_line(_frame(id="1", method="ping")))
        self.assertTrue(response["ok"])
        self.assertEqual(response["result"], {"pong": True})
        self.assertEqual(response["protocol"], ipc.PROTOCOL_VERSION)
        self.assertEqual(response["id"], "1")

    def test_hello_reports_versions_and_methods(self):
        response = _parse(ipc.handle_line(_frame(id="2", method="hello")))
        self.assertTrue(response["ok"])
        result = response["result"]
        self.assertEqual(result["protocolVersion"], ipc.PROTOCOL_VERSION)
        self.assertIn("appVersion", result)
        self.assertEqual(result["methods"], list(ipc.METHODS))
        self.assertTrue(result["readOnly"])

    def test_invalid_json_is_reported_with_a_code(self):
        response = _parse(ipc.handle_line(b"not json\n"))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "invalid_json")

    def test_non_object_request_is_rejected(self):
        response = _parse(ipc.handle_line(b"[1, 2]\n"))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "invalid_request")

    def test_missing_method_is_rejected(self):
        response = _parse(ipc.handle_line(_frame(id="3")))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "missing_method")
        self.assertEqual(response["id"], "3")

    def test_unknown_method_lists_the_supported_ones(self):
        response = _parse(ipc.handle_line(_frame(id="4", method="send_email")))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "unknown_method")
        self.assertIn("hello", response["error"]["message"])

    def test_empty_line_is_rejected(self):
        response = _parse(ipc.handle_line(b"\n"))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "empty_request")

    def test_invalid_utf8_is_rejected(self):
        response = _parse(ipc.handle_line(b"\xff\xfe\n"))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "invalid_encoding")

    def test_line_over_one_mebibyte_is_rejected(self):
        request = {"id": "big", "method": "ping", "pad": "x" * (ipc.MAX_LINE_BYTES + 10)}
        response = _parse(ipc.handle_line((json.dumps(request) + "\n").encode("utf-8")))
        self.assertFalse(response["ok"])
        self.assertEqual(response["error"]["code"], "line_too_long")


class StatusTest(unittest.TestCase):
    def setUp(self):
        self._home = tempfile.TemporaryDirectory()
        self.home = Path(self._home.name)
        self._previous = os.environ.get("POLYSPAN_HOME")
        os.environ["POLYSPAN_HOME"] = str(self.home)
        os.environ.pop("TRACKING_DB_PATH", None)

    def tearDown(self):
        if self._previous is None:
            os.environ.pop("POLYSPAN_HOME", None)
        else:
            os.environ["POLYSPAN_HOME"] = self._previous
        self._home.cleanup()

    def _build_db(self, versions=(1, 2, 3), extra_table=True):
        path = self.home / "data" / "tracking.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        conn.execute(
            "CREATE TABLE schema_migrations("
            "version INTEGER PRIMARY KEY, name TEXT, checksum TEXT, applied_at TEXT)"
        )
        for version in versions:
            conn.execute(
                "INSERT INTO schema_migrations VALUES(?,?,?,?)",
                (version, f"m{version}", "x", "2026-01-01"),
            )
        if extra_table:
            conn.execute("CREATE TABLE sends(id INTEGER PRIMARY KEY)")
        conn.commit()
        conn.close()
        return path

    def test_missing_database_is_reported_and_not_created(self):
        payload = _parse(ipc.handle_line(_frame(id="1", method="status")))["result"]
        self.assertFalse(payload["exists"])
        self.assertFalse(payload["readable"])
        self.assertIsNone(payload["schemaVersion"])
        # A probe must not have side effects.
        self.assertFalse((self.home / "data" / "tracking.db").exists())

    def test_existing_database_reports_schema_version_and_tables(self):
        self._build_db()
        payload = _parse(ipc.handle_line(_frame(id="1", method="status")))["result"]
        self.assertTrue(payload["exists"])
        self.assertTrue(payload["readable"])
        self.assertEqual(payload["schemaVersion"], 3)
        # schema_migrations plus sends; sqlite_% is excluded.
        self.assertEqual(payload["tables"], 2)

    def test_hello_includes_the_schema_version(self):
        self._build_db(versions=(1,))
        result = _parse(ipc.handle_line(_frame(id="1", method="hello")))["result"]
        self.assertEqual(result["schemaVersion"], 1)

    def test_status_does_not_write_to_the_database(self):
        path = self._build_db()
        before = path.stat().st_mtime_ns
        _parse(ipc.handle_line(_frame(id="1", method="status")))
        self.assertEqual(path.stat().st_mtime_ns, before)

    def test_database_without_migration_table_reports_no_version(self):
        path = self.home / "data" / "tracking.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE legacy(id INTEGER)")
        conn.commit()
        conn.close()
        payload = _parse(ipc.handle_line(_frame(id="1", method="status")))["result"]
        self.assertTrue(payload["readable"])
        self.assertIsNone(payload["schemaVersion"])


class ServeTest(unittest.TestCase):
    def test_one_response_per_request_in_order(self):
        stdin = io.BytesIO(
            _frame(id="a", method="ping")
            + _frame(id="b", method="hello")
            + _frame(id="c", method="nope")
        )
        frames = []
        code = ipc.serve(stdin, frames.append)
        self.assertEqual(code, 0)
        self.assertEqual(len(frames), 3)
        ids = [json.loads(frame)["id"] for frame in frames]
        self.assertEqual(ids, ["a", "b", "c"])
        self.assertTrue(frames[0].endswith("\n"))
        self.assertTrue(frames[1].endswith("\n"))
        self.assertTrue(frames[2].endswith("\n"))

    def test_empty_stdin_exits_zero_without_output(self):
        frames = []
        self.assertEqual(ipc.serve(io.BytesIO(b""), frames.append), 0)
        self.assertEqual(frames, [])


class ProcessTest(unittest.TestCase):
    """The real entry point, so the stdout discipline is covered end to end."""

    def test_module_entry_point_keeps_stdout_clean(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ)
            env["POLYSPAN_HOME"] = home
            env.pop("TRACKING_DB_PATH", None)
            completed = subprocess.run(
                [sys.executable, "-m", "backend.ipc"],
                input=_frame(id="1", method="hello") + _frame(id="2", method="status"),
                capture_output=True,
                cwd=str(Path(__file__).resolve().parents[1]),
                env=env,
                timeout=60,
            )
            self.assertEqual(completed.returncode, 0)
            lines = [line for line in completed.stdout.decode("utf-8").splitlines() if line]
            self.assertEqual(len(lines), 2, f"stdout must carry one frame per line: {lines}")
            for line in lines:
                parsed = json.loads(line)
                self.assertIn("protocol", parsed)
                self.assertIn("id", parsed)

    def test_eof_on_stdin_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ)
            env["POLYSPAN_HOME"] = home
            completed = subprocess.run(
                [sys.executable, "-m", "backend.ipc"],
                input=b"",
                capture_output=True,
                cwd=str(Path(__file__).resolve().parents[1]),
                env=env,
                timeout=60,
            )
            self.assertEqual(completed.returncode, 0)
            self.assertEqual(completed.stdout, b"")

    def test_legacy_print_output_cannot_corrupt_stdout(self):
        """A stray print() in inherited code must land on stderr, not between frames."""
        script = (
            "import sys\n"
            "from backend import ipc\n"
            "ipc._claim_stdout()\n"          # what main() does before anything else
            "print('legacy noise')\n"        # plain print
            "sys.stdout.write('more noise\\n')  # direct write to the redirected wrapper\n"
            "sys.stdout.flush()\n"
            "ipc.main()\n"
        )
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ)
            env["POLYSPAN_HOME"] = home
            completed = subprocess.run(
                [sys.executable, "-c", script],
                input=_frame(id="1", method="ping"),
                capture_output=True,
                cwd=str(Path(__file__).resolve().parents[1]),
                env=env,
                timeout=60,
            )
            self.assertEqual(completed.returncode, 0)

            lines = [line for line in completed.stdout.decode("utf-8").splitlines() if line]
            self.assertEqual(len(lines), 1, f"expected exactly one frame, got: {lines}")
            parsed = json.loads(lines[0])
            self.assertEqual(parsed["id"], "1")
            self.assertTrue(parsed["ok"])

            # The noise still has to be recoverable, just on the other stream.
            self.assertIn("legacy noise", completed.stderr.decode("utf-8", "replace"))
            self.assertIn("more noise", completed.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
