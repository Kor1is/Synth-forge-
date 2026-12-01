"""Module workspace page handling M1-M16 and custom workspace plugins."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from core import db
from core.config import DATA_DEMO_DIR, MODULE_BY_ID
from core.demo_loader import load_demo_project
from core.env_check import is_module_ready
from core.extensions import discover_custom_adapters
from core.tasks import execute_module_run
from ui.components import render_page_header, render_run_result


def _ensure_project_id() -> str:
    pid = st.session_state.get("selected_project_id", "")
    if not pid:
        proj = load_demo_project()
        pid = proj["id"]
        st.session_state["selected_project_id"] = pid
    return pid


def _read_demo(rel: str, fallback: str = "") -> str:
    p = DATA_DEMO_DIR / rel
    return p.read_text(encoding="utf-8") if p.exists() else fallback


def _render_extension_notice(module_id: str, detail: str) -> None:
    st.warning(f"模块 {module_id} 为可选外接扩展模块，当前环境未就绪：{detail}")
    st.info(
        "如需启用此扩展：\n"
        "- **M4 (COBRApy)**：在虚拟环境中安装 `pip install cobra`\n"
        "- **M7 (ColabFold)**：在 **设置 → 外接扩展接口** 中配置 `colabfold_batch` 路径\n"
        "- **M12 (Cello + Java)**：在 **设置 → 外接扩展接口** 中配置 `java` 与 `cello` 路径"
    )
    if st.button("前往设置页配置外接扩展路径", key=f"goto_ext_{module_id}"):
        st.session_state["page"] = "settings"
        st.rerun()


def render_module() -> None:
    mod_id = st.session_state.get("active_module", "M1")
    spec = MODULE_BY_ID.get(mod_id)

    if spec:
        render_page_header(f"{spec.id} · {spec.name}", spec.desc, badge=spec.group)
    else:
        plugins = {p["module_id"]: p for p in discover_custom_adapters() if "module_id" in p}
        pinfo = plugins.get(mod_id, {"name": mod_id, "description": "用户自定义扩展模块", "group": "扩展"})
        render_page_header(f"{mod_id} · {pinfo['name']}", pinfo["description"], badge=pinfo["group"])

    ready, detail = is_module_ready(mod_id)
    if not ready:
        _render_extension_notice(mod_id, detail)

    pid = _ensure_project_id()
    params: dict[str, Any] = {}
    submitted = False

    if mod_id == "M1":
        default_seq = _read_demo("demo_constructs.fasta")
        with st.form("form_m1"):
            seq = st.text_area("输入 DNA 序列或 FASTA", value=default_seq, height=150)
            min_orf = st.number_input("最小 ORF 长度 (aa)", min_value=5, max_value=300, value=20)
            if st.form_submit_button("运行序列分析", type="primary"):
                params = {"sequence": seq, "min_orf_aa": int(min_orf)}
                submitted = True

    elif mod_id == "M2":
        default_cds = (
            "ATGGCGAGCAAACTGATCGTGAACGGCACCAAATTTGAAGCGGAAGGCTTTCGCCTGGAAGGCCCGCTGACC"
            "CATGGCGATGTGAGCACCCTGAAACTGACCGAAGATGGCAGCAGCCTGGAAACCGTGAACGAACTGACCGTGTAA"
        )
        with st.form("form_m2"):
            seq = st.text_area("输入待优化编码区 DNA 序列", value=default_cds, height=130)
            host = st.selectbox("目标表达宿主", ["ecoli", "yeast", "cho"], format_func=lambda x: {"ecoli": "大肠杆菌 (E. coli)", "yeast": "酿酒酵母 (Yeast)", "cho": "哺乳动物 (CHO)"}[x])
            avoid = st.text_input("避开酶切/基序（逗号分隔）", value="GGTCTC,GAAGAC")
            if st.form_submit_button("执行密码子优化", type="primary"):
                params = {"sequence": seq, "host": host, "avoid_motifs": avoid}
                submitted = True

    elif mod_id == "M3":
        default_seq = _read_demo("demo_constructs.fasta")
        with st.form("form_m3"):
            seq = st.text_area("模板 DNA 序列", value=default_seq, height=130)
            c1, c2 = st.columns(2)
            t_start = c1.number_input("目标起始位置 (1-based)", min_value=1, value=30)
            t_end = c2.number_input("目标结束位置 (1-based)", min_value=50, value=500)
            c3, c4 = st.columns(2)
            tm_min = c3.number_input("最低 Tm (°C)", value=55.0)
            tm_max = c4.number_input("最高 Tm (°C)", value=65.0)
            if st.form_submit_button("设计引物对", type="primary"):
                params = {"sequence": seq, "target_start": int(t_start), "target_end": int(t_end), "tm_min": tm_min, "tm_max": tm_max}
                submitted = True

    elif mod_id == "M4":
        default_sbml = _read_demo("m4/toy_metabolism.xml")
        with st.form("form_m4"):
            sbml_xml = st.text_area("SBML 模型 XML", value=default_sbml, height=160)
            if st.form_submit_button("运行代谢通量求解 (COBRApy)", disabled=not ready):
                params = {"sbml_xml": sbml_xml}
                submitted = True

    elif mod_id == "M5":
        mode_labels = {
            "moles": "DNA 质量 ↔ 摩尔数换算",
            "dilution": "C1V1 = C2V2 稀释配液",
            "copy_number": "DNA 拷贝数计算",
            "od600": "OD600 菌体浓度估算",
            "efficiency": "电转/热激转化效率 (CFU/μg)",
            "tm": "引物最近邻 Tm 计算",
            "primer_resuspension": "干粉引物加水重悬计算",
        }
        mode = st.selectbox("选择实验计算类型", list(mode_labels), format_func=lambda m: mode_labels[m])
        with st.form("form_m5"):
            p: dict[str, Any] = {"calc_mode": mode}
            if mode == "moles":
                p["mass_ng"] = st.number_input("DNA 质量 (ng)", value=100.0)
                p["length_bp"] = st.number_input("片段长度 (bp)", min_value=1, value=3000)
            elif mode == "dilution":
                p["c1"] = st.number_input("母液浓度 C1", value=100.0)
                p["c2"] = st.number_input("目标浓度 C2", value=10.0)
                p["v2"] = st.number_input("目标总体积 V2 (μL)", value=50.0)
            elif mode == "copy_number":
                p["mass_ng"] = st.number_input("模板质量 (ng)", value=10.0)
                p["length_bp"] = st.number_input("模板长度 (bp)", min_value=1, value=4000)
            elif mode == "od600":
                p["od600"] = st.number_input("实测 OD600", value=0.6)
                p["volume_ml"] = st.number_input("菌液体积 (mL)", value=50.0)
            elif mode == "efficiency":
                p["colonies"] = st.number_input("平板菌落数", value=240.0)
                p["dna_ug"] = st.number_input("转化质粒总量 (μg)", value=0.01, format="%.4f")
                p["total_vol_ul"] = st.number_input("复苏总体积 (μL)", value=1000.0)
                p["plated_ul"] = st.number_input("涂板体积 (μL)", value=100.0)
            elif mode == "tm":
                p["primer"] = st.text_input("引物序列 (5'->3')", value="ATGGCGAGCAAACTGATCGT")
                p["na_mm"] = st.number_input("Na+ 浓度 (mM)", value=50.0)
            else:
                p["nmol"] = st.number_input("合成管报告量 (nmol)", value=25.0)
                p["target_um"] = st.number_input("目标母液浓度 (μM)", value=100.0)
            if st.form_submit_button("立即计算", type="primary"):
                params = p
                submitted = True

    elif mod_id == "M6":
        constructs = db.list_constructs(pid)
        default_seq = constructs[0]["sequence"] if constructs else _read_demo("demo_constructs.fasta")
        default_feats = constructs[0]["features"] if constructs else []
        with st.form("form_m6"):
            seq = st.text_area("待检查序列", value=default_seq, height=130)
            if st.form_submit_button("执行 1-based 设计规则检查", type="primary"):
                params = {"sequence": seq, "features": default_feats}
                submitted = True

    elif mod_id == "M7":
        with st.form("form_m7"):
            prot = st.text_area("输入蛋白氨基酸序列 (FASTA)", value=">syn_peptide\nMASKLIVNGTKFEAEGFRLEGPLTHGDVSTLKL", height=120)
            if st.form_submit_button("提交 ColabFold 结构预测", disabled=not ready):
                params = {"protein_fasta": prot}
                submitted = True

    elif mod_id == "M8":
        default_model = _read_demo("demo_structure_model.pdb")
        default_ref = _read_demo("demo_structure_ref.pdb")
        with st.form("form_m8"):
            up_model = st.file_uploader("上传待评估 PDB（可选，留空使用下方示例坐标）", type=["pdb"])
            model_pdb = st.text_area("待评估模型 PDB 坐标", value=default_model, height=130)
            ref_pdb = st.text_area("参考晶体结构 PDB 坐标（可选，用于 RMSD / TM-score）", value=default_ref, height=110)
            if st.form_submit_button("执行结构评估", type="primary"):
                m_text = up_model.getvalue().decode("utf-8", errors="ignore") if up_model else model_pdb
                params = {"model_pdb": m_text, "reference_pdb": ref_pdb}
                submitted = True

    elif mod_id == "M9":
        constructs = db.list_constructs(pid)
        default_ref = constructs[0]["sequence"] if constructs else _read_demo("demo_constructs.fasta")
        default_reads = _read_demo("demo_reads.fasta")
        with st.form("form_m9"):
            ref_seq = st.text_area("设计参考序列", value=default_ref, height=110)
            reads_fa = st.text_area("测序 Reads (FASTA，支持自动反向互补识别)", value=default_reads, height=120)
            if st.form_submit_button("执行测序比对验证", type="primary"):
                params = {"reference_sequence": ref_seq, "reads_fasta": reads_fa}
                submitted = True

    elif mod_id == "M10":
        constructs = db.list_constructs(pid)
        if constructs:
            names = [c["name"] for c in constructs]
            sel = st.selectbox("选择项目构建体", range(len(constructs)), format_func=lambda i: names[i])
            chosen = constructs[sel]
        else:
            chosen = {"name": "DemoConstruct", "sequence": _read_demo("demo_constructs.fasta"), "features": []}
        if st.button("生成环形质粒图谱", type="primary", key="btn_m10"):
            params = {"name": chosen["name"], "sequence": chosen["sequence"], "features": chosen["features"]}
            submitted = True

    elif mod_id == "M11":
        default_frags = _read_demo("demo_constructs.fasta")
        with st.form("form_m11"):
            method = st.selectbox("组装策略", ["Gibson", "Golden Gate (BsaI)"])
            ov = st.number_input("Gibson 重叠区长度 (bp)", min_value=12, max_value=60, value=20)
            frags = st.text_area("待组装片段 (Multi-FASTA)", value=default_frags, height=140)
            if st.form_submit_button("规划组装与引物方案", type="primary"):
                params = {"method": method, "overlap_bp": int(ov), "fragments_fasta": frags}
                submitted = True

    elif mod_id == "M12":
        default_v = _read_demo("demo_circuit.v")
        with st.form("form_m12"):
            v_code = st.text_area("Verilog 基因线路描述", value=default_v, height=130)
            if st.form_submit_button("运行 Cello 基因线路映射", disabled=not ready):
                params = {"verilog": v_code}
                submitted = True

    elif mod_id == "M13":
        with st.form("form_m13"):
            rbs = st.text_input("目标 RBS 序列", value="AGAGAGGAGAAATACTAG")
            cands = st.text_area(
                "候选对比列表 (名称:序列，每行一条)",
                value="synRBS_Strong:AAAGAGGAGAAATACTAG\nsynRBS_Medium:AGAGAGGAGAAATACTAG\nsynRBS_Weak:AGAGAGTCCTACTAGATG",
                height=100,
            )
            if st.form_submit_button("本地启发式评估 RBS 强度", type="primary"):
                params = {"rbs_sequence": rbs, "candidates": cands}
                submitted = True
        st.caption("外部可选参考入口（仅在您手动点击时由浏览器打开）：[De Novo DNA RBS Calculator](https://salislab.net/software/)")

    elif mod_id == "M14":
        with st.form("form_m14_search"):
            c1, c2 = st.columns(2)
            q = c1.text_input("关键词检索", placeholder="例如：启动子 / synP")
            cat = c2.selectbox("分类筛选", ["全部", "启动子", "RBS", "CDS", "终止子", "部件"])
            if st.form_submit_button("检索与导出资源库", type="primary"):
                params = {"action": "search", "query": q, "category": cat}
                submitted = True
        with st.expander("➕ 导入新部件资源"):
            with st.form("form_m14_add"):
                n_name = st.text_input("资源名称")
                n_cat = st.selectbox("资源分类", ["启动子", "RBS", "CDS", "终止子", "部件"])
                n_seq = st.text_area("DNA 序列", height=80)
                if st.form_submit_button("导入到本地资源库"):
                    params = {"action": "import", "name": n_name, "new_category": n_cat, "sequence": n_seq}
                    submitted = True

    elif mod_id == "M15":
        constructs = db.list_constructs(pid)
        if len(constructs) >= 2:
            idx_a = st.selectbox("构建体 A", range(len(constructs)), index=0, format_func=lambda i: constructs[i]["name"], key="m15_a")
            idx_b = st.selectbox("构建体 B", range(len(constructs)), index=1, format_func=lambda i: constructs[i]["name"], key="m15_b")
            if st.button("对比两个构建体差异", type="primary", key="btn_m15"):
                ca, cb = constructs[idx_a], constructs[idx_b]
                params = {
                    "name_a": ca["name"], "seq_a": ca["sequence"], "features_a": ca["features"],
                    "name_b": cb["name"], "seq_b": cb["sequence"], "features_b": cb["features"],
                }
                submitted = True
        else:
            st.info("请先在首页加载示例数据或创建至少 2 个构建体，再进行差异对比。")

    elif mod_id == "M16":
        default_fa = _read_demo("demo_constructs.fasta")
        with st.form("form_m16"):
            target = st.selectbox("批量复用的目标模块", ["M1", "M2", "M6"])
            fa = st.text_area("批量输入 Multi-FASTA (1–50 条)", value=default_fa, height=150)
            if st.form_submit_button("开始批量运行", type="primary"):
                params = {"target_module": target, "batch_fasta": fa}
                submitted = True

    else:
        with st.form("form_custom_plugin"):
            raw_seq = st.text_area("输入序列或参数", value="ATGGCGAGCAAACTGATCGTGTAA")
            if st.form_submit_button("运行自定义扩展插件", type="primary"):
                params = {"sequence": raw_seq}
                submitted = True

    if submitted:
        run_rec = execute_module_run(pid, mod_id, params)
        st.session_state["active_run_id"] = run_rec["id"]

    active_id = st.session_state.get("active_run_id", "")
    active_run = db.get_run(active_id) if active_id else None
    if active_run and active_run["module_id"] == mod_id:
        st.divider()
        render_run_result(active_run)
