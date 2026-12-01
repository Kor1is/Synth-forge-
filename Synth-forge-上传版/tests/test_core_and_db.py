"""Core infrastructure, DB, task lifecycle, extensions SDK, and deliverables tests."""
from __future__ import annotations

import time
from pathlib import Path

from adapters.deliverables import build_d1_report, build_d2_protocol_card
from core import db
from core.demo_loader import load_demo_project
from core.env_check import self_check
from core.extensions import discover_custom_adapters, load_extension_config, save_extension_config
from core.logging_utils import scrub_sensitive_paths
from core.tasks import cancel_run, execute_module_run, retry_run, submit_async_run


def test_self_check_core_ready():
    report = self_check()
    assert report["summary"]["core_ready"] is True
    assert "streamlit" in report["core"]


def test_demo_loader_idempotent():
    p1 = load_demo_project()
    p2 = load_demo_project()
    assert p1["id"] == p2["id"]
    constructs = db.list_constructs(p1["id"])
    assert len(constructs) >= 2
    assert len(db.list_parts(p1["id"])) >= 4


def test_task_lifecycle_and_sha256():
    proj = load_demo_project()
    run = execute_module_run(proj["id"], "M1", {"sequence": "ATGGCGAGCAAACTGATCGTGAACGGCACCAAATTTGAATAA"})
    assert run["status"] == "done"
    assert run["result"]["artifacts"]
    for art in run["result"]["artifacts"]:
        assert len(art["sha256"]) == 64


def test_task_retry_and_cancel():
    proj = load_demo_project()
    failed = execute_module_run(proj["id"], "M1", {"sequence": "AT"})
    assert failed["status"] == "failed"
    retried = retry_run(failed["id"])
    assert retried is not None
    assert retried["id"] != failed["id"]

    queued = db.create_run(proj["id"], "M1", {"sequence": "ATGGCGAGCAAACTGTAA"}, status="queued")
    cancelled = cancel_run(queued["id"])
    assert cancelled is not None
    assert cancelled["status"] == "cancelled"


def test_async_submit_completes():
    proj = load_demo_project()
    rec = submit_async_run(proj["id"], "M5", {"calc_mode": "moles", "mass_ng": 100.0, "length_bp": 3000})
    for _ in range(40):
        cur = db.get_run(rec["id"])
        if cur and cur["status"] == "done":
            break
        time.sleep(0.05)
    cur = db.get_run(rec["id"])
    assert cur is not None and cur["status"] == "done"


def test_log_scrubbing():
    from core.config import ROOT_DIR

    raw = f"Error at {ROOT_DIR / 'secret.txt'} under {Path.home()}"
    scrubbed = scrub_sensitive_paths(raw)
    assert str(ROOT_DIR) not in scrubbed
    assert str(Path.home()) not in scrubbed
    assert "<PROJECT_ROOT>" in scrubbed


def test_extension_config_and_custom_plugin(isolated_workspace: Path):
    saved = save_extension_config({"colabfold_bin": "/opt/cf_bin", "timeout_sec": 120})
    assert saved["timeout_sec"] == 120
    loaded = load_extension_config()
    assert loaded["colabfold_bin"] == "/opt/cf_bin"

    plugin_file = isolated_workspace / "plugins" / "custom_ping.py"
    plugin_file.write_text(
        "from adapters.base import AdapterResult, BaseAdapter\n"
        "class PingAdapter(BaseAdapter):\n"
        "    module_id = 'EXT_PING'\n"
        "    name = 'Ping'\n"
        "    def run(self, params, run_dir, log_fn=None):\n"
        "        return AdapterResult(status='done', summary='pong', metrics={'ok': 1})\n",
        encoding="utf-8",
    )
    found = discover_custom_adapters(isolated_workspace / "plugins")
    assert any(p.get("module_id") == "EXT_PING" for p in found)


def test_d1_and_d2_deliverables():
    proj = load_demo_project()
    r1 = execute_module_run(proj["id"], "M1", {"sequence": "ATGGCGAGCAAACTGATCGTGAACGGCACCAAATTTGAATAA"})
    d1 = build_d1_report(proj["name"], [r1])
    assert d1["html_path"].exists()
    assert "Infinity Workbench" in d1["html"]

    c = db.list_constructs(proj["id"])[0]
    d2 = build_d2_protocol_card(c)
    assert d2["html_path"].exists()
    assert c["name"] in d2["html"]
