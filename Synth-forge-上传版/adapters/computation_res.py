"""M5 (Lab Calculations), M14 (Resource Library), and M16 (Batch Run) adapters."""
from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any, Callable

from Bio.SeqUtils import MeltingTemp as mt

from adapters.base import AdapterResult, BaseAdapter, out_dir_from_run
from core import db
from core.config import E_INVALID_INPUT
from core.files import clean_dna_sequence, parse_fasta_records


class M5LabCalcAdapter(BaseAdapter):
    module_id = "M5"
    name = "实验计算"
    group = "计算"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        mode = str(params.get("calc_mode", "moles"))
        metrics: dict[str, Any] = {}
        rows: list[dict[str, Any]] = []

        if mode == "moles":
            mass_ng = float(params.get("mass_ng", 100.0))
            length_bp = max(1, int(params.get("length_bp", 3000)))
            mw = length_bp * 650.0
            pmol = round((mass_ng * 1000.0) / mw, 4)
            fmol = round(pmol * 1000.0, 2)
            metrics = {"分子量 (g/mol)": round(mw, 1), "物质的量 (pmol)": pmol, "fmol": fmol}
            rows = [{"参数": k, "结果": v} for k, v in metrics.items()]
            summary = f"{mass_ng} ng ({length_bp} bp dsDNA) 约合 {pmol} pmol ({fmol} fmol)。"

        elif mode == "dilution":
            c1 = float(params.get("c1", 100.0))
            c2 = float(params.get("c2", 10.0))
            v2 = float(params.get("v2", 50.0))
            if c1 <= 0:
                return AdapterResult(status="failed", summary="母液浓度 C1 必须大于 0", error_code=E_INVALID_INPUT)
            v1 = round((c2 * v2) / c1, 3)
            diluent = round(max(0.0, v2 - v1), 3)
            metrics = {"母液体积 V1 (μL)": v1, "缓冲液体积 (μL)": diluent, "终体积 V2 (μL)": v2}
            rows = [{"组分": "母液", "体积 (μL)": v1}, {"组分": "无核酸酶水/缓冲液", "体积 (μL)": diluent}]
            summary = f"配制 {v2} μL ({c2}) 工作液：吸取母液 {v1} μL + 稀释液 {diluent} μL。"

        elif mode == "copy_number":
            mass_ng = float(params.get("mass_ng", 10.0))
            length_bp = max(1, int(params.get("length_bp", 4000)))
            copies = (mass_ng * 6.022e23) / (length_bp * 1e9 * 650.0)
            metrics = {"拷贝数 (copies)": f"{copies:.3e}", "片段长度 (bp)": length_bp}
            rows = [{"参数": "拷贝数", "数值": f"{copies:.4e}"}]
            summary = f"{mass_ng} ng ({length_bp} bp) 对应约 {copies:.3e} 个分子拷贝。"

        elif mode == "od600":
            od = float(params.get("od600", 0.6))
            vol_ml = float(params.get("volume_ml", 50.0))
            cells_per_ml = od * 8.0e8
            total_cells = cells_per_ml * vol_ml
            metrics = {"细胞密度 (cells/mL)": f"{cells_per_ml:.2e}", "总细胞数": f"{total_cells:.2e}"}
            rows = [{"参数": k, "数值": v} for k, v in metrics.items()]
            summary = f"OD600={od}（大肠杆菌经验值 8×10⁸/mL）在 {vol_ml} mL 中约含 {total_cells:.2e} 个细胞。"

        elif mode == "efficiency":
            colonies = float(params.get("colonies", 240.0))
            dna_ug = max(1e-9, float(params.get("dna_ug", 0.01)))
            total_vol_ul = float(params.get("total_vol_ul", 1000.0))
            plated_ul = max(1e-6, float(params.get("plated_ul", 100.0)))
            cfu_per_ug = (colonies / dna_ug) * (total_vol_ul / plated_ul)
            metrics = {"转化效率 (CFU/μg)": f"{cfu_per_ug:.2e}", "菌落数": colonies}
            rows = [{"参数": "转化效率", "数值": f"{cfu_per_ug:.3e} CFU/μg"}]
            summary = f"转化效率约为 {cfu_per_ug:.2e} CFU/μg DNA。"

        elif mode == "tm":
            primer = clean_dna_sequence(str(params.get("primer", "ATGGCGAGCAAACTGATCGT")))
            na_mm = float(params.get("na_mm", 50.0))
            if len(primer) < 8:
                return AdapterResult(status="failed", summary="引物长度至少需要 8 nt", error_code=E_INVALID_INPUT)
            tm_nn = round(float(mt.Tm_NN(primer, Na=na_mm, dNTPs=0.2)), 2)
            gc = round(100.0 * (primer.count("G") + primer.count("C")) / len(primer), 1)
            metrics = {"引物长度 (nt)": len(primer), "Tm_NN (°C)": tm_nn, "GC (%)": gc}
            rows = [{"引物": primer, "长度": len(primer), "GC (%)": gc, "Tm_NN (°C)": tm_nn}]
            summary = f"引物 ({len(primer)} nt, GC {gc}%) 的最近邻 Tm 为 {tm_nn} °C。"

        else:  # primer_resuspension
            nmol = float(params.get("nmol", 25.0))
            target_um = max(0.1, float(params.get("target_um", 100.0)))
            water_ul = round((nmol * 1000.0) / target_um, 1)
            metrics = {"合成量 (nmol)": nmol, "目标浓度 (μM)": target_um, "需加水 (μL)": water_ul}
            rows = [{"参数": k, "数值": v} for k, v in metrics.items()]
            summary = f"{nmol} nmol 干粉引物加入 {water_ul} μL 无核酸酶水即可配成 {target_um} μM 母液。"

        if log_fn:
            log_fn(f"M5 ({mode}): {summary}")

        return AdapterResult(status="done", summary=summary, metrics=metrics, tables={"计算结果": rows})


