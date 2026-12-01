"""Home page: quick project creation, one-click synthetic demo loader, and workflow overview."""
from __future__ import annotations

import streamlit as st

from core import db
from core.config import MODULE_GROUPS, MODULES
from core.demo_loader import load_demo_project
from ui.components import render_page_header


def render_home() -> None:
    render_page_header(
        "Infinity Workbench 合成生物学工作台",
        "本地离线 · 单机可审计 · 部件 → 组装 → 结构/测序验证 → 实验卡 → 汇总报告",
        badge="Local-First",
    )

    c1, c2 = st.columns([1.2, 1.0], gap="medium")
    with c1:
        st.markdown("#### 🚀 快速开始")
        if st.button("✨ 加载合成示例数据 (Demo)", type="primary", use_container_width=True, key="home_load_demo"):
            proj = load_demo_project()
            st.session_state["selected_project_id"] = proj["id"]
            st.success(f"已载入示例项目：{proj['name']}")
            st.rerun()

        with st.form("home_new_project_form"):
            pname = st.text_input("新建项目名称", placeholder="例如：GFP_表达载体优化_2026")
            pdesc = st.text_input("项目简介（可选）", placeholder="记录实验目的或载体背景")
            if st.form_submit_button("创建新项目", use_container_width=True):
                if not pname.strip():
                    st.warning("请输入项目名称。")
                else:
                    created = db.create_project(pname.strip(), pdesc.strip())
                    st.session_state["selected_project_id"] = created["id"]
                    st.success(f"已创建项目：{created['name']}")
                    st.rerun()

    with c2:
        pid = st.session_state.get("selected_project_id", "")
        parts = db.list_parts(pid) if pid else []
        constructs = db.list_constructs(pid) if pid else []
        strains = db.list_strains(pid) if pid else []
        runs = db.list_runs(pid) if pid else []
        st.markdown("#### 📊 当前项目概览")
        m1, m2 = st.columns(2)
        m1.metric("DNA 部件 (Parts)", len(parts))
        m2.metric("构建体 (Constructs)", len(constructs))
        m3, m4 = st.columns(2)
        m3.metric("宿主菌株 (Strains)", len(strains))
        m4.metric("历史运行 (Runs)", len(runs))

    st.divider()
    st.markdown("#### 🧭 功能模块矩阵")
    cols = st.columns(len(MODULE_GROUPS))
    for idx, grp in enumerate(MODULE_GROUPS):
        with cols[idx]:
            st.markdown(f"**{grp}**")
            for mod in [m for m in MODULES if m.group == grp]:
                if st.button(f"{mod.id} {mod.name}", key=f"home_tile_{mod.id}", use_container_width=True):
                    st.session_state["active_module"] = mod.id
                    st.session_state["page"] = "module"
                    st.rerun()
