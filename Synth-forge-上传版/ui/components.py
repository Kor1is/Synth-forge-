"""Twelve reusable UI components and seven run/module UI states."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from core.logging_utils import RunLogger

STATUS_MAP = {
    "done": ("已完成", "iw-badge-ok"),
    "partial": ("部分完成 (降级)", "iw-badge-warn"),
    "running": ("运行中", "iw-badge-accent"),
    "queued": ("排队中", "iw-badge-accent"),
    "failed": ("失败", "iw-badge-err"),
    "cancelled": ("已取消", "iw-badge-warn"),
    "missing": ("未就绪", "iw-badge-warn"),
}


def status_badge_html(status: str) -> str:
    label, cls = STATUS_MAP.get(status, (status, ""))
    return f'<span class="iw-badge {cls}">{label}</span>'


def render_page_header(title: str, subtitle: str = "", badge: str = "") -> None:
    badge_html = f'<span class="iw-badge iw-badge-accent">{badge}</span>' if badge else ""
    st.markdown(
        f"""
        <div class="iw-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
            <div>
              <h2 style="margin:0;font-size:1.35rem;">{title}</h2>
              <div style="color:var(--iw-muted);font-size:0.9rem;margin-top:4px;">{subtitle}</div>
            </div>
            <div>{badge_html}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, message: str) -> None:
    st.markdown(
        f"""
        <div class="iw-card-muted">
          <strong>{title}</strong>
          <div style="color:var(--iw-muted);font-size:0.9rem;margin-top:4px;">{message}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_strip(metrics: dict[str, Any]) -> None:
    if not metrics:
        return
    items = list(metrics.items())
    cols = st.columns(min(4, len(items)))
    for idx, (k, v) in enumerate(items):
        cols[idx % len(cols)].metric(str(k), str(v))


def render_warnings_banner(warnings: list[str]) -> None:
    for w in warnings:
        st.warning(w)


def render_error_panel(error_code: str, error_message: str, remediation: str = "") -> None:
    st.error(f"[{error_code or 'ERROR'}] {error_message}")
    if remediation:
        st.info(remediation)


def render_table_card(title: str, rows: list[dict[str, Any]]) -> None:
    st.markdown(f"**{title}**")
    if not rows:
        st.caption("暂无明细数据。")
        return
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_figure_gallery(figures: list[str]) -> None:
    valid = [Path(f) for f in figures if Path(f).exists()]
    if not valid:
        return
    cols = st.columns(min(2, len(valid)))
    for idx, p in enumerate(valid):
        cols[idx % len(cols)].image(str(p), caption=p.name, use_container_width=True)


def render_artifact_downloads(artifacts: list[dict[str, Any]], key_prefix: str = "art") -> None:
    if not artifacts:
        return
    st.markdown("**生成产物与 SHA-256 校验**")
    for idx, art in enumerate(artifacts):
        p = Path(art.get("file_path") or art.get("path") or "")
        if not p.exists():
            continue
        c1, c2 = st.columns([3, 1])
        sha = str(art.get("sha256", ""))[:12]
        c1.caption(f"{art.get('name', p.name)} · {art.get('size_bytes', p.stat().st_size)} B · sha256:{sha}")
        c2.download_button(
            label="下载",
            data=p.read_bytes(),
            file_name=p.name,
            key=f"{key_prefix}_{idx}_{p.name}",
            use_container_width=True,
        )


def render_log_drawer(log_path: str) -> None:
    if not log_path:
        return
    p = Path(log_path)
    if not p.exists():
        return
    with st.expander("查看运行日志 (已自动隐私脱敏)", expanded=False):
        st.code(RunLogger(p).read(), language="text")


def render_run_result(run: dict[str, Any]) -> None:
    if not run:
        render_empty_state("暂无运行结果", "请先选择模块或填写参数后运行。")
        return

    res = run.get("result") or {}
    st.markdown(
        f'<div class="iw-card"><strong>运行状态：</strong> {status_badge_html(run["status"])} &nbsp; '
        f'<span class="iw-mono" style="color:var(--iw-muted);font-size:0.82rem;">{run["id"]}</span>'
        f'<div style="margin-top:6px;">{run.get("summary") or res.get("summary") or ""}</div></div>',
        unsafe_allow_html=True,
    )

    if run["status"] == "failed":
        render_error_panel(run.get("error_code", ""), run.get("error_message", ""))
    render_warnings_banner(res.get("warnings") or [])
    render_metric_strip(res.get("metrics") or {})
    render_figure_gallery(res.get("figures") or [])
    for tname, rows in (res.get("tables") or {}).items():
        render_table_card(tname, rows)
    render_artifact_downloads(res.get("artifacts") or [], key_prefix=run["id"])
    render_log_drawer(run.get("log_path", ""))


def render_dependency_chip(name: str, status: str, detail: str) -> None:
    st.markdown(
        f'<div class="iw-card-muted" style="display:flex;justify-content:space-between;align-items:center;">'
        f'<div><strong>{name}</strong><div style="color:var(--iw-muted);font-size:0.82rem;">{detail}</div></div>'
        f'<div>{status_badge_html(status)}</div></div>',
        unsafe_allow_html=True,
    )
