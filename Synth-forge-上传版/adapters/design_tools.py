"""M3 (Primer Design), M11 (Assembly Planning), and M13 (RBS Strength) adapters."""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
from Bio.Seq import Seq
from Bio.SeqUtils import MeltingTemp as mt

from adapters.base import AdapterResult, BaseAdapter, out_dir_from_run
from core.config import E_INVALID_INPUT
from core.files import clean_dna_sequence, parse_fasta_records


def _primer_tm(primer: str) -> float:
    return round(float(mt.Tm_NN(primer, Na=50, dNTPs=0.2)), 2)


def _gc_pct(s: str) -> float:
    return round(100.0 * (s.count("G") + s.count("C")) / max(len(s), 1), 1)


def _self_dimer_score(primer: str) -> int:
    """Count max complementary match over 3' end tail."""
    rc = str(Seq(primer).reverse_complement())
    best = 0
    for k in range(3, min(10, len(primer)) + 1):
        if primer[-k:] in rc:
            best = k
    return best


class M3PrimerDesignAdapter(BaseAdapter):
    module_id = "M3"
    name = "引物设计"
    group = "设计"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        seq = clean_dna_sequence(str(params.get("sequence", "")))
        if len(seq) < 80:
            return AdapterResult(
                status="failed",
                summary="模板序列过短（至少需要 80 bp）",
                error_code=E_INVALID_INPUT,
                error_message="Template sequence must be >= 80 bp.",
            )

        target_start = max(1, int(params.get("target_start", 25)))
        target_end = min(len(seq), int(params.get("target_end", len(seq) - 25)))
        tm_min = float(params.get("tm_min", 55.0))
        tm_max = float(params.get("tm_max", 65.0))
        gc_min = float(params.get("gc_min", 40.0))
        gc_max = float(params.get("gc_max", 65.0))
        tm_opt = 0.5 * (tm_min + tm_max)

        fwd_cands = []
        for length in range(18, 26):
            for offset in range(max(0, target_start - 30), max(1, target_start - length + 5)):
                if offset + length > len(seq):
                    continue
                p = seq[offset : offset + length]
                tm_v = _primer_tm(p)
                gc_v = _gc_pct(p)
                if tm_min <= tm_v <= tm_max and gc_min <= gc_v <= gc_max:
                    clamp = 0 if p[-1] in ("G", "C") else 1.5
                    penalty = abs(tm_v - tm_opt) + clamp + _self_dimer_score(p) * 0.8
                    fwd_cands.append((penalty, offset + 1, p, tm_v, gc_v))

        rev_cands = []
        for length in range(18, 26):
            for end_pos in range(max(target_end, length), min(len(seq), target_end + 35) + 1):
                start_idx = end_pos - length
                if start_idx < 0:
                    continue
                p = str(Seq(seq[start_idx:end_pos]).reverse_complement())
                tm_v = _primer_tm(p)
                gc_v = _gc_pct(p)
                if tm_min <= tm_v <= tm_max and gc_min <= gc_v <= gc_max:
                    clamp = 0 if p[-1] in ("G", "C") else 1.5
                    penalty = abs(tm_v - tm_opt) + clamp + _self_dimer_score(p) * 0.8
                    rev_cands.append((penalty, end_pos, p, tm_v, gc_v))

        # Relax constraints gracefully if strict scan found nothing
        warnings: list[str] = []
        if not fwd_cands:
            p = seq[max(0, target_start - 20) : max(20, target_start)]
            fwd_cands.append((5.0, max(1, target_start - 19), p, _primer_tm(p), _gc_pct(p)))
            warnings.append("严格约束下未匹配到理想正向引物，已自动放宽输出最近邻候选。")
        if not rev_cands:
            p = str(Seq(seq[max(0, target_end - 20) : target_end]).reverse_complement())
            rev_cands.append((5.0, target_end, p, _primer_tm(p), _gc_pct(p)))
            warnings.append("严格约束下未匹配到理想反向引物，已自动放宽输出最近邻候选。")

        fwd_cands.sort(key=lambda x: x[0])
        rev_cands.sort(key=lambda x: x[0])

        pairs: list[dict[str, Any]] = []
        for fp in fwd_cands[:4]:
            for rp in rev_cands[:4]:
                if rp[1] <= fp[1] + 20:
                    continue
                tm_diff = round(abs(fp[3] - rp[3]), 2)
                score = round(max(0.0, 100.0 - (fp[0] + rp[0] + tm_diff * 2.0) * 3.0), 1)
                pairs.append(
                    {
                        "score": score,
                        "product_bp": rp[1] - fp[1] + 1,
                        "fwd_seq": fp[2],
                        "fwd_tm": fp[3],
                        "fwd_gc": fp[4],
                        "rev_seq": rp[2],
                        "rev_tm": rp[3],
                        "rev_gc": rp[4],
                        "tm_diff": tm_diff,
                    }
                )
        pairs.sort(key=lambda x: x["score"], reverse=True)
        pairs = pairs[:10]

        out_dir = out_dir_from_run(run_dir)
        csv_path = out_dir / "primer_pairs.tsv"
        header = "score\tproduct_bp\tfwd_seq\tfwd_tm\tfwd_gc\trev_seq\trev_tm\trev_gc\ttm_diff\n"
        body = "\n".join(
            f"{p['score']}\t{p['product_bp']}\t{p['fwd_seq']}\t{p['fwd_tm']}\t{p['fwd_gc']}\t"
            f"{p['rev_seq']}\t{p['rev_tm']}\t{p['rev_gc']}\t{p['tm_diff']}"
            for p in pairs
        )
        csv_path.write_text(header + body + "\n", encoding="utf-8")

        if log_fn:
            log_fn(f"M3 generated {len(pairs)} primer pairs.")

        best = pairs[0] if pairs else {}
        return AdapterResult(
            status="done",
            summary=f"设计完成 {len(pairs)} 对候选引物；最佳产物长度 {best.get('product_bp', 0)} bp，综合评分 {best.get('score', 0)}。",
            metrics={
                "候选引物对数": len(pairs),
                "最佳评分": best.get("score", 0),
                "最佳产物 (bp)": best.get("product_bp", 0),
                "最佳 Tm 差 (°C)": best.get("tm_diff", 0),
            },
            tables={"候选引物对": pairs},
            warnings=warnings,
            artifacts=[{"name": "primer_pairs.tsv", "kind": "table", "path": str(csv_path)}],
        )


