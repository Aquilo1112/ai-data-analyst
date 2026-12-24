
import streamlit as st
import pandas as pd
import numpy as np
import hashlib
import pickle
import re
import html as html_lib
import uuid
from pathlib import Path

from io import BytesIO
from openpyxl import load_workbook

from modules.data_quality import detect_data_quality
from modules.data_cleaner import (
    clean_city_names,
    remove_exact_duplicates,
    get_cleaning_summary,
    get_cleaning_impact,
    preview_date_conversion,
    convert_date_column,
    preview_numeric_conversion,
    convert_numeric_column,
    preview_missing_values,
    apply_missing_value_strategy
)

from ai.intent_parser import parse_user_intent
from ai.tool_executor import execute_analysis
from ai.response_generator import (
    generate_analysis_response,
    generate_analysis_response_stream,
)

from modules.chart_generator import (
    create_analysis_chart,
    detect_chart_preference,
    get_metric_items,
    resolve_chart_option,
)

CHART_OPTIONS = {
    "自动（推荐）": None,
    "柱状图": "bar",
    "水平条形图": "hbar",
    "饼图 / 扇形图": "pie",
    "折线图": "line",
    "散点图": "scatter",
}

# =====================================
# 1. 页面配置
# =====================================

st.set_page_config(
    page_title="AI Data Analyst",
    layout="wide"
)


# =====================================
# 全局视觉主题：v1.1 冻结 token
# =====================================

st.markdown("""
<style>
:root {
    --bg: #F6F7F9;
    --surface: #FFFFFF;
    --surface-subtle: #EEF2F5;
    --ink: #172B3A;
    --muted: #5E6C78;
    --ink-disabled: #93A1AC;
    --line: #D9E0E6;
    --line-subtle: #EBEFF2;
    --line-strong: #8A99A6;
    --brand: #1F5A52;
    --brand-hover: #17463F;
    --brand-subtle: #E8F1EF;
    --success: #237A57;
    --success-subtle: #E8F3ED;
    --success-line: #CDE7D9;
    --warning: #9A6700;
    --warning-text: #875A00;
    --warning-subtle: #FBF1DC;
    --warning-line: #EFE0B8;
    --danger: #B42318;
    --danger-subtle: #FCEBE9;
    --danger-line: #F3D2CE;
    --shadow-card: 0 1px 2px rgba(23, 43, 58, .04);
}

/* 页面背景与基础字族 */
.stApp {
    background: var(--bg);
    color: var(--ink);
    font-family: "Inter", "SF Pro Text", ui-sans-serif, "PingFang SC",
        "Microsoft YaHei", "Noto Sans SC", sans-serif;
    font-size: 14px;
    line-height: 22px;
    font-variant-numeric: tabular-nums;
}

/* 页面整体宽度与留白 */
.block-container {
    max-width: 1600px;
    padding: 1.5rem 1rem 2rem;
}

/* 标题阶梯（仅应用页正文，排除 AI Markdown / 指标卡 / 侧栏 / Expander） */
.block-container h1:not([data-testid="stChatMessage"] h1):not([data-testid="stMetric"] h1):not([data-testid="stSidebar"] h1):not([data-testid="stExpander"] h1) {
    color: var(--ink);
    font-size: 28px;
    line-height: 36px;
    font-weight: 650;
    margin-top: 0;
}
.block-container h2:not([data-testid="stChatMessage"] h2):not([data-testid="stMetric"] h2):not([data-testid="stSidebar"] h2):not([data-testid="stExpander"] h2) {
    color: var(--ink);
    font-size: 20px;
    line-height: 28px;
    font-weight: 600;
    margin-top: 0;
}
.block-container h3:not([data-testid="stChatMessage"] h3):not([data-testid="stMetric"] h3):not([data-testid="stSidebar"] h3):not([data-testid="stExpander"] h3) {
    color: var(--ink);
    font-size: 16px;
    line-height: 24px;
    font-weight: 600;
    margin-top: 0;
}

/* 正文与控件标签（不写裸 span 规则） */
.block-container [data-testid="stMarkdownContainer"] p {
    color: var(--ink);
}
[data-testid="stWidgetLabel"] {
    color: var(--ink);
}

/* 侧栏分组小标题 */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
    color: var(--muted);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.02em;
}

/* 指标卡片 */
[data-testid="stMetric"] {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 10px;
    box-shadow: var(--shadow-card);
    padding: 16px;
    min-height: 112px;
    overflow: hidden;
}
[data-testid="stMetricLabel"] {
    color: var(--muted) !important;
    font-size: 12px !important;
    line-height: 18px !important;
    font-weight: 600 !important;
    letter-spacing: 0.02em;
}
[data-testid="stMetricValue"] {
    color: var(--ink) !important;
    font-size: 28px !important;
    line-height: 36px !important;
    font-weight: 650 !important;
    font-variant-numeric: tabular-nums;
}
/* 二级指标：仅第 3、4 张卡片的值缩至 14px */
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(4)) > [data-testid="stColumn"]:nth-child(3) [data-testid="stMetricValue"],
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(4)) > [data-testid="stColumn"]:nth-child(4) [data-testid="stMetricValue"],
[data-testid="stMetric"]:nth-child(3) [data-testid="stMetricValue"],
[data-testid="stMetric"]:nth-child(4) [data-testid="stMetricValue"] {
    font-size: 14px !important;
    line-height: 22px !important;
    font-weight: 600 !important;
}

/* 按钮：次级白底描边 */
.stButton > button,
[data-testid="stDownloadButton"] > button,
[data-testid="stFormSubmitButton"] > button {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 8px;
    height: 36px;
    min-height: 36px;
    color: var(--ink);
    font-size: 14px;
    font-weight: 500;
    transition: border-color .15s ease, background-color .15s ease;
}
.stButton > button:hover,
[data-testid="stDownloadButton"] > button:hover,
[data-testid="stFormSubmitButton"] > button:hover {
    border-color: var(--line-strong);
    background-color: var(--surface-subtle);
    color: var(--ink);
}
.stButton > button:focus-visible,
[data-testid="stDownloadButton"] > button:focus-visible,
[data-testid="stFormSubmitButton"] > button:focus-visible {
    outline: 2px solid var(--brand);
    outline-offset: 2px;
}

/* 唯一实心主按钮（页头「新建分析」样式槽位） */
.stButton > button[kind="primary"] {
    background-color: var(--brand);
    border: 1px solid var(--brand);
    border-radius: 8px;
    height: 40px;
    min-height: 40px;
    color: #FFFFFF;
    font-size: 14px;
    font-weight: 600;
}
.stButton > button[kind="primary"] span,
.stButton > button[kind="primary"] p,
.stButton > button[kind="primary"] [data-testid="stMarkdownContainer"] p {
    color: #FFFFFF !important;
}
.stButton > button[kind="primary"]:hover {
    background-color: var(--brand-hover);
    border-color: var(--brand-hover);
    color: #FFFFFF;
}

/* Tab */
[data-baseweb="tab-list"] {
    border-bottom: 1px solid var(--line);
}
button[data-baseweb="tab"] {
    color: var(--muted);
    font-size: 14px;
    line-height: 22px;
    font-weight: 400;
    padding: 0 16px;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--ink);
    font-weight: 600;
    box-shadow: inset 0 -2px 0 var(--brand);
}
div[data-baseweb="tab-highlight"] {
    background: transparent !important;
}
/* Streamlit 新版 React Aria Tab（等价映射） */
[data-testid="stTabs"] [role="tablist"] {
    border-bottom: 1px solid var(--line);
}
[data-testid="stTab"] {
    color: var(--muted);
    font-size: 14px;
    line-height: 22px;
    font-weight: 400;
    padding: 0 16px;
}
[data-testid="stTab"][aria-selected="true"] {
    color: var(--ink);
    font-weight: 600;
    box-shadow: inset 0 -2px 0 var(--brand);
}
[data-testid="stTab"] .react-aria-SelectionIndicator {
    background: var(--brand) !important;
    height: 2px;
}

/* 数据表格外框（不裁切内部滚动） */
[data-testid="stDataFrame"] {
    border: 1px solid var(--line);
    border-radius: 10px;
    box-shadow: var(--shadow-card);
}

/* 输入框 */
[data-testid="stTextInput"] input,
[data-testid="stChatInput"] textarea {
    border-radius: 8px;
    border: 1px solid var(--line-strong);
}

/* 分割线 */
hr {
    border-color: var(--line-subtle);
}

/* 提示框：收窄语义色覆写 */
.block-container [data-testid="stAlert"] {
    border-radius: 8px;
}
.block-container [data-testid="stAlert"] [data-baseweb="notification"][kind="warning"] [data-testid="stMarkdownContainer"] p,
.block-container [data-testid="stAlertContentWarning"] [data-testid="stMarkdownContainer"] p {
    color: var(--warning-text);
}

/* 窄屏（半屏办公）时指标卡片缩小，避免换行挤压 */
@media (max-width: 1100px) {
    [data-testid="stMetric"] {
        padding: 8px 10px;
        min-width: 0;
        min-height: auto;
    }
    [data-testid="stMetricLabel"] {
        font-size: 11px !important;
        color: var(--muted) !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.05rem !important;
        color: var(--ink) !important;
    }
}

</style>
""", unsafe_allow_html=True)


# =====================================
# 2. Session State 初始化
# =====================================

