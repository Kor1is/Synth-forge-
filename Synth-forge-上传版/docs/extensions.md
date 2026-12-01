# 外接扩展接口开发指南 (Extensions SDK)

Infinity Workbench 为外部科研工具和用户自定义分析模块提供了标准化、零侵入的扩展接口，无需修改仓库核心代码即可扩展。

## 1. 为 M4 / M7 / M12 绑定外部可执行程序

所有外部工具均仅在用户主动配置后通过 `subprocess.run(..., shell=False)` 调用，配置文件保存在 **`workspace/extensions_config.json`**（已被 `.gitignore` 忽略，绝不会误上传至 GitHub）。

你可以在应用内 **“设置 → 外接扩展接口”** 面板直接填写并保存：
- `colabfold_bin`（对应环境变量 `COLABFOLD_BIN` / `IW_COLABFOLD_BIN`）
- `java_bin`（对应环境变量 `IW_JAVA_BIN`）
- `cello_cmd`（对应环境变量 `IW_CELLO_CMD`）
- `timeout_sec`（外部进程超时秒数，默认 `300`）

## 2. 通过 `workspace/plugins/` 注册自定义模块

在 `workspace/plugins/` 下新建任意 `.py` 文件（例如 `my_tool.py`），继承 `adapters.base.BaseAdapter` 即可被 `core.extensions.discover_custom_adapters()` 自动发现：

```python
from pathlib import Path
from adapters.base import AdapterResult, BaseAdapter


class MyCustomAdapter(BaseAdapter):
    module_id = "EXT_DEMO"
    name = "自定义扩展工具"
    group = "分析"
    description = "在 workspace/plugins/ 中编写的本地扩展模块"

    def run(self, params: dict, run_dir: Path, log_fn=None) -> AdapterResult:
        if log_fn:
            log_fn("Running custom extension...")
        return AdapterResult(
            status="done",
            summary="扩展运行成功",
            metrics={"input_keys": len(params)},
            tables={},
            figures=[],
            artifacts=[],
            warnings=[],
        )
```

> 安全提醒：切勿将包含个人路径、API Key 或私有数据的脚本提交到代码仓库，请统一放入被 `.gitignore` 忽略的 `workspace/plugins/` 目录中。
