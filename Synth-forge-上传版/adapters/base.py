"""Base adapter interface and shared plotting/resource helpers."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from core.config import DATA_RES_DIR

# Configure clean fonts without failing if Chinese system fonts vary across OS
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "PingFang SC", "DejaVu Sans", "Arial"]
plt.rcParams["axes.unicode_minus"] = False


@dataclass
class AdapterResult:
    status: str = "done"  # done | partial | failed
    summary: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    figures: list[str] = field(default_factory=list)
    artifacts: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error_code: str = ""
    error_message: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


class BaseAdapter:
    module_id: str = ""
    name: str = ""
    group: str = ""
    description: str = ""

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        raise NotImplementedError


def load_codon_resources() -> dict[str, Any]:
    path = DATA_RES_DIR / "codon_tables.json"
    return json.loads(path.read_text(encoding="utf-8"))


def out_dir_from_run(run_dir: Path) -> Path:
    out = run_dir / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    return out
