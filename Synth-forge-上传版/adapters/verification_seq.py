"""M6 (Design Rules), M9 (Sequencing Verification), M10 (Plasmid Map), and M15 (Construct Diff)."""
from __future__ import annotations

import difflib
import math
from pathlib import Path
from typing import Any, Callable

import matplotlib.patches as patches
import matplotlib.pyplot as plt
from Bio.Align import PairwiseAligner
from Bio.Seq import Seq

from adapters.base import AdapterResult, BaseAdapter, load_codon_resources, out_dir_from_run
from core.config import E_INVALID_INPUT
from core.files import clean_dna_sequence, parse_fasta_records


class M6DesignRulesAdapter(BaseAdapter):
    module_id = "M6"
    name = "设计规则"
    group = "验证"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        seq = clean_dna_sequence(str(params.get("sequence", "")))
        features: list[dict[str, Any]] = list(params.get("features") or [])
        if len(seq) < 10:
            return AdapterResult(
                status="failed",
                summary="序列过短，无法执行规则检查",
                error_code=E_INVALID_INPUT,
                error_message="Sequence must be >= 10 bp.",
            )

        findings: list[dict[str, Any]] = []
        # 1. Check ambiguous bases N
        for idx, ch in enumerate(seq, start=1):
            if ch == "N":
                findings.append({"severity": "error", "position_1based": idx, "rule": "NO_AMBIGUOUS_N", "message": "发现未知碱基 N"})

        # 2. Check homopolymer runs >= 7
        run_char, run_start, run_len = "", 1, 0
        for idx, ch in enumerate(seq, start=1):
            if ch == run_char:
                run_len += 1
            else:
                if run_len >= 7:
                    findings.append({"severity": "warning", "position_1based": run_start, "rule": "HOMOPOLYMER>=7", "message": f"连续 {run_len} 个 {run_char} 同聚物可能引发合成/测序滑移"})
                run_char, run_start, run_len = ch, idx, 1
        if run_len >= 7:
            findings.append({"severity": "warning", "position_1based": run_start, "rule": "HOMOPOLYMER>=7", "message": f"连续 {run_len} 个 {run_char} 同聚物"})

        # 3. Forbidden Golden Gate Type IIS sites (BsaI / BbsI / BsmBI)
        for enz, motif in (("BsaI", "GGTCTC"), ("BbsI", "GAAGAC"), ("BsmBI", "CGTCTC")):
            rc_motif = str(Seq(motif).reverse_complement())
            for pat in (motif, rc_motif):
                pos = 0
                while True:
                    i = seq.find(pat, pos)
                    if i == -1:
                        break
                    findings.append({"severity": "warning", "position_1based": i + 1, "rule": f"INTERNAL_{enz.upper()}", "message": f"存在内部 {enz} 位点 ({pat})"})
                    pos = i + 1

        # 4. Feature boundary & CDS start/stop rules (1-based)
        for feat in features:
            s = int(feat.get("start", 1))
            e = int(feat.get("end", len(seq)))
            if s < 1 or e > len(seq) or s > e:
                findings.append({"severity": "error", "position_1based": max(1, s), "rule": "FEATURE_BOUNDS", "message": f"Feature {feat.get('name')} 越界 ({s}..{e})"})
                continue
            if str(feat.get("type", "")).upper() == "CDS":
                sub = seq[s - 1 : e]
                if len(sub) % 3 != 0:
                    findings.append({"severity": "error", "position_1based": s, "rule": "CDS_MOD3", "message": f"CDS {feat.get('name')} 长度 {len(sub)} 不是 3 的倍数"})
                if not sub.startswith("ATG"):
                    findings.append({"severity": "info", "position_1based": s, "rule": "CDS_START_ATG", "message": f"CDS {feat.get('name')} 起始密码子非 ATG"})
                if sub[-3:] not in ("TAA", "TAG", "TGA"):
                    findings.append({"severity": "warning", "position_1based": e - 2, "rule": "CDS_STOP", "message": f"CDS {feat.get('name')} 缺少标准终止密码子"})

        err_cnt = sum(1 for f in findings if f["severity"] == "error")
        warn_cnt = sum(1 for f in findings if f["severity"] == "warning")
        info_cnt = sum(1 for f in findings if f["severity"] == "info")

        if log_fn:
            log_fn(f"M6 checked {len(seq)} bp: {err_cnt} errors, {warn_cnt} warnings, {info_cnt} info")

        return AdapterResult(
            status="done",
            summary=f"规则检查完成：Error {err_cnt} 项、Warning {warn_cnt} 项、Info {info_cnt} 项。",
            metrics={"Error": err_cnt, "Warning": warn_cnt, "Info": info_cnt, "检查碱基数": len(seq)},
            tables={"规则检查明细": findings},
        )


