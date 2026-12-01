"""Comprehensive tests for all 13 built-in modules (M1-M3, M5, M6, M8-M11, M13-M16)."""
from __future__ import annotations

from pathlib import Path

from core import db
from core.config import DATA_DEMO_DIR
from core.demo_loader import load_demo_project
from core.tasks import execute_module_run


def test_m1_sequence_analysis():
    proj = load_demo_project()
    seq = (DATA_DEMO_DIR / "demo_constructs.fasta").read_text(encoding="utf-8")
    run = execute_module_run(proj["id"], "M1", {"sequence": seq, "min_orf_aa": 15})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["长度 (bp)"] > 500
    assert run["result"]["figures"]


def test_m2_codon_optimization():
    proj = load_demo_project()
    cds = "ATGGCTAGTAAATTAATTGTTAATGGTACTAAATTTGAAGCTGAAGGTTTTCGTTTAGAAGGTCCATTAACTTAA"
    run = execute_module_run(proj["id"], "M2", {"sequence": cds, "host": "ecoli"})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["优化后 CAI"] >= run["result"]["metrics"]["优化前 CAI"]


def test_m3_primer_design():
    proj = load_demo_project()
    c = db.list_constructs(proj["id"])[0]
    run = execute_module_run(proj["id"], "M3", {"sequence": c["sequence"], "target_start": 40, "target_end": 420})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["候选引物对数"] >= 1


def test_m5_all_seven_lab_calculators():
    proj = load_demo_project()
    modes = [
        {"calc_mode": "moles", "mass_ng": 100, "length_bp": 3000},
        {"calc_mode": "dilution", "c1": 100, "c2": 10, "v2": 50},
        {"calc_mode": "copy_number", "mass_ng": 10, "length_bp": 4000},
        {"calc_mode": "od600", "od600": 0.6, "volume_ml": 50},
        {"calc_mode": "efficiency", "colonies": 240, "dna_ug": 0.01, "total_vol_ul": 1000, "plated_ul": 100},
        {"calc_mode": "tm", "primer": "ATGGCGAGCAAACTGATCGT", "na_mm": 50},
        {"calc_mode": "primer_resuspension", "nmol": 25, "target_um": 100},
    ]
    for p in modes:
        run = execute_module_run(proj["id"], "M5", p)
        assert run["status"] == "done"


def test_m6_design_rules():
    proj = load_demo_project()
    c = db.list_constructs(proj["id"])[0]
    run = execute_module_run(proj["id"], "M6", {"sequence": c["sequence"] + "AAAAAAAA", "features": c["features"]})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["Warning"] >= 1


def test_m8_structure_evaluation():
    proj = load_demo_project()
    model_pdb = (DATA_DEMO_DIR / "demo_structure_model.pdb").read_text(encoding="utf-8")
    ref_pdb = (DATA_DEMO_DIR / "demo_structure_ref.pdb").read_text(encoding="utf-8")
    run = execute_module_run(proj["id"], "M8", {"model_pdb": model_pdb, "reference_pdb": ref_pdb})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["残基数 (CA)"] == 24
    assert isinstance(run["result"]["metrics"]["Cα RMSD (Å)"], float)


def test_m9_sequencing_verification():
    proj = load_demo_project()
    c = db.list_constructs(proj["id"])[0]
    reads = (DATA_DEMO_DIR / "demo_reads.fasta").read_text(encoding="utf-8")
    run = execute_module_run(proj["id"], "M9", {"reference_sequence": c["sequence"], "reads_fasta": reads})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["覆盖率 (%)"] > 20.0
    assert run["result"]["metrics"]["检出 SNP 数"] >= 1


def test_m10_plasmid_map():
    proj = load_demo_project()
    c = db.list_constructs(proj["id"])[0]
    run = execute_module_run(proj["id"], "M10", {"name": c["name"], "sequence": c["sequence"], "features": c["features"]})
    assert run["status"] == "done"
    assert Path(run["result"]["figures"][0]).exists()


def test_m11_assembly_gibson_and_goldengate():
    proj = load_demo_project()
    frags = (DATA_DEMO_DIR / "demo_constructs.fasta").read_text(encoding="utf-8")
    for method in ("Gibson", "Golden Gate (BsaI)"):
        run = execute_module_run(proj["id"], "M11", {"method": method, "fragments_fasta": frags})
        assert run["status"] in ("done", "partial")
        assert run["result"]["metrics"]["片段数量"] == 4


def test_m13_rbs_strength():
    proj = load_demo_project()
    run = execute_module_run(proj["id"], "M13", {"rbs_sequence": "AGAGAGGAGAAATACTAG"})
    assert run["status"] == "done"
    assert run["result"]["metrics"]["候选数量"] >= 3


def test_m14_resource_library():
    proj = load_demo_project()
    run = execute_module_run(
        proj["id"],
        "M14",
        {"action": "import", "name": "TestPartX", "new_category": "启动子", "sequence": "TTGACAGCTAGCTCAGTCCTAG"},
    )
    assert run["status"] == "done"
    assert run["result"]["metrics"]["匹配资源数"] >= 1


def test_m15_construct_diff():
    proj = load_demo_project()
    cs = db.list_constructs(proj["id"])
    run = execute_module_run(
        proj["id"],
        "M15",
        {
            "name_a": cs[0]["name"],
            "seq_a": cs[0]["sequence"],
            "features_a": cs[0]["features"],
            "name_b": cs[1]["name"],
            "seq_b": cs[1]["sequence"],
            "features_b": cs[1]["features"],
        },
    )
    assert run["status"] == "done"
    assert run["result"]["metrics"]["序列差异块"] >= 1


def test_m16_batch_run():
    proj = load_demo_project()
    batch = ">ok_1\nATGGCGAGCAAACTGATCGTGTAA\n>bad_short\nAT\n>ok_2\nTTGACAGCTAGCTCAGTCCTAGGTATAATGCTAGC\n"
    run = execute_module_run(proj["id"], "M16", {"target_module": "M1", "batch_fasta": batch})
    assert run["status"] == "partial"
    assert run["result"]["metrics"]["成功数"] == 2
    assert run["result"]["metrics"]["失败数"] == 1
