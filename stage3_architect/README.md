# Stage3 账单分析 GUI 与 EXE

本目录实现：选择加密 ZIP 目录 → 破解/解压（含进度）→ 调用 stage2 分析 → 生成并打开 HTML 报告；支持密码缓存与 PyInstaller 打包为单文件 exe。

---

## 功能概览

- 选择包含加密 ZIP 的目录，自动破解（6 位数字）、解压并调用 stage2 分析生成 HTML 报告。
- 破解进度条与分析步骤在界面中展示；**分析完成后自动在浏览器中打开报告**，也可通过「打开报告」按钮再次打开。
- **密码缓存**：已破解的 ZIP 密码写入**用户选择的 ZIP 目录下**的 `zip_passwords.json`，用户可直接打开该文件查看或备份已破解密码；下次同路径 ZIP 可直接解压。

---

## 一、构建计划（原 Plan）

### 1.1 现状与依赖关系

- **zip_extractor.py**：6 位数字暴力破解 + 解压，多线程；`crack_password()`、`extract_files()`、`extract_bill_files()` 可直接复用。
- **stage2_builder/run_analysis.py**：从配置的 `original_data_path` 读 CSV，经 DataLoader → DataCleaner → BillAnalyzer → `generate_html_report()` 生成 HTML；需新增「指定数据目录」的入口。
- **数据路径**：run_analysis 通过 `config['data']['original_data_path']` 得到目录，DataLoader 在该目录下按文件名模式扫描支付宝/微信 CSV。
- **测试数据**：可用 `data/original zip` 或任意包含加密 zip 的目录。

**前端与后端交互（流程图）：**

```mermaid
flowchart LR
  subgraph gui [GUI]
    A[选择 ZIP 目录]
    B[破解进度]
    C[分析中间结果]
    D[打开 HTML 报告]
  end
  subgraph backend [后端]
    E[zip_extractor + 密码缓存]
    F[run_analysis_from_path]
    G[HTML 报告]
  end
  A --> E
  E --> B
  E --> F
  F --> C
  F --> G
  G --> D
```

### 1.2 阶段 1：验证 zip_extractor 与 run_analysis

- **测试 zip_extractor**：独立脚本（如 `test_zip_performance.py`）扫描目录下 `.zip`，有缓存则直接解压，否则破解再解压，记录每文件破解/解压耗时与平均破解时间。
- **测试 run_analysis**：新增 `run_analysis_from_path(data_path, config_path=None, output_dir=None, open_browser=True)`，内部逻辑与 `main()` 一致但使用传入的 `data_path`；返回 HTML 报告路径。

### 1.3 阶段 2：密码缓存与 zip 进度回调

- **密码缓存**：单文件存储；GUI 与测试脚本均使用「**ZIP 所在目录下的 zip_passwords.json**」读写缓存，用户可直接查看；若未传 `cache_file`（仅脚本兼容），仍使用默认路径（开发时 `stage3_architect/cache/zip_passwords.json`，exe 后 `%APPDATA%/BillAnalysis/zip_passwords.json`）；格式 `{ "zip绝对路径": "6位密码" }`；模块 `password_cache.py` 提供 `load_cache(cache_file=None)`、`save_cache(cache, cache_file=None)`、`get_password(zip_path, cache_file=None)`、`set_password(zip_path, password, cache_file=None)`。
- **进度回调**：`crack_password()` 增加可选参数 `progress_callback: Callable[[int, int], None]`（已尝试数, 总数），多线程内用线程安全计数器，每约 1000 次调用一次，供 GUI 进度条使用。

### 1.4 阶段 3：GUI 设计与实现

- **技术选型**：PyQt6。
- **主界面**：选择目录、开始破解并分析、破解进度（当前文件名 + 进度条）、分析步骤只读文本框、打开报告按钮。
- **后台**：工作线程中依次「查缓存 → 破解（无则）→ 解压 → run_analysis_from_path(解压目录)」，通过 Qt 信号把进度与步骤文案传到主线程。
- **集成**：GUI 入口在 stage3_architect（`gui_main.py`），运行时将 stage2_builder 加入 `sys.path` 并调用 `run_analysis_from_path`；打包时把 stage2_builder 代码与 config 一并打入。

### 1.5 阶段 4：打包为 EXE

- 使用 PyInstaller，入口为 `gui_main.py`；需包含 stage3_architect（zip_extractor、password_cache、GUI）、stage2_builder（src、config、run_analysis）及 run_analysis 依赖；密码缓存路径打包后使用用户目录；提供 `.spec` 便于重复构建。

### 1.6 实施顺序（与 Todo 对应）

| 顺序 | 内容 |
|------|------|
| 1 | 编写 `test_zip_performance.py`，在选定目录测试 zip_extractor 解压并统计每文件平均破解时间 |
| 2 | 在 run_analysis.py 中实现 `run_analysis_from_path()`，并用解压目录测试生成 HTML |
| 3 | 实现 password_cache 模块与 zip_extractor 的 progress_callback |
| 4 | 实现 PyQt6 GUI（选目录、进度、分析中间结果、打开报告） |
| 5 | 配置 PyInstaller 打包 exe，使用户目录存放密码缓存 |

---

## 二、实施总结

**前端与后端交互（流程图）：**

