# Stage2 Builder — 账单分析报告生成

本目录包含账单分析系统的核心代码：从原始账单 CSV 加载、清洗、分析到生成 HTML 报告。

---

## 一、入口脚本与配置的关系

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        入口脚本与 config/config.yaml                          │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────┐    读取配置      ┌─────────────────────────┐
  │  run_analysis.py     │ ───────────────► │  config/config.yaml      │
  │  （正式数据报告）     │                  │  数据路径、编码、字段等   │
  └──────────┬───────────┘                  └────────────▲────────────┘
             │                                            │
             │ 调用                                        │ 读取
             ▼                                            │
  ┌──────────────────────┐                                │
  │  demo_run_analysis.py │ ───────────────────────────────┘
  │  （Demo 数据报告）     │    读取配置
  └──────────┬───────────┘
             │
             │ 调用
             ▼
  ┌──────────────────────┐    读取配置      ┌─────────────────────────┐
  │ verify_refund_removal│ ───────────────► │  config/config.yaml      │
  │ （退款剔除验证）      │                  └─────────────────────────┘
  └──────────────────────┘

  数据流（无代码调用关系）：
  ┌──────────────────────┐    写入 CSV      ┌─────────────────┐    读取     ┌──────────────────────┐
  │ generate_demo_data.py │ ───────────────► │  data/demo/      │ ◄─────────── │  demo_run_analysis.py │
  │ （生成 Demo 数据）     │                  │  支付宝/微信 CSV  │              │  （Demo 报告）        │
  └──────────────────────┘                  └─────────────────┘              └──────────────────────┘
```

- **run_analysis.py**：使用 `config.yaml` 中的 `original_data_path`（默认 `data/original data`），生成正式数据的分析报告。
- **demo_run_analysis.py**：同样读取 `config.yaml`，但**数据路径固定为** `data/demo`，用于演示；该目录下的 CSV 由 **generate_demo_data.py** 生成。
- **generate_demo_data.py**：独立脚本，不依赖 `src/` 或配置，只向 `data/demo/` 写入支付宝、微信格式的 Demo CSV，与 **demo_run_analysis.py** 通过「数据目录」关联，无直接代码调用。

---

## 二、run_analysis / demo_run_analysis 与 src、config 的调用关系

```mermaid
flowchart TB
    subgraph 入口脚本
        A[run_analysis.py]
        B[demo_run_analysis.py]
    end

    subgraph 配置
        C[config/config.yaml]
    end

    subgraph src 模块
        U[utils]
        L[data_loader]
        D[data_cleaner]
        AN[analyzer]
    end

    A --> |load_config, setup_logging| U
    A --> |DataLoader, DataCleaner, BillAnalyzer| L
    A --> D
    A --> AN
    B --> U
    B --> L
    B --> D
    B --> AN

    U --> |读取| C
    L --> |使用 config| C
    D --> |使用 config| C
    AN --> |使用 config| C

    L --> |classify_files, validate_dataframe, get_data_path| U
    D --> |validate_dataframe| U
```

- **run_analysis.py** 与 **demo_run_analysis.py** 都只依赖：`src.utils`、`src.data_loader`、`src.data_cleaner`、`src.analyzer`，且通过 **utils.load_config()** 读取 **config/config.yaml**。
- HTML 报告由各自脚本内的 `generate_html_report()` 生成，**未使用** `src.report_generator` 和 `src.visualizer`。

---

## 三、src 内部模块依赖

```mermaid
flowchart LR
    subgraph 入口使用的模块
        U[utils]
        L[data_loader]
        D[data_cleaner]
        AN[analyzer]
    end

    subgraph 当前未在入口中使用的模块
        R[report_generator]
        V[visualizer]
    end

    L --> U
    D --> U
    R --> V
    R --> AN

    C[config/config.yaml]
    U --> C
    L -.-> C
    D -.-> C
    AN -.-> C
    V -.-> C
```

| 模块 | 依赖的 src 模块 | 说明 |
|------|------------------|------|
| **utils** | — | 提供 `load_config`（读 config.yaml）、`setup_logging`、`classify_files`、`validate_dataframe`、`get_data_path` |
| **data_loader** | utils | 按 config 从目录加载支付宝/微信 CSV，依赖 utils 做文件分类与路径解析 |
| **data_cleaner** | utils | 清洗、标准化账单，依赖 utils 做校验 |
| **analyzer** | — | 对清洗后的 DataFrame 做统计、季度、Top5 等分析，仅用 config |
| **report_generator** | visualizer, analyzer | 用 Visualizer 做图表、用 BillAnalyzer 做分析，生成 HTML；当前未被 run_analysis/demo_run_analysis 调用 |
| **visualizer** | — | 基于 plotly 的图表，仅用 config；仅被 report_generator 使用 |

---

## 四、数据流总览（按使用场景）

```mermaid
flowchart LR
    subgraph 正式分析
        C1[config.yaml]
        P1[data/original data]
        A1[run_analysis.py]
        C1 --> A1
        P1 --> A1
        A1 --> O1[output/*.html]
    end

    subgraph Demo 演示
        G[generate_demo_data.py]
        P2[data/demo]
        A2[demo_run_analysis.py]
        C2[config.yaml]
        G --> P2
        P2 --> A2
        C2 --> A2
        A2 --> O2[output/demo_*.html]
    end
```

- **正式分析**：`config.yaml` 指定 `data/original data`，**run_analysis.py** 从该目录读数据，输出到 `output/`。
- **Demo 演示**：**generate_demo_data.py** 生成 `data/demo/` 下 CSV → **demo_run_analysis.py** 固定从 `data/demo` 读取并生成 Demo 报告。

---

## 五、文件与职责速览

| 路径 | 职责 |
|------|------|
| **run_analysis.py** | 正式数据入口：读 config → 加载 `data/original data` → 清洗 → 分析 → 生成 HTML 报告 |
| **demo_run_analysis.py** | Demo 入口：读 config、固定读 `data/demo` → 与 run_analysis 相同流水线 → 生成 Demo 报告 |
| **generate_demo_data.py** | 独立脚本：生成 2020–2025 年支付宝/微信 Demo CSV 到 `data/demo/`，供 demo_run_analysis 使用 |
| **verify_refund_removal.py** | 验证脚本：用 config 与 DataLoader/DataCleaner 验证「退款剔除」逻辑 |
| **config/config.yaml** | 数据路径、编码、字段映射、分析/报告等配置，由 utils.load_config 读取 |
| **src/utils.py** | 日志、配置加载、文件分类、校验、路径解析 |
| **src/data_loader.py** | 从指定目录加载支付宝/微信 CSV，依赖 utils 与 config |
| **src/data_cleaner.py** | 清洗与标准化，依赖 utils 与 config |
| **src/analyzer.py** | 汇总统计、季度统计、Top5 等，依赖 config |
| **src/report_generator.py** | 使用 Visualizer + BillAnalyzer 生成 HTML（当前入口脚本未使用） |
| **src/visualizer.py** | Plotly 图表封装，仅被 report_generator 使用 |
