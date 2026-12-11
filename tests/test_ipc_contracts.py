import json
import subprocess
import sys
from pathlib import Path

import pytest

from backend.ipc_contracts import METHODS, schema, valid

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = json.loads((ROOT / "contracts/examples/messages.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("example", EXAMPLES, ids=[example["name"] for example in EXAMPLES])
def test_shared_example(example):
    value = example["value"]
    if example["type"] == "request":
        matched = (valid(value, schema("protocol", "request")) and value["method"] in METHODS
                   and valid(value["params"], schema(value["method"], "params")))
    elif example["type"] == "event":
        matched = valid(value, schema("job-events", "event"))
    else:
        matched = (valid(value, schema("protocol", "failure"))
                   or (valid(value, schema("protocol", "success"))
                       and valid(value["result"], schema(example["method"], "result"))))
    assert matched is example["valid"]


def test_generated_types_match_shared_schemas():
    subprocess.run([sys.executable, "scripts/generate-ipc-types.py", "--check"], cwd=ROOT, check=True)


def test_send_requires_the_matching_stored_plan_token_and_count():
    import sqlite3
    from contextlib import closing

    from backend.application.errors import Conflict
    from backend.application.runner import _check_plan

    token = "0" * 64
    plan = {"token": token, "expires_at": "9999-01-01T00:00:00+00:00", "ready": 3}
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE jobs(id, kind, campaign_id, status, result)")
        conn.execute("INSERT INTO jobs VALUES (7, 'campaign.plan', 9, 'succeeded', ?)", (json.dumps(plan),))
        assert _check_plan(conn, 9, 7, 3, token) == plan
        with pytest.raises(Conflict):
            _check_plan(conn, 9, 7, 3, "1" * 64)
        with pytest.raises(Conflict):
            _check_plan(conn, 9, 7, 2, token)
        with pytest.raises(Conflict):
            _check_plan(conn, 9, 7, 3, None)