class M11AssemblyAdapter(BaseAdapter):
    module_id = "M11"
    name = "组装方案"
    group = "设计"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        fasta_text = str(params.get("fragments_fasta", ""))
        method = str(params.get("method", "Gibson"))
        overlap_len = int(params.get("overlap_bp", 20))
        records = parse_fasta_records(fasta_text)
        if len(records) < 2:
            return AdapterResult(
                status="failed",
                summary="至少需要 2 条片段序列才能规划组装方案",
                error_code=E_INVALID_INPUT,
                error_message="Provide at least 2 FASTA fragments.",
            )

        has_dnaweaver = importlib.util.find_spec("dnaweaver") is not None
        warnings: list[str] = []
        status = "done"
        if not has_dnaweaver:
            status = "partial"
            warnings.append("未安装可选组件 DNA Weaver，已自动降级为内置重叠区/粘性末端规划引擎。")

        enzyme_site = "GGTCTC" if method.lower().startswith("golden") else ""
        overhangs = ["GGAG", "TACT", "AATG", "GCTT", "CGCT"]

        primer_rows: list[dict[str, Any]] = []
        assembled_parts: list[str] = []
        pipette_rows: list[dict[str, Any]] = []

        for idx, rec in enumerate(records):
            seq = rec["sequence"]
            next_rec = records[(idx + 1) % len(records)]
            prev_rec = records[(idx - 1) % len(records)]
            core_f = seq[:20]
            core_r = str(Seq(seq[-20:]).reverse_complement())

            if method.lower().startswith("golden"):
                oh_l = overhangs[idx % len(overhangs)]
                oh_r = overhangs[(idx + 1) % len(overhangs)]
                fwd_tail = f"{enzyme_site}A{oh_l}"
                rev_tail = str(Seq(f"{oh_r}T").reverse_complement()) + enzyme_site
                assembled_parts.append(oh_l + seq)
            else:
                ov_l = prev_rec["sequence"][-overlap_len:]
                ov_r = next_rec["sequence"][:overlap_len]
                fwd_tail = ov_l
                rev_tail = str(Seq(ov_r).reverse_complement())
                assembled_parts.append(seq)

            primer_rows.append(
                {
                    "fragment": rec["id"],
                    "length_bp": len(seq),
                    "fwd_primer": fwd_tail + core_f,
                    "rev_primer": rev_tail + core_r,
                    "core_tm_f": _primer_tm(core_f),
                }
            )
            pipette_rows.append(
                {
                    "step": idx + 1,
                    "reagent": f"PCR Fragment: {rec['id']}",
                    "volume_ul": 2.0,
                    "notes": f"等摩尔比稀释至 0.05 pmol/μL",
                }
            )

        pipette_rows.append(
            {
                "step": len(records) + 1,
                "reagent": "2x Gibson Master Mix" if not method.lower().startswith("golden") else "BsaI-HFv2 + T4 Ligase",
                "volume_ul": 10.0,
                "notes": "冰上加样，50°C 孵育 45 min" if not method.lower().startswith("golden") else "37°C / 16°C 循环 30 轮",
            }
        )

        assembled_seq = "".join(assembled_parts)
        out_dir = out_dir_from_run(run_dir)
        fasta_out = out_dir / "assembled_construct.fasta"
        fasta_out.write_text(f">assembled_{method} len={len(assembled_seq)}\n{assembled_seq}\n", encoding="utf-8")

        if log_fn:
            log_fn(f"M11 planned {method} assembly for {len(records)} fragments -> {len(assembled_seq)} bp")

        return AdapterResult(
            status=status,
            summary=f"生成 {method} 组装方案：{len(records)} 个片段，拼接总长 {len(assembled_seq)} bp。",
            metrics={
                "组装方式": method,
                "片段数量": len(records),
                "拼接总长 (bp)": len(assembled_seq),
                "规划引擎": "DNA Weaver" if has_dnaweaver else "内置重叠降级引擎",
            },
            tables={"片段引物设计": primer_rows, "推荐加样顺序": pipette_rows},
            warnings=warnings,
            artifacts=[{"name": "assembled_construct.fasta", "kind": "fasta", "path": str(fasta_out)}],
            extra={"assembled_sequence": assembled_seq},
        )


