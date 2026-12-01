"""Reports & A4 Protocol Cards page (D1 & D2 deliverables)."""
from __future__ import annotations

import streamlit as st

from adapters.deliverables import build_d1_report, build_d2_protocol_card
from core import db
from core.demo_loader import load_demo_project
from ui.components import render_empty_state, render_page_header


def render_reports() -> None:
    render_page_header(
        "📄 报告与 A4 实验卡 (D1 / D2)",
        "生成多任务汇总 HTML/PDF 实验报告 (D1) 与带 60 bp 分块序列和签名栏的 A4 湿实验卡 (D2)",
        badge="Deliverables",
    )

    pid = st.session_state.get("selected_project_id", "")
    if not pid:
        proj = load_demo_project()
        pid = proj["id"]
        st.session_state["selected_project_id"] = pid

    project = db.get_project(pid) or {"name": "Infinity Workbench Project"}
    runs = db.list_runs(pid, limit=30)
    constructs = db.list_constructs(pid)

    tab_d1, tab_d2 = st.tabs(["D1 · 多 Run 实验汇总报告", "D2 · A4 湿实验卡"])

    with tab_d1:
        if not runs:
            render_empty_state("暂无运行记录", "请先运行至少一个分析或验证模块，再勾选生成汇总报告。")
        else:
            title = st.text_input("报告标题", value=f"{project['name']} - 实验验证报告")
            run_labels = {r["id"]: f"{r['module_id']} | {r['status']} | {r.get('summary', '')[:42]}" for r in runs}
            selected_ids = st.multiselect(
                "勾选要纳入报告的运行记录",
                options=[r["id"] for r in runs],
                default=[r["id"] for r in runs[:3]],
                format_func=lambda rid: run_labels.get(rid, rid),
            )
            if st.button("生成 D1 汇总报告", type="primary", key="gen_d1_btn"):
                chosen_runs = [r for r in runs if r["id"] in selected_ids]
                out = build_d1_report(project["name"], chosen_runs, title=title)
                st.success(f"报告已生成：{out['html_path'].name}")
                c1, c2 = st.columns(2)
                c1.download_button(
                    "下载 HTML 报告（支持浏览器 Ctrl+P 另存为 PDF）",
                    data=out["html_path"].read_bytes(),
                    file_name=out["html_path"].name,
                    mime="text/html",
                    use_container_width=True,
                )
                if out["pdf_path"] and out["pdf_path"].exists():
                    c2.download_button(
                        "下载 PDF 报告 (WeasyPrint)",
                        data=out["pdf_path"].read_bytes(),
                        file_name=out["pdf_path"].name,
                        mime="application/pdf",
                        use_container_width=True,
                    )
                with st.expander("在线预览报告", expanded=True):
                    st.components.v1.html(out["html"], height=520, scrolling=True)

    with tab_d2:
        if not constructs:
            render_empty_state("暂无构建体", "请先在构建体工作室创建构建体或加载示例数据。")
        else:
            idx = st.selectbox(
                "选择要生成实验卡的构建体",
                range(len(constructs)),
                format_func=lambda i: constructs[i]["name"],
            )
            if st.button("生成 A4 实验卡 (D2)", type="primary", key="gen_d2_btn"):
                out = build_d2_protocol_card(constructs[idx])
                st.success(f"A4 实验卡已生成：{out['html_path'].name}")
                st.download_button(
                    "下载 A4 实验卡 (HTML)",
                    data=out["html_path"].read_bytes(),
                    file_name=out["html_path"].name,
                    mime="text/html",
                )
                with st.expander("在线预览 A4 实验卡", expanded=True):
                    st.components.v1.html(out["html"], height=520, scrolling=True)
