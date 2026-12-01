"""SQLite persistence layer with idempotent schema initialization and CRUD helpers."""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from core.config import DB_PATH
from core.files import ensure_workspace_dirs


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    ensure_workspace_dirs()
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parts (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    part_type TEXT NOT NULL,
    sequence TEXT NOT NULL,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS constructs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    sequence TEXT NOT NULL,
    is_circular INTEGER NOT NULL DEFAULT 1,
    features_json TEXT NOT NULL DEFAULT '[]',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS strains (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    host TEXT NOT NULL,
    genotype TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resources (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    sequence TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    module_id TEXT NOT NULL,
    status TEXT NOT NULL,
    params_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT NOT NULL DEFAULT '{}',
    summary TEXT DEFAULT '',
    error_code TEXT DEFAULT '',
    error_message TEXT DEFAULT '',
    log_path TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    file_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES runs(id) ON DELETE CASCADE
);
"""


def init_db(db_path: Path | None = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        # Idempotent additive check for future columns
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(runs)").fetchall()}
        if "error_code" not in cols:
            conn.execute("ALTER TABLE runs ADD COLUMN error_code TEXT DEFAULT ''")


def list_projects(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]


def create_project(name: str, description: str = "", project_id: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    pid = project_id or _new_id("prj")
    now = _now()
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (pid, name, description, now, now),
        )
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
        return dict(row)


def get_project(project_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return dict(row) if row else None


def list_parts(project_id: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM parts WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def add_part(
    project_id: str,
    name: str,
    part_type: str,
    sequence: str,
    notes: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    pid = _new_id("prt")
    now = _now()
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO parts (id, project_id, name, part_type, sequence, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (pid, project_id, name, part_type, sequence.upper(), notes, now),
        )
        row = conn.execute("SELECT * FROM parts WHERE id = ?", (pid,)).fetchone()
        return dict(row)


def list_constructs(project_id: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM constructs WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["features"] = json.loads(d.get("features_json") or "[]")
            d["is_circular"] = bool(d.get("is_circular", 1))
            out.append(d)
        return out


def get_construct(construct_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        r = conn.execute("SELECT * FROM constructs WHERE id = ?", (construct_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["features"] = json.loads(d.get("features_json") or "[]")
        d["is_circular"] = bool(d.get("is_circular", 1))
        return d


def save_construct(
    project_id: str,
    name: str,
    sequence: str,
    is_circular: bool = True,
    features: list[dict[str, Any]] | None = None,
    notes: str = "",
    construct_id: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    cid = construct_id or _new_id("cst")
    now = _now()
    feat_json = json.dumps(features or [], ensure_ascii=False)
    with get_conn(db_path) as conn:
        existing = conn.execute("SELECT id FROM constructs WHERE id = ?", (cid,)).fetchone()
        if existing:
            conn.execute(
                """UPDATE constructs
                   SET name = ?, sequence = ?, is_circular = ?, features_json = ?, notes = ?, updated_at = ?
                   WHERE id = ?""",
                (name, sequence.upper(), int(is_circular), feat_json, notes, now, cid),
            )
        else:
            conn.execute(
                """INSERT INTO constructs
                   (id, project_id, name, sequence, is_circular, features_json, notes, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (cid, project_id, name, sequence.upper(), int(is_circular), feat_json, notes, now, now),
            )
    return get_construct(cid, db_path=db_path) or {}


def list_strains(project_id: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM strains WHERE project_id = ? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def add_strain(
    project_id: str,
    name: str,
    host: str,
    genotype: str = "",
    notes: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    sid = _new_id("str")
    now = _now()
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO strains (id, project_id, name, host, genotype, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sid, project_id, name, host, genotype, notes, now),
        )
        row = conn.execute("SELECT * FROM strains WHERE id = ?", (sid,)).fetchone()
        return dict(row)


def list_resources(query: str = "", category: str = "", db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        sql = "SELECT * FROM resources WHERE 1=1"
        args: list[Any] = []
        if category and category != "全部":
            sql += " AND category = ?"
            args.append(category)
        if query.strip():
            sql += " AND (name LIKE ? OR metadata_json LIKE ?)"
            q = f"%{query.strip()}%"
            args.extend([q, q])
        sql += " ORDER BY created_at DESC"
        rows = conn.execute(sql, args).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["metadata"] = json.loads(d.get("metadata_json") or "{}")
            out.append(d)
        return out


def add_resource(
    name: str,
    category: str,
    sequence: str,
    metadata: dict[str, Any] | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    rid = _new_id("res")
    now = _now()
    meta_json = json.dumps(metadata or {}, ensure_ascii=False)
    with get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO resources (id, name, category, sequence, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (rid, name, category, sequence.upper(), meta_json, now),
        )
        row = conn.execute("SELECT * FROM resources WHERE id = ?", (rid,)).fetchone()
        d = dict(row)
        d["metadata"] = json.loads(d.get("metadata_json") or "{}")
        return d


def create_run(
    project_id: str,
    module_id: str,
    params: dict[str, Any],
    run_id: str | None = None,
    log_path: str = "",
    status: str = "queued",
    db_path: Path | None = None,
) -> dict[str, Any]:
    rid = run_id or _new_id("run")
    now = _now()
    with get_conn(db_path) as conn:
        conn.execute(
            """INSERT INTO runs
               (id, project_id, module_id, status, params_json, result_json, summary, error_code, error_message, log_path, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, '{}', '', '', '', ?, ?, ?)""",
            (rid, project_id, module_id, status, json.dumps(params, ensure_ascii=False), log_path, now, now),
        )
    return get_run(rid, db_path=db_path) or {}


def update_run(
    run_id: str,
    *,
    status: str | None = None,
    result: dict[str, Any] | None = None,
    summary: str | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
    log_path: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    fields: list[str] = []
    values: list[Any] = []
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if result is not None:
        fields.append("result_json = ?")
        values.append(json.dumps(result, ensure_ascii=False))
    if summary is not None:
        fields.append("summary = ?")
        values.append(summary)
    if error_code is not None:
        fields.append("error_code = ?")
        values.append(error_code)
    if error_message is not None:
        fields.append("error_message = ?")
        values.append(error_message)
    if log_path is not None:
        fields.append("log_path = ?")
        values.append(log_path)
    fields.append("updated_at = ?")
    values.append(_now())
    values.append(run_id)
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE runs SET {', '.join(fields)} WHERE id = ?", values)
    return get_run(run_id, db_path=db_path)


def get_run(run_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        r = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["params"] = json.loads(d.get("params_json") or "{}")
        d["result"] = json.loads(d.get("result_json") or "{}")
        return d


def list_runs(project_id: str | None = None, limit: int = 50, db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        if project_id:
            rows = conn.execute(
                "SELECT * FROM runs WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["params"] = json.loads(d.get("params_json") or "{}")
            d["result"] = json.loads(d.get("result_json") or "{}")
            out.append(d)
        return out


def add_artifact(
    run_id: str,
    name: str,
    kind: str,
    file_path: str,
    sha256: str,
    size_bytes: int,
    db_path: Path | None = None,
) -> dict[str, Any]:
    aid = _new_id("art")
    now = _now()
    with get_conn(db_path) as conn:
        conn.execute(
            """INSERT INTO artifacts (id, run_id, name, kind, file_path, sha256, size_bytes, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (aid, run_id, name, kind, file_path, sha256, size_bytes, now),
        )
        row = conn.execute("SELECT * FROM artifacts WHERE id = ?", (aid,)).fetchone()
        return dict(row)


def list_artifacts(run_id: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM artifacts WHERE run_id = ? ORDER BY created_at ASC", (run_id,)
        ).fetchall()
        return [dict(r) for r in rows]