```mermaid
flowchart LR
  subgraph gui [GUI]
    A[选择 ZIP 目录]
    B[破解进度]
    C[分析中间结果]
    D[打开 HTML 报告]
  end
  subgraph backend [后端]
    E[zip_extractor + 密码缓存]
    F[run_analysis_from_path]
    G[HTML 报告]
  end
  A --> E
  E --> B
  E --> F
  F --> C
  F --> G
  G --> D
```

### 2.1 测试脚本 `test_zip_performance.py`

- 接收一个目录参数（默认 `data/original zip`），扫描该目录下所有 `.zip`。
- 对每个 zip：若密码缓存存在则直接用密码解压，否则调用 `ZipExtractor().crack_password(zip_path)` 再 `extract_files()`。
- 记录每个文件的破解耗时与解压耗时，输出平均每文件破解时间；使用 `password_cache` 模块读写缓存。

### 2.2 `run_analysis_from_path()`（stage2_builder）

- 在 **stage2_builder/run_analysis.py** 中新增 `run_analysis_from_path(data_path, config_path=None, output_dir=None, open_browser=True, step_callback=None)`。
- 对指定数据目录执行与 `main()` 相同的流程（加载配置 → DataLoader → DataCleaner → BillAnalyzer → 季度统计与 Top5 → generate_html_report），返回生成的 HTML 报告路径；`step_callback` 用于 GUI 展示中间步骤文案。

### 2.3 密码缓存与 zip 进度回调

- **password_cache.py**：所有接口支持可选参数 `cache_file`；GUI 与 test_zip_performance 使用「ZIP 所在目录下的 zip_passwords.json」读写缓存，用户可直接查看已破解密码；未传 `cache_file` 时仍使用默认路径（开发时 `stage3_architect/cache/zip_passwords.json`，打包后 `%APPDATA%/BillAnalysis/zip_passwords.json`）。
- **zip_extractor.py**：`crack_password()` 增加可选参数 `progress_callback: Callable[[int, int], None]`，多线程内用线程安全计数器，每约 1000 次尝试调用一次回调，供 GUI 更新进度条。

### 2.4 PyQt6 GUI（gui_main.py）

- 主界面：选择目录（按钮 + 文本框）、「开始破解并分析」、破解进度（当前文件名 + 进度条）、分析步骤只读文本框、「打开报告」按钮；**统一 QSS 配色**（主色深青 `#0d7377`，浅灰背景，GroupBox 边框与进度条同主色）。
- **分析完成后自动在浏览器中打开报告**；保留「打开报告」按钮便于用户稍后再次打开同一报告。
- 后台 Worker 线程：对选定目录下每个 zip 先查**该目录下的 zip_passwords.json** 缓存，有则直接解压，无则调用带 `progress_callback` 的 `crack_password()`，成功后写缓存到同一目录并解压；全部解压完成后调用 `run_analysis_from_path(解压目录, output_dir=…)`，报告路径通过信号传回 GUI；exe 下报告输出到 `%APPDATA%/BillAnalysis/output`。

### 2.5 PyInstaller 打包

- **BillAnalysis.spec**：入口为 `gui_main.py`；将 stage2_builder 整目录作为 datas 打入；仅打包 PyQt6 的 `platforms` 与 `styles` 插件以减小体积；hiddenimports 包含 run_analysis、src 子模块、pyzipper、password_cache、zip_extractor 等；**excludes** 含 PySide6、matplotlib、scipy、plotly、dash、seaborn、IPython、jupyter、jedi、parso、PIL、tkinter 等（若运行缺模块可从 excludes 中移除对应项）。
- 在**仓库根目录**执行：`pyinstaller stage3_architect/BillAnalysis.spec`，生成 `dist/BillAnalysis.exe`（单文件、无控制台）。
- **更小体积**：若在 Conda 下打包易达约 200MB。建议用**纯 pip 虚拟环境**打包以降至约 60–100MB，例如：`python -m venv .venv` → 激活后 `pip install PyQt6 pandas numpy openpyxl pyyaml pyzipper pyinstaller` → 在仓库根目录执行 `pyinstaller stage3_architect/BillAnalysis.spec`。

---

## 三、使用说明

### 运行 GUI（开发）

在仓库根目录或本目录下：

```bash
python stage3_architect/gui_main.py
```

或先 `cd stage3_architect` 再 `python gui_main.py`。

### 打包 EXE

在**仓库根目录**执行：

```bash
pyinstaller stage3_architect/BillAnalysis.spec
```

生成 `dist/BillAnalysis.exe`。报告输出目录：exe 运行时为 `%APPDATA%/BillAnalysis/output`。

为获得更小 exe（约 60–100MB 而非 Conda 下的约 200MB），建议使用纯 pip 虚拟环境打包：

```bash
python -m venv .venv
.venv\Scripts\activate
pip install PyQt6 pandas numpy openpyxl pyyaml pyzipper pyinstaller
pyinstaller stage3_architect/BillAnalysis.spec
```

### 测试脚本

- **test_zip_performance.py**：对指定目录下所有 `.zip` 破解/解压并统计平均破解时间（使用密码缓存）。用法：`python stage3_architect/test_zip_performance.py [目录]`，默认目录为 `data/original zip`。
- **test_wechat_simple.py**：单文件微信 ZIP 解压与分类测试。