class M14ResourceLibAdapter(BaseAdapter):
    module_id = "M14"
    name = "资源库"
    group = "资源"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        db_path = Path(params["_db_path"]) if params.get("_db_path") else None
        action = str(params.get("action", "search"))
        query = str(params.get("query", ""))
        category = str(params.get("category", "全部"))

        if action == "import":
            name = str(params.get("name", "")).strip()
            seq = clean_dna_sequence(str(params.get("sequence", "")))
            cat = str(params.get("new_category", "部件")).strip() or "部件"
            if not name or not seq:
                return AdapterResult(status="failed", summary="导入资源需要名称与有效序列", error_code=E_INVALID_INPUT)
            db.add_resource(name, cat, seq, {"notes": str(params.get("notes", ""))}, db_path=db_path)

        items = db.list_resources(query=query, category=category, db_path=db_path)
        table_rows = [
            {
                "id": it["id"],
                "名称": it["name"],
                "分类": it["category"],
                "长度 (bp)": len(it["sequence"]),
                "创建时间": it["created_at"],
            }
            for it in items
        ]

        out_dir = out_dir_from_run(run_dir)
        csv_path = out_dir / "resources_export.csv"
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["id", "名称", "分类", "长度 (bp)", "创建时间"])
        writer.writeheader()
        writer.writerows(table_rows)
        csv_path.write_text(buf.getvalue(), encoding="utf-8")

        if log_fn:
            log_fn(f"M14 action={action}, matched {len(table_rows)} resources")

        return AdapterResult(
            status="done",
            summary=f"资源库检索完成：共匹配 {len(table_rows)} 条本地资源。",
            metrics={"匹配资源数": len(table_rows), "筛选分类": category},
            tables={"资源列表": table_rows},
            artifacts=[{"name": "resources_export.csv", "kind": "csv", "path": str(csv_path)}],
        )


class M16BatchRunAdapter(BaseAdapter):
    module_id = "M16"
    name = "批量运行"
    group = "计算"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        from adapters.registry import get_adapter

        target_module = str(params.get("target_module", "M1"))
        if target_module == "M16":
            target_module = "M1"
        fasta_text = str(params.get("batch_fasta", ""))
        records = parse_fasta_records(fasta_text)
        if not records:
            return AdapterResult(
                status="failed",
                summary="批量运行未解析到任何有效 FASTA 序列",
                error_code=E_INVALID_INPUT,
                error_message="Provide 1-50 FASTA entries.",
            )
        if len(records) > 50:
            records = records[:50]

        sub_adapter = get_adapter(target_module)
        out_dir = out_dir_from_run(run_dir)
        batch_rows: list[dict[str, Any]] = []
        ok_count = 0
        fail_count = 0

        for idx, rec in enumerate(records, start=1):
            item_dir = out_dir / f"item_{idx:02d}"
            item_dir.mkdir(parents=True, exist_ok=True)
            item_params = dict(params.get("extra_params") or {})
            item_params["sequence"] = rec["sequence"]
            item_params["name"] = rec["id"]
            try:
                res = sub_adapter.run(item_params, item_dir, log_fn=log_fn)
                if res.status in ("done", "partial"):
                    ok_count += 1
                else:
                    fail_count += 1
                batch_rows.append(
                    {
                        "序号": idx,
                        "条目": rec["id"],
                        "长度 (bp)": len(rec["sequence"]),
                        "状态": res.status,
                        "摘要": res.summary,
                    }
                )
            except Exception as exc:
                fail_count += 1
                batch_rows.append(
                    {"序号": idx, "条目": rec["id"], "长度 (bp)": len(rec["sequence"]), "状态": "failed", "摘要": str(exc)}
                )

        overall_status = "done" if fail_count == 0 else ("partial" if ok_count > 0 else "failed")
        tsv_path = out_dir / "batch_summary.tsv"
        lines = ["index\titem\tlength_bp\tstatus\tsummary"]
        for r in batch_rows:
            lines.append(f"{r['序号']}\t{r['条目']}\t{r['长度 (bp)']}\t{r['状态']}\t{r['摘要']}")
        tsv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        return AdapterResult(
            status=overall_status,
            summary=f"批量运行 ({target_module}) 完成：共 {len(records)} 项，成功 {ok_count} 项，失败 {fail_count} 项。",
            metrics={"总条目数": len(records), "成功数": ok_count, "失败数": fail_count, "目标模块": target_module},
            tables={"批量执行明细": batch_rows},
            artifacts=[{"name": "batch_summary.tsv", "kind": "table", "path": str(tsv_path)}],
        )
