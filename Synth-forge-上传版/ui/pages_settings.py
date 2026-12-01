"""Settings page: Dependency Self-Check, External Extension SDK config, and Workspace Cleanup."""
from __future__ import annotations

import shutil

import streamlit as st

from core.config import PLUGINS_DIR, RUNS_DIR, TMP_DIR
from core.env_check import self_check
from core.extensions import (
    discover_custom_adapters,
    load_extension_config,
    save_extension_config,
)
from ui.components import render_dependency_chip, render_page_header


def render_settings() -> None:
    render_page_header(
        "⚙️ 系统设置、依赖自检与外接扩展接口",
        "所有扩展路径仅保存在本地 workspace/extensions_config.json（已被 git 忽略，绝不泄漏隐私）",
        badge="Settings",
    )

    tab_chk, tab_ext, tab_clean = st.tabs(["依赖环境自检", "外接扩展接口 (M4/M7/M12 & 插件)", "本地数据与清理"])

    with tab_chk:
        report = self_check()
        st.markdown("#### 核心依赖状态")
        for pkg, info in report["core"].items():
            render_dependency_chip(pkg, info["status"], info["detail"])

        st.markdown("#### 可选外部组件状态")
        for pkg, info in report["optional"].items():
            render_dependency_chip(pkg, info["status"], info["detail"])

    with tab_ext:
        st.markdown("#### 外部可执行程序绑定（可选）")
        st.caption("留空则保持对应模块安全灰显；填写本机可执行路径后重启或刷新即可启用。")
        cfg = load_extension_config()
        with st.form("ext_config_form"):
            cf_bin = st.text_input("M7 · ColabFold 可执行路径 (colabfold_batch)", value=cfg.get("colabfold_bin", ""))
            java_bin = st.text_input("M12 · Java 可执行路径 (java)", value=cfg.get("java_bin", ""))
            cello_cmd = st.text_input("M12 · Cello 启动命令/脚本路径", value=cfg.get("cello_cmd", ""))
            timeout_sec = st.number_input("外部进程超时上限 (秒)", min_value=10, max_value=7200, value=int(cfg.get("timeout_sec", 300)))
            if st.form_submit_button("保存外接扩展配置", type="primary"):
                save_extension_config(
                    {
                        "colabfold_bin": cf_bin,
                        "java_bin": java_bin,
                        "cello_cmd": cello_cmd,
                        "timeout_sec": int(timeout_sec),
                    }
                )
                st.success("已保存至本地 workspace/extensions_config.json")
                st.rerun()

        st.divider()
        st.markdown("#### 自定义适配器插件 (`workspace/plugins/*.py`)")
        PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
        plugins = discover_custom_adapters()
        if not plugins:
            st.info(f"当前尚未发现自定义插件。可将继承 `BaseAdapter` 的 `.py` 文件放入 `workspace/plugins/` 实现零侵入扩展（详见 `docs/extensions.md`）。")
        else:
            for p in plugins:
                if "error" in p:
                    st.error(f"{p['source']}: {p['error']}")
                else:
                    render_dependency_chip(f"{p['module_id']} · {p['name']}", "done", f"来自 {p['source']}")

    with tab_clean:
        st.markdown("#### 运行缓存清理")
        st.caption("清理运行产物与临时文件不会影响源码；历史记录将从运行列表移除。")
        if st.button("清空临时缓存目录 (workspace/tmp)", use_container_width=True):
            if TMP_DIR.exists():
                shutil.rmtree(TMP_DIR, ignore_errors=True)
                TMP_DIR.mkdir(parents=True, exist_ok=True)
            st.success("已清理 workspace/tmp。")
        if st.button("清理所有运行产物目录 (workspace/runs)", use_container_width=True):
            if RUNS_DIR.exists():
                shutil.rmtree(RUNS_DIR, ignore_errors=True)
                RUNS_DIR.mkdir(parents=True, exist_ok=True)
            st.success("已清理 workspace/runs。")
