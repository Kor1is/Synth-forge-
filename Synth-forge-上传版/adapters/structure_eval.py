"""M8 Structure Evaluation adapter (RMSD, pLDDT, TM-score, SASA, secondary structure)."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Callable

import biotite.structure as struc
import biotite.structure.io.pdb as pdb
import matplotlib.pyplot as plt
import numpy as np

from adapters.base import AdapterResult, BaseAdapter, out_dir_from_run
from core.config import E_INVALID_INPUT


def _load_pdb_array(pdb_text: str):
    pdb_file = pdb.PDBFile.read(io.StringIO(pdb_text))
    arr = pdb_file.get_structure(model=1, extra_fields=["b_factor"])
    # Filter amino acids / standard protein atoms
    arr = arr[struc.filter_amino_acids(arr)]
    return arr


def _kabsch_rmsd_and_tm(coords_m: np.ndarray, coords_r: np.ndarray) -> tuple[float, float]:
    n = min(len(coords_m), len(coords_r))
    if n < 3:
        return 0.0, 1.0
    P = coords_m[:n] - coords_m[:n].mean(axis=0)
    Q = coords_r[:n] - coords_r[:n].mean(axis=0)
    H = P.T @ Q
    U, _S, Vt = np.linalg.svd(H)
    d = np.linalg.det(Vt.T @ U.T)
    R = Vt.T @ np.diag([1.0, 1.0, 1.0 if d >= 0 else -1.0]) @ U.T
    P_aligned = P @ R.T
    diff2 = np.sum((P_aligned - Q) ** 2, axis=1)
    rmsd = float(np.sqrt(np.mean(diff2)))
    # TM-score approximation
    d0 = max(0.5, 1.24 * (max(n - 15, 1) ** (1.0 / 3.0)) - 1.8) if n > 21 else 0.5
    tm = float(np.mean(1.0 / (1.0 + diff2 / (d0 ** 2))))
    return round(rmsd, 3), round(tm, 4)


class M8StructureEvalAdapter(BaseAdapter):
    module_id = "M8"
    name = "结构评估"
    group = "验证"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        model_pdb = str(params.get("model_pdb", "")).strip()
        ref_pdb = str(params.get("reference_pdb", "")).strip()
        if "ATOM" not in model_pdb:
            return AdapterResult(
                status="failed",
                summary="缺少有效 PDB 原子坐标 (ATOM 记录)",
                error_code=E_INVALID_INPUT,
                error_message="Provide valid PDB coordinates containing ATOM records.",
            )

        arr = _load_pdb_array(model_pdb)
        if len(arr) == 0:
            return AdapterResult(
                status="failed",
                summary="PDB 文件中未解析到氨基酸原子",
                error_code=E_INVALID_INPUT,
                error_message="No amino acid atoms found in PDB.",
            )

        ca = arr[arr.atom_name == "CA"]
        res_ids = [int(r) for r in ca.res_id] if len(ca) else []
        bfactors = [float(b) for b in ca.b_factor] if len(ca) and hasattr(ca, "b_factor") else []
        mean_plddt = round(float(np.mean(bfactors)), 2) if bfactors else 0.0

        # SASA via Biotite Shrake-Rupley
        try:
            sasa_vals = struc.sasa(arr, probe_radius=1.4, point_number=100)
            total_sasa = round(float(np.nansum(sasa_vals)), 1)
        except Exception:
            total_sasa = 0.0

        # Secondary structure via Biotite P-SEA
        alpha_pct, beta_pct, coil_pct = 0.0, 0.0, 100.0
        try:
            sse = struc.annotate_sse(arr)
            if len(sse) > 0:
                total_r = len(sse)
                alpha_pct = round(100.0 * float(np.sum(sse == "a")) / total_r, 1)
                beta_pct = round(100.0 * float(np.sum(sse == "b")) / total_r, 1)
                coil_pct = round(max(0.0, 100.0 - alpha_pct - beta_pct), 1)
        except Exception:
            pass

        rmsd_val: float | str = "N/A"
        tm_val: float | str = "N/A"
        if "ATOM" in ref_pdb:
            ref_arr = _load_pdb_array(ref_pdb)
            ref_ca = ref_arr[ref_arr.atom_name == "CA"]
            if len(ca) >= 3 and len(ref_ca) >= 3:
                rmsd_val, tm_val = _kabsch_rmsd_and_tm(ca.coord, ref_ca.coord)

        out_dir = out_dir_from_run(run_dir)
        fig_path = out_dir / "m8_plddt_sse.png"
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.5, 3.2), dpi=140)
        if res_ids and bfactors:
            ax1.plot(res_ids, bfactors, color="#0284C7", linewidth=2)
            ax1.axhline(70, color="#10B981", linestyle="--", linewidth=1, label="pLDDT 70")
            ax1.set_ylim(0, 105)
            ax1.legend()
        ax1.set_title("Per-Residue B-factor / pLDDT")
        ax1.set_xlabel("Residue Index")
        ax1.set_ylabel("Score")

        ax2.bar(["α-Helix", "β-Sheet", "Coil"], [alpha_pct, beta_pct, coil_pct], color=["#0284C7", "#6366F1", "#94A3B8"])
        ax2.set_ylim(0, 100)
        ax2.set_title("Secondary Structure (%)")
        fig.tight_layout()
        fig.savefig(fig_path)
        plt.close(fig)

        if log_fn:
            log_fn(f"M8 evaluated {len(ca)} residues: pLDDT={mean_plddt}, RMSD={rmsd_val}, TM={tm_val}, SASA={total_sasa}")

        return AdapterResult(
            status="done",
            summary=f"评估 {len(ca)} 个残基：平均 pLDDT/B-factor {mean_plddt}，Cα RMSD={rmsd_val} Å，TM-score={tm_val}，SASA={total_sasa} Å²。",
            metrics={
                "残基数 (CA)": len(ca),
                "平均 pLDDT": mean_plddt,
                "Cα RMSD (Å)": rmsd_val,
                "TM-score": tm_val,
                "总 SASA (Å²)": total_sasa,
            },
            tables={
                "结构评估明细": [
                    {"指标": "α-螺旋比例 (%)", "数值": alpha_pct},
                    {"指标": "β-折叠比例 (%)", "数值": beta_pct},
                    {"指标": "无规卷曲比例 (%)", "数值": coil_pct},
                    {"指标": "总溶剂可及表面积 SASA (Å²)", "数值": total_sasa},
                ]
            },
            figures=[str(fig_path)],
            artifacts=[{"name": "structure_eval.png", "kind": "image", "path": str(fig_path)}],
        )