class M9SequencingAdapter(BaseAdapter):
    module_id = "M9"
    name = "测序验证"
    group = "验证"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        ref = clean_dna_sequence(str(params.get("reference_sequence", "")))
        reads = parse_fasta_records(str(params.get("reads_fasta", "")))
        if len(ref) < 20 or not reads:
            return AdapterResult(
                status="failed",
                summary="缺少有效参考序列或测序 reads",
                error_code=E_INVALID_INPUT,
                error_message="Provide reference sequence (>=20 bp) and at least 1 FASTA read.",
            )

        aligner = PairwiseAligner()
        aligner.mode = "global"
        aligner.match_score = 2.0
        aligner.mismatch_score = -2.0
        aligner.open_gap_score = -4.0
        aligner.extend_gap_score = -1.0
        aligner.open_end_gap_score = 0.0
        aligner.extend_end_gap_score = 0.0

        coverage = [0] * len(ref)
        read_rows: list[dict[str, Any]] = []
        variant_rows: list[dict[str, Any]] = []

        for r in reads:
            q_fwd = r["sequence"]
            q_rev = str(Seq(q_fwd).reverse_complement())
            aln_f = aligner.align(ref, q_fwd)[0]
            aln_r = aligner.align(ref, q_rev)[0]
            if aln_r.score > aln_f.score:
                best_aln, orientation, used_q = aln_r, "Reverse-Complement (-)", q_rev
            else:
                best_aln, orientation, used_q = aln_f, "Forward (+)", q_fwd

            aligned_ref_blocks, aligned_q_blocks = best_aln.aligned
            matches = 0
            mismatches = 0
            total_aligned = 0
            for (rs, re_), (qs, qe) in zip(aligned_ref_blocks, aligned_q_blocks):
                for r_i, q_i in zip(range(rs, re_), range(qs, qe)):
                    coverage[r_i] += 1
                    total_aligned += 1
                    if ref[r_i] == used_q[q_i]:
                        matches += 1
                    else:
                        mismatches += 1
                        variant_rows.append(
                            {
                                "read_id": r["id"],
                                "position_1based": r_i + 1,
                                "ref_base": ref[r_i],
                                "read_base": used_q[q_i],
                                "type": "SNP",
                            }
                        )
            identity = round(100.0 * matches / max(total_aligned, 1), 2)
            read_rows.append(
                {
                    "read_id": r["id"],
                    "read_len": len(q_fwd),
                    "orientation": orientation,
                    "aligned_bp": total_aligned,
                    "identity_pct": identity,
                    "mismatches": mismatches,
                }
            )

        covered_bp = sum(1 for c in coverage if c > 0)
        cov_pct = round(100.0 * covered_bp / len(ref), 2)
        mean_id = round(sum(r["identity_pct"] for r in read_rows) / len(read_rows), 2)

        out_dir = out_dir_from_run(run_dir)
        fig_path = out_dir / "m9_coverage.png"
        fig, ax = plt.subplots(figsize=(9.0, 3.0), dpi=140)
        ax.fill_between(range(1, len(ref) + 1), coverage, color="#0284C7", alpha=0.35)
        ax.plot(range(1, len(ref) + 1), coverage, color="#0284C7", linewidth=1.2)
        ax.set_title(f"Sequencing Read Coverage ({cov_pct}% covered)")
        ax.set_xlabel("Reference Position (bp)")
        ax.set_ylabel("Depth (x)")
        fig.tight_layout()
        fig.savefig(fig_path)
        plt.close(fig)

        if log_fn:
            log_fn(f"M9 aligned {len(reads)} reads: coverage={cov_pct}%, variants={len(variant_rows)}")

        return AdapterResult(
            status="done",
            summary=f"完成 {len(reads)} 条测序 reads 比对：覆盖度 {cov_pct}%，平均一致率 {mean_id}%，检出差异位点 {len(variant_rows)} 个。",
            metrics={
                "Reads 数量": len(reads),
                "覆盖率 (%)": cov_pct,
                "平均一致率 (%)": mean_id,
                "检出 SNP 数": len(variant_rows),
            },
            tables={"Reads 比对摘要": read_rows, "差异位点 (Variants)": variant_rows},
            figures=[str(fig_path)],
            artifacts=[{"name": "coverage_plot.png", "kind": "image", "path": str(fig_path)}],
        )


