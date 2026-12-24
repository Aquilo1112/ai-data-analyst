
import logging

import pandas as pd
import plotly.express as px


logger = logging.getLogger(__name__)


# 用户问题中出现这些关键词时，优先按指定图表类型绘制
CHART_KEYWORDS = {
    "pie": [
        "饼图",
        "饼状图",
        "饼形图",
        "圆饼图",
        "扇形图",
        "扇形",
        "环形图",
        "圆环图",
        "环状图",
        "甜甜圈图",
        "占比图",
        "比例图",
        "pie chart",
        "pie",
    ],
    "line": ["折线图", "趋势图", "走势图", "变化曲线", "line chart"],
    "hbar": ["横向柱状图", "水平柱状图", "横向条形图", "条形图"],
    "bar": ["柱状图", "柱形图", "bar chart"],
    "scatter": ["散点图", "scatter"],
}


def detect_chart_preference(question):
    """从用户问题中识别图表类型偏好；未指定时返回 None（自动）。"""

    if not isinstance(question, str):
        return None

    text = question.lower()

    for chart_type in ["pie", "line", "hbar", "bar", "scatter"]:
        for keyword in CHART_KEYWORDS[chart_type]:
            if keyword in text:
                return chart_type

    return None


def _find_dataframe(result_data):
    """从工具返回结果中提取 DataFrame。"""

    if isinstance(result_data, pd.DataFrame):
        return result_data

    if isinstance(result_data, pd.Series):
        return result_data.rename("结果").reset_index()

    if isinstance(result_data, dict):
        for value in result_data.values():
            found = _find_dataframe(value)
            if found is not None:
                return found

    if isinstance(result_data, list) and result_data:
        if all(isinstance(item, dict) for item in result_data):
            return pd.DataFrame(result_data)

    return None


def _find_metrics(result_data):
    """提取指标计算结果。"""

    if not isinstance(result_data, dict):
        return {}

    if isinstance(result_data.get("results"), dict):
        return result_data["results"]

    return {}


def get_metric_items(result_data):
    """将指标结果整理成 Streamlit 指标卡片可用的数据。"""

    metrics = _find_metrics(result_data)

    metric_names = {
        "sum": "总和",
        "mean": "平均值",
        "median": "中位数",
        "max": "最大值",
        "min": "最小值",
        "count": "数量",
    }

    items = []

    for key, value in metrics.items():
        if isinstance(value, (int, float)):
            items.append({
                "label": metric_names.get(key, key),
                "value": value,
            })

    return items


def _choose_axes(df, tool_name, parameters):
    """根据工具类型和参数挑选横轴与纵轴字段。"""

    x_column = None

    if tool_name in ("analyze_trend", "analyze_trend_by_group"):
        x_column = parameters.get("date_column")

    elif tool_name == "compare_periods":
        period_label = parameters.get("period_label")
        if period_label in df.columns:
            x_column = period_label

    elif tool_name in [
        "group_and_aggregate",
        "compare_groups",
        "sort_and_rank",
    ]:
        group_by = parameters.get("group_by")

        if isinstance(group_by, list):
            x_column = group_by[0] if group_by else None
        else:
            x_column = group_by

    if x_column not in df.columns:
        non_numeric_columns = df.select_dtypes(
            exclude="number"
        ).columns.tolist()

        if non_numeric_columns:
            x_column = non_numeric_columns[0]
        elif len(df.columns) >= 2:
            x_column = df.columns[0]
        else:
            return None, None

    y_column = parameters.get("value_column")

    if y_column not in df.columns:
        numeric_columns = df.select_dtypes(
            include="number"
        ).columns.tolist()

        candidates = [
            column for column in numeric_columns
            if column != x_column
        ]

        if not candidates:
            return None, None

        y_column = candidates[0]

    return x_column, y_column


def _get_group_column(result_data, parameters):
    """分组趋势结果中用于区分折线的分组字段。"""

    group_by = parameters.get("group_by")

    if isinstance(group_by, list):
        group_by = group_by[0] if group_by else None

    df = _find_dataframe(result_data)

    if group_by and df is not None and group_by in df.columns:
        return group_by

    return None


