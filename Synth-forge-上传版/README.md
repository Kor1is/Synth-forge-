# Infinity Workbench

本地单机、无账号、无云端依赖的合成生物学工作台。它把 **部件 → 组装方案 → 结构验证 → 测序验证 → 记录留痕 → 实验卡 → 报告** 串成一条可复现的实验流程。

> 本项目代码、界面文案与演示数据均为原创；演示序列是合成的，不包含 Addgene、iGEM 或论文附件中的受版权保护材料。详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

![Infinity Workbench](docs/assets/app-icon.png)

## 能做什么

默认安装即开即用 **13 个纯内置核心模块 + 构建体工作室 + D1 实验报告 + D2 A4 实验卡**；同时为 **3 个重型可选模块（代谢模型 M4、结构预测 M7、基因线路 M12）** 预留了标准化的外接扩展接口与设置页配置面板。

| 分组 | 模块 | 说明 | 运行模式 |
| --- | --- | --- | --- |
| 分析 | 序列分析 (M1) | 长度、GC、6 框 ORF、翻译、常见酶切位点 | 内置可用 |
| 分析 | 密码子优化 (M2) | 大肠杆菌 / 酵母 / CHO 宿主，输出 FASTA、CAI 与 GC 曲线 | 内置可用 |
| 分析 | 代谢模型 (M4) | 载入 SBML，培养基覆盖、目标代谢物与敲除建议 | 可选扩展 (COBRApy) |
| 设计 | 引物设计 (M3) | 目标区间、Tm / GC 约束、二聚体评分与候选引物对 | 内置可用 |
| 设计 | 组装方案 (M11) | Gibson / Golden Gate 片段重叠、引物与加样顺序 | 内置可用（支持 DNA Weaver 增强） |
| 设计 | 基因线路 (M12) | 通过外部 Cello 进程把 Verilog 映射为构建体 | 可选扩展 (Cello + Java) |
| 设计 | RBS 强度 (M13) | 本地反 SD 杂交启发式候选表与外部计算入口 | 内置可用 |
| 验证 | 结构预测 (M7) | 通过外部 ColabFold 进程预测 PDB | 可选扩展 (ColabFold) |
| 验证 | 结构评估 (M8) | RMSD、pLDDT、TM-score、SASA、二级结构比例 | 内置可用 |
| 验证 | 测序验证 (M9) | 设计序列与 reads 比对，自动识别反向互补与突变位点 | 内置可用 |
| 验证 | 质粒图谱 (M10) | 环形图与 feature 注释表 | 内置可用 |
| 验证 | 设计规则 (M6) | 1-based 位置的 error / warning / info 规则检查 | 内置可用 |
| 验证 | 构建体差异 (M15) | 两个构建体的序列与 feature 差异比对 | 内置可用 |
| 计算 | 实验计算 (M5) | 摩尔、稀释、拷贝数、OD600、转化效率、Tm、引物重悬 | 内置可用 |
| 计算 | 批量运行 (M16) | 1–50 个文件复用已有模块，单项失败不中断 | 内置可用 |
| 资源 | 资源库 (M14) | 本地部件与质粒资源的导入、导出、检索 | 内置可用 |

交付能力：**实验报告 D1**（多 run 汇总 HTML，可用浏览器打印为 PDF）与 **A4 实验卡 D2**（按构建体生成，含 60 bp 分块序列和签名栏）。

## Windows 一键安装与带图标桌面快捷方式

1. 首次使用只需双击根目录的 **`一键部署与桌面快捷方式.cmd`**：
   - 自动检测本机 Python 3.11+，创建隔离的 `.venv` 虚拟环境并安装 `requirements.txt`。
   - 自动在 Windows 桌面生成带高清图标（`docs\assets\app.ico`）的 **`Infinity Workbench`** 快捷方式，无需手动更改图标。
2. 以后只需双击桌面图标或根目录的 **`启动 Infinity Workbench.cmd`**：
   - 仅绑定 `127.0.0.1:8501` 启动本地服务，等待端口就绪后自动打开默认浏览器。
   - 若服务已在运行，重复双击不会重复开进程，而是直接为你重新打开页面。
   - 所有运行产物与扩展路径配置均保存在本地 `workspace\` 下，安全不污染系统目录。

## 命令行快速开始

要求 Python 3.11+。所有命令都在项目根目录执行。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Linux / macOS：

```bash
bash scripts/setup_env.sh
.venv/bin/python -m streamlit run app.py
```

首次启动可在首页点击 **“加载示例数据”**，将创建完全合成的演示项目与演示构建体。

## 设计约束与隐私安全

- **本地优先**：运行时不发起网络请求；唯一的外部跳转是 M13 页面上由用户手动点击的计算服务链接。
- **单机单用户**：没有登录、云同步、遥测或远程数据库。SQLite、日志与产物都在 `workspace/`（已被 `.gitignore` 忽略）。
- **隐私脱敏**：运行日志自动将本机根目录与用户目录脱敏为 `<PROJECT_ROOT>` 和 `<USER_HOME>`；外接工具路径保存在 `workspace/extensions_config.json`，不会随代码提交泄漏。
- **可审计**：每次运行有独立日志、状态机（`queued / running / done / partial / failed / cancelled`）、产物 SHA-256 校验和；失败与部分成功都可重试。
- **主题唯一来源**：颜色 token 只在 `core/config.py` 定义，组件只读 CSS 变量，支持亮色/暗色一键切换。

## 目录结构

```text
app.py                         入口与路由
一键部署与桌面快捷方式.cmd     Windows 首次初始化与桌面快捷方式生成（自动绑定图标）
启动 Infinity Workbench.cmd    Windows 启动器（本机服务 + 默认浏览器）
core/                          配置、数据库、任务队列、文件、日志、主题、扩展接口、自检
adapters/                      M1–M16 适配器与 D1/D2 交付物生成器
ui/                            布局、12 个固定组件、5 个核心页面
templates/                     报告与实验卡 Jinja2 模板
data/demo/                     原创合成示例数据
data/resources/                可再分发的离线密码子与酶切资源表
docs/                          使用、依赖、扩展开发与图标资产
tests/                         适配器、核心与 UI 冒烟测试
workspace/                     运行产物与本地扩展配置（git 忽略）
DISCLAIMER.md                  生物安全、隐私与责任边界
```

## 可选外部工具与外接扩展接口

默认安装仅包含宽松许可证依赖，**13 个内置模块可直接运行**；M4、M7、M12 在未配置对应外部工具时优雅灰显（或展示扩展配置引导），程序调用返回 `E_DEP_MISSING`，绝不崩溃。你可以在 **“设置 → 外接扩展接口”** 中填写本机可执行文件路径，或在 `workspace/plugins/` 下放入自定义适配器插件（详见 **[docs/extensions.md](docs/extensions.md)** 与 **[docs/dependencies.md](docs/dependencies.md)**）。

## 依赖自检与测试

```powershell
.\.venv\Scripts\python.exe -c "from core.env_check import self_check; print(self_check())"
.\.venv\Scripts\python.exe -m pytest
```

未安装可选组件时预期结果：核心测试全部通过，3 个依赖可选扩展的测试自动 `skipped`（`>=25 passed, 3 skipped`）。

## 免责声明与许可

本项目仅用于教学、科研构思和实验流程整理，**不构成医疗、临床、制药或生物安全建议**，完整条款见 **[DISCLAIMER.md](DISCLAIMER.md)**。代码以 MIT License 发布，第三方依赖见 **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)**。
