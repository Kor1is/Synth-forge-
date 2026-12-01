"""Idempotent synthetic demo project loader (strictly original synthetic sequences)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from core import db
from core.config import DATA_DEMO_DIR
from core.files import parse_genbank_text

DEMO_PROJECT_NAME = "合成生物学演示项目 (Demo)"


def load_demo_project(db_path: Path | None = None) -> dict[str, Any]:
    """Create or return the synthetic demo project with parts, constructs, strains, and resources."""
    for p in db.list_projects(db_path=db_path):
        if p["name"] == DEMO_PROJECT_NAME:
            return p

    project = db.create_project(
        DEMO_PROJECT_NAME,
        "全合成演示工程：覆盖部件管理、序列分析、引物设计、Gibson 组装、结构评估与测序验证。",
        db_path=db_path,
    )
    pid = project["id"]

    # Original synthetic parts (not from Addgene/iGEM/GenBank)
    prom = "TTGACAGCTAGCTCAGTCCTAGGTATAATGCTAGC"
    rbs = "AGAGAGGAGAAATACTAG"
    cds = (
        "ATGGCGAGCAAACTGATCGTGAACGGCACCAAATTTGAAGCGGAAGGCTTTCGCCTGGAAGGCCCGCTGACC"
        "CATGGCGATGTGAGCACCCTGAAACTGACCGAAGATGGCAGCAGCCTGGAAACCGTGAACGAACTGACCGTG"
        "AAACTGGAAGGCAACGATGTGGAAGATCTGCTGGAACTGGTGAGCGAACTGGGCGATCTGAGCGTGACCAAA"
        "GGCGATCTGAAACTGACCGATAAAGCGAGCGAACTGGTGACCGCGCTGCTGAAAGAACTGACCGGCCGCAAA"
        "GTGAGCGGCAAACTGACCCTGACCGTGAAACTGGAAGGCGATAGCGTGGATCTGAAACTGACCAAAGGCGCG"
        "AGCACCCTGAAAGAACTGACCGGCAAACTGAGCGGCAAACTGGAACTGACCGATAAACTGGCGACCCTGGCG"
        "CTGGAACTGGATGCGAGCACCGGCAAACTGCTGAAACTGACCGCGAGCCTGGATAAACTGACCGGCAAACTG"
        "CTGACCAAACTGGAAGGCAGCGAACTGGGCAGCACCCTGGTGAAACTGCTGGAACTGAGCGGCAAACTGTAA"
    )
    term = "CCAGGCATCAAATAAAACGAAAGGCTCAGTCGAAAGACTGGGCCTTTCGTTTTATCTGTTGTTTGTCGGTGAACGCTCTC"

    db.add_part(pid, "synP-01_Promoter", "promoter", prom, "合成组成型启动子示例", db_path=db_path)
    db.add_part(pid, "synRBS-01_Medium", "RBS", rbs, "合成核糖体结合位点示例", db_path=db_path)
    db.add_part(pid, "synReporter-01_CDS", "CDS", cds, "合成荧光报告蛋白编码区示例", db_path=db_path)
    db.add_part(pid, "synTerm-01_Double", "terminator", term, "合成双向终止子示例", db_path=db_path)

    gb_path = DATA_DEMO_DIR / "demo_plasmid.gb"
    if gb_path.exists():
        parsed = parse_genbank_text(gb_path.read_text(encoding="utf-8"))
        v1_seq = parsed["sequence"]
        v1_feats = parsed["features"]
    else:
        backbone = "GCTAGCTAGTCATCGATCGATCGATGCTAGCTAGCATGCATGCATGCGATCGTAGCTAGCTAG" * 10
        v1_seq = prom + rbs + cds + term + backbone
        v1_feats = [
            {"name": "synP-01", "type": "promoter", "start": 1, "end": len(prom), "strand": 1},
            {"name": "synRBS-01", "type": "RBS", "start": len(prom) + 1, "end": len(prom) + len(rbs), "strand": 1},
            {"name": "synReporter-01", "type": "CDS", "start": len(prom) + len(rbs) + 1, "end": len(prom) + len(rbs) + len(cds), "strand": 1},
            {"name": "synTerm-01", "type": "terminator", "start": len(prom) + len(rbs) + len(cds) + 1, "end": len(prom) + len(rbs) + len(cds) + len(term), "strand": 1},
        ]

    db.save_construct(
        pid,
        "pSynth-GFP-v1",
        v1_seq,
        is_circular=True,
        features=v1_feats,
        notes="合成基础报告载体 v1",
        db_path=db_path,
    )

    # Second construct variant for M15 Construct Diff demo
    v2_seq = v1_seq[:35] + "AAGGAGG" + v1_seq[42:]
    v2_feats = [dict(f) for f in v1_feats]
    v2_feats.append({"name": "His6-Tag", "type": "misc_feature", "start": len(prom) + len(rbs) + len(cds) - 18, "end": len(prom) + len(rbs) + len(cds), "strand": 1})
    db.save_construct(
        pid,
        "pSynth-GFP-v2",
        v2_seq,
        is_circular=True,
        features=v2_feats,
        notes="RBS 增强 + 末端标签迭代版 v2",
        db_path=db_path,
    )

    db.add_strain(pid, "E.coli DH5a-Demo", "Escherichia coli", "endA1 recA1 lacZΔM15", "常规克隆宿主", db_path=db_path)
    db.add_strain(pid, "E.coli BL21-Demo", "Escherichia coli", "ompT hsdSB gal dcm", "蛋白表达验证宿主", db_path=db_path)

    if not db.list_resources(db_path=db_path):
        db.add_resource("synP-01 强启动子", "启动子", prom, {"strength": "high", "host": "E. coli"}, db_path=db_path)
        db.add_resource("synRBS-01 标准 RBS", "RBS", rbs, {"tir_tier": "medium"}, db_path=db_path)
        db.add_resource("synReporter-01 合成蛋白", "CDS", cds, {"length_aa": len(cds) // 3 - 1}, db_path=db_path)
        db.add_resource("synTerm-01 终止子", "终止子", term, {"efficiency": "0.96"}, db_path=db_path)

    return project
