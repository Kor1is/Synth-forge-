"""Theme injection using CSS variables sourced strictly from core.config.THEME_TOKENS."""
from __future__ import annotations

import streamlit as st

from core.config import THEME_TOKENS


def build_theme_css(theme_name: str = "light") -> str:
    tokens = THEME_TOKENS.get(theme_name, THEME_TOKENS["light"])
    vars_block = "\n".join(f"    {k}: {v};" for k, v in tokens.items())
    return f"""
<style>
:root {{
{vars_block}
}}

.stApp {{
    background-color: var(--iw-bg);
    color: var(--iw-text);
    font-family: -apple-system, "SF Pro Text", "PingFang SC", "Microsoft YaHei", sans-serif;
}}

.iw-card {{
    background: var(--iw-surface);
    border: 1px solid var(--iw-border);
    border-radius: 12px;
    padding: 1rem 1.2rem;
    box-shadow: var(--iw-shadow);
    margin-bottom: 0.9rem;
}}

.iw-card-muted {{
    background: var(--iw-surface-alt);
    border: 1px solid var(--iw-border);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.75rem;
}}

.iw-topbar {{
    background: var(--iw-surface);
    border: 1px solid var(--iw-border);
    border-radius: 12px;
    padding: 0.75rem 1.1rem;
    box-shadow: var(--iw-shadow);
    margin-bottom: 0.9rem;
}}

.iw-badge {{
    display: inline-block;
    padding: 0.16rem 0.55rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    border: 1px solid var(--iw-border);
    background: var(--iw-surface-alt);
    color: var(--iw-text);
}}

.iw-badge-ok {{ background: var(--iw-ok-soft); color: var(--iw-ok); border-color: var(--iw-ok); }}
.iw-badge-warn {{ background: var(--iw-warn-soft); color: var(--iw-warn); border-color: var(--iw-warn); }}
.iw-badge-err {{ background: var(--iw-err-soft); color: var(--iw-err); border-color: var(--iw-err); }}
.iw-badge-accent {{ background: var(--iw-accent-soft); color: var(--iw-accent); border-color: var(--iw-accent); }}

.iw-statusbar {{
    margin-top: 1.5rem;
    padding: 0.55rem 1rem;
    border-top: 1px solid var(--iw-border);
    color: var(--iw-muted);
    font-size: 0.8rem;
    display: flex;
    justify-content: space-between;
}}

.iw-mono {{
    font-family: "JetBrains Mono", "Cascadia Code", Consolas, monospace;
}}
</style>
"""


def inject_css() -> None:
    theme_name = st.session_state.get("theme", "light")
    st.markdown(build_theme_css(theme_name), unsafe_allow_html=True)