defaults = {
    "original_df": None,
    "active_df": None,
    "file_name": None,
    "data_key": None,
    "chat_history": [],
    "cleaning_history": [],

    # 新增：分析任务记忆
    "analysis_tasks": [],
    "active_task_id": None,

    # 消息自增编号：给每条消息一个稳定 ID，避免图表状态错位
    "msg_seq": 0,
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value


# =====================================
# 2.1 会话持久化：刷新页面后自动恢复
# =====================================

CACHE_DIR = Path(__file__).resolve().parent / ".session_cache"
CACHE_DIR.mkdir(exist_ok=True)


def _sanitize_session_key(session_key):
    """会话缓存文件名只允许安全字符。"""

    return re.sub(r"[^a-zA-Z0-9_-]", "", str(session_key or ""))


def save_session_cache():
    """把当前会话状态保存到本地缓存，刷新页面后可恢复。"""

    session_key = st.session_state.get("session_key")

    if not session_key or st.session_state.active_df is None:
        return

    payload = {
        "original_df": st.session_state.original_df,
        "active_df": st.session_state.active_df,
        "file_name": st.session_state.file_name,
        "data_key": st.session_state.data_key,
        "chat_history": st.session_state.chat_history,
        "cleaning_history": st.session_state.cleaning_history,
        "analysis_tasks": st.session_state.analysis_tasks,
        "active_task_id": st.session_state.active_task_id,
        "msg_seq": st.session_state.get("msg_seq", 0),
    }

    try:
        with open(
            CACHE_DIR / f"{_sanitize_session_key(session_key)}.pkl",
            "wb"
        ) as f:
            pickle.dump(payload, f)
    except Exception:
        # 缓存失败不影响正常使用
        pass


def restore_session_cache():
    """从本地缓存恢复上次会话（数据、清洗、对话、任务）。"""

    session_key = _sanitize_session_key(st.query_params.get("s"))

    if not session_key:
        return False

    cache_file = CACHE_DIR / f"{session_key}.pkl"

    if not cache_file.exists():
        return False

    try:
        with open(cache_file, "rb") as f:
            payload = pickle.load(f)
    except Exception:
        return False

    for key, value in payload.items():
        st.session_state[key] = value

    st.session_state.session_key = session_key

    return True


# 当前没有数据时才尝试恢复，避免覆盖刚上传的新文件
if (
    st.session_state.active_df is None
    and restore_session_cache()
):
    st.toast("已自动恢复上次的会话进度")


# =====================================
# 3. 数据读取
# =====================================

def get_visible_sheets(file_bytes):
    """只获取 Excel 中可见的工作表"""

    workbook = load_workbook(
        BytesIO(file_bytes),
        read_only=True,
        data_only=True
    )

    sheets = [
        sheet.title
        for sheet in workbook.worksheets
        if sheet.sheet_state == "visible"
    ]

    workbook.close()

    return sheets


def read_uploaded_file(file_bytes, file_name, sheet_name=None):
    """读取 Excel 或 CSV"""

    if file_name.lower().endswith(".csv"):

        encodings = ["utf-8-sig", "utf-8", "gbk"]

        for encoding in encodings:

            try:

                return pd.read_csv(
                    BytesIO(file_bytes),
                    encoding=encoding
                )

            except UnicodeDecodeError:
                continue

        raise ValueError("无法识别 CSV 文件编码。")

    elif file_name.lower().endswith(".xlsx"):

        return pd.read_excel(
            BytesIO(file_bytes),
            sheet_name=sheet_name,
            dtype=object
        )

    else:

        raise ValueError("目前只支持 XLSX 和 CSV 文件。")


# =====================================
# 4. 数据类型辅助函数
# =====================================

def numeric_series(series):
    """尝试把字段转换为数值，用于统计分析"""

    cleaned = series.astype("string").str.replace(
        ",", "", regex=False
    )

    return pd.to_numeric(
        cleaned,
        errors="coerce"
    )


def get_numeric_columns(df):
    """识别具有较高数值比例的字段"""

    result = []

    excluded = {
        "订单ID",
        "客户ID",
        "商品ID",
    }

    for column in df.columns:

        if column in excluded:
            continue

        converted = numeric_series(df[column])

        non_empty = df[column].notna().sum()

        if non_empty == 0:
            continue

        numeric_count = converted.notna().sum()

        if numeric_count / non_empty >= 0.8:
            result.append(column)

    return result


def get_column_type(series, column_name):
    """根据实际内容推断字段类型"""

    if column_name == "订单日期":
        return "日期型"

    converted = numeric_series(series)

    non_empty = series.notna().sum()

    if non_empty == 0:
        return "空字段"

    numeric_ratio = converted.notna().sum() / non_empty

    if numeric_ratio >= 0.8:
        return "数值型"

    if column_name in ["订单ID", "客户ID", "商品ID"]:
        return "标识符"

    return "文本/分类"


# =====================================
# 5. 数据概况
# =====================================

def get_data_profile(df):

    rows = len(df)
    columns = len(df.columns)

    missing = int(df.isna().sum().sum())

    total_cells = rows * columns

    missing_rate = (
        missing / total_cells * 100
        if total_cells > 0 else 0
    )

    duplicates = int(df.duplicated().sum())

    return {
        "rows": rows,
        "columns": columns,
        "missing": missing,
        "missing_rate": missing_rate,
        "duplicates": duplicates,
    }



def attach_cleaning_impact(before_df, after_df, logs):
    """为每条清洗日志附加本次操作前后的关键指标快照。"""
    impact = get_cleaning_impact(before_df, after_df, column="销售额")
    enriched_logs = []
    for item in logs:
        log_item = dict(item)
        log_item["impact"] = impact
        enriched_logs.append(log_item)
    return enriched_logs


def build_data_quality_context(
    df,
    original_df=None,
    file_name=None,
    cleaning_history=None,
):
    """
    为 AI 分析提供当前工作区数据的来源、范围和质量摘要。
    只传递汇总信息，不传递整行原始数据。
    """

    profile = get_data_profile(df)
    quality_result = detect_data_quality(df)
    original_rows = len(original_df) if original_df is not None else None
    history = cleaning_history or []

    operation_history = [
        {
            "operation": item.get("operation", "未命名操作"),
            "column": item.get("column", ""),
            "changed_rows": int(item.get("changed_rows", 0)),
            "description": item.get("description", ""),
        }
        for item in history[-10:]
    ]

    issue_summaries = []

    for issue in quality_result.get("issues", []):
        issue_summaries.append({
            "category": issue.get("category", "未分类"),
            "name": issue.get("name", "未命名问题"),
            "count": int(issue.get("count", 0)),
            "severity": issue.get("severity", "unknown"),
            "description": issue.get("description", ""),
        })

    return {
        "data_provenance": {
            "file_name": file_name,
            "data_version": "当前工作区数据副本（使用用户当前确认后的数据状态）",
            "original_row_count": original_rows,
            "current_row_count": profile["rows"],
            "row_count_delta_from_original": (
                profile["rows"] - original_rows
                if original_rows is not None else None
            ),
            "operation_history_recent": operation_history,
            "note": (
                "本次分析使用当前工作区数据副本。操作历史仅用于说明此前记录的操作，"
                "不代表每条历史操作在当前状态下仍然生效；若执行过恢复原始数据，"
                "应以当前行数和当前数据内容为准。"
            ),
        },
        "total_rows": profile["rows"],
        "total_columns": profile["columns"],
        "missing_cells": profile["missing"],
        "missing_rate_percent": round(profile["missing_rate"], 2),
        "missing_by_column": {
            str(column): int(count)
            for column, count in df.isna().sum().items()
            if int(count) > 0
        },
        "exact_duplicate_rows": profile["duplicates"],
        "quality_issue_hit_count": int(
            quality_result.get("issue_count", 0)
        ),
        "quality_affected_rows": int(
            quality_result.get("affected_rows", 0)
        ),
        "quality_issue_type_count": len(issue_summaries),
        "issues": issue_summaries,
        "interpretation_note": (
            "问题命中次数可能包含同一行被多个规则命中的情况，"
            "不等于唯一问题行数。"
        ),
    }

def select_analysis_task(question):
    """
    根据用户问题，从历史分析任务中选择相关任务。

    规则：
    - 明确提到第一次、最早：选择最早任务
    - 明确提到上一次、刚才：选择最近任务
    - 其他追问：优先选择当前活动任务
    """

    tasks = st.session_state.get("analysis_tasks", [])

    if not tasks:
        return None

    question = question.strip()

    # 明确指向最早的一次分析
    first_keywords = [
        "第一次",
        "最开始",
        "最早",
        "第一个分析",
        "最初"
    ]

    if any(keyword in question for keyword in first_keywords):
        return tasks[0]

    # 明确指向最近一次分析
    latest_keywords = [
        "上一次",
        "上一个",
        "刚才",
        "上一轮",
        "最近一次"
    ]

    if any(keyword in question for keyword in latest_keywords):
        return tasks[-1]

    # 默认选择当前活动任务
    active_task_id = st.session_state.get("active_task_id")

    for task in reversed(tasks):
        if task.get("task_id") == active_task_id:
            return task

    return tasks[-1]


def is_likely_followup(question):
    """
    判断问题是否可能是对历史分析的追问。
    这是 MVP 的规则判断，不代表完整语义理解。
    """

    followup_keywords = [
        "多少条记录",
        "几条记录",
        "参与计算",
        "有效记录数",
        "记录数",
        "是否排除",
        "有没有排除",
        "是否包含",
        "有没有包含",
        "退款订单",
        "取消订单",
        "上一次",
        "上一个",
        "刚才",
        "第一次",
        "最开始",
        "最早",
        "之前",
        "那个结果",
        "这个结果",
        "它的平均值",
        "它的总和",
        "它的最大值",
        "它的最小值",
        "其中",
    ]

    return any(
        keyword in question
        for keyword in followup_keywords
    )


def answer_from_saved_task(question, task):
    """
    根据历史分析任务回答常见追问。
    优先使用已经保存的 Pandas 计算结果。
    """

    analysis_result = task.get("analysis_result", {})
    result_data = analysis_result.get("result", {})

    if not isinstance(result_data, dict):
        result_data = {}

    parameters = analysis_result.get("parameters", {})
    tool_name = analysis_result.get("tool")

    question = question.strip()

    # =====================================
    # 1. 询问有效记录数
    # =====================================

    count_keywords = [
        "多少条记录",
        "几条记录",
        "参与计算",
        "有效记录数",
        "记录数"
    ]

    if any(keyword in question for keyword in count_keywords):

        valid_count = result_data.get("valid_count")

        if valid_count is not None:
            return (
                f"根据历史分析任务「{task['question']}」的计算结果，"
                f"共有 **{valid_count} 条有效记录**参与了计算。\n\n"
                "该数量来自 Pandas 工具返回的 `valid_count`，"
                "不是数据集的总行数。"
            )

        return (
            "这次历史分析没有保存明确的有效记录数，"
            "因此无法准确确认参与计算的记录数量。"
        )

    # =====================================
    # 2. 询问是否排除退款、取消订单
    # =====================================

    scope_keywords = [
        "排除",
        "过滤",
        "筛选",
        "取消订单",
        "退款订单",
        "退款"
    ]

    if any(keyword in question for keyword in scope_keywords):

        if tool_name == "filter_data":

            column = parameters.get("column")
            operator = parameters.get("operator")
            value = parameters.get("value")

            return (
                f"历史任务使用了 `filter_data` 工具，"
                f"筛选条件为字段「{column}」`{operator} {value}`。\n\n"
                "是否排除了退款订单或取消订单，"
                "需要根据这个具体筛选条件判断，"
                "不能仅凭执行过筛选就认为已经排除。"
            )

        return (
            f"根据历史任务「{task['question']}」，"
            f"本次使用工具 `{tool_name}` 执行分析。\n\n"
            "历史任务没有记录针对订单状态、退款金额或取消订单"
            "的额外筛选条件，因此不能认为计算结果已经排除了这些记录。"
        )

    # =====================================
    # 3. 询问历史计算指标
    # =====================================

    metrics = result_data.get("results", {})

    if isinstance(metrics, dict):

        metric_aliases = {
            "总和": "sum",
            "总计": "sum",
            "平均值": "mean",
            "平均数": "mean",
            "均值": "mean",
            "最大值": "max",
            "最高值": "max",
            "最小值": "min",
            "最低值": "min",
            "中位数": "median",
        }

        for chinese_name, metric_key in metric_aliases.items():

            if chinese_name in question and metric_key in metrics:

                column = parameters.get("column", "相关字段")
                value = metrics[metric_key]

                return (
                    f"根据历史任务「{task['question']}」的计算结果，"
                    f"字段「{column}」的{chinese_name}为 **{value}**。\n\n"
                    "这是从之前保存的 Pandas 计算结果中读取的，"
                    "没有重新计算。"
                )

    # =====================================
    # 4. 其他追问：使用历史计算结果让 AI 解释
    # =====================================

    return generate_analysis_response(
        user_question=question,
        analysis_result=analysis_result,
        data_quality_context=task.get("data_quality_context"),
    )

def get_dataframe_fingerprint(df):
    """
    生成当前 DataFrame 的指纹。
    用于判断连续追问时，数据是否发生变化。
    """

    try:
        data_bytes = pd.util.hash_pandas_object(
            df,
            index=True
        ).values.tobytes()

    except TypeError:
        data_bytes = df.astype("string").fillna(
            "<NA>"
        ).to_csv(index=True).encode("utf-8")

    return hashlib.sha256(data_bytes).hexdigest()

def get_column_info(df):

    return pd.DataFrame({
        "字段名称": df.columns,
        "推断类型": [
            get_column_type(df[col], col)
            for col in df.columns
        ],
        "数据类型": [
            str(df[col].dtype)
            for col in df.columns
        ],
        "缺失值": [
            int(df[col].isna().sum())
            for col in df.columns
        ],
        "唯一值数量": [
            int(df[col].nunique())
            for col in df.columns
        ]
    })


# =====================================
# 6. 分析方向推荐
# =====================================

def generate_recommendations(df):
    """
    根据数据的实际特征动态生成推荐问题：
    有日期列推趋势、有分类列推分组、有状态列推分布。
    """

    numeric_columns = get_numeric_columns(df)

    def looks_like_id(column):
        name = str(column).lower()
        return any(
            keyword in name
            for keyword in ["id", "编号", "编码", "订单号", "手机"]
        )

    categorical_columns = [
        col for col in df.columns
        if (
            get_column_type(df[col], col) == "文本/分类"
            and 1 < df[col].nunique() <= 20
            and not looks_like_id(col)
        )
    ]

    date_columns = [
        col for col in df.columns
        if (
            str(df[col].dtype).startswith("datetime")
            or "日期" in str(col)
            or "时间" in str(col)
        )
    ]

    status_columns = [
        col for col in df.columns
        if "状态" in str(col)
    ]

    recommendations = []

    if date_columns and numeric_columns:
        recommendations.append(
            f"按月分析「{numeric_columns[0]}」的变化趋势。"
        )

    if categorical_columns and numeric_columns:
        recommendations.append(
            f"按「{categorical_columns[0]}」统计"
            f"「{numeric_columns[0]}」总和。"
        )

    if status_columns:
        recommendations.append(
            f"按「{status_columns[0]}」统计订单数量分布。"
        )

    if numeric_columns:
        recommendations.append(
            f"查看「{numeric_columns[0]}」的总和、平均值和最大值。"
        )

    if len(numeric_columns) >= 2:
        recommendations.append(
            f"比较「{numeric_columns[0]}」和"
            f"「{numeric_columns[1]}」之间的关系。"
        )

    if not recommendations:

        recommendations.append(
            "目前没有识别到足够的分析字段，建议先检查数据类型。"
        )

    return recommendations


def render_markdown_answer(content):
    """
    渲染 AI 回答。
    「数据口径与注意事项」较长，默认折叠，减少聊天区滚动。
    """

    if not isinstance(content, str):
        st.markdown(content)
        return

    marker_variants = [
        "### 数据口径与注意事项",
        "#### 数据口径与注意事项",
        "**数据口径与注意事项**",
    ]

    split_pos = -1
    marker_len = 0

    for marker in marker_variants:
        pos = content.find(marker)
        if pos != -1:
            split_pos = pos
            marker_len = len(marker)
            break

    if split_pos == -1:
        st.markdown(content)
        return

    main_text = content[:split_pos].strip()
    rest_text = content[split_pos + marker_len:].strip()

    if main_text:
        st.markdown(main_text)

    with st.expander("数据口径与注意事项", expanded=False):
        st.markdown(rest_text)


@st.dialog("可视化分析", width="large")
def _show_chart_dialog(fig):
    """弹窗放大查看图表，长图不再挤在小栏里。"""

    st.plotly_chart(
        fig,
        use_container_width=True,
        height=680,
        config={
            "toImageButtonOptions": {
                "format": "png",
                "filename": "分析图表",
                "scale": 2,
            }
        },
    )


def _md_to_html(text):
    """极简 Markdown 转 HTML：标题 / 列表 / 加粗 / 行内代码。"""

    escaped = html_lib.escape(text or "")
    lines = escaped.split("\n")

    out = []
    in_list = False

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("### "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h3>{stripped[4:]}</h3>")

        elif stripped.startswith("## "):
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<h2>{stripped[3:]}</h2>")

        elif stripped.startswith(("- ", "• ")):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{stripped[2:]}</li>")

        elif not stripped:
            if in_list:
                out.append("</ul>")
                in_list = False

        else:
            if in_list:
                out.append("</ul>")
                in_list = False
            out.append(f"<p>{stripped}</p>")

    if in_list:
        out.append("</ul>")

    html_text = "\n".join(out)
    html_text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html_text)
    html_text = re.sub(r"`(.+?)`", r"<code>\1</code>", html_text)

    return html_text


def _result_to_html_table(result_data):
    """把 Pandas 计算结果整理成 HTML 表格。"""

    try:
        if isinstance(result_data, pd.DataFrame):
            return result_data.to_html(
                index=False,
                border=0,
                classes="result-table",
                max_rows=50,
            )

        if isinstance(result_data, pd.Series):
            return result_data.rename("结果").to_frame().to_html(
                index=True,
                border=0,
                classes="result-table",
                max_rows=50,
            )

        if isinstance(result_data, dict):
            for value in result_data.values():
                if isinstance(value, pd.DataFrame):
                    return value.to_html(
                        index=False,
                        border=0,
                        classes="result-table",
                        max_rows=50,
                    )
                if isinstance(value, list) and value and all(
                    isinstance(item, dict) for item in value
                ):
                    return pd.DataFrame(value).to_html(
                        index=False,
                        border=0,
                        classes="result-table",
                        max_rows=50,
                    )
            return (
                "<pre>"
                + html_lib.escape(str(result_data)[:3000])
                + "</pre>"
            )

        if isinstance(result_data, list) and result_data and all(
            isinstance(item, dict) for item in result_data
        ):
            return pd.DataFrame(result_data).to_html(
                index=False,
                border=0,
                classes="result-table",
                max_rows=50,
            )
    except Exception:
        pass

    return (
        "<pre>"
        + html_lib.escape(str(result_data)[:3000])
        + "</pre>"
    )


def build_analysis_report_html(task, related_message=None):
    """把一次分析任务导出为独立 HTML 报告（含图表和明细表）。"""

    analysis_result = task.get("analysis_result", {})
    parameters = analysis_result.get("parameters", {})
    tool_name = analysis_result.get("tool")

    # 图表
    chart_html = ""
    try:
        fig = create_analysis_chart(
            tool_name=tool_name,
            result_data=analysis_result.get("result"),
            parameters=parameters,
        )
        if fig is not None:
            chart_html = fig.to_html(
                full_html=False,
                include_plotlyjs="cdn",
                config={"responsive": True},
            )
    except Exception:
        chart_html = ""

    # 指标卡片（如有）
    metrics_html = ""
    try:
        metric_items = get_metric_items(analysis_result.get("result"))
        if metric_items:
            cards = []
            for item in metric_items:
                value = item["value"]
                if hasattr(value, "item"):
                    value = value.item()
                if isinstance(value, (int, float)):
                    num = float(value)
                    shown = (
                        f"{num:,.0f}"
                        if num.is_integer()
                        else f"{num:,.2f}"
                    )
                else:
                    shown = str(value)
                cards.append(
                    f'<div class="metric-card"><span class="metric-label">'
                    f"{html_lib.escape(str(item['label']))}"
                    f'</span><span class="metric-value">'
                    f"{html_lib.escape(shown)}"
                    f"</span></div>"
                )
            metrics_html = (
                '<div class="metric-row">'
                + "".join(cards)
                + "</div>"
            )
    except Exception:
        metrics_html = ""

    # AI 结论
    answer_html = ""
    if related_message and related_message.get("content"):
        answer_html = _md_to_html(related_message["content"])

    table_html = _result_to_html_table(analysis_result.get("result"))

    params_html = "<ul>"
    for key, value in (parameters or {}).items():
        params_html += (
            f"<li><code>{html_lib.escape(str(key))}</code>："
            f"{html_lib.escape(str(value))}</li>"
        )
    params_html += "</ul>"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>分析报告：{html_lib.escape(task.get('question', ''))}</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
body {{
    font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
    max-width: 960px;
    margin: 0 auto;
    padding: 32px 24px 64px;
    color: #243247;
    background: #F7F9FC;
}}
.card {{
    background: #fff;
    border: 1px solid #E5EAF1;
    border-radius: 12px;
    padding: 24px 28px;
    margin-bottom: 20px;
    box-shadow: 0 2px 6px rgba(30,58,95,.04);
}}
h1 {{ font-size: 22px; color: #1E3A5F; margin: 0 0 8px; }}
h2 {{ font-size: 16px; color: #2866AC; margin: 24px 0 8px; }}
h3 {{ font-size: 15px; color: #1E3A5F; margin: 16px 0 6px; }}
.meta {{ color: #64748B; font-size: 13px; }}
.metric-row {{
    display: flex; flex-wrap: wrap; gap: 12px; margin: 12px 0;
}}
.metric-card {{
    flex: 1 1 140px;
    border: 1px solid #E5EAF1; border-radius: 10px;
    padding: 12px 16px; background: #FAFCFF;
    display: flex; flex-direction: column; gap: 4px;
}}
.metric-label {{ color: #64748B; font-size: 12px; }}
.metric-value {{ color: #1E3A5F; font-size: 20px; font-weight: 650; }}
.result-table {{
    border-collapse: collapse; width: 100%; font-size: 13px;
}}
.result-table th, .result-table td {{
    border-bottom: 1px solid #E5EAF1; padding: 6px 10px;
    text-align: left;
}}
.result-table th {{ background: #F0F6FD; color: #1E3A5F; }}
code {{
    background: #F0F6FD; padding: 1px 5px; border-radius: 4px;
    font-size: 12px;
}}
pre {{
    background: #F0F6FD; padding: 12px; border-radius: 8px;
    font-size: 12px; overflow-x: auto;
}}
.footer {{ color: #94A3B8; font-size: 12px; text-align: center;
    margin-top: 24px; }}
</style>
</head>
<body>

<div class="card">
    <h1>分析报告</h1>
    <p class="meta">分析问题：{html_lib.escape(task.get('question', ''))}</p>
    <p class="meta">使用工具：<code>{html_lib.escape(str(tool_name))}</code>
    &nbsp;|&nbsp; 任务编号：{task.get('task_id', '-')}</p>
    <h2>分析参数</h2>
    {params_html}
</div>

{metrics_html}

{f'<div class="card"><h2>可视化分析</h2>' + chart_html + '</div>' if chart_html else ''}

<div class="card">
    <h2>AI 分析结论</h2>
    {answer_html or '<p class="meta">（本次任务未生成 AI 结论）</p>'}
</div>

<div class="card">
    <h2>详细计算结果</h2>
    {table_html}
</div>

<p class="footer">
    本报告由 AI Data Analyst 生成 · 计算由 Pandas 完成 ·
    请结合「数据口径与注意事项」理解结论
</p>

</body>
</html>"""

    return html


def render_analysis_data(
    result_data,
    analysis_result=None,
    chart_key=None,
    compact=False,
    question=None,
    chart_preference=None,
):
    """展示 Pandas 计算结果、指标卡片、图表和明细表格。"""

    analysis_result = analysis_result or {}

    tool_name = analysis_result.get("tool")
    parameters = analysis_result.get("parameters", {})

    # 1. 指标计算结果：展示指标卡片
    if tool_name == "calculate_metrics":

        metric_items = get_metric_items(result_data)

        if metric_items:
            # 窄栏（聊天区）里每行最多放 2 个卡片，避免数字被截断
            per_row = 2 if compact else len(metric_items)

            for row_start in range(0, len(metric_items), per_row):
                row_items = metric_items[row_start:row_start + per_row]
                columns = st.columns(len(row_items))

                for column, item in zip(columns, row_items):
                    value = item["value"]

                    if hasattr(value, "item"):
                        value = value.item()

                    if isinstance(value, (int, float)):
                        num = float(value)
                        display_value = (
                            f"{num:,.0f}"
                            if num.is_integer()
                            else f"{num:,.2f}"
                        )
                    else:
                        display_value = str(value)

                    column.metric(
                        label=item["label"],
                        value=display_value,
                    )

    # 2. 自动生成图表（每张图旁可切换类型，问题关键词优先）
    # question_chart 是本次任务初始偏好，用于确定下拉框的初始选项；
    # 用户之后选择「自动（推荐）」时，应回到按工具自动推荐，而不是回到关键词偏好。
    question_chart = (
        detect_chart_preference(question)
        or chart_preference
    )
    requested_chart = question_chart

    chart_type, chart_note, _, _, _ = resolve_chart_option(
        tool_name=tool_name,
        result_data=result_data,
        parameters=parameters,
        requested=requested_chart,
    )

    if chart_note:
        st.caption(chart_note)

    if chart_type is not None:

        # 每张图旁的图表类型切换器（所见即所得）
        if chart_key:
            type_labels = list(CHART_OPTIONS.keys())
            default_label = next(
                (
                    label
                    for label, type_value in CHART_OPTIONS.items()
                    if type_value == question_chart
                ),
                "自动（推荐）",
            )

            selected_label = st.selectbox(
                "图表类型",
                options=type_labels,
                index=type_labels.index(default_label),
                key=f"chart_type_{chart_key}",
            )

            user_chart_type = CHART_OPTIONS.get(selected_label)

            if user_chart_type != requested_chart:
                # 自动模式（None）与手动类型都重新解析，保证切回自动生效
                (
                    chart_type,
                    fallback_note,
                    _, _, _,
                ) = resolve_chart_option(
                    tool_name=tool_name,
                    result_data=result_data,
                    parameters=parameters,
                    requested=user_chart_type,
                )

                if fallback_note:
                    st.caption(fallback_note)

                requested_chart = user_chart_type

        fig = create_analysis_chart(
            tool_name=tool_name,
            result_data=result_data,
            parameters=parameters,
            chart_type=requested_chart,
        )

        if fig is not None:
            header_col, zoom_col = st.columns([4, 1])
            header_col.markdown("**可视化分析**")

            if chart_key and zoom_col.button(
                "放大",
                key=f"zoom_{chart_key}",
                use_container_width=True,
            ):
                _show_chart_dialog(fig)

            st.plotly_chart(
                fig,
                use_container_width=True,
                key=chart_key,
                config={
                    "toImageButtonOptions": {
                        "format": "png",
                        "filename": "分析图表",
                        "scale": 2,
                    }
                },
            )

    # 3. 展示原始计算结果，方便用户核对
    st.markdown("**详细计算结果**")

    if isinstance(result_data, pd.DataFrame):

        st.dataframe(
            result_data,
            use_container_width=True,
            hide_index=True,
        )
        return

    if isinstance(result_data, pd.Series):

        st.dataframe(
            result_data.rename("结果").to_frame(),
            use_container_width=True,
        )
        return

    if isinstance(result_data, dict):

        rendered_any = False

        for key, value in result_data.items():

            if isinstance(value, pd.DataFrame):

                st.markdown(f"**{key}**")
                st.dataframe(
                    value,
                    use_container_width=True,
                    hide_index=True,
                )
                rendered_any = True

            elif isinstance(value, pd.Series):

                st.markdown(f"**{key}**")
                st.dataframe(
                    value.rename("结果").to_frame(),
                    use_container_width=True,
                )
                rendered_any = True

            elif isinstance(value, list) and value and all(
                isinstance(item, dict) for item in value
            ):

                st.markdown(f"**{key}**")
                st.dataframe(
                    pd.DataFrame(value),
                    use_container_width=True,
                    hide_index=True,
                )
                rendered_any = True

        if not rendered_any:
            st.json(result_data, expanded=True)

        else:
            simple_values = {
                key: value
                for key, value in result_data.items()
                if not isinstance(
                    value,
                    (pd.DataFrame, pd.Series, list)
                )
            }

            if simple_values:
                st.json(simple_values, expanded=False)

        return

    if isinstance(result_data, list):

        if result_data and all(
            isinstance(item, dict) for item in result_data
        ):
            st.dataframe(
                pd.DataFrame(result_data),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.write(result_data)

        return

    st.write(result_data)


# =====================================
# 7. 页面布局
# =====================================

# 文件上传和管理放在侧边栏
# 数据概览放在页面顶部
# 主体采用工作区 + AI 助手两栏布局

# =====================================
# 左侧：文件管理
# =====================================

with st.sidebar:

    st.markdown("**数据管理**")

    uploaded_file = st.file_uploader(
        "上传 Excel 或 CSV",
        type=["xlsx", "csv"],
        help="目前支持 XLSX 和 CSV 格式。"
    )

    if uploaded_file is not None:

        file_bytes = uploaded_file.getvalue()

        file_name = uploaded_file.name

        file_hash = hashlib.md5(
            file_bytes
        ).hexdigest()

        if len(file_bytes) > 20 * 1024 * 1024:

            st.error("文件不能超过 20 MB。")

        else:

            try:

                sheet_name = None

                st.markdown("**工作表**")

                st.caption(file_name)

                if file_name.lower().endswith(".xlsx"):

                    visible_sheets = get_visible_sheets(
                        file_bytes
                    )

                    if not visible_sheets:

                        st.error("文件中没有可读取的可见工作表。")

                        st.stop()

                    sheet_name = st.selectbox(
                        "选择工作表",
                        visible_sheets,
                        key=f"sheet_{file_hash}"
                    )

                current_key = f"{file_hash}_{sheet_name}"

                if st.session_state.data_key != current_key:

                    df = read_uploaded_file(
                        file_bytes,
                        file_name,
                        sheet_name
                    )

                    if df.empty:

                        st.error("当前工作表没有数据。")

                    else:

                        st.session_state.original_df = df.copy(
                            deep=True
                        )

                        st.session_state.active_df = df.copy(
                            deep=True
                        )

                        st.session_state.file_name = file_name

                        st.session_state.data_key = current_key

                        st.session_state.chat_history = []

                        st.session_state.cleaning_history = []

                        st.session_state.analysis_tasks = []

                        st.session_state.active_task_id = None

                        st.success("文件上传成功！")

                        # 建立会话缓存：刷新页面后自动恢复
                        st.session_state.session_key = (
                            uuid.uuid4().hex[:12]
                        )
                        st.query_params["s"] = (
                            st.session_state.session_key
                        )
                        save_session_cache()

            except Exception as e:

                st.error(f"文件读取失败：{e}")

    # =================================
    # 会话数据导出与结束
    # =================================

    if st.session_state.active_df is not None:

        st.divider()

        st.markdown("**导出与恢复**")

        st.caption(
            "当前会话进度已自动缓存，刷新页面可恢复；"
            "清洗结果只保存在页面内，需要留存请下载。"
        )

        try:
            excel_buffer = BytesIO()
            st.session_state.active_df.to_excel(
                excel_buffer,
                index=False,
                engine="openpyxl",
            )
            excel_data = excel_buffer.getvalue()

            base_name = (
                Path(st.session_state.file_name or "数据").stem
                if st.session_state.file_name
                else "数据"
            )

            st.download_button(
                "下载当前数据（Excel）",
                data=excel_data,
                file_name=f"清洗后数据_{base_name}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="download_active_data",
            )
        except Exception as e:
            st.caption(f"数据导出暂不可用：{e}")

        if st.button(
            "结束会话并清除缓存",
            use_container_width=True,
            key="end_session",
        ):
            session_key = st.session_state.get("session_key")

            if session_key:
                cache_file = (
                    CACHE_DIR
                    / f"{_sanitize_session_key(session_key)}.pkl"
                )
                if cache_file.exists():
                    cache_file.unlink()

            st.query_params.clear()

            for state_key in [
                "original_df", "active_df", "file_name",
                "data_key", "chat_history", "cleaning_history",
                "analysis_tasks", "active_task_id",
                "msg_seq", "session_key",
            ]:
                st.session_state.pop(state_key, None)

            st.rerun()

# =====================================
# 顶部：数据概览
# =====================================
st.title("数据概览")
st.caption("统计范围：当前清洗后的工作区数据")

if st.session_state.active_df is not None:
    df = st.session_state.active_df
    profile = get_data_profile(df)
    metric1, metric2, metric3, metric4 = st.columns(4)
    metric1.metric(
        "数据行数",
        f"{profile['rows']:,}"
    )
    metric2.metric(
        "字段数量",
        profile["columns"]
    )
    metric3.metric(
        "数据质量",
        "良好" if profile["missing"] == 0 and profile["duplicates"] == 0 else "待核对",
        help=f"缺失单元格 {profile['missing']:,} 个，完全重复行 {profile['duplicates']:,} 行"
    )
    metric4.metric(
        "分析任务",
        "结果沉淀于任务库",
        help=f"已沉淀 {len(st.session_state.analysis_tasks)} 个分析任务，完整结果见「分析结果」Tab"
    )

    st.divider()

# =====================================
# 主体：工作区 + AI 助手
# =====================================
workspace_col, assistant_col = st.columns(
    [1.9, 1],
    gap="small"
)

# =====================================
# 中间：数据工作区
# =====================================

with workspace_col:

    if st.session_state.active_df is None:

        st.caption("先在左侧上传 Excel 或 CSV 文件，即可开始分析。")

    else:

        df = st.session_state.active_df

        tab1, tab2, tab3, tab4 = st.tabs([
            "数据预览",
            "分析结果",
            "数据质量",
            "数据清洗"
        ])

        # -----------------------------
        # Tab 1：数据预览
        # -----------------------------

        with tab1:

            data_version = st.radio(
                "选择数据版本",
                options=[
                    "当前清洗数据",
                    "原始数据"
                ],
                horizontal=True,
                key="data_preview_version"
            )

            if data_version == "原始数据":
                preview_data = st.session_state.original_df
            else:
                preview_data = st.session_state.active_df

            st.caption(
                f"当前查看：{data_version} | "
                f"{len(preview_data):,} 行 × "
                f"{len(preview_data.columns)} 列"
            )

            search_term = st.text_input(
                "搜索任意单元格",
                placeholder="输入关键词，如 电子产品 / 北京 / 2026-03",
                key="data_preview_search"
            )

            # 数值 / 日期范围筛选（类 Excel 的区间筛选）
            preview_key = st.session_state.get("data_key")

            range_filters = {}

            with st.expander(
                "数值 / 日期范围筛选",
                expanded=False
            ):
                numeric_filter_columns = get_numeric_columns(
                    preview_data
                )

                date_filter_columns = [
                    col for col in preview_data.columns
                    if str(preview_data[col].dtype).startswith(
                        "datetime"
                    )
                ]

                if not numeric_filter_columns and not date_filter_columns:
                    st.caption("当前数据没有可筛选的数值或日期字段。")

                if numeric_filter_columns:

                    range_column = st.selectbox(
                        "选择数值字段",
                        options=numeric_filter_columns,
                        key=f"range_column_{preview_key}"
                    )

                    column_values = pd.to_numeric(
                        preview_data[range_column],
                        errors="coerce"
                    )

                    value_min = float(column_values.min())
                    value_max = float(column_values.max())

                    if pd.notna(value_min) and value_min < value_max:

                        low, high = st.slider(
                            f"「{range_column}」取值范围",
                            min_value=value_min,
                            max_value=value_max,
                            value=(value_min, value_max),
                            key=f"range_slider_{preview_key}_{range_column}"
                        )

                        range_filters[range_column] = (
                            column_values >= low
                        ) & (column_values <= high)

                if date_filter_columns:

                    date_column = st.selectbox(
                        "选择日期字段",
                        options=date_filter_columns,
                        key=f"date_column_{preview_key}"
                    )

                    date_values = pd.to_datetime(
                        preview_data[date_column],
                        errors="coerce"
                    ).dropna()

                    if not date_values.empty:

                        date_range = st.date_input(
                            f"「{date_column}」日期范围",
                            value=(
                                date_values.min().date(),
                                date_values.max().date(),
                            ),
                            key=f"date_range_{preview_key}_{date_column}"
                        )

                        if (
                            isinstance(date_range, tuple)
                            and len(date_range) == 2
                        ):
                            range_filters[date_column] = (
                                pd.to_datetime(
                                    preview_data[date_column],
                                    errors="coerce"
                                )
                                >= pd.Timestamp(date_range[0])
                            ) & (
                                pd.to_datetime(
                                    preview_data[date_column],
                                    errors="coerce"
                                )
                                <= pd.Timestamp(date_range[1])
                            )

            cols_key = (
                f"data_preview_columns_{st.session_state.get('data_key')}"
            )
            selected_columns = st.session_state.get(
                cols_key,
                preview_data.columns.tolist()
            )

            with st.expander("自定义显示列", expanded=False):
                selected_columns = st.multiselect(
                    "选择要显示的列",
                    options=preview_data.columns.tolist(),
                    default=preview_data.columns.tolist(),
                    key=cols_key
                )

            display_data = (
                preview_data[selected_columns]
                if selected_columns
                else preview_data.copy()
            )

            if search_term.strip():
                keyword = search_term.strip()
                mask = display_data.astype(str).apply(
                    lambda col: col.str.contains(
                        keyword,
                        case=False,
                        na=False
                    )
                ).any(axis=1)
                display_data = display_data[mask]

            # 应用数值 / 日期范围筛选
            for filter_column, filter_mask in range_filters.items():
                if filter_column in display_data.columns:
                    display_data = display_data[
                        filter_mask.reindex(
                            display_data.index,
                            fill_value=True
                        )
                    ]

            if display_data.empty:
                st.caption("没有匹配的数据，请调整关键词或筛选条件。")
            else:
                st.dataframe(
                    display_data,
                    use_container_width=True,
                    height=520
                )

            st.caption(
                f"当前展示 {len(display_data):,} 行 / "
                f"共 {len(preview_data):,} 行数据。"
                "（可点击表头排序，或用列筛选图标、"
                "上方的数值/日期范围筛选）"
            )

            with st.expander("查看字段信息"):
                column_info = get_column_info(preview_data)
                st.dataframe(
                    column_info,
                    use_container_width=True,
                    hide_index=True
                )

        # -----------------------------
        # Tab 2：分析结果
        # -----------------------------

        with tab2:

            analysis_tasks = st.session_state.analysis_tasks

            if not analysis_tasks:

                st.caption("还没有已完成的分析，先在右侧提问。")

            else:

                st.caption(
                    f"共完成 {len(analysis_tasks)} 个成功的分析任务，"
                    "全部历史记录都可以在下面选择查看。"
                )

                # 默认选择最近一次成功的分析任务
                task_ids = [
                    task["task_id"]
                    for task in analysis_tasks
                ]

                selected_task_id = st.selectbox(
                    "选择分析任务",
                    options=task_ids,
                    index=len(task_ids) - 1,
                    format_func=lambda task_id: (
                        f"任务 {task_id}："
                        + next(
                            (
                                task["question"]
                                for task in analysis_tasks
                                if task["task_id"] == task_id
                            ),
                            ""
                        )
                    ),
                    key="analysis_result_task_selector"
                )

                selected_task = next(
                    (
                        task
                        for task in analysis_tasks
                        if task["task_id"] == selected_task_id
                    ),
                    None
                )

                if selected_task:

                    st.markdown("#### 分析问题")

                    st.info(selected_task["question"])

                    # 找到该任务对应的 AI 回答
                    related_message = next(
                        (
                            message
                            for message in reversed(
                                st.session_state.chat_history
                            )
                            if (
                                message.get("role") == "assistant"
                                and message.get("task_id") == selected_task_id
                            )
                        ),
                        None
                    )

                    if related_message:

                        st.markdown("#### AI 分析结论")

                        render_markdown_answer(
                            related_message["content"]
                        )

                    st.divider()

                    st.markdown("#### 计算结果与可视化")

                    saved_result = selected_task.get(
                        "analysis_result",
                        {}
                    )

                    if (
                        saved_result.get("success") is True
                        and saved_result.get("status") == "completed"
                    ):

                        render_analysis_data(
                            result_data=saved_result.get("result"),
                            analysis_result=saved_result,
                            chart_key="analysis_result_tab_chart",
                            question=selected_task.get("question"),
                        )

                    else:

                        st.warning(
                            "该任务没有可展示的完整计算结果。"
                        )

                    # 一键导出本次分析报告（含图表与明细）
                    try:
                        report_html = build_analysis_report_html(
                            selected_task,
                            related_message,
                        )

                        st.download_button(
                            "导出本次分析报告（HTML）",
                            data=report_html.encode("utf-8"),
                            file_name=(
                                f"分析报告_任务"
                                f"{selected_task['task_id']}.html"
                            ),
                            mime="text/html",
                            use_container_width=True,
                            key=(
                                "export_report_"
                                f"{selected_task['task_id']}"
                            ),
                        )
                    except Exception as e:
                        st.caption(f"报告导出暂不可用：{e}")

        # -----------------------------
        # Tab 3：数据质量
        # -----------------------------

        with tab3:

            st.markdown("### 数据质量检查")

            st.caption(
                "系统会检查数据中的缺失值、重复记录、"
                "异常数值、格式问题和业务逻辑问题。"
            )

            quality_result = detect_data_quality(df)

            issues = quality_result["issues"]

            if not issues:

                st.success("暂未发现明显的数据质量问题。")

            else:

                # 质量概况
                metric1, metric2, metric3 = st.columns(3)

                metric1.metric(
                    "问题命中次数",
                    quality_result["issue_count"]
                )

                metric2.metric(
                    "涉及数据行",
                    quality_result["affected_rows"]
                )

                metric3.metric(
                    "问题类型",
                    len(issues)
                )

                st.divider()

                st.markdown("**各类问题分布**")

                summary = quality_result["category_summary"]

                summary_df = pd.DataFrame({
                    "问题类别": list(summary.keys()),
                    "问题数量": list(summary.values())
                })

                st.bar_chart(
                    summary_df.set_index("问题类别")
                )

                st.divider()

                st.markdown("**检测结果详情**")

                issue_table = pd.DataFrame([
                    {
                        "问题类别": issue["category"],
                        "问题名称": issue["name"],
                        "问题数量": issue["count"],
                        "严重程度": (
                            "高"
                            if issue["severity"] == "danger"
                            else "一般"
                        )
                    }
                    for issue in issues
                ])

                st.dataframe(
                    issue_table,
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown("**问题详情与处理建议**")

                for index, issue in enumerate(issues):

                    with st.expander(
                        f"{issue['name']}（{issue['count']} 条）"
                    ):

                        st.markdown(
                            f"**问题类别：** {issue['category']}"
                        )

                        st.markdown(
                            f"**问题说明：** {issue['description']}"
                        )

                        st.markdown(
                            f"**处理建议：** {issue['suggestion']}"
                        )

                        st.markdown("**涉及 Excel 行号：**")

                        rows = issue["rows"]

                        st.write(
                            ", ".join(map(str, rows[:30]))
                            + (
                                f" ……（共 {len(rows)} 行）"
                                if len(rows) > 30
                                else ""
                            )
                        )

                        if len(rows) > 30:

                            st.caption(
                                "页面仅展示前 30 个行号，"
                                "完整行号已保留在检测结果中。"
                            )

                        # 命中数据行下钻：直接查看有问题的数据
                        hit_positions = [
                            row_number - 2
                            for row_number in rows
                            if 0 <= row_number - 2 < len(df)
                        ]

                        if hit_positions:

                            st.markdown("**命中数据行预览：**")

                            hit_df = df.iloc[
                                hit_positions[:20]
                            ]

                            st.dataframe(
                                hit_df,
                                use_container_width=True,
                                hide_index=True,
                            )

                            if len(hit_positions) > 20:
                                st.caption(
                                    f"仅展示前 20 行命中数据，"
                                    f"共 {len(hit_positions)} 行。"
                                )

                # =============================
                # 异常值速览（IQR 方法）
                # =============================

                with st.expander(
                    "📈 异常值速览（IQR 方法）",
                    expanded=False
                ):

                    outlier_rows = []

                    for outlier_column in get_numeric_columns(df):

                        outlier_values = pd.to_numeric(
                            df[outlier_column],
                            errors="coerce"
                        ).dropna()

                        if len(outlier_values) < 10:
                            continue

                        q1 = outlier_values.quantile(0.25)
                        q3 = outlier_values.quantile(0.75)
                        iqr = q3 - q1

                        if iqr <= 0:
                            continue

                        lower = q1 - 1.5 * iqr
                        upper = q3 + 1.5 * iqr

                        outlier_mask = (
                            (outlier_values < lower)
                            | (outlier_values > upper)
                        )

                        for position in (
                            outlier_values[outlier_mask]
                            .sort_values(ascending=False)
                            .head(3)
                            .index
                        ):
                            outlier_rows.append({
                                "字段": outlier_column,
                                "数值": outlier_values[position],
                                "Excel 行号": int(position) + 2,
                            })

                    if outlier_rows:
                        st.dataframe(
                            pd.DataFrame(outlier_rows),
                            use_container_width=True,
                            hide_index=True,
                        )
                        st.caption(
                            "列出每个数值字段最极端的 3 个值；"
                            "判定标准：超出四分位距（IQR）1.5 倍。"
                            "异常值不一定是错误，请结合业务判断。"
                        )
                    else:
                        st.success("未发现明显异常值。")

        # -----------------------------
        # Tab 4：数据清洗
        # -----------------------------

        with tab4:

            # -----------------------------
            # 日期与数值格式转换
            # -----------------------------

            st.divider()

            st.markdown("#### 日期与数值格式转换")

            current_df = st.session_state.active_df

            # 排除明显属于标识符的字段
            def is_identifier_column(column):
                name = str(column).lower()

                keywords = [
                    "id", "编号", "编码",
                    "电话", "手机号", "邮编",
                    "订单号", "商品号"
                ]

                return any(
                    keyword in name
                    for keyword in keywords
                )

            object_columns = current_df.select_dtypes(
                include=["object", "string"]
            ).columns.tolist()

            # 日期字段候选
            date_candidates = [
                column
                for column in object_columns
                if (
                    "日期" in str(column)
                    or "时间" in str(column)
                    or "date" in str(column).lower()
                    or "time" in str(column).lower()
                )
            ]

            # 数值字段候选：排除标识符
            numeric_candidates = [
                column
                for column in object_columns
                if not is_identifier_column(column)
            ]

            if not date_candidates:
                st.info(
                    "没有自动识别到日期文本字段。"
                    "如果日期字段名称不包含日期、时间或 date，"
                    "可以先检查字段命名。"
                )

            else:
                st.markdown("**日期格式标准化**")

                selected_date_column = st.selectbox(
                    "选择需要转换的日期字段",
                    options=date_candidates,
                    key="date_conversion_column"
                )

                date_preview = preview_date_conversion(
                    current_df,
                    selected_date_column
                )

                if date_preview["valid"]:
                    st.success(date_preview["message"])

                    st.write(
                        f"预计涉及记录数："
                        f"{date_preview['changed_count']}"
                    )

                    preview_df = pd.DataFrame({
                        "原始值": current_df[
                            selected_date_column
                        ].head(10).astype(str),

                        "转换后": date_preview[
                            "converted"
                        ].head(10).astype(str)
                    })

                    st.dataframe(
                        preview_df,
                        use_container_width=True,
                        hide_index=True
                    )

                    if st.button(
                        "确认转换日期字段",
                        key="execute_date_conversion"
                    ):

                        before_df = st.session_state.active_df.copy(deep=True)
                        cleaned_df, logs = convert_date_column(
                            before_df,
                            selected_date_column
                        )

                        if logs:
                            logs = attach_cleaning_impact(before_df, cleaned_df, logs)
                            st.session_state.active_df = cleaned_df

                            st.session_state.cleaning_history.extend(
                                logs
                            )

                            st.success("日期字段转换成功！")
                            st.rerun()

                else:
                    st.warning(date_preview["message"])

                    if date_preview.get("invalid_values"):
                        st.markdown("**无法识别的日期原始值：**")

                        st.dataframe(
                            pd.DataFrame({
                                "原始值": date_preview["invalid_values"]
                            }),
                            use_container_width=True,
                            hide_index=True
                        )

            st.divider()

            if numeric_candidates:

                st.markdown("**数值文本转换**")

                selected_numeric_columns = st.multiselect(
                    "选择需要转换的数值字段（可多选）",
                    options=numeric_candidates,
                    default=[],
                    placeholder="可同时选择多个字段，一起转换",
                )

                if not selected_numeric_columns:

                    st.caption(
                        "可一次选择多个字段一起转换；"
                        "日期字段请在上方「日期格式标准化」中转换。"
                    )

                else:

                    numeric_previews = {
                        column: preview_numeric_conversion(
                            current_df,
                            column
                        )
                        for column in selected_numeric_columns
                    }

                    valid_columns = [
                        column
                        for column in selected_numeric_columns
                        if numeric_previews[column]["valid"]
                    ]

                    invalid_columns = [
                        column
                        for column in selected_numeric_columns
                        if not numeric_previews[column]["valid"]
                    ]

                    for column in valid_columns:

                        preview = numeric_previews[column]

                        st.success(
                            f"「{column}」{preview['message']}"
                            f"预计涉及记录数：{preview['changed_count']}"
                        )

                        preview_df = pd.DataFrame({
                            "原始值": current_df[column]
                            .head(10)
                            .astype(str),
                            "转换后": preview["converted"]
                            .head(10)
                            .astype(str)
                        })

                        with st.expander(
                            f"查看「{column}」转换前后对照",
                            expanded=len(valid_columns) == 1
                        ):
                            st.dataframe(
                                preview_df,
                                use_container_width=True,
                                hide_index=True
                            )

                    for column in invalid_columns:

                        st.warning(
                            f"「{column}」："
                            f"{numeric_previews[column]['message']}"
                        )

                    if valid_columns:

                        summary_text = (
                            f"将转换 {len(valid_columns)} 个字段："
                            + "、".join(valid_columns)
                        )

                        if invalid_columns:
                            summary_text += (
                                "；无法转换的字段会被自动跳过，"
                                "不会改动其数据。"
                            )

                        st.caption(summary_text)

                        if st.button(
                            f"确认转换所选字段（{len(valid_columns)} 个）",
                            key="execute_numeric_conversion"
                        ):

                            before_df = st.session_state.active_df.copy(
                                deep=True
                            )
                            cleaned_df = before_df.copy(deep=True)
                            all_logs = []

                            for column in valid_columns:

                                cleaned_df, column_logs = (
                                    convert_numeric_column(
                                        cleaned_df,
                                        column
                                    )
                                )

                                all_logs.extend(column_logs)

                            if all_logs:

                                all_logs = attach_cleaning_impact(
                                    before_df,
                                    cleaned_df,
                                    all_logs
                                )

                                st.session_state.active_df = cleaned_df

                                st.session_state.cleaning_history.extend(
                                    all_logs
                                )

                                st.success("数值字段转换成功！")
                                st.rerun()

                    else:

                        st.warning(
                            "所选字段均无法转换为数值，"
                            "请调整选择后再试。"
                        )

            else:
                st.caption("没有可供转换的文本字段。")


            st.caption(
                "选择需要执行的清洗操作。"
                "系统只会修改当前数据副本，不会覆盖原始数据。"
            )

            current_df = st.session_state.active_df
            original_df = st.session_state.original_df

            # 清洗前后对比
            summary = get_cleaning_summary(
                original_df,
                current_df
            )

            metric1, metric2, metric3 = st.columns(3)

            metric1.metric(
                "原始数据行数",
                summary["original_rows"]
            )

            metric2.metric(
                "当前数据行数",
                summary["cleaned_rows"],
                delta=summary["cleaned_rows"] - summary["original_rows"]
            )

            metric3.metric(
                "已减少记录",
                summary["removed_rows"]
            )

            st.divider()

            st.markdown("#### 选择清洗操作")

            with st.form("data_cleaning_form"):

                selected_operations = st.multiselect(
                    "请选择需要执行的操作",
                    options=[
                        "去除城市名称首尾空格",
                        "删除完全重复记录"
                    ],
                    default=[],
                    help="每项操作都需要你主动选择并确认。"
                )

                confirm_cleaning = st.checkbox(
                    "我已了解清洗操作，确认在当前数据副本上执行。",
                    value=False
                )

                submitted = st.form_submit_button(
                    "确认并执行清洗",
                    type="primary",
                    use_container_width=True
                )

            if submitted:

                if not selected_operations:

                    st.warning("请至少选择一项清洗操作。")

                elif not confirm_cleaning:

                    st.warning("请先勾选确认选项。")

                else:

                    cleaned_df = st.session_state.active_df.copy(
                        deep=True
                    )

                    all_logs = []

                    # 操作一：城市名称标准化
                    if "去除城市名称首尾空格" in selected_operations:

                        before_operation_df = cleaned_df.copy(deep=True)
                        cleaned_df, logs = clean_city_names(cleaned_df)
                        logs = attach_cleaning_impact(
                            before_operation_df, cleaned_df, logs
                        )
                        all_logs.extend(logs)

                    # 操作二：删除完全重复记录
                    if "删除完全重复记录" in selected_operations:

                        before_operation_df = cleaned_df.copy(deep=True)
                        cleaned_df, logs = remove_exact_duplicates(cleaned_df)
                        logs = attach_cleaning_impact(
                            before_operation_df, cleaned_df, logs
                        )
                        all_logs.extend(logs)

                    if all_logs:

                        st.session_state.active_df = cleaned_df

                        st.session_state.cleaning_history.extend(
                            all_logs
                        )

                        st.success(
                            "清洗完成！原始数据保持不变，"
                            "清洗结果已更新到当前数据副本。"
                        )

                        st.rerun()

                    else:

                        st.info(
                            "没有发现需要处理的数据，"
                            "当前数据没有发生变化。"
                        )

            st.divider()

            st.markdown("#### 清洗结果对比")

            # -----------------------------
            # 缺失值处理
            # -----------------------------

            st.divider()

            st.markdown("#### 缺失值处理")

            current_df = st.session_state.active_df

            missing_columns = [
                column
                for column in current_df.columns
                if current_df[column].isna().any()
            ]

            if not missing_columns:

                st.success("当前数据没有缺失值。")

            else:

                st.caption(
                    "请选择需要处理的字段和填充策略。"
                    "系统不会自动修改数据，必须经过你的确认。"
                )

                selected_missing_column = st.selectbox(
                    "选择需要处理缺失值的字段",
                    options=missing_columns,
                    key="missing_value_column"
                )

                missing_preview = preview_missing_values(
                    current_df,
                    selected_missing_column
                )

                st.info(missing_preview["message"])

                missing_count = missing_preview["missing_count"]

                st.write(
                    f"当前字段缺失值数量：**{missing_count}**"
                )

                strategy = st.selectbox(
                    "选择处理策略",
                    options=missing_preview["strategy_options"],
                    key="missing_value_strategy"
                )

                custom_value = None

                if strategy == "填充指定值":

                    custom_value = st.text_input(
                        "请输入填充值",
                        placeholder="例如：未知 或 0",
                        key="missing_custom_value"
                    )

                elif strategy == "填充均值":

                    mean_value = current_df[
                        selected_missing_column
                    ].mean()

                    st.caption(
                        f"系统计算的均值：{mean_value:.4f}"
                    )

                elif strategy == "填充中位数":

                    median_value = current_df[
                        selected_missing_column
                    ].median()

                    st.caption(
                        f"系统计算的中位数：{median_value:.4f}"
                    )

                elif strategy == "填充众数":

                    modes = current_df[
                        selected_missing_column
                    ].mode(dropna=True)

                    if not modes.empty:
                        st.caption(
                            f"系统计算的众数：{modes.iloc[0]}"
                        )

                st.warning(
                    f"确认后，将修改「{selected_missing_column}」"
                    f"字段中的 {missing_count} 个缺失值。"
                )

                if st.button(
                    "确认执行缺失值处理",
                    key="execute_missing_cleaning",
                    type="primary"
                ):

                    before_df = st.session_state.active_df.copy(deep=True)
                    cleaned_df, logs, message = (
                        apply_missing_value_strategy(
                            before_df,
                            selected_missing_column,
                            strategy,
                            custom_value
                        )
                    )

                    if logs:
                        logs = attach_cleaning_impact(before_df, cleaned_df, logs)
                        st.session_state.active_df = cleaned_df

                        st.session_state.cleaning_history.extend(
                            logs
                        )

                        st.success(message)
                        st.rerun()

                    else:

                        st.error(message)


            current_df = st.session_state.active_df

            original_df = st.session_state.original_df

            summary = get_cleaning_summary(
                original_df,
                current_df
            )

            comparison = pd.DataFrame({
                "指标": [
                    "数据行数",
                    "字段数量",
                    "缺失值数量",
                    "完全重复行数量"
                ],
                "清洗前": [
                    summary["original_rows"],
                    summary["original_columns"],
                    summary["original_missing"],
                    summary["original_duplicates"]
                ],
                "清洗后": [
                    summary["cleaned_rows"],
                    summary["cleaned_columns"],
                    summary["cleaned_missing"],
                    summary["cleaned_duplicates"]
                ]
            })

            st.dataframe(
                comparison,
                use_container_width=True,
                hide_index=True
            )

            st.markdown("#### 当前数据预览")

            st.caption(
                f"展示当前工作区全部 {len(current_df):,} 行数据"
                "（可上下滚动、点击表头排序、按列筛选）；"
                "需要按关键词搜索或按数值/日期范围筛选，"
                "请使用上方「数据预览」Tab。"
            )

            st.dataframe(
                current_df,
                use_container_width=True,
                height=420
            )

            st.divider()

            st.markdown("#### 清洗操作记录")

            history = st.session_state.cleaning_history

            if history:

                history_df = pd.DataFrame([
                    {
                        "操作": item["operation"],
                        "字段": item["column"],
                        "处理记录数": item["changed_rows"],
                        "说明": item["description"]
                    }
                    for item in history
                ])

                st.dataframe(
                    history_df,
                    use_container_width=True,
                    hide_index=True
                )

                st.markdown("**单次操作影响详情**")

                def format_impact_value(value, metric_key):
                    if value is None or pd.isna(value):
                        return "—"
                    number = float(value)
                    if metric_key in {"mean"}:
                        return f"{number:,.2f}"
                    if number.is_integer():
                        return f"{number:,.0f}"
                    return f"{number:,.2f}"

                def format_impact_delta(before_value, after_value, metric_key):
                    if before_value is None or after_value is None:
                        return "无法比较"
                    if pd.isna(before_value) or pd.isna(after_value):
                        return "无法比较"
                    delta = float(after_value) - float(before_value)
                    if metric_key == "mean":
                        return f"{delta:+,.2f}"
                    if delta.is_integer():
                        return f"{delta:+,.0f}"
                    return f"{delta:+,.2f}"

                for history_index, item in enumerate(history):
                    impact = item.get("impact")
                    if not impact:
                        continue

                    before = impact.get("before", {})
                    after = impact.get("after", {})
                    with st.expander(
                        f"{history_index + 1}. {item['operation']}：查看前后指标变化",
                        expanded=False
                    ):
                        metric_definitions = [
                            ("数据行数", "row_count"),
                            ("数据缺失单元格", "missing_cells"),
                        ]

                        if before.get("column_exists") and after.get("column_exists"):
                            metric_definitions.extend([
                                ("销售额有效记录数", "valid_count"),
                                ("销售额缺失值", "missing_count"),
                                ("销售额总和", "sum"),
                                ("销售额平均值", "mean"),
                                ("销售额最大值", "max"),
                            ])
                        else:
                            st.info("当前数据中没有「销售额」字段，因此仅展示数据规模变化。")

                        impact_rows = []
                        for label, key in metric_definitions:
                            before_value = before.get(key)
                            after_value = after.get(key)
                            impact_rows.append({
                                "指标": label,
                                "操作前": format_impact_value(before_value, key),
                                "操作后": format_impact_value(after_value, key),
                                "变化量（后 - 前）": format_impact_delta(
                                    before_value, after_value, key
                                ),
                            })

                        st.dataframe(
                            pd.DataFrame(impact_rows),
                            use_container_width=True,
                            hide_index=True
                        )
                        st.caption(
                            "变化量 = 操作后 - 操作前；正数表示增加，负数表示减少。"
                            "这里展示的是字段级统计，不代表已按订单状态、退款等业务规则计算经营收入。"
                        )

            else:

                st.caption("还没有清洗记录。")

            st.divider()

            st.markdown("#### 恢复原始数据")

            st.warning(
                "恢复后，当前数据将重新变为最初上传的状态。"
                "原始数据本身始终保留。"
            )

            if st.button(
                "恢复原始数据",
                key="restore_original_data"
            ):

                before_restore_df = st.session_state.active_df.copy(deep=True)
                restored_df = st.session_state.original_df.copy(deep=True)
                restore_log = {
                    "operation": "恢复原始数据",
                    "column": "全部字段",
                    "changed_rows": 0,
                    "description": "用户将当前数据恢复为最初上传的原始数据。"
                }
                restore_log["impact"] = get_cleaning_impact(
                    before_restore_df, restored_df, column="销售额"
                )
                st.session_state.active_df = restored_df
                st.session_state.cleaning_history.append(restore_log)

                st.success("已恢复原始数据。")

                st.rerun()


# =====================================
# 右侧：AI 助手
# =====================================


with assistant_col:

    st.markdown("**AI 数据助手**")

    if st.session_state.active_df is None:

        st.caption("上传数据后，可以在这里提问。")

    else:

        df = st.session_state.active_df

        selected_question = None

        with st.expander("推荐分析方向", expanded=False):

            recommendations = generate_recommendations(df)

            for index, recommendation in enumerate(recommendations):

                if st.button(
                    recommendation,
                    key=f"recommendation_{index}",
                    use_container_width=True
                ):
                    selected_question = recommendation

        st.markdown("**向 AI 提出问题**")

        typed_question = st.chat_input(
            "例如：帮我分析销售额最高的产品"
        )

        # 失败消息的「重试」按钮会在这里取回问题
        retry_question = st.session_state.pop(
            "retry_question",
            None
        )

        # 推荐问题、手动输入、重试共用一套分析流程。
        question_to_process = (
            typed_question or selected_question or retry_question
        )

        if question_to_process:

            question = question_to_process.strip()

            st.session_state.chat_history.append({
                "role": "user",
                "content": question
            })

            # 先给一个占位回答区，处理过程和结果直接在这里可见
            with st.chat_message("assistant"):

                progress = st.empty()
                progress.info("AI 正在理解问题并分析数据...")

                try:

                    # =====================================
                    # 1. 获取当前数据
                    # =====================================

                    current_data = st.session_state.active_df.copy(
                        deep=True
                    )

                    current_fingerprint = get_dataframe_fingerprint(
                        current_data
                    )

                    assistant_message = None

                    # =====================================
                    # 2. 判断是否为历史任务追问
                    # =====================================

                    selected_task = None

                    if (
                        is_likely_followup(question)
                        and st.session_state.analysis_tasks
                    ):

                        selected_task = select_analysis_task(
                            question
                        )

                    if selected_task is not None:

                        progress.info(
                            "正在从历史分析任务中查找答案..."
                        )

                        ai_answer = answer_from_saved_task(
                            question,
                            selected_task
                        )

                        assistant_message = {
                            "role": "assistant",
                            "content": ai_answer,
                            "analysis_result": None,
                            "is_followup": True,
                            "related_task_id": selected_task["task_id"],
                        }

                    # =====================================
                    # 3. 新任务：正常执行分析
                    # =====================================

                    else:

                        progress.info(
                            "正在理解问题，识别要使用的分析工具..."
                        )

                        category_values = {
                            col: current_data[col]
                            .dropna()
                            .unique()[:20]
                            .tolist()
                            for col in current_data.columns
                            if not pd.api.types.is_numeric_dtype(
                                current_data[col]
                            )
                            and current_data[col].nunique(
                                dropna=True
                            ) <= 20
                        }

                        intent = parse_user_intent(
                            user_question=question,
                            columns=(
                                current_data.columns.tolist()
                            ),
                            numeric_columns=get_numeric_columns(
                                current_data
                            ),
                            category_values=category_values,
                        )

                        progress.info(
                            f"已识别工具 `{intent.get('tool')}`，"
                            "正在用 Pandas 计算..."
                        )

                        execution_result = execute_analysis(
                            df=current_data,
                            intent=intent
                        )

                        data_quality_context = (
                            build_data_quality_context(
                                current_data
                            )
                        )

                        progress.empty()
                        progress.info(
                            "Pandas 计算完成，正在生成分析解释..."
                        )

                        # 流式输出：解释逐字出现，不用干等十几秒
                        answer_stream = (
                            generate_analysis_response_stream(
                                user_question=question,
                                analysis_result=execution_result,
                                data_quality_context=(
                                    data_quality_context
                                ),
                            )
                        )

                        ai_answer = st.write_stream(
                            answer_stream
                        )

                        assistant_message = {
                            "role": "assistant",
                            "content": ai_answer,
                            "analysis_result": execution_result,
                            "data_fingerprint": current_fingerprint,
                            "question": question,
                        }

                        # 只有成功完成的分析任务才加入任务记忆
                        if (
                            execution_result.get("success") is True
                            and execution_result.get("status") == "completed"
                        ):

                            task_id = (
                                len(st.session_state.analysis_tasks) + 1
                            )

                            task = {
                                "task_id": task_id,
                                "question": question,
                                "analysis_result": execution_result,
                                "data_quality_context": data_quality_context,
                                "data_fingerprint": current_fingerprint,
                            }

                            st.session_state.analysis_tasks.append(
                                task
                            )

                            st.session_state.active_task_id = task_id

                            assistant_message["task_id"] = task_id

                except Exception as e:

                    assistant_message = {
                        "role": "assistant",
                        "content": (
                            "这次分析没有成功完成。\n\n"
                            f"**原因：** {str(e)}\n\n"
                            "**常见排查方向：**\n"
                            "- 问题中提到的字段名是否与数据一致"
                            "（可在「数据预览 → 查看字段信息」核对）\n"
                            "- 换一种更具体的描述，"
                            "例如「按商品类别统计销售额总和」\n"
                            "- 如果是网络超时，稍后点击"
                            "下方「重试该问题」再试一次"
                        ),
                        "analysis_result": None,
                        "failed_question": question,
                    }

                    progress.error("分析失败，请查看原因或重试。")

                # 给这条回答分配稳定的消息 ID，
                # 避免新增消息后图表 / 按钮状态错位
                st.session_state.msg_seq = (
                    st.session_state.get("msg_seq", 0) + 1
                )
                assistant_message["msg_id"] = (
                    st.session_state.msg_seq
                )

            st.session_state.chat_history.append(
                assistant_message
            )

            # 保存会话进度，然后整体刷新一次页面：
            # 让「分析任务」指标和「分析结果」Tab 立即显示最新状态
            save_session_cache()
            st.rerun()


        # =====================================
        # 展示完整对话历史：
        # 按「提问 + 回答」成对分组，最新的一组在最上面，
        # 组内保持「先问题、后回答」的阅读顺序
        # 放在固定高度容器内，滚动局限在聊天区，不把整页拉长
        # =====================================

        chat_pairs = []

        for fallback_idx, message in enumerate(
            st.session_state.chat_history
        ):

            entry = (
                message,
                len(st.session_state.chat_history) - fallback_idx
            )

            if (
                message.get("role") == "user"
                or not chat_pairs
            ):
                chat_pairs.append([entry])
            else:
                chat_pairs[-1].append(entry)

        with st.container(height=760, border=True):

            for pair in reversed(chat_pairs):

                for message, fallback_id in pair:

                    stable_id = message.get(
                        "msg_id",
                        fallback_id
                    )

                    with st.chat_message(message["role"]):

                        render_markdown_answer(message["content"])

                        saved_result = message.get("analysis_result")

                        if (
                            message["role"] == "assistant"
                            and isinstance(saved_result, dict)
                            and saved_result.get("success") is True
                            and saved_result.get("status") == "completed"
                        ):
                            with st.expander(
                                "查看计算结果",
                                expanded=False
                            ):
                                render_analysis_data(
                                    result_data=(
                                        saved_result.get("result")
                                    ),
                                    analysis_result=saved_result,
                                    chart_key=f"chat_chart_{stable_id}",
                                    compact=True,
                                    question=message.get("question"),
                                )

                        # 失败消息：提供一键重试
                        if (
                            message["role"] == "assistant"
                            and message.get("failed_question")
                        ):
                            if st.button(
                                "重试该问题",
                                key=f"retry_{stable_id}",
                            ):
                                st.session_state.retry_question = (
                                    message["failed_question"]
                                )
                                st.rerun()

        if st.button(
            "清空对话",
            use_container_width=True,
            key="clear_ai_chat"
        ):
            st.session_state.chat_history = []
            st.session_state.analysis_tasks = []
            st.session_state.active_task_id = None
            st.rerun()

        st.caption(
            "计算由 Pandas 完成，AI 负责理解问题和解释结果。"
        )


# =====================================
# 脚本结束前：保存会话进度
# （刷新页面、意外关闭后都能自动恢复）
# =====================================
save_session_cache()
