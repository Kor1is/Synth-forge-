"""Tests for optional external adapters (M4, M7, M12): clean E_DEP_MISSING + optional skipif."""
from __future__ import annotations

import pytest

from core.config import DATA_DEMO_DIR, E_DEP_MISSING
from core.demo_loader import load_demo_project
from core.env_check import is_module_ready
from core.tasks import execute_module_run


def test_m4_missing_returns_clean_code():
    ready, _ = is_module_ready("M4")
    if ready:
        pytest.skip("COBRApy is installed in this environment")
    proj = load_demo_project()
    run = execute_module_run(proj["id"], "M4", {"sbml_xml": "<sbml/>"})
    assert run["status"] == "failed"
    assert run["error_code"] == E_DEP_MISSING


def test_m7_missing_returns_clean_code():
    ready, _ = is_module_ready("M7")
    if ready:
        pytest.skip("ColabFold is installed in this environment")
    proj = load_demo_project()
    run = execute_module_run(proj["id"], "M7", {"protein_fasta": ">p\nMASK"})
    assert run["status"] == "failed"
    assert run["error_code"] == E_DEP_MISSING


def test_m12_missing_returns_clean_code():
    ready, _ = is_module_ready("M12")
    if ready:
        pytest.skip("Cello + Java are installed in this environment")
    proj = load_demo_project()
    run = execute_module_run(proj["id"], "M12", {"verilog": "module top(); endmodule"})
    assert run["status"] == "failed"
    assert run["error_code"] == E_DEP_MISSING


@pytest.mark.slow
@pytest.mark.skipif(not is_module_ready("M4")[0], reason="Optional dependency COBRApy not installed")
def test_m4_execution_when_installed():
    proj = load_demo_project()
    xml = (DATA_DEMO_DIR / "m4" / "toy_metabolism.xml").read_text(encoding="utf-8")
    run = execute_module_run(proj["id"], "M4", {"sbml_xml": xml})
    assert run["status"] == "done"


@pytest.mark.slow
@pytest.mark.skipif(not is_module_ready("M7")[0], reason="Optional external tool ColabFold not configured")
def test_m7_execution_when_installed():
    proj = load_demo_project()
    run = execute_module_run(proj["id"], "M7", {"protein_fasta": ">syn\nMASKLIVNGTKFE"})
    assert run["status"] == "done"


@pytest.mark.slow
@pytest.mark.skipif(not is_module_ready("M12")[0], reason="Optional external tool Cello+Java not configured")
def test_m12_execution_when_installed():
    proj = load_demo_project()
    v = (DATA_DEMO_DIR / "demo_circuit.v").read_text(encoding="utf-8")
    run = execute_module_run(proj["id"], "M12", {"verilog": v})
    assert run["status"] == "done"
