"""D1 multi-run HTML report and D2 A4 construct protocol card generators."""
from __future__ import annotations

import base64
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core.config import MODULE_BY_ID, TEMPLATES_DIR, WORKSPACE_DIR
from core.files import ensure_workspace_dirs


def _jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )


def build_d1_report(
    project_name: str,
    runs: list[dict[str, Any]],
    title: str = "Infinity Workbench 实验汇总报告 (D1)",
    out_dir: Path | None = None,
) -> dict[str, Any]:
    ensure_workspace_dirs()
    target_dir = out_dir or (WORKSPACE_DIR / "reports")
    target_dir.mkdir(parents=True, exist_ok=True)

    rendered_runs = []
    for r in runs:
        res = r.get("result") or {}
        figs_b64 = []
        for fpath in res.get("figures") or []:
            p = Path(fpath)
            if p.exists() and p.is_file():
                figs_b64.append(base64.b64encode(p.read_bytes()).decode("ascii"))
        mod_spec = MODULE_BY_ID.get(r["module_id"])
        rendered_runs.append(
            {
                "id": r["id"],
                "module_id": r["module_id"],
                "module_name": mod_spec.name if mod_spec else r["module_id"],
                "status": r["status"],
                "summary": r.get("summary") or res.get("summary") or "",
                "metrics": res.get("metrics") or {},
                "tables": res.get("tables") or {},
                "figures_b64": figs_b64,
            }
        )

    env = _jinja_env()
    tmpl = env.get_template("report_d1.html.j2")
    html = tmpl.render(
        title=title,
        project_name=project_name,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        runs=rendered_runs,
    )
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    html_path = target_dir / f"report_d1_{ts}.html"
    html_path.write_text(html, encoding="utf-8")

    pdf_path: Path | None = None
    if importlib.util.find_spec("weasyprint") is not None:
        try:
            import weasyprint  # type: ignore

            pdf_candidate = target_dir / f"report_d1_{ts}.pdf"
            weasyprint.HTML(string=html).write_pdf(str(pdf_candidate))
            pdf_path = pdf_candidate
        except Exception:
            pdf_path = None

    return {"html_path": html_path, "pdf_path": pdf_path, "html": html}


def build_d2_protocol_card(
    construct: dict[str, Any],
    out_dir: Path | None = None,
) -> dict[str, Any]:
    ensure_workspace_dirs()
    target_dir = out_dir or (WORKSPACE_DIR / "reports")
    target_dir.mkdir(parents=True, exist_ok=True)

    seq = str(construct.get("sequence", "")).upper()
    gc = round(100.0 * (seq.count("G") + seq.count("C")) / max(len(seq), 1), 2)
    chunks = []
    for i in range(0, len(seq), 60):
        line = seq[i : i + 60]
        grouped = " ".join(line[j : j + 10] for j in range(0, len(line), 10))
        chunks.append(f"{i + 1:6d}  {grouped}")

    env = _jinja_env()
    tmpl = env.get_template("card_d2.html.j2")
    html = tmpl.render(
        construct=construct,
        length_bp=len(seq),
        gc_percent=gc,
        chunked_sequence="\n".join(chunks),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    )
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(construct.get("name", "construct")))
    html_path = target_dir / f"card_d2_{safe_name}.html"
    html_path.write_text(html, encoding="utf-8")
    return {"html_path": html_path, "html": html}
