"""Application layout: session initialization, topbar, grouped sidebar, right task rail, statusbar."""
from __future__ import annotations

from typing import Any

import streamlit as st

from core import db
from core.config import APP_NAME, APP_VERSION, MODULE_GROUPS, MODULES
from core.env_check import is_module_ready, self_check
from core.extensions import discover_custom_adapters
from core.tasks import cancel_run, retry_run
from ui.components import status_badge_html


def init_state(projects: list[dict[str, Any]]) -> None:
    if "page" not in st.session_state:
        st.session_state["page"] = "home"
    if "active_module" not in st.session_state:
        st.session_state["active_module"] = "M1"
    if "theme" not in st.session_state:
        st.session_state["theme"] = "light"
    if "selected_project_id" not in st.session_state or (
        projects and st.session_state["selected_project_id"] not in {p["id"] for p in projects}
    ):
        st.session_state["selected_project_id"] = projects[0]["id"] if projects else ""
    if "active_run_id" not in st.session_state:
        st.session_state["active_run_id"] = ""


def render_topbar(projects: list[dict[str, Any]]) -> None:
    c1, c2, c3, c4 = st.columns([2.6, 2.2, 1.2, 1.0])
    with c1:
        st.markdown(f"### ∞ {APP_NAME} <span class='iw-badge'>v{APP_VERSION}</span>", unsafe_allow_html=True)
    with c2:
        if projects:
            id_to_name = {p["id"]: p["name"] for p in projects}
            ids = [p["id"] for p in projects]
            cur = st.session_state.get("selected_project_id")
            idx = ids.index(cur) if cur in ids else 0
            chosen = st.selectbox(
                "当前项目",
                options=ids,
                index=idx,
                format_func=lambda pid: id_to_name.get(pid, pid),
                label_visibility="collapsed",
                key="topbar_project_select",
            )
            st.session_state["selected_project_id"] = chosen
        else:
            st.info("暂无项目，请在首页加载示例或新建项目。")
    with c3:
        if st.button("🏠 工作台首页", use_container_width=True, key="nav_home_top"):
            st.session_state["page"] = "home"
            st.rerun()
    with c4:
        cur_theme = st.session_state.get("theme", "light")
        label = "🌙 暗色" if cur_theme == "light" else "☀️ 亮色"
        if st.button(label, use_container_width=True, key="toggle_theme_btn"):
            st.session_state["theme"] = "dark" if cur_theme == "light" else "light"
            st.rerun()


def render_sidebar() -> None:
    check_report = self_check()
    with st.sidebar:
        st.markdown("## 导航工作区")
        nav_cols = st.columns(2)
        if nav_cols[0].button("🧬 构建体", use_container_width=True, key="sb_construct"):
            st.session_state["page"] = "construct"
            st.rerun()
        if nav_cols[1].button("📄 报告/卡", use_container_width=True, key="sb_reports"):
            st.session_state["page"] = "reports"
            st.rerun()
        if st.button("⚙️ 设置与扩展自检", use_container_width=True, key="sb_settings"):
            st.session_state["page"] = "settings"
            st.rerun()

        st.divider()
        for grp in MODULE_GROUPS:
            st.markdown(f"**{grp}**")
            for mod in [m for m in MODULES if m.group == grp]:
                ready, _detail = is_module_ready(mod.id, check_report)
                suffix = "" if ready else " (可扩展·未配)"
                btn_type = (
                    "primary"
                    if st.session_state.get("page") == "module"
                    and st.session_state.get("active_module") == mod.id
                    else "secondary"
                )
                if st.button(
                    f"{mod.id} · {mod.name}{suffix}",
                    key=f"sb_mod_{mod.id}",
                    type=btn_type,
                    use_container_width=True,
                ):
                    st.session_state["page"] = "module"
                    st.session_state["active_module"] = mod.id
                    st.rerun()

        custom_plugins = [p for p in discover_custom_adapters() if "module_id" in p]
        if custom_plugins:
            st.divider()
            st.markdown("**用户扩展插件**")
            for plg in custom_plugins:
                mid = plg["module_id"]
                if st.button(f"{mid} · {plg['name']}", key=f"sb_plg_{mid}", use_container_width=True):
                    st.session_state["page"] = "module"
                    st.session_state["active_module"] = mid
                    st.rerun()


def render_right_rail() -> None:
    st.markdown("#### 📋 任务队列与记录")
    pid = st.session_state.get("selected_project_id", "")
    runs = db.list_runs(project_id=pid or None, limit=12)
    if not runs:
        st.caption("当前项目还没有运行记录。")
        return

    for r in runs:
        with st.container(border=True):
            st.markdown(
                f"**{r['module_id']}** &nbsp; {status_badge_html(r['status'])}<br>"
                f"<span style='font-size:0.82rem;color:var(--iw-muted);'>{r.get('summary') or r['id']}</span>",
                unsafe_allow_html=True,
            )
            c1, c2, c3 = st.columns(3)
            if c1.button("查看", key=f"rail_view_{r['id']}", use_container_width=True):
                st.session_state["active_run_id"] = r["id"]
                st.session_state["active_module"] = r["module_id"]
                st.session_state["page"] = "module"
                st.rerun()
            if r["status"] in ("failed", "partial", "cancelled"):
                if c2.button("重试", key=f"rail_retry_{r['id']}", use_container_width=True):
                    new_run = retry_run(r["id"])
                    if new_run:
                        st.session_state["active_run_id"] = new_run["id"]
                    st.rerun()
            elif r["status"] in ("queued", "running"):
                if c3.button("取消", key=f"rail_cancel_{r['id']}", use_container_width=True):
                    cancel_run(r["id"])
                    st.rerun()


def render_statusbar() -> None:
    pid = st.session_state.get("selected_project_id", "")
    runs = db.list_runs(project_id=pid or None, limit=100)
    st.markdown(
        f"""
        <div class="iw-statusbar">
          <span>本地离线模式 · 数据保存在 workspace/ · 无云端同步或遥测</span>
          <span>当前项目累计运行记录：{len(runs)} 次</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
