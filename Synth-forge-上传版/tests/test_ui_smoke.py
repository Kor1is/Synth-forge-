"""Streamlit AppTest UI smoke tests across core pages."""
from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from core.config import ROOT_DIR


@pytest.mark.ui
def test_app_home_and_demo_load():
    at = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=15)
    at.run()
    assert not at.exception
    demo_btns = [b for b in at.button if b.key == "home_load_demo"]
    assert demo_btns
    demo_btns[0].click().run()
    assert not at.exception


@pytest.mark.ui
def test_app_navigate_module_construct_reports_settings():
    at = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=15)
    at.run()
    assert not at.exception

    for btn_key in ("sb_mod_M1", "sb_construct", "sb_reports", "sb_settings"):
        btns = [b for b in at.button if b.key == btn_key]
        assert btns, f"Missing navigation button {btn_key}"
        btns[0].click().run()
        assert not at.exception
