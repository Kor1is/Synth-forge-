# 依赖与可选组件说明

## 默认核心依赖（MIT 兼容）

运行 `pip install -r requirements.txt` 即可自动安装全部 9 个核心依赖：
`streamlit`、`pandas`、`numpy`、`matplotlib`、`biopython`、`jinja2`、`openpyxl`、`pillow`、`biotite`。

安装完成后，13 个内置模块、构建体工作室、D1 实验报告与 D2 A4 实验卡全部立即可用。

## 可选组件与降级策略

| 组件 | 对应模块 | 缺失时表现 | 启用方法 |
| --- | --- | --- | --- |
| `cobra` (GPL-3.0) | M4 代谢模型 | 侧边栏灰显，运行返回 `E_DEP_MISSING` | 在 `.venv` 中执行 `pip install cobra` |
| `colabfold_batch` | M7 结构预测 | 侧边栏灰显，不联网下载模型 | 在“设置 → 外接扩展接口”填入可执行路径或设置 `COLABFOLD_BIN` |
| `java` + `cello` | M12 基因线路 | 侧边栏灰显 | 安装 Java/Cello 并在设置页填写命令路径 |
| `dnaweaver` | M11 组装增强 | 自动使用内置 Gibson/Golden Gate 重叠算法（标记 `partial` + 提示） | 可选 `pip install dnaweaver` |
| `weasyprint` | D1 PDF 导出 | 生成自包含打印友好 HTML，可由浏览器直接导出 PDF | 可选 `pip install weasyprint`（Windows 需 GTK） |

## 运行自检

```powershell
.\.venv\Scripts\python.exe -c "from core.env_check import self_check; print(self_check())"
```