def _prepare_chart_df(df, x_column, y_column, group_column=None):
    """整理绘图数据：数值转换并丢弃空值。"""

    columns = [x_column, y_column]

    if group_column and group_column not in columns:
        columns.append(group_column)

    chart_df = df[columns].copy()

    chart_df[y_column] = pd.to_numeric(
        chart_df[y_column],
        errors="coerce"
    )

    chart_df = chart_df.dropna(
        subset=[x_column, y_column]
    )

    return chart_df


def resolve_chart_option(
    tool_name,
    result_data,
    parameters=None,
    requested=None,
):
    """
    决定最终使用的图表类型，并给出不适合可视化时的降级说明。

    返回 (chart_type, note, chart_df, x_column, y_column)。
    chart_type 为 None 表示不建议画图。
    """

    parameters = parameters or {}

    df = _find_dataframe(result_data)

    if df is None or df.empty:
        return (
            None,
            "当前结果没有可绘制的明细数据，仅展示指标卡片与详细结果。",
            None,
            None,
            None,
        )

    x_column, y_column = _choose_axes(df, tool_name, parameters)

    if x_column is None or y_column is None:
        return (
            None,
            "当前结果缺少适合作图的维度或数值字段，仅展示详细结果。",
            None,
            None,
            None,
        )

    group_column = (
        _get_group_column(result_data, parameters)
        if tool_name == "analyze_trend_by_group"
        else None
    )

    chart_df = _prepare_chart_df(
        df,
        x_column,
        y_column,
        group_column=group_column,
    )

    if chart_df.empty:
        return (
            None,
            "绘图字段中没有可用的非空数值，已跳过图表。",
            None,
            x_column,
            y_column,
        )

    # 明细行数过多时不再画条形图，避免出现无法阅读的密集图形
    if (
        len(chart_df) > 30
        and not (tool_name == "analyze_trend_by_group" and group_column)
    ):
        return (
            None,
            f"共 {len(chart_df)} 行明细，超过图表可读范围，"
            "已跳过图表；建议按月份或类别汇总后再对比。",
            None,
            x_column,
            y_column,
        )

    # 分组趋势以时间轴多系列对比为主
    if tool_name == "analyze_trend_by_group":
        if requested not in (None, "line"):
            return (
                "line",
                "分组趋势结果适合按时间轴对比，已使用多系列折线图。",
                chart_df,
                x_column,
                y_column,
            )

        return "line", None, chart_df, x_column, y_column

    # 用户未指定：保持默认自动匹配
    if requested is None:
        if tool_name == "analyze_trend":
            return "line", None, chart_df, x_column, y_column

        if tool_name in [
            "group_and_aggregate",
            "compare_groups",
            "compare_periods",
            "sort_and_rank",
        ]:
            return "hbar", None, chart_df, x_column, y_column

        return None, None, chart_df, x_column, y_column

    # 用户显式指定图表类型，先检查是否适合当前数据
    if requested == "pie":
        if len(chart_df) > 8:
            return (
                "hbar",
                f"共 {len(chart_df)} 个类别，超过饼图建议的 8 个，"
                "已自动改用水平条形图。",
                chart_df,
                x_column,
                y_column,
            )

        if (
            (chart_df[y_column] < 0).any()
            or chart_df[y_column].sum() <= 0
        ):
            return (
                "hbar",
                "饼图要求数值非负且总和大于 0，已自动改用水平条形图。",
                chart_df,
                x_column,
                y_column,
            )

        return "pie", None, chart_df, x_column, y_column

    if requested == "line":
        date_hint = (
            tool_name == "analyze_trend"
            or "日期" in str(x_column)
            or "时间" in str(x_column)
            or pd.api.types.is_datetime64_any_dtype(chart_df[x_column])
        )

        if not date_hint:
            return (
                "hbar",
                "折线图适合时间或连续趋势，当前横轴是分类字段，"
                "已自动改用水平条形图。",
                chart_df,
                x_column,
                y_column,
            )

        return "line", None, chart_df, x_column, y_column

    if requested == "scatter":
        # 散点图需要两个数值轴，不能沿用分类图表的横轴选择逻辑。
        # 从完整结果中重新挑选两个数值字段；不足两个时降级为水平条形图。
        numeric_columns = df.select_dtypes(
            include="number"
        ).columns.tolist()

        if len(numeric_columns) < 2:
            return (
                "hbar",
                "散点图需要至少两个数值字段，"
                "当前结果仅有一个数值字段，已自动改用水平条形图。",
                chart_df,
                x_column,
                y_column,
            )

        scatter_x, scatter_y = numeric_columns[0], numeric_columns[1]
        scatter_df = df[[scatter_x, scatter_y]].copy()

        for column in (scatter_x, scatter_y):
            scatter_df[column] = pd.to_numeric(
                scatter_df[column],
                errors="coerce",
            )

        scatter_df = scatter_df.dropna(
            subset=[scatter_x, scatter_y]
        )

        if scatter_df.empty:
            return (
                None,
                "散点图所需数值字段没有可用的非空值，已跳过图表。",
                None,
                scatter_x,
                scatter_y,
            )

        if len(scatter_df) > 30:
            return (
                None,
                f"共 {len(scatter_df)} 行明细，超过图表可读范围，"
                "已跳过图表；建议先汇总后再对比。",
                None,
                scatter_x,
                scatter_y,
            )

        return "scatter", None, scatter_df, scatter_x, scatter_y

    if requested in ("bar", "hbar"):
        return requested, None, chart_df, x_column, y_column

    return "hbar", None, chart_df, x_column, y_column


