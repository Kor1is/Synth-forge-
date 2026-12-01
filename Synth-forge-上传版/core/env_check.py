"""Runtime dependency self-check for core packages and optional external tools."""
from __future__ import annotations

import importlib
from typing import Any

from core.extensions import load_extension_config, probe_binary, resolve_binary

CORE_PACKAGES = (
    "streamlit",
    "pandas",
    "numpy",
    "matplotlib",
    "Bio",
    "jinja2",
    "openpyxl",
    "PIL",
    "biotite",
)


def _check_python_pkg(mod_name: str) -> dict[str, str]:
    try:
        mod = importlib.import_module(mod_name)
        ver = getattr(mod, "__version__", "installed")
        return {"status": "ready", "detail": str(ver)}
    except ImportError as exc:
        return {"status": "missing", "detail": str(exc)}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


def self_check() -> dict[str, Any]:
    core_status = {pkg: _check_python_pkg(pkg) for pkg in CORE_PACKAGES}
    ext_cfg = load_extension_config()

    cobra_status = _check_python_pkg("cobra")
    dnaweaver_status = _check_python_pkg("dnaweaver")
    weasyprint_status = _check_python_pkg("weasyprint")

    colabfold_path = resolve_binary(ext_cfg.get("colabfold_bin", ""), ("colabfold_batch",))
    if colabfold_path:
        ok, detail = probe_binary(colabfold_path, ("--help",))
        colabfold_status = {"status": "ready" if ok else "error", "detail": detail}
    else:
        colabfold_status = {"status": "missing", "detail": "colabfold_batch not found (optional M7)"}

    java_path = resolve_binary(ext_cfg.get("java_bin", ""), ("java",))
    cello_path = resolve_binary(ext_cfg.get("cello_cmd", ""), ("cello",))
    if java_path and cello_path:
        ok_j, det_j = probe_binary(java_path, ("-version",))
        cello_status = {"status": "ready" if ok_j else "error", "detail": f"java={det_j}"}
    else:
        missing_parts = []
        if not java_path:
            missing_parts.append("java")
        if not cello_path:
            missing_parts.append("cello")
        cello_status = {
            "status": "missing",
            "detail": f"missing {', '.join(missing_parts)} (optional M12)",
        }

    optional_status = {
        "cobra": cobra_status,
        "colabfold": colabfold_status,
        "cello": cello_status,
        "dnaweaver": dnaweaver_status,
        "weasyprint": weasyprint_status,
    }
    core_ready = all(v["status"] == "ready" for v in core_status.values())
    return {
        "core": core_status,
        "optional": optional_status,
        "summary": {
            "core_ready": core_ready,
            "optional_ready_count": sum(1 for v in optional_status.values() if v["status"] == "ready"),
        },
    }


def is_module_ready(module_id: str, report: dict[str, Any] | None = None) -> tuple[bool, str]:
    check = report or self_check()
    if module_id == "M4":
        st = check["optional"]["cobra"]
        return st["status"] == "ready", st["detail"]
    if module_id == "M7":
        st = check["optional"]["colabfold"]
        return st["status"] == "ready", st["detail"]
    if module_id == "M12":
        st = check["optional"]["cello"]
        return st["status"] == "ready", st["detail"]
    return True, "ready"
