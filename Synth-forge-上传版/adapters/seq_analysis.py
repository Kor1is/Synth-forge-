"""M1 (Sequence Analysis) and M2 (Codon Optimization) adapters."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

import matplotlib.pyplot as plt
from Bio.Seq import Seq

from adapters.base import AdapterResult, BaseAdapter, load_codon_resources, out_dir_from_run
from core.config import E_INVALID_INPUT
from core.files import clean_dna_sequence


def _gc_percent(seq: str) -> float:
    if not seq:
        return 0.0
    gc = seq.count("G") + seq.count("C")
    return round(100.0 * gc / len(seq), 2)


def _find_orfs(seq: str, min_aa: int = 20) -> list[dict[str, Any]]:
    orfs: list[dict[str, Any]] = []
    n = len(seq)
    for strand_label, s in (("+", seq), ("-", str(Seq(seq).reverse_complement()))):
        for frame in range(3):
            i = frame
            while i + 3 <= len(s):
                codon = s[i : i + 3]
                if codon == "ATG":
                    j = i + 3
                    found_stop = False
                    while j + 3 <= len(s):
                        stop_c = s[j : j + 3]
                        if stop_c in ("TAA", "TAG", "TGA"):
                            aa_len = (j - i) // 3
                            if aa_len >= min_aa:
                                start_1 = i + 1 if strand_label == "+" else n - (j + 2)
                                end_1 = j + 3 if strand_label == "+" else n - i
                                protein = str(Seq(s[i : j + 3]).translate(to_stop=True))
                                orfs.append(
                                    {
                                        "strand": strand_label,
                                        "frame": frame + 1,
                                        "start": min(start_1, end_1),
                                        "end": max(start_1, end_1),
                                        "length_bp": j + 3 - i,
                                        "length_aa": aa_len,
                                        "preview_aa": protein[:18] + ("..." if len(protein) > 18 else ""),
                                    }
                                )
                            i = j + 3
                            found_stop = True
                            break
                        j += 3
                    if not found_stop:
                        i += 3
                else:
                    i += 3
    orfs.sort(key=lambda x: x["length_aa"], reverse=True)
    return orfs


class M1SequenceAnalysisAdapter(BaseAdapter):
    module_id = "M1"
    name = "序列分析"
    group = "分析"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        seq = clean_dna_sequence(str(params.get("sequence", "")))
        if len(seq) < 6:
            return AdapterResult(
                status="failed",
                summary="序列过短或不包含有效 DNA 碱基",
                error_code=E_INVALID_INPUT,
                error_message="Please provide at least 6 valid A/T/G/C bases.",
            )

        min_orf_aa = int(params.get("min_orf_aa", 20))
        res_data = load_codon_resources()
        enzymes: dict[str, str] = res_data["restriction_enzymes"]

        counts = {b: seq.count(b) for b in ("A", "T", "G", "C", "N")}
        gc_pct = _gc_percent(seq)
        at_pct = round(100.0 * (counts["A"] + counts["T"]) / len(seq), 2)
        orfs = _find_orfs(seq, min_aa=min_orf_aa)

        sites: list[dict[str, Any]] = []
        for enz, motif in enzymes.items():
            pos = 0
            while True:
                idx = seq.find(motif, pos)
                if idx == -1:
                    break
                sites.append({"enzyme": enz, "motif": motif, "position_1based": idx + 1})
                pos = idx + 1
        sites.sort(key=lambda x: x["position_1based"])

        # Translation of frame 1
        trim = len(seq) - (len(seq) % 3)
        aa_frame1 = str(Seq(seq[:trim]).translate()) if trim >= 3 else ""

        out_dir = out_dir_from_run(run_dir)
        fig_path = out_dir / "m1_base_gc.png"
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 3.4), dpi=140)
        bases = ["A", "T", "G", "C"]
        ax1.bar(bases, [counts[b] for b in bases], color=["#10B981", "#F59E0B", "#0284C7", "#6366F1"])
        ax1.set_title("Base Composition")
        ax1.set_ylabel("Count (bp)")

        win = max(12, min(40, len(seq) // 8 or 12))
        xs, ys = [], []
        for i in range(0, max(1, len(seq) - win + 1), max(1, win // 3)):
            sub = seq[i : i + win]
            xs.append(i + win // 2)
            ys.append(_gc_percent(sub))
        ax2.plot(xs, ys, color="#0284C7", linewidth=2)
        ax2.axhline(gc_pct, color="#64748B", linestyle="--", linewidth=1, label=f"Mean {gc_pct}%")
        ax2.set_title("Sliding GC% Profile")
        ax2.set_xlabel("Position (bp)")
        ax2.set_ylabel("GC (%)")
        ax2.set_ylim(0, 100)
        ax2.legend()
        fig.tight_layout()
        fig.savefig(fig_path)
        plt.close(fig)

        orf_txt = out_dir / "translation_frame1.txt"
        orf_txt.write_text(f">frame_1_translation\n{aa_frame1}\n", encoding="utf-8")

        if log_fn:
            log_fn(f"M1 analyzed {len(seq)} bp, GC={gc_pct}%, ORFs={len(orfs)}, sites={len(sites)}")

        return AdapterResult(
            status="done",
            summary=f"完成 {len(seq)} bp 序列分析：GC {gc_pct}%，识别 {len(orfs)} 个 ORF 与 {len(sites)} 个酶切位点。",
            metrics={
                "长度 (bp)": len(seq),
                "GC 含量 (%)": gc_pct,
                "AT 含量 (%)": at_pct,
                "ORF 数量": len(orfs),
                "酶切位点数": len(sites),
            },
            tables={"ORFs": orfs, "酶切位点": sites},
            figures=[str(fig_path)],
            artifacts=[
                {"name": "base_gc_chart.png", "kind": "image", "path": str(fig_path)},
                {"name": "translation_frame1.txt", "kind": "text", "path": str(orf_txt)},
            ],
            extra={"translation_frame1": aa_frame1},
        )


def _compute_cai(seq: str, weights: dict[str, float]) -> float:
    codons = [seq[i : i + 3] for i in range(0, len(seq) - (len(seq) % 3), 3)]
    if not codons:
        return 0.0
    # Normalize per amino acid max weight
    aa_max: dict[str, float] = {}
    for c, w in weights.items():
        aa = str(Seq(c).translate())
        aa_max[aa] = max(aa_max.get(aa, 0.0), w)
    logs = []
    for c in codons:
        if "N" in c:
            continue
        aa = str(Seq(c).translate())
        if aa == "*":
            continue
        w = weights.get(c, 0.1)
        m = max(aa_max.get(aa, 1.0), 1e-6)
        logs.append(math.log(max(w / m, 0.01)))
    if not logs:
        return 0.0
    return round(math.exp(sum(logs) / len(logs)), 4)


class M2CodonOptAdapter(BaseAdapter):
    module_id = "M2"
    name = "密码子优化"
    group = "分析"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        seq = clean_dna_sequence(str(params.get("sequence", "")))
        host = str(params.get("host", "ecoli")).lower()
        avoid_raw = str(params.get("avoid_motifs", "GGTCTC,GAAGAC"))
        avoid_motifs = [m.strip().upper() for m in avoid_raw.split(",") if m.strip()]

        if len(seq) < 9:
            return AdapterResult(
                status="failed",
                summary="编码序列过短，至少需要 9 bp",
                error_code=E_INVALID_INPUT,
                error_message="Sequence must be at least 9 bp.",
            )

        res_data = load_codon_resources()
        hosts = res_data["hosts"]
        if host not in hosts:
            host = "ecoli"
        weights: dict[str, float] = hosts[host]["weights"]

        trim = len(seq) - (len(seq) % 3)
        cds_in = seq[:trim]
        aa_seq = str(Seq(cds_in).translate(to_stop=False))

        # Group synonymous codons sorted by weight descending
        aa_to_codons: dict[str, list[tuple[str, float]]] = {}
        for codon, w in weights.items():
            aa = str(Seq(codon).translate())
            aa_to_codons.setdefault(aa, []).append((codon, w))
        for aa in aa_to_codons:
            aa_to_codons[aa].sort(key=lambda item: item[1], reverse=True)

        chosen_codons: list[str] = []
        for idx, aa in enumerate(aa_seq):
            candidates = aa_to_codons.get(aa, [(cds_in[idx * 3 : idx * 3 + 3], 1.0)])
            selected = candidates[0][0]
            # Avoid creating forbidden restriction motifs across junction if possible
            prefix_tail = "".join(chosen_codons[-2:])
            for cand, _w in candidates:
                window = prefix_tail + cand
                if not any(m in window for m in avoid_motifs):
                    selected = cand
                    break
            chosen_codons.append(selected)

        opt_seq = "".join(chosen_codons)
        cai_before = _compute_cai(cds_in, weights)
        cai_after = _compute_cai(opt_seq, weights)
        gc_before = _gc_percent(cds_in)
        gc_after = _gc_percent(opt_seq)

        out_dir = out_dir_from_run(run_dir)
        fasta_path = out_dir / f"optimized_{host}.fasta"
        fasta_path.write_text(f">optimized_{host} CAI={cai_after} GC={gc_after}%\n{opt_seq}\n", encoding="utf-8")

        fig_path = out_dir / "m2_gc_comparison.png"
        fig, ax = plt.subplots(figsize=(8.5, 3.2), dpi=140)
        win = max(15, min(45, len(cds_in) // 6 or 15))
        step = max(3, win // 3)
        xs = list(range(0, max(1, len(cds_in) - win + 1), step))
        gc_b = [_gc_percent(cds_in[i : i + win]) for i in xs]
        gc_a = [_gc_percent(opt_seq[i : i + win]) for i in xs]
        ax.plot(xs, gc_b, label=f"Original (CAI {cai_before})", color="#94A3B8", linestyle="--")
        ax.plot(xs, gc_a, label=f"Optimized {host} (CAI {cai_after})", color="#0284C7", linewidth=2)
        ax.set_title(f"Codon Optimization ({hosts[host]['label']})")
        ax.set_xlabel("Position (bp)")
        ax.set_ylabel("Local GC (%)")
        ax.set_ylim(0, 100)
        ax.legend()
        fig.tight_layout()
        fig.savefig(fig_path)
        plt.close(fig)

        if log_fn:
            log_fn(f"M2 optimized {len(opt_seq)} bp for {host}: CAI {cai_before} -> {cai_after}")

        return AdapterResult(
            status="done",
            summary=f"面向 {hosts[host]['label']} 优化 {len(opt_seq)} bp：CAI 从 {cai_before} 提升至 {cai_after}。",
            metrics={
                "目标宿主": host,
                "优化前 CAI": cai_before,
                "优化后 CAI": cai_after,
                "优化前 GC (%)": gc_before,
                "优化后 GC (%)": gc_after,
            },
            tables={
                "优化前后对比": [
                    {"指标": "序列长度 (bp)", "优化前": len(cds_in), "优化后": len(opt_seq)},
                    {"指标": "CAI 指数", "优化前": cai_before, "优化后": cai_after},
                    {"指标": "GC 含量 (%)", "优化前": gc_before, "优化后": gc_after},
                ]
            },
            figures=[str(fig_path)],
            artifacts=[
                {"name": fasta_path.name, "kind": "fasta", "path": str(fasta_path)},
                {"name": "gc_comparison.png", "kind": "image", "path": str(fig_path)},
            ],
            extra={"optimized_sequence": opt_seq},
        )