class M10PlasmidMapAdapter(BaseAdapter):
    module_id = "M10"
    name = "质粒图谱"
    group = "验证"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        seq = clean_dna_sequence(str(params.get("sequence", "")))
        features: list[dict[str, Any]] = list(params.get("features") or [])
        name = str(params.get("name", "Construct"))
        if len(seq) < 20:
            return AdapterResult(
                status="failed",
                summary="序列过短，无法绘制质粒图谱",
                error_code=E_INVALID_INPUT,
                error_message="Construct sequence must be >= 20 bp.",
            )

        out_dir = out_dir_from_run(run_dir)
        fig_path = out_dir / "m10_plasmid_map.png"

        fig, ax = plt.subplots(figsize=(6.4, 6.4), dpi=150)
        ax.set_xlim(-1.65, 1.65)
        ax.set_ylim(-1.65, 1.65)
        ax.set_aspect("equal")
        ax.axis("off")

        backbone = patches.Circle((0, 0), 1.0, fill=False, edgecolor="#64748B", linewidth=3.0)
        ax.add_patch(backbone)

        palette = {
            "promoter": "#10B981",
            "RBS": "#F59E0B",
            "CDS": "#0284C7",
            "terminator": "#EF4444",
            "misc_feature": "#6366F1",
        }
        n = len(seq)
        for idx, feat in enumerate(features):
            s = max(1, int(feat.get("start", 1)))
            e = min(n, int(feat.get("end", n)))
            if e <= s:
                continue
            theta1 = 90.0 - (e / n) * 360.0
            theta2 = 90.0 - (s / n) * 360.0
            col = palette.get(str(feat.get("type", "")), "#6366F1")
            arc = patches.Wedge((0, 0), 1.07, theta1, theta2, width=0.14, facecolor=col, edgecolor="#FFFFFF", linewidth=1.2)
            ax.add_patch(arc)
            mid_rad = math.radians(0.5 * (theta1 + theta2))
            lx = 1.32 * math.cos(mid_rad)
            ly = 1.32 * math.sin(mid_rad)
            ax.annotate(
                f"{feat.get('name', 'feat')}\n({s}-{e})",
                xy=(1.07 * math.cos(mid_rad), 1.07 * math.sin(mid_rad)),
                xytext=(lx, ly),
                ha="center",
                va="center",
                fontsize=8.5,
                fontweight="bold",
                arrowprops={"arrowstyle": "-", "color": col, "lw": 1.0},
            )

        gc_pct = round(100.0 * (seq.count("G") + seq.count("C")) / n, 1)
        ax.text(0, 0.08, name, ha="center", va="center", fontsize=13, fontweight="bold", color="#0F172A")
        ax.text(0, -0.09, f"{n} bp · GC {gc_pct}%", ha="center", va="center", fontsize=10, color="#475569")

        fig.tight_layout()
        fig.savefig(fig_path, transparent=False, facecolor="#FFFFFF")
        plt.close(fig)

        if log_fn:
            log_fn(f"M10 rendered plasmid map for {name} ({n} bp, {len(features)} features).")

        return AdapterResult(
            status="done",
            summary=f"完成 {name}（{n} bp，{len(features)} 个注释特征）环形图谱绘制。",
            metrics={"构建体": name, "总长度 (bp)": n, "GC (%)": gc_pct, "特征数量": len(features)},
            tables={"Feature 注释表": features},
            figures=[str(fig_path)],
            artifacts=[{"name": "plasmid_map.png", "kind": "image", "path": str(fig_path)}],
        )


