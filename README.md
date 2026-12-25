# AI Data Analyst

一个基于 **Streamlit + Pandas + LLM** 的本地对话式数据分析工作台。上传 Excel/CSV 后，可以用自然语言提问，系统把问题解析为结构化分析任务、由 Pandas 在后端真实计算，再生成有据可依的结论与交互图表。

设计目标是把「AI 负责理解与表达，Pandas 负责计算」严格分离：模型不直接碰原始数据、不自行估算数字，所有结论都来自可复现的工具输出。

> 相关文档：[产品需求文档（PRD）](prd.md) · [测试报告](docs/TEST_REPORT.md) · [意图解析评测报告](docs/INTENT_EVAL.md)

---

## 界面预览

**产品主界面**：左侧数据管理、中间工作区、右侧 AI 助手

![产品主界面](docs/screenshots/product_main.png)

**分析结果**：以「对比分析美妆和家具的按月销售额变化」为例，展示图表类型切换、多系列趋势图与明细结果

![分析结果](docs/screenshots/analysis_result.png)

---

## 核心特性

- **自然语言驱动分析**：意图解析支持关键词快路径（常见指标/分组/排名 0 秒命中）与 LLM 结构化任务解析，后端强校验字段名与参数，拒绝编造字段。
- **8 个内置分析工具**：指标计算、分组聚合、排序排名、条件筛选、时间趋势、组间对比、时间×分类交叉趋势、指定月份/年份对比。
- **有据可依的流式解释**：逐字流式输出，提示词硬性约束「只能依据后端真实计算结果作答」，不得自行加总、数结果行数或猜测业务原因；大结果自动截断并标注。
- **完整的数据清洗闭环**：中文日期解析（含 `2026年9月5日`）、数值文本多选转换（任一值失败整列拒绝）、缺失值/重复行处理、IQR 异常值速览、一键恢复原始数据；清洗历史可追溯。
- **可视化与降级保护**：支持自动推荐与手动切换（柱状/水平条形/饼图/折线/散点），问题关键词优先；类别过多、负值、非时间轴、散点缺少两个数值列或明细超过 30 行时自动降级或跳过，并给出明确说明。
- **会话持久化与任务记忆**：本地缓存保存数据、清洗、对话与任务状态，刷新页面自动恢复；支持针对历史任务的追问，无需重复计算。
- **多形式导出**：清洗后数据 Excel 下载、Plotly 图表 PNG、单次分析报告 HTML。

---

## 工作区结构

页面顶部为数据概览，主体采用「工作区 + AI 助手」双栏布局，工作区包含 4 个 Tab：

| Tab | 用途 |
|---|---|
| 数据预览 | 全量数据浏览、dtype 与缺失统计、数值/日期范围筛选 |
| 分析结果 | 历史任务选择器、指标卡片、交互图表、明细表、HTML 报告导出 |
| 数据质量 | 缺失/重复/异常值下钻与命中行预览 |
| 数据清洗 | 日期与数值类型转换、缺失值与重复行处理、原始/清洗数据切换与恢复 |

---

## 内置分析工具

| 工具 | 能力 |
|---|---|
| `calculate_metrics` | 单列总和、均值、中位数、最大/最小、计数 |
| `group_and_aggregate` | 按一列或多列分组后聚合 |
| `sort_and_rank` | 按数值列排序取 Top/Bottom N |
| `filter_data` | 单条件数值或文本筛选 |
| `analyze_trend` | 按日/周/月/季汇总的时间趋势 |
| `compare_groups` | 分组间指标对比 |
| `analyze_trend_by_group` | 时间 × 分类双维度交叉趋势，支持口语类别词模糊匹配并回显映射口径 |
| `compare_periods` | 指定月份/年份对比（支持「三月」「3月」「2026-03」「2026」等写法） |

---

## 技术架构

```text
用户提问
   │
   ▼
ai/intent_parser.py ── 关键词快路径 / LLM 结构化解析 + 后端参数校验
   │
   ▼
ai/tool_executor.py ── TOOL_REGISTRY 分发
   │
   ▼
tools/analysis_tools.py ── Pandas 真实计算（唯一数据来源）
   │
   ├──► modules/chart_generator.py ── 图表选型、降级与 Plotly 绘制
   └──► ai/response_generator.py ── 基于真实计算结果的流式解释
```

| 模块 | 职责 |
|---|---|
| `app.py` | Streamlit 页面、会话状态、清洗交互、缓存与导出 |
| `ai/llm_client.py` | SiliconFlow OpenAI 兼容客户端，客户端复用、超时控制、关闭 Qwen3 思考链 |
| `ai/intent_parser.py` | 自然语言 → 分析任务，工具 schema 与参数校验 |
| `ai/tool_executor.py` | 工具注册、执行与数据范围记录 |
| `ai/response_generator.py` | 结果上下文构造、流式解释生成 |
| `tools/analysis_tools.py` | 8 个 Pandas 分析工具实现 |
| `modules/data_cleaner.py` | 日期/数值转换、清洗影响评估 |
| `modules/data_quality.py` | 数据画像、缺失/重复/异常值检测 |
| `modules/chart_generator.py` | 图表偏好识别、自动推荐、降级与 Plotly 绘图 |

---

