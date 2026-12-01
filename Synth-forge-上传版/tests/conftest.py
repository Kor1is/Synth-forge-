"""Pytest configuration keeping all test state inside tmp_path (never polluting repo workspace)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def isolated_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ws = tmp_path / "workspace"
    runs = ws / "runs"
    tmp = ws / "tmp"
    plugins = ws / "plugins"
    db_file = ws / "workbench.sqlite3"
    ext_cfg = ws / "extensions_config.json"

    for d in (ws, runs, tmp, plugins):
        d.mkdir(parents=True, exist_ok=True)

    import core.config as cfg
    import core.db as db_mod
    import core.files as files_mod
    import core.extensions as ext_mod
    import core.logging_utils as log_mod
    import adapters.deliverables as deliv_mod

    for mod in (cfg, db_mod, files_mod, ext_mod, log_mod, deliv_mod):
        if hasattr(mod, "WORKSPACE_DIR"):
            monkeypatch.setattr(mod, "WORKSPACE_DIR", ws)
        if hasattr(mod, "RUNS_DIR"):
            monkeypatch.setattr(mod, "RUNS_DIR", runs)
        if hasattr(mod, "TMP_DIR"):
            monkeypatch.setattr(mod, "TMP_DIR", tmp)
        if hasattr(mod, "PLUGINS_DIR"):
            monkeypatch.setattr(mod, "PLUGINS_DIR", plugins)
        if hasattr(mod, "DB_PATH"):
            monkeypatch.setattr(mod, "DB_PATH", db_file)
        if hasattr(mod, "EXTENSIONS_CONFIG_PATH"):
            monkeypatch.setattr(mod, "EXTENSIONS_CONFIG_PATH", ext_cfg)

    db_mod.init_db(db_file)
    return ws
