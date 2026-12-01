"""Per-run logging with automatic privacy path scrubbing."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from core.config import ROOT_DIR, WORKSPACE_DIR


def scrub_sensitive_paths(text: str) -> str:
    """Scrub local host paths and user home directory before persisting logs."""
    result = text
    replacements = [
        (str(WORKSPACE_DIR), "<WORKSPACE>"),
        (str(WORKSPACE_DIR).replace("\\", "/"), "<WORKSPACE>"),
        (str(ROOT_DIR), "<PROJECT_ROOT>"),
        (str(ROOT_DIR).replace("\\", "/"), "<PROJECT_ROOT>"),
        (str(Path.home()), "<USER_HOME>"),
        (str(Path.home()).replace("\\", "/"), "<USER_HOME>"),
    ]
    for raw, alias in replacements:
        if raw:
            result = result.replace(raw, alias)
    return result


class RunLogger:
    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, message: str, level: str = "INFO") -> None:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        safe_msg = scrub_sensitive_paths(str(message))
        line = f"[{ts}] [{level}] {safe_msg}\n"
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(line)

    def read(self) -> str:
        if not self.log_path.exists():
            return ""
        return self.log_path.read_text(encoding="utf-8")
