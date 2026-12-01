"""Task execution engine: state machine, background runner, logs, SHA-256 artifact registry."""
from __future__ import annotations

import threading
import traceback
from pathlib import Path
from typing import Any

from adapters.registry import get_adapter
from core import db
from core.config import E_CANCELLED, E_EXEC_FAILED
from core.files import create_run_dirs, sha256_file
from core.logging_utils import RunLogger

_CANCEL_FLAGS: dict[str, threading.Event] = {}
_LOCK = threading.Lock()


def _get_cancel_event(run_id: str) -> threading.Event:
    with _LOCK:
        ev = _CANCEL_FLAGS.get(run_id)
        if ev is None:
            ev = threading.Event()
            _CANCEL_FLAGS[run_id] = ev
        return ev


def cancel_run(run_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    ev = _get_cancel_event(run_id)
    ev.set()
    run = db.get_run(run_id, db_path=db_path)
    if run and run["status"] in ("queued", "running"):
        return db.update_run(
            run_id,
            status="cancelled",
            error_code=E_CANCELLED,
            error_message="Run cancelled by user.",
            summary="任务已取消",
            db_path=db_path,
        )
    return run


def execute_module_run(
    project_id: str,
    module_id: str,
    params: dict[str, Any],
    *,
    existing_run_id: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Execute a module synchronously (or inside worker thread) with full DB + artifact audit trail."""
    if existing_run_id:
        run_rec = db.get_run(existing_run_id, db_path=db_path)
        run_id = existing_run_id
    else:
        run_rec = db.create_run(project_id, module_id, params, status="queued", db_path=db_path)
        run_id = run_rec["id"]

    run_dir, inputs_dir, outputs_dir = create_run_dirs(run_id)
    log_path = run_dir / "run.log"
    logger = RunLogger(log_path)
    cancel_ev = _get_cancel_event(run_id)

    db.update_run(run_id, status="running", log_path=str(log_path), db_path=db_path)
    logger.log(f"Started module {module_id} (run_id={run_id})")

    try:
        if cancel_ev.is_set():
            db.update_run(
                run_id,
                status="cancelled",
                error_code=E_CANCELLED,
                error_message="Cancelled before execution.",
                summary="任务已取消",
                db_path=db_path,
            )
            return db.get_run(run_id, db_path=db_path) or {}

        adapter = get_adapter(module_id)
        exec_params = dict(params)
        exec_params["_project_id"] = project_id
        exec_params["_db_path"] = str(db_path) if db_path else ""
        exec_params["_inputs_dir"] = str(inputs_dir)
        exec_params["_outputs_dir"] = str(outputs_dir)

        result = adapter.run(exec_params, run_dir, log_fn=logger.log)

        if cancel_ev.is_set():
            logger.log("Cancellation observed after step.", level="WARN")
            db.update_run(
                run_id,
                status="cancelled",
                error_code=E_CANCELLED,
                error_message="Cancelled by user.",
                summary="任务已取消",
                db_path=db_path,
            )
            return db.get_run(run_id, db_path=db_path) or {}

        # Register artifacts with SHA-256 checksums
        registered_artifacts: list[dict[str, Any]] = []
        for art in result.artifacts:
            art_path = Path(art["path"])
            if art_path.exists() and art_path.is_file():
                digest = sha256_file(art_path)
                size = art_path.stat().st_size
                rec = db.add_artifact(
                    run_id,
                    art.get("name", art_path.name),
                    art.get("kind", "file"),
                    str(art_path),
                    digest,
                    size,
                    db_path=db_path,
                )
                registered_artifacts.append(rec)

        payload = {
            "summary": result.summary,
            "metrics": result.metrics,
            "tables": result.tables,
            "figures": [str(f) for f in result.figures],
            "warnings": result.warnings,
            "artifacts": registered_artifacts,
            "extra": result.extra,
        }
        logger.log(f"Finished with status={result.status}: {result.summary}")
        db.update_run(
            run_id,
            status=result.status,
            result=payload,
            summary=result.summary,
            error_code=result.error_code or "",
            error_message=result.error_message or "",
            db_path=db_path,
        )
    except Exception as exc:
        logger.log(f"Execution exception: {exc}\n{traceback.format_exc()}", level="ERROR")
        db.update_run(
            run_id,
            status="failed",
            error_code=E_EXEC_FAILED,
            error_message=str(exc),
            summary=f"执行失败: {exc}",
            db_path=db_path,
        )
    return db.get_run(run_id, db_path=db_path) or {}


def submit_async_run(
    project_id: str,
    module_id: str,
    params: dict[str, Any],
    db_path: Path | None = None,
) -> dict[str, Any]:
    run_rec = db.create_run(project_id, module_id, params, status="queued", db_path=db_path)
    run_id = run_rec["id"]

    def _worker() -> None:
        execute_module_run(project_id, module_id, params, existing_run_id=run_id, db_path=db_path)

    thread = threading.Thread(target=_worker, daemon=True, name=f"iw-{run_id}")
    thread.start()
    return run_rec


def retry_run(run_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    old = db.get_run(run_id, db_path=db_path)
    if not old:
        return None
    return execute_module_run(old["project_id"], old["module_id"], old["params"], db_path=db_path)
