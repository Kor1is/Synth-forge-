"""Construct Studio page: inspect, import GenBank, create constructs, run M10/M6/M15."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import db
from core.demo_loader import load_demo_project
from core.files import clean_dna_sequence, parse_genbank_text
from core.tasks import execute_module_run
from ui.components import render_empty_state, render_page_header, render_run_result


def render_construct() -> None:
    render_page_header(
        "🧬 构建体工作室 (Construct Studio)",
        "管理质粒/线性构建体、导入 GenBank、查看环形图谱并运行规则校验",
        badge="Constructs",
    )

    pid = st.session_state.get("selected_project_id", "")
    if not pid:
        proj = load_demo_project()
        pid = proj["id"]
        st.session_state["selected_project_id"] = pid

    constructs = db.list_constructs(pid)
    tab_view, tab_new, tab_gb = st.tabs(["构建体列表与分析", "手工新建构建体", "导入 GenBank (.gb)"])

    with tab_view:
        if not constructs:
            render_empty_state("暂无构建体", "可点击首页“加载示例数据”或切换到“新建/导入”标签页创建构建体。")
        else:
            sel_idx = st.selectbox(
                "选择构建体",
                range(len(constructs)),
                format_func=lambda i: f"{constructs[i]['name']} ({len(constructs[i]['sequence'])} bp)",
            )
            c = constructs[sel_idx]
            st.caption(f"拓扑：{'环状' if c['is_circular'] else '线性'} · 备注：{c.get('notes', '')}")
            if c.get("features"):
                st.dataframe(pd.DataFrame(c["features"]), use_container_width=True, hide_index=True)

            b1, b2 = st.columns(2)
            if b1.button("绘制环形质粒图谱 (M10)", type="primary", use_container_width=True):
                run = execute_module_run(pid, "M10", {"name": c["name"], "sequence": c["sequence"], "features": c["features"]})
                st.session_state["construct_last_run"] = run["id"]
            if b2.button("运行 1-based 设计规则检查 (M6)", use_container_width=True):
                run = execute_module_run(pid, "M6", {"sequence": c["sequence"], "features": c["features"]})
                st.session_state["construct_last_run"] = run["id"]

            last_id = st.session_state.get("construct_last_run")
            if last_id:
                run_obj = db.get_run(last_id)
                if run_obj:
                    st.divider()
                    render_run_result(run_obj)

    with tab_new:
        with st.form("new_construct_form"):
            cname = st.text_input("构建体名称", placeholder="例如：pSynth-Reporter-v3")
            cseq = st.text_area("DNA 序列", height=120)
            circ = st.checkbox("环状质粒 (Circular)", value=True)
            notes = st.text_input("备注")
            if st.form_submit_button("保存构建体", type="primary"):
                cleaned = clean_dna_sequence(cseq)
                if not cname.strip() or len(cleaned) < 20:
                    st.warning("请输入名称和至少 20 bp 有效 DNA 序列。")
                else:
                    db.save_construct(pid, cname.strip(), cleaned, is_circular=circ, notes=notes)
                    st.success(f"已保存构建体 {cname.strip()}")
                    st.rerun()

    with tab_gb:
        up = st.file_uploader("上传 GenBank 文件 (.gb / .gbk)", type=["gb", "gbk"])
        if up and st.button("解析并导入 GenBank", type="primary"):
            try:
                parsed = parse_genbank_text(up.getvalue().decode("utf-8", errors="ignore"))
                db.save_construct(
                    pid,
                    parsed["name"],
                    parsed["sequence"],
                    is_circular=parsed["is_circular"],
                    features=parsed["features"],
                    notes=parsed["description"],
                )
                st.success(f"成功导入 {parsed['name']}（{len(parsed['sequence'])} bp，{len(parsed['features'])} 个特征）。")
                st.rerun()
            except Exception as exc:
                st.error(f"GenBank 解析失败：{exc}")
