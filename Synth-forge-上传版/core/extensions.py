"""Standardized External Extension SDK & workspace plugin discovery."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from core.config import EXTENSIONS_CONFIG_PATH, PLUGINS_DIR
from core.files import ensure_workspace_dirs

DEFAULT_EXTENSION_CONFIG: dict[str, Any] = {
    "colabfold_bin": "",
    "java_bin": "",
    "cello_cmd": "",
    "timeout_sec": 300,
    "extra_env": {},
}


def load_extension_config(config_path: Path | None = None) -> dict[str, Any]:
    target = config_path or EXTENSIONS_CONFIG_PATH
    cfg = dict(DEFAULT_EXTENSION_CONFIG)
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    # Environment variable fallback (never persisted back to repo)
    if not cfg.get("colabfold_bin"):
        cfg["colabfold_bin"] = os.environ.get("COLABFOLD_BIN") or os.environ.get("IW_COLABFOLD_BIN") or ""
    if not cfg.get("java_bin"):
        cfg["java_bin"] = os.environ.get("IW_JAVA_BIN") or ""
    if not cfg.get("cello_cmd"):
        cfg["cello_cmd"] = os.environ.get("IW_CELLO_CMD") or ""
    return cfg


def save_extension_config(data: dict[str, Any], config_path: Path | None = None) -> dict[str, Any]:
    ensure_workspace_dirs()
    target = config_path or EXTENSIONS_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    clean = {
        "colabfold_bin": str(data.get("colabfold_bin", "")).strip(),
        "java_bin": str(data.get("java_bin", "")).strip(),
        "cello_cmd": str(data.get("cello_cmd", "")).strip(),
        "timeout_sec": max(10, int(data.get("timeout_sec", 300) or 300)),
        "extra_env": dict(data.get("extra_env") or {}),
    }
    target.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    return clean


def resolve_binary(configured: str, fallback_names: tuple[str, ...]) -> str | None:
    if configured:
        p = Path(configured)
        if p.exists() and p.is_file():
            return str(p)
        found = shutil.which(configured)
        if found:
            return found
        return None
    for name in fallback_names:
        found = shutil.which(name)
        if found:
            return found
    return None


def probe_binary(cmd_or_path: str | None, version_args: tuple[str, ...] = ("--version",)) -> tuple[bool, str]:
    if not cmd_or_path:
        return False, "not configured / not on PATH"
    resolved = resolve_binary(cmd_or_path, (cmd_or_path,))
    if not resolved:
        return False, f"executable not found: {cmd_or_path}"
    try:
        proc = subprocess.run(
            [resolved, *version_args],
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = (proc.stdout or proc.stderr or "").strip().splitlines()
        first_line = output[0] if output else f"exit={proc.returncode}"
        return proc.returncode == 0, first_line[:160]
    except Exception as exc:
        return False, str(exc)[:160]


def run_external_command(
    cmd: list[str],
    cwd: Path,
    timeout: int = 300,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_overrides:
        for k, v in env_overrides.items():
            env[str(k)] = str(v)
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def discover_custom_adapters(plugins_dir: Path | None = None) -> list[dict[str, Any]]:
    """Discover optional user-provided adapter classes inside workspace/plugins/*.py."""
    target_dir = plugins_dir or PLUGINS_DIR
    if not target_dir.exists():
        return []
    discovered: list[dict[str, Any]] = []
    for py_file in sorted(target_dir.glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"iw_plugin_{py_file.stem}", py_file)
            if not spec or not spec.loader:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            for attr_name in dir(mod):
                obj = getattr(mod, attr_name)
                if (
                    isinstance(obj, type)
                    and hasattr(obj, "module_id")
                    and hasattr(obj, "run")
                    and obj.__name__ != "BaseAdapter"
                ):
                    discovered.append(
                        {
                            "module_id": getattr(obj, "module_id"),
                            "name": getattr(obj, "name", obj.__name__),
                            "group": getattr(obj, "group", "分析"),
                            "description": getattr(obj, "description", "自定义扩展插件"),
                            "cls": obj,
                            "source": py_file.name,
                        }
                    )
        except Exception as exc:
            discovered.append({"error": str(exc), "source": py_file.name})
    return discovered