class M15ConstructDiffAdapter(BaseAdapter):
    module_id = "M15"
    name = "构建体差异"
    group = "验证"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        seq_a = clean_dna_sequence(str(params.get("seq_a", "")))
        seq_b = clean_dna_sequence(str(params.get("seq_b", "")))
        name_a = str(params.get("name_a", "Construct A"))
        name_b = str(params.get("name_b", "Construct B"))
        feats_a = list(params.get("features_a") or [])
        feats_b = list(params.get("features_b") or [])

        if not seq_a or not seq_b:
            return AdapterResult(
                status="failed",
                summary="缺少待对比的两个构建体序列",
                error_code=E_INVALID_INPUT,
                error_message="Both Construct A and Construct B sequences are required.",
            )

        sm = difflib.SequenceMatcher(None, seq_a, seq_b, autojunk=False)
        opcodes = sm.get_opcodes()
        seq_diffs: list[dict[str, Any]] = []
        for tag, i1, i2, j1, j2 in opcodes:
            if tag == "equal":
                continue
            seq_diffs.append(
                {
                    "type": tag,
                    "pos_a": f"{i1 + 1}..{i2}",
                    "pos_b": f"{j1 + 1}..{j2}",
                    "len_a": i2 - i1,
                    "len_b": j2 - j1,
                    "seq_a_preview": seq_a[i1:i2][:24],
                    "seq_b_preview": seq_b[j1:j2][:24],
                }
            )

        map_a = {f.get("name", ""): f for f in feats_a}
        map_b = {f.get("name", ""): f for f in feats_b}
        all_names = sorted(set(map_a) | set(map_b))
        feat_diffs: list[dict[str, Any]] = []
        for fn in all_names:
            fa, fb = map_a.get(fn), map_b.get(fn)
            if fa and not fb:
                feat_diffs.append({"feature": fn, "change": "Removed", "detail": f"{fa.get('start')}..{fa.get('end')}"})
            elif fb and not fa:
                feat_diffs.append({"feature": fn, "change": "Added", "detail": f"{fb.get('start')}..{fb.get('end')}"})
            elif fa and fb and (fa.get("start") != fb.get("start") or fa.get("end") != fb.get("end")):
                feat_diffs.append({"feature": fn, "change": "Shifted", "detail": f"{fa.get('start')}..{fa.get('end')} -> {fb.get('start')}..{fb.get('end')}"})

        similarity = round(100.0 * sm.ratio(), 2)
        if log_fn:
            log_fn(f"M15 compared {name_a} vs {name_b}: similarity={similarity}%, seq_diffs={len(seq_diffs)}")

        return AdapterResult(
            status="done",
            summary=f"对比 {name_a} ({len(seq_a)} bp) 与 {name_b} ({len(seq_b)} bp)：相似度 {similarity}%，发现 {len(seq_diffs)} 处序列差异与 {len(feat_diffs)} 处特征变化。",
            metrics={
                "序列相似度 (%)": similarity,
                "序列差异块": len(seq_diffs),
                "Feature 变化": len(feat_diffs),
                "长度差 (bp)": len(seq_b) - len(seq_a),
            },
            tables={"序列差异列表": seq_diffs, "Feature 差异": feat_diffs},
        )