class M13RbsAdapter(BaseAdapter):
    module_id = "M13"
    name = "RBS 强度"
    group = "设计"

    # Canonical E. coli 16S 3' anti-SD core: CCUCCU
    _ANTI_SD = "CTCCT"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        rbs_seq = clean_dna_sequence(str(params.get("rbs_sequence", "AGAGAGGAGAAATACTAG")))
        candidates_raw = str(
            params.get(
                "candidates",
                "BBa_syn_Strong:AAAGAGGAGAAATACTAG\n"
                "BBa_syn_Medium:AGAGAGGAGAAATACTAG\n"
                "BBa_syn_Weak:AGAGAGTCCTACTAGATG\n"
                "Input_RBS:" + rbs_seq,
            )
        )

        rows: list[dict[str, Any]] = []
        for idx, line in enumerate(candidates_raw.splitlines(), start=1):
            s = line.strip()
            if not s:
                continue
            if ":" in s:
                label, seq_part = s.split(":", 1)
            else:
                label, seq_part = f"RBS_{idx}", s
            seq_clean = clean_dna_sequence(seq_part)
            if not seq_clean:
                continue
            # Heuristic anti-SD hybridization score + spacing to 3' end
            sd_motifs = ("AGGAGG", "AAGGAG", "AGGAG", "GGAGG", "GAGGA", "AGGA")
            motif_score = 0.0
            matched = "-"
            for m in sd_motifs:
                pos = seq_clean.rfind(m)
                if pos != -1:
                    spacer = len(seq_clean) - (pos + len(m))
                    spacing_penalty = abs(spacer - 7) * 0.45
                    motif_score = max(1.0, len(m) * 2.2 - spacing_penalty)
                    matched = m
                    break
            if motif_score == 0.0:
                motif_score = 1.5
            tir_est = round(min(100000.0, 120.0 * (2.15 ** motif_score)), 1)
            tier = "强 (High)" if tir_est >= 15000 else ("中 (Medium)" if tir_est >= 2500 else "弱 (Low)")
            rows.append(
                {
                    "name": label.strip(),
                    "sequence": seq_clean,
                    "sd_motif": matched,
                    "tir_relative": tir_est,
                    "tier": tier,
                }
            )

        rows.sort(key=lambda x: x["tir_relative"], reverse=True)
        out_dir = out_dir_from_run(run_dir)
        fig_path = out_dir / "m13_rbs_tir.png"
        if rows:
            fig, ax = plt.subplots(figsize=(7.5, 3.2), dpi=140)
            ax.barh([r["name"] for r in rows], [r["tir_relative"] for r in rows], color="#0284C7")
            ax.set_xlabel("Heuristic Relative Strength (AU)")
            ax.set_title("RBS Strength Comparison (Local Heuristic)")
            ax.invert_yaxis()
            fig.tight_layout()
            fig.savefig(fig_path)
            plt.close(fig)

        if log_fn:
            log_fn(f"M13 evaluated {len(rows)} RBS candidates.")

        top = rows[0] if rows else {}
        return AdapterResult(
            status="done",
            summary=f"完成 {len(rows)} 条 RBS 启发式强度评估，最高候选为 {top.get('name', '-')}（{top.get('tir_relative', 0)} AU）。",
            metrics={"候选数量": len(rows), "最强候选": top.get("name", "-"), "最高相对强度": top.get("tir_relative", 0)},
            tables={"RBS 候选强度表": rows},
            figures=[str(fig_path)] if fig_path.exists() else [],
            artifacts=[{"name": "rbs_strength.png", "kind": "image", "path": str(fig_path)}] if fig_path.exists() else [],
        )
