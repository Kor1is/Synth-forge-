"""Central configuration, paths, module registry metadata, error codes, and theme tokens."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT_DIR: Path = Path(__file__).resolve().parent.parent
WORKSPACE_DIR: Path = ROOT_DIR / "workspace"
RUNS_DIR: Path = WORKSPACE_DIR / "runs"
TMP_DIR: Path = WORKSPACE_DIR / "tmp"
PLUGINS_DIR: Path = WORKSPACE_DIR / "plugins"
DATA_DIR: Path = ROOT_DIR / "data"
DATA_DEMO_DIR: Path = DATA_DIR / "demo"
DATA_RES_DIR: Path = DATA_DIR / "resources"
TEMPLATES_DIR: Path = ROOT_DIR / "templates"
DOCS_DIR: Path = ROOT_DIR / "docs"
APP_ICON: Path = DOCS_DIR / "assets" / "app-icon.png"
APP_ICO: Path = DOCS_DIR / "assets" / "app.ico"
DB_PATH: Path = WORKSPACE_DIR / "workbench.sqlite3"
EXTENSIONS_CONFIG_PATH: Path = WORKSPACE_DIR / "extensions_config.json"

APP_NAME: str = "Infinity Workbench"
APP_VERSION: str = "1.1.0"

# Standardized error codes
E_DEP_MISSING = "E_DEP_MISSING"
E_INVALID_INPUT = "E_INVALID_INPUT"
E_EXEC_FAILED = "E_EXEC_FAILED"
E_CANCELLED = "E_CANCELLED"

# Run lifecycle states
RUN_STATES = ("queued", "running", "done", "partial", "failed", "cancelled")

# Single source of truth for UI colors (components only read CSS variables)
THEME_TOKENS: dict[str, dict[str, str]] = {
    "light": {
        "--iw-bg": "#F8FAFC",
        "--iw-surface": "#FFFFFF",
        "--iw-surface-alt": "#F1F5F9",
        "--iw-border": "#E2E8F0",
        "--iw-text": "#0F172A",
        "--iw-muted": "#475569",
        "--iw-accent": "#0284C7",
        "--iw-accent-soft": "#E0F2FE",
        "--iw-accent-2": "#4F46E5",
        "--iw-ok": "#059669",
        "--iw-ok-soft": "#D1FAE5",
        "--iw-warn": "#D97706",
        "--iw-warn-soft": "#FEF3C7",
        "--iw-err": "#DC2626",
        "--iw-err-soft": "#FEE2E2",
        "--iw-shadow": "0 1px 3px rgba(15, 23, 42, 0.08)",
    },
    "dark": {
        "--iw-bg": "#0B1221",
        "--iw-surface": "#111C33",
        "--iw-surface-alt": "#172542",
        "--iw-border": "#243558",
        "--iw-text": "#F1F5F9",
        "--iw-muted": "#94A3B8",
        "--iw-accent": "#38BDF8",
        "--iw-accent-soft": "#0C4A6E",
        "--iw-accent-2": "#818CF8",
        "--iw-ok": "#34D399",
        "--iw-ok-soft": "#064E3B",
        "--iw-warn": "#FBBF24",
        "--iw-warn-soft": "#78350F",
        "--iw-err": "#F87171",
        "--iw-err-soft": "#7F1D1D",
        "--iw-shadow": "0 2px 8px rgba(0, 0, 0, 0.35)",
    },
}

MODULE_GROUPS = ("分析", "设计", "验证", "计算", "资源")


@dataclass(frozen=True)
class ModuleSpec:
    id: str
    code: str
    name: str
    group: str
    desc: str
    optional_dep: str | None = None
    demo_capable: bool = True


MODULES: tuple[ModuleSpec, ...] = (
    ModuleSpec("M1", "M1", "序列分析", "分析", "长度、GC 含量、6 框 ORF、翻译与常见酶切位点"),
    ModuleSpec("M2", "M2", "密码子优化", "分析", "大肠杆菌 / 酵母 / CHO 宿主密码子优化、CAI 与 GC 曲线"),
    ModuleSpec("M4", "M4", "代谢模型", "分析", "载入 SBML 模型，培养基覆盖、通量优化与敲除建议", optional_dep="cobra"),
    ModuleSpec("M3", "M3", "引物设计", "设计", "目标区间 Tm / GC 约束、二聚体评分与候选引物对"),
    ModuleSpec("M11", "M11", "组装方案", "设计", "Gibson / Golden Gate 片段重叠、引物与加样顺序"),
    ModuleSpec("M12", "M12", "基因线路", "设计", "通过外部 Cello + Java 将 Verilog 映射为基因构建体", optional_dep="cello"),
    ModuleSpec("M13", "M13", "RBS 强度", "设计", "本地反 SD 杂交启发式 RBS 强度评估与候选表"),
    ModuleSpec("M7", "M7", "结构预测", "验证", "通过外部 ColabFold 进程预测蛋白三维 PDB 结构", optional_dep="colabfold"),
    ModuleSpec("M8", "M8", "结构评估", "验证", "Cα RMSD、pLDDT、TM-score、SASA 与二级结构比例"),
    ModuleSpec("M9", "M9", "测序验证", "验证", "设计序列与测序 reads 比对，自动识别反向互补与突变"),
    ModuleSpec("M10", "M10", "质粒图谱", "验证", "环形质粒图谱绘制与 feature 注释表"),
    ModuleSpec("M6", "M6", "设计规则", "验证", "1-based 位置的 error / warning / info 设计规范检查"),
    ModuleSpec("M15", "M15", "构建体差异", "验证", "两个构建体的序列比对与 feature 增删差异分析"),
    ModuleSpec("M5", "M5", "实验计算", "计算", "摩尔质量、稀释、拷贝数、OD600、转化效率、Tm 与引物重悬"),
    ModuleSpec("M16", "M16", "批量运行", "计算", "对 1–50 个文件复用已有分析模块，单项失败不中断"),
    ModuleSpec("M14", "M14", "资源库", "资源", "本地部件与质粒资源的导入、导出与快速检索"),
)

MODULE_BY_ID: dict[str, ModuleSpec] = {m.id: m for m in MODULES}
