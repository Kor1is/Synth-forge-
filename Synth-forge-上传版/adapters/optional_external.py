"""Optional external-tool adapters (M4 COBRApy, M7 ColabFold, M12 Cello + Java)."""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, Callable

from adapters.base import AdapterResult, BaseAdapter, out_dir_from_run
from core.config import E_DEP_MISSING, E_EXEC_FAILED, E_INVALID_INPUT
from core.extensions import load_extension_config, resolve_binary, run_external_command


class M4MetabolicAdapter(BaseAdapter):
    module_id = "M4"
    name = "代谢模型"
    group = "分析"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        if importlib.util.find_spec("cobra") is None:
            return AdapterResult(
                status="failed",
                summary="未安装可选依赖 COBRApy (GPL-3.0)，M4 模块不可用。",
                error_code=E_DEP_MISSING,
                error_message="Optional dependency 'cobra' is not installed. Run: pip install cobra",
            )
        import cobra  # type: ignore

        sbml_text = str(params.get("sbml_xml", "")).strip()
        if not sbml_text:
            return AdapterResult(
                status="failed",
                summary="缺少 SBML XML 模型内容",
                error_code=E_INVALID_INPUT,
                error_message="Provide SBML XML content.",
            )
        in_xml = run_dir / "inputs" / "model.xml"
        in_xml.parent.mkdir(parents=True, exist_ok=True)
        in_xml.write_text(sbml_text, encoding="utf-8")

        model = cobra.io.read_sbml_model(str(in_xml))
        sol = model.optimize()
        if log_fn:
            log_fn(f"M4 solved model {model.id}: status={sol.status}, obj={sol.objective_value}")
        return AdapterResult(
            status="done",
            summary=f"COBRApy 求解完成：反应数 {len(model.reactions)}，目标通量 {round(float(sol.objective_value or 0.0), 4)}。",
            metrics={
                "反应数": len(model.reactions),
                "代谢物数": len(model.metabolites),
                "基因数": len(model.genes),
                "目标通量": round(float(sol.objective_value or 0.0), 4),
            },
        )


class M7StructurePredAdapter(BaseAdapter):
    module_id = "M7"
    name = "结构预测"
    group = "验证"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        cfg = load_extension_config()
        bin_path = resolve_binary(cfg.get("colabfold_bin", ""), ("colabfold_batch",))
        if not bin_path:
            return AdapterResult(
                status="failed",
                summary="未配置外部 ColabFold 可执行程序 (colabfold_batch)，请在设置页配置路径。",
                error_code=E_DEP_MISSING,
                error_message="External tool colabfold_batch not found.",
            )

        fasta_text = str(params.get("protein_fasta", "")).strip()
        if not fasta_text:
            return AdapterResult(
                status="failed",
                summary="缺少蛋白质 FASTA 序列",
                error_code=E_INVALID_INPUT,
                error_message="Provide protein FASTA sequence.",
            )
        in_fa = run_dir / "inputs" / "query.fasta"
        in_fa.parent.mkdir(parents=True, exist_ok=True)
        in_fa.write_text(fasta_text if fasta_text.startswith(">") else f">query\n{fasta_text}\n", encoding="utf-8")
        out_dir = out_dir_from_run(run_dir)
        proc = run_external_command(
            [bin_path, str(in_fa), str(out_dir)],
            cwd=run_dir,
            timeout=int(cfg.get("timeout_sec", 300)),
            env_overrides=cfg.get("extra_env"),
        )
        if proc.returncode != 0:
            return AdapterResult(
                status="failed",
                summary="ColabFold 外部进程执行失败",
                error_code=E_EXEC_FAILED,
                error_message=(proc.stderr or proc.stdout)[:400],
            )
        pdbs = sorted(out_dir.glob("*.pdb"))
        return AdapterResult(
            status="done",
            summary=f"ColabFold 预测完成，生成 {len(pdbs)} 个 PDB 文件。",
            metrics={"生成 PDB 数": len(pdbs)},
            artifacts=[{"name": p.name, "kind": "pdb", "path": str(p)} for p in pdbs],
        )


class M12CircuitDesignAdapter(BaseAdapter):
    module_id = "M12"
    name = "基因线路"
    group = "设计"

    def run(
        self,
        params: dict[str, Any],
        run_dir: Path,
        log_fn: Callable[[str], None] | None = None,
    ) -> AdapterResult:
        cfg = load_extension_config()
        java_bin = resolve_binary(cfg.get("java_bin", ""), ("java",))
        cello_cmd = resolve_binary(cfg.get("cello_cmd", ""), ("cello",))
        if not java_bin or not cello_cmd:
            return AdapterResult(
                status="failed",
                summary="未检测到外部 Java + Cello 工具链，请在设置页配置路径。",
                error_code=E_DEP_MISSING,
                error_message="External Cello or Java binary is missing.",
            )

        verilog = str(params.get("verilog", "")).strip()
        if not verilog:
            return AdapterResult(
                status="failed",
                summary="缺少 Verilog 线路描述代码",
                error_code=E_INVALID_INPUT,
                error_message="Provide Verilog circuit code.",
            )
        in_v = run_dir / "inputs" / "circuit.v"
        in_v.parent.mkdir(parents=True, exist_ok=True)
        in_v.write_text(verilog, encoding="utf-8")
        out_dir = out_dir_from_run(run_dir)
        proc = run_external_command(
            [cello_cmd, "-v", str(in_v), "-o", str(out_dir)],
            cwd=run_dir,
            timeout=int(cfg.get("timeout_sec", 300)),
            env_overrides=cfg.get("extra_env"),
        )
        if proc.returncode != 0:
            return AdapterResult(
                status="failed",
                summary="Cello 外部进程执行失败",
                error_code=E_EXEC_FAILED,
                error_message=(proc.stderr or proc.stdout)[:400],
            )
        return AdapterResult(
            status="done",
            summary="Cello 基因线路映射完成。",
            metrics={"输出文件数": len(list(out_dir.iterdir()))},
        )