## 目录结构

```text
ai-data-analyst/
├── ai/
│   ├── intent_parser.py
│   ├── llm_client.py
│   ├── response_generator.py
│   └── tool_executor.py
├── modules/
│   ├── chart_generator.py
│   ├── data_cleaner.py
│   └── data_quality.py
├── tools/
│   └── analysis_tools.py
├── tests/
│   ├── test_core_assertions.py      # 31 个离线断言用例，无需 API Key
│   ├── eval_intent.py               # 30 题意图解析评测，需 API Key
│   ├── test_analysis_tools.py
│   ├── test_executor_edge_cases.py
│   ├── test_intent.py
│   ├── test_llm.py
│   ├── test_response_edge_cases.py
│   ├── test_response_generator.py
│   └── test_tool_executor.py
├── data/
│   └── sample_data.xlsx
├── docs/
│   ├── TEST_REPORT.md
│   ├── INTENT_EVAL.md               # 当前意图解析评测结果
│   ├── INTENT_EVAL_v1.md            # 优化提示词前的基线结果
│   └── screenshots/
│       ├── product_main.png
│       └── analysis_result.png
├── reports/
├── app.py
├── prd.md
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

`data/sample_data.xlsx` 为 1013 行 × 18 列的虚构电商订单明细，可直接上传体验；不含任何真实个人或企业数据。

`reports/` 目前是预留空目录（由 `.gitkeep` 占位）：Excel 数据与 HTML 分析报告均通过浏览器下载（`st.download_button`），不会写入服务器项目文件夹；项目说明与截图统一放在 `README.md` 和 `docs/`。

---

## 快速开始

需要 Python 3.10+，以及 SiliconFlow 的 API Key（用于意图解析与结果解释）。

```bash
# 1. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置环境变量
cp .env.example .env             # Windows: copy .env.example .env
# 编辑 .env，填入 SILICONFLOW_API_KEY

# 4. 启动应用
streamlit run app.py
```

浏览器打开 `http://localhost:8501`，上传 `data/sample_data.xlsx` 即可开始提问。

> 修改 `ai/`、`tools/`、`modules/` 下的代码后，需要重启 Streamlit 进程才能加载新模块；页面上的「File change」提示不足以刷新已导入的模块。

---

## 示例提问

- `帮我计算一下销售额的总和、平均值和最大值`
- `按商品类别统计销售额总和，用饼图展示`
- `我想对比分析美妆和家具的按月销售额变化`
- `三月和八月的销售额对比`
- `帮我分析2026年每个月的销售额趋势`
- `找出销售额最高的前10笔订单`

---

## 测试与评测

所有脚本均不依赖 pytest，在项目根目录直接运行即可。

**离线核心断言测试（无需 API Key，31 个明确 assert 用例，全部通过）**：

```bash
python tests/test_core_assertions.py
```

覆盖工具注册表与函数签名一致性、8 个 Pandas 工具的计算正确性、意图标准化与后端校验、关键词快路径边界、执行器调度与数据范围记录，以及示例数据集成校验。

**早期 7 个脚本级冒烟测试**（多数为 print 式，无异常即通过）：

```bash
python tests/test_analysis_tools.py
python tests/test_intent.py            # 需 API Key
python tests/test_tool_executor.py     # 需 API Key
python tests/test_executor_edge_cases.py
python tests/test_response_generator.py # 需 API Key
python tests/test_response_edge_cases.py
python tests/test_llm.py               # 需 API Key
```

**意图解析评测（需 API Key，30 题，真实调用模型）**：

```bash
python tests/eval_intent.py            # 结果写入 docs/INTENT_EVAL.md
```

当前结果：工具选择准确率 28/30（93.3%），关键参数准确率 26/30（86.7%）；优化提示词前的基线为 23/30（见 `docs/INTENT_EVAL_v1.md`）。失败案例与口径限制见 [docs/INTENT_EVAL.md](docs/INTENT_EVAL.md)。

完整测试环境、逐模块实测结果、已知问题与项目限制见 [docs/TEST_REPORT.md](docs/TEST_REPORT.md)。

---

## 已知限制

- **单表分析**：当前一次只处理一个上传文件/工作表，暂不支持跨表或跨年份合并对比。
- **分析意图范围**：仅支持 8 个预定义工具；不支持跨列运算（如「把销售额和退款金额加起来」）或「先筛选再聚合」这类复合任务，遇到时会返回澄清提示。
- **小模型遵循能力**：在 30 题评测中，8B 模型对多约束复合句仍有少量失误（如多分组维度遗漏、升序判定、先筛选再聚合应澄清），详见评测报告。
- **本地会话缓存**：`.session_cache/` 使用 pickle 保存会话状态，仅适用于可信的本地环境，不应作为公开服务的安全存储方案；该目录已加入 `.gitignore`，不会提交。
- **导出范围**：支持 Excel、图表 PNG 与 HTML 报告，暂不支持 CSV 或 PDF 报告导出。
- **模型依赖**：意图解析与解释生成需要可用的 SiliconFlow API Key；离线时仅能使用数据清洗与内置表格/图表功能。
- **大结果保护**：明细超过 30 行时跳过图表，传给解释模型的明细仅保留前 10 + 后 5 行并标注截断。
