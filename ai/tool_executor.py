from tools.analysis_tools import (
    calculate_metrics,
    group_and_aggregate,
    sort_and_rank,
    filter_data,
    analyze_trend,
    compare_groups,
    analyze_trend_by_group,
    compare_periods,
)


# 工具名称与实际 Python 函数的映射
TOOL_REGISTRY = {
    "calculate_metrics": calculate_metrics,
    "group_and_aggregate": group_and_aggregate,
    "sort_and_rank": sort_and_rank,
    "filter_data": filter_data,
    "analyze_trend": analyze_trend,
    "compare_groups": compare_groups,
    "analyze_trend_by_group": analyze_trend_by_group,
    "compare_periods": compare_periods,
}


def _get_used_columns(parameters, df_columns):
    """从工具参数中提取实际引用的数据字段。"""

    used = []

    # 固定顺序，保证 data_scope.used_columns 输出可复现
    field_parameter_names = (
        "column",
        "group_by",
        "value_column",
        "date_column",
    )

    for key in field_parameter_names:
        value = parameters.get(key)

        candidates = (
            value if isinstance(value, (list, tuple))
            else [value]
        )

        for candidate in candidates:
            if (
                isinstance(candidate, str)
                and candidate in df_columns
                and candidate not in used
            ):
                used.append(candidate)

    return used


def _build_data_scope(df, parameters):
    """记录本次任务的数据范围，不传递原始行数据。"""

    used_columns = _get_used_columns(
        parameters,
        df.columns
    )

    missing_by_used_column = {
        str(column): int(df[column].isna().sum())
        for column in used_columns
    }

    return {
        "dataset_row_count": int(len(df)),
        "dataset_column_count": int(len(df.columns)),
        "used_columns": used_columns,
        "missing_by_used_column": missing_by_used_column,
        "note": (
            "数据集行数不等于本次工具实际参与计算的有效记录数。"
            "有效记录数必须以具体工具返回的计算结果为准。"
        ),
    }


def execute_analysis(df, intent):
    """
    根据 Intent Parser 返回的结构化任务，
    调用对应的 Pandas 分析工具。

    参数：
        df: 当前用于分析的 DataFrame
        intent: 意图解析结果

    返回：
        工具执行结果及数据范围信息
    """

    if df is None or df.empty:
        raise ValueError("当前没有可供分析的数据")

    if not isinstance(intent, dict):
        raise ValueError("分析任务格式不正确")

    # 如果模型认为需要进一步澄清，则不执行
    if intent.get("needs_clarification") is True:
        return {
            "success": False,
            "status": "needs_clarification",
            "message": intent.get(
                "reason",
                "需要进一步确认分析需求"
            ),
        }

    tool_name = intent.get("tool")
    parameters = intent.get("parameters")

    # 检查工具是否存在
    if tool_name not in TOOL_REGISTRY:
        raise ValueError(
            f"不支持的分析工具：{tool_name}"
        )

    if not isinstance(parameters, dict):
        raise ValueError("分析参数格式不正确")

    # 获取对应的 Python 函数
    tool_function = TOOL_REGISTRY[tool_name]

    try:
        # 执行 Pandas 分析
        result = tool_function(
            df=df,
            **parameters
        )

        # 记录本次分析的数据范围
        data_scope = _build_data_scope(
            df,
            parameters
        )

        return {
            "success": True,
            "status": "completed",
            "tool": tool_name,
            "parameters": parameters,
            "data_scope": data_scope,
            "result": result,
        }

    except Exception as e:
        raise RuntimeError(
            f"分析工具 {tool_name} 执行失败：{str(e)}"
        ) from e