def create_analysis_chart(
    tool_name,
    result_data,
    parameters=None,
    chart_type=None,
):
    """
    根据分析工具类型与用户偏好生成 Plotly 图表。

    返回 Plotly Figure；如果当前结果不适合绘图，则返回 None。
    """

    chart_type, _, chart_df, x_column, y_column = resolve_chart_option(
        tool_name=tool_name,
        result_data=result_data,
        parameters=parameters,
        requested=chart_type,
    )

    if chart_type is None or chart_df is None:
        return None

    group_column = (
        _get_group_column(result_data, parameters)
        if tool_name == "analyze_trend_by_group"
        and chart_type == "line"
        else None
    )

    try:
        if chart_type == "line":
            line_df = chart_df.copy()
            line_df[x_column] = pd.to_datetime(
                line_df[x_column],
                errors="coerce"
            )
            line_df = line_df.dropna(
                subset=[x_column]
            ).sort_values(x_column)

            if line_df.empty:
                return None

            fig = px.line(
                line_df,
                x=x_column,
                y=y_column,
                color=group_column,
                markers=True,
                title="分组趋势变化" if group_column else "数据变化趋势",
                labels={
                    x_column: x_column,
                    y_column: y_column,
                    **(
                        {group_column: group_column}
                        if group_column
                        else {}
                    ),
                },
            )

        elif chart_type == "pie":
            fig = px.pie(
                chart_df,
                names=x_column,
                values=y_column,
                title="数据占比分析",
                hole=0.35,
            )

            fig.update_traces(
                textposition="inside",
                textinfo="percent+label",
            )

        elif chart_type == "bar":
            bar_df = chart_df.sort_values(
                y_column,
                ascending=False
            )

            fig = px.bar(
                bar_df,
                x=x_column,
                y=y_column,
                title="数据对比分析",
                labels={
                    x_column: x_column,
                    y_column: y_column,
                },
                text=y_column,
            )

            fig.update_traces(
                texttemplate="%{text:,.2f}",
                textposition="outside",
                cliponaxis=False,
            )

        elif chart_type == "scatter":
            fig = px.scatter(
                chart_df,
                x=x_column,
                y=y_column,
                title="数据关系分析",
                labels={
                    x_column: x_column,
                    y_column: y_column,
                },
            )

        else:
            # 默认水平条形图
            bar_df = chart_df.sort_values(
                y_column,
                ascending=True
            )

            fig = px.bar(
                bar_df,
                x=y_column,
                y=x_column,
                orientation="h",
                title="数据对比分析",
                labels={
                    x_column: x_column,
                    y_column: y_column,
                },
                text=y_column,
            )

            fig.update_traces(
                texttemplate="%{text:,.2f}",
                textposition="outside",
                cliponaxis=False,
            )

        if tool_name == "compare_periods":
            if chart_type == "hbar":
                fig.update_yaxes(type="category")
            elif chart_type == "bar":
                fig.update_xaxes(type="category")

        fig.update_layout(
            height=420,
            margin=dict(l=20, r=30, t=60, b=30),
            showlegend=bool(group_column),
        )

        return fig

    except Exception:
        logger.exception("生成分析图表失败")
        return None
