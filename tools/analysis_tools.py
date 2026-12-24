
import difflib
import re

import pandas as pd
import numpy as np


# ==============================
# 通用辅助函数
# ==============================

def _check_column(df, column):
    """检查字段是否存在"""
    if column not in df.columns:
        raise ValueError(f"数据中不存在字段：{column}")


def _clean_number(value):
    """将 NumPy 数值转换为 Python 原生数值"""
    if pd.isna(value):
        return None

    if isinstance(value, (np.integer,)):
        return int(value)

    if isinstance(value, (np.floating,)):
        return float(value)

    return value


def _records_to_list(df):
    """将 DataFrame 转换为可序列化的记录"""
    records = df.replace({np.nan: None}).to_dict(orient="records")

    for record in records:
        for key, value in record.items():
            record[key] = _clean_number(value)

    return records


# ==============================
# 1. 指标计算
# ==============================

def calculate_metrics(df, column, metrics=None):
    """
    计算指定字段的统计指标。

    metrics 支持：
    sum, mean, median, max, min, count
    """

    _check_column(df, column)

    if metrics is None:
        metrics = ["sum", "mean", "max", "min"]

    series = pd.to_numeric(df[column], errors="coerce").dropna()

    if series.empty:
        raise ValueError(f"字段「{column}」没有可用于计算的数值")

    available_metrics = {
        "sum": lambda: series.sum(),
        "mean": lambda: series.mean(),
        "median": lambda: series.median(),
        "max": lambda: series.max(),
        "min": lambda: series.min(),
        "count": lambda: series.count(),
    }

    results = {}

    for metric in metrics:
        if metric not in available_metrics:
            raise ValueError(f"不支持的统计指标：{metric}")

        results[metric] = _clean_number(
            available_metrics[metric]()
        )

    return {
        "tool": "calculate_metrics",
        "column": column,
        "valid_count": int(series.count()),
        "results": results
    }


# ==============================
# 2. 分组聚合
# ==============================

def group_and_aggregate(
    df,
    group_by,
    value_column,
    aggregation="sum"
):
    """
    按指定字段分组，并计算聚合指标。

    aggregation 支持：
    sum, mean, count, max, min
    """

    _check_column(df, group_by)
    _check_column(df, value_column)

    allowed = ["sum", "mean", "count", "max", "min"]

    if aggregation not in allowed:
        raise ValueError(f"不支持的聚合方式：{aggregation}")

    working_df = df.copy()

    if aggregation != "count":
        working_df[value_column] = pd.to_numeric(
            working_df[value_column],
            errors="coerce"
        )

    grouped = (
        working_df
        .groupby(group_by, dropna=False)[value_column]
        .agg(aggregation)
        .reset_index()
    )

    grouped = grouped.sort_values(
        value_column,
        ascending=False
    )

    return {
        "tool": "group_and_aggregate",
        "group_by": group_by,
        "value_column": value_column,
        "aggregation": aggregation,
        "results": _records_to_list(grouped)
    }


# ==============================
# 3. 排序与排名
# ==============================

def sort_and_rank(
    df,
    column,
    ascending=False,
    top_n=10
):
    """按照指定字段排序，返回前 N 条记录"""

    _check_column(df, column)

    if not isinstance(top_n, int) or top_n <= 0:
        raise ValueError("top_n 必须是正整数")

    working_df = df.copy()

    numeric_values = pd.to_numeric(
        working_df[column],
        errors="coerce"
    )

    if numeric_values.notna().any():
        working_df[column] = numeric_values

    result = (
        working_df
        .sort_values(
            column,
            ascending=ascending,
            na_position="last"
        )
        .head(top_n)
    )

    return {
        "tool": "sort_and_rank",
        "column": column,
        "ascending": ascending,
        "top_n": top_n,
        "results": _records_to_list(result)
    }


# ==============================
# 4. 条件筛选
# ==============================

def filter_data(
    df,
    column,
    operator,
    value
):
    """
    按照条件筛选数据。

    支持：
    >, >=, <, <=, ==, !=, contains
    """

    _check_column(df, column)

    working_series = df[column]

    if operator in [">", ">=", "<", "<="]:
        series = pd.to_numeric(
            working_series,
            errors="coerce"
        )

        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError("数值比较的条件必须是数字")

        conditions = {
            ">": series > value,
            ">=": series >= value,
            "<": series < value,
            "<=": series <= value
        }

        mask = conditions[operator]

    elif operator == "==":
        mask = working_series.astype(str) == str(value)

    elif operator == "!=":
        mask = working_series.astype(str) != str(value)

    elif operator == "contains":
        mask = working_series.astype(str).str.contains(
            str(value),
            na=False,
            regex=False
        )

    else:
        raise ValueError(f"不支持的筛选操作符：{operator}")

    result = df.loc[mask].copy()

    return {
        "tool": "filter_data",
        "column": column,
        "operator": operator,
        "value": value,
        "matched_count": len(result),
        "results": _records_to_list(result)
    }



# ==============================
# 5. 时间趋势分析
# ==============================

def analyze_trend(
    df,
    date_column,
    value_column,
    frequency="M",
    aggregation="sum"
):
    """
    按时间周期统计指标。

    frequency：
    D = 按天
    W = 按周
    M = 按月
    Q = 按季度
    """

    _check_column(df, date_column)
    _check_column(df, value_column)

    if frequency not in ["D", "W", "M", "Q"]:
        raise ValueError("frequency 仅支持 D、W、M、Q")

    if aggregation not in ["sum", "mean", "count"]:
        raise ValueError("aggregation 仅支持 sum、mean、count")

    # 将用户使用的频率参数转换为 Pandas 推荐的频率
    frequency_map = {
        "D": "D",
        "W": "W",
        "M": "ME",
        "Q": "QE"
    }

    pandas_frequency = frequency_map[frequency]

    working_df = df[[date_column, value_column]].copy()

    working_df[date_column] = pd.to_datetime(
        working_df[date_column],
        errors="coerce"
    )

    if aggregation != "count":
        working_df[value_column] = pd.to_numeric(
            working_df[value_column],
            errors="coerce"
        )

    working_df = working_df.dropna(subset=[date_column])

    if working_df.empty:
        raise ValueError("没有有效的日期数据")

    result = (
        working_df
        .set_index(date_column)
        .resample(pandas_frequency)[value_column]
        .agg(aggregation)
        .reset_index()
    )

    result[date_column] = (
        result[date_column].dt.strftime("%Y-%m-%d")
    )

    return {
        "tool": "analyze_trend",
        "date_column": date_column,
        "value_column": value_column,
        "frequency": frequency,
        "aggregation": aggregation,
        "results": _records_to_list(result)
    }


# ==============================
# 6. 分组对比
# ==============================

def compare_groups(
    df,
    group_by,
    value_column,
    aggregation="mean"
):
    """
    对比不同分组的指标表现。

    aggregation：
    mean, sum, count, median
    """

    _check_column(df, group_by)
    _check_column(df, value_column)

    if aggregation not in ["mean", "sum", "count", "median"]:
        raise ValueError("不支持的分组对比方式")

    working_df = df.copy()

    if aggregation != "count":
        working_df[value_column] = pd.to_numeric(
            working_df[value_column],
            errors="coerce"
        )

    result = (
        working_df
        .groupby(group_by, dropna=False)[value_column]
        .agg(aggregation)
        .reset_index()
    )

    result = result.sort_values(
        value_column,
        ascending=False
    )

    return {
        "tool": "compare_groups",
        "group_by": group_by,
        "value_column": value_column,
        "aggregation": aggregation,
        "results": _records_to_list(result)
    }


# ==============================
# 7. 分组时间趋势分析
# ==============================

# 常见口语类别词到字段实际取值的同义映射
CATEGORY_SYNONYMS = {
    "美妆": ["美妆个护"],
    "化妆": ["美妆个护"],
    "个护": ["美妆个护"],
    "护肤": ["美妆个护"],
    "家具": ["家居用品"],
    "家居": ["家居用品"],
    "家纺": ["家居用品"],
    "日用": ["家居用品"],
    "数码": ["电子产品"],
    "电子": ["电子产品"],
    "3c": ["电子产品"],
    "食品": ["食品饮料"],
    "饮料": ["食品饮料"],
    "服饰": ["服装鞋帽"],
    "服装": ["服装鞋帽"],
    "鞋帽": ["服装鞋帽"],
}


def _resolve_categories(series, categories):
    """
    将用户口中的类别词映射到数据中真实存在的类别值。

    匹配顺序：精确匹配 → 子串包含 → 同义词映射 → 近似匹配。
    返回 (matched_values, category_mapping, unmatched_terms, all_values)。
    """

    all_values = [
        str(value).strip()
        for value in series.dropna().unique()
        if str(value).strip()
    ]

    if categories is None:
        return (
            all_values,
            {},
            [],
            all_values,
        )

    if isinstance(categories, str):
        terms = [categories]
    else:
        terms = [str(term).strip() for term in categories if str(term).strip()]

    if not terms:
        return (
            all_values,
            {},
            [],
            all_values,
        )

    mapping = {}
    matched_set = set()

    for term in terms:
        lowered = term.lower()

        hits = [
            value for value in all_values
            if value.lower() == lowered
        ]

        if not hits:
            hits = [
                value for value in all_values
                if lowered in value.lower() or value.lower() in lowered
            ]

        if not hits:
            synonyms = CATEGORY_SYNONYMS.get(lowered, [])
            for synonym in synonyms:
                syn_lowered = synonym.lower()
                hits.extend(
                    value for value in all_values
                    if syn_lowered in value.lower()
                    or value.lower() in syn_lowered
                )
            hits = list(dict.fromkeys(hits))

        if not hits:
            close = difflib.get_close_matches(
                lowered,
                [value.lower() for value in all_values],
                n=1,
                cutoff=0.6,
            )
            if close:
                hits = [
                    value for value in all_values
                    if value.lower() == close[0]
                ]

        mapping[term] = hits
        matched_set.update(hits)

    matched_values = [
        value for value in all_values
        if value in matched_set
    ]
    unmatched_terms = [
        term for term, hits in mapping.items()
        if not hits
    ]

    return (
        matched_values,
        mapping,
        unmatched_terms,
        all_values,
    )


def analyze_trend_by_group(
    df,
    date_column,
    group_by,
    value_column,
    frequency="M",
    aggregation="sum",
    categories=None,
):
    """
    按时间周期 + 分组字段交叉统计数值指标。

    例如：对比美妆个护和家居用品的按月销售额变化。

    frequency：
    D = 按天，W = 按周，M = 按月，Q = 按季度
    aggregation：
    sum, mean, count

    categories 为可选的用户口语类别词（字符串或列表），
    后端会映射到字段中的真实取值，并在结果中说明映射口径。
    """

    _check_column(df, date_column)
    _check_column(df, group_by)
    _check_column(df, value_column)

    if frequency not in ["D", "W", "M", "Q"]:
        raise ValueError("frequency 仅支持 D、W、M、Q")

    if aggregation not in ["sum", "mean", "count"]:
        raise ValueError("aggregation 仅支持 sum、mean、count")

    frequency_map = {
        "D": "D",
        "W": "W",
        "M": "ME",
        "Q": "QE",
    }

    working_df = df[[date_column, group_by, value_column]].copy()
    working_df[date_column] = pd.to_datetime(
        working_df[date_column],
        errors="coerce",
    )

    if aggregation != "count":
        working_df[value_column] = pd.to_numeric(
            working_df[value_column],
            errors="coerce",
        )

    working_df = working_df.dropna(subset=[date_column])

    if working_df.empty:
        raise ValueError("没有有效的日期数据")

    (
        matched_values,
        category_mapping,
        unmatched_terms,
        all_values,
    ) = _resolve_categories(working_df[group_by], categories)

    if categories is not None and not matched_values:
        available = "、".join(all_values[:20])
        raise ValueError(
            f"无法匹配到类别「{', '.join(unmatched_terms)}」。"
            f"字段「{group_by}」的可用取值：{available}"
        )

    if matched_values:
        working_df = working_df[
            working_df[group_by].astype(str).str.strip().isin(matched_values)
        ]

        if working_df.empty:
            raise ValueError(
                f"类别「{', '.join(matched_values)}」没有可用的日期记录"
            )

    valid_count = (
        int(len(working_df))
        if aggregation == "count"
        else int(working_df[value_column].notna().sum())
    )

    grouped = (
        working_df
        .groupby(
            [
                pd.Grouper(
                    key=date_column,
                    freq=frequency_map[frequency],
                ),
                group_by,
            ],
            dropna=False,
        )[value_column]
        .agg(aggregation)
        .reset_index()
    )

    grouped = grouped.sort_values(
        [date_column, group_by]
    )

    grouped[date_column] = (
        grouped[date_column].dt.strftime("%Y-%m-%d")
    )

    return {
        "tool": "analyze_trend_by_group",
        "date_column": date_column,
        "group_by": group_by,
        "value_column": value_column,
        "frequency": frequency,
        "aggregation": aggregation,
        "categories": categories,
        "matched_categories": matched_values,
        "category_mapping": category_mapping,
        "unmatched_categories": unmatched_terms,
        "available_categories": all_values,
        "valid_count": valid_count,
        "results": _records_to_list(grouped),
    }


# ==============================
# 8. 指定月份 / 年份对比
# ==============================

_CN_MONTHS = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
    "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12,
}


def _parse_period(term, available_years):
    """将「三月」「3月」「2026-08」「2026」等解析为 YYYY-MM 或 YYYY。"""

    text = str(term).strip().lower()

    if not text:
        return None

    # YYYY-MM / YYYY年M月 / YYYY/M
    match = re.match(
        r"^(\d{4})\s*[-/年.]\s*(\d{1,2})\s*月?$",
        text,
    )
    if match:
        year, month = int(match.group(1)), int(match.group(2))
        if 1 <= month <= 12:
            return f"{year:04d}-{month:02d}"
        return None

    # YYYY 年
    match = re.match(r"^(\d{4})\s*年?$", text)
    if match:
        return match.group(1)

    # M月 / 中文月（无年份时使用数据中的年份）
    month = None

    match = re.match(r"^(\d{1,2})\s*月?$", text)
    if match:
        candidate = int(match.group(1))
        if 1 <= candidate <= 12:
            month = candidate

    if month is None:
        cn = text.rstrip("月")
        month = _CN_MONTHS.get(cn)

    if month is not None and available_years:
        return f"{available_years[0]:04d}-{month:02d}"

    return None


def compare_periods(
    df,
    date_column,
    value_column,
    periods,
    aggregation="sum",
):
    """
    对比指定月份或年份的数值指标。

    periods 支持「三月」「3月」「2026-03」「2026年8月」「2026」等表达，
    未指定年份时默认使用数据中首次出现的年份。
    """

    _check_column(df, date_column)
    _check_column(df, value_column)

    if aggregation not in ["sum", "mean", "count", "max", "min"]:
        raise ValueError("不支持的聚合方式")

    if isinstance(periods, str):
        terms = [periods]
    elif isinstance(periods, (list, tuple)):
        terms = [str(term).strip() for term in periods if str(term).strip()]
    else:
        raise ValueError("periods 必须是字符串或字符串列表")

    if not terms:
        raise ValueError("请至少指定一个要对比的月份或年份")

    working_df = df[[date_column, value_column]].copy()
    working_df[date_column] = pd.to_datetime(
        working_df[date_column],
        errors="coerce",
    )

    if aggregation != "count":
        working_df[value_column] = pd.to_numeric(
            working_df[value_column],
            errors="coerce",
        )

    working_df = working_df.dropna(subset=[date_column])

    if working_df.empty:
        raise ValueError("没有有效的日期数据")

    available_years = sorted(
        working_df[date_column].dt.year.dropna().unique().tolist()
    )

    parsed = [
        (term, _parse_period(term, available_years))
        for term in terms
    ]

    period_mapping = {
        term: key for term, key in parsed if key
    }
    unmatched_periods = [
        term for term, key in parsed if not key
    ]
    period_keys = list(dict.fromkeys(
        key for _, key in parsed if key
    ))

    if not period_keys:
        raise ValueError(
            f"无法识别时间范围「{', '.join(terms)}」。"
            "请改用「3月」「8月」「2026-03」或「2026」这类表达。"
        )

    is_year = all(len(key) == 4 for key in period_keys)
    period_label = "年份" if is_year else "月份"
    period_series = working_df[date_column].dt.strftime(
        "%Y" if is_year else "%Y-%m"
    )

    filtered = working_df[period_series.isin(period_keys)]

    if filtered.empty:
        raise ValueError(
            f"数据中不存在「{', '.join(period_keys)}」的记录。"
            f"可用年份：{', '.join(str(y) for y in available_years)}"
        )

    valid_count = (
        int(len(filtered))
        if aggregation == "count"
        else int(filtered[value_column].notna().sum())
    )

    grouped = (
        filtered
        .assign(**{period_label: period_series[filtered.index]})
        .groupby(period_label, dropna=False)[value_column]
        .agg(aggregation)
        .reset_index()
    )

    # 按用户提问顺序排列，便于逐项对比
    order = {key: index for index, key in enumerate(period_keys)}
    grouped["_order"] = grouped[period_label].map(order)
    grouped = grouped.sort_values("_order").drop(columns=["_order"])

    return {
        "tool": "compare_periods",
        "date_column": date_column,
        "value_column": value_column,
        "aggregation": aggregation,
        "periods": periods,
        "period_label": period_label,
        "period_mapping": period_mapping,
        "unmatched_periods": unmatched_periods,
        "valid_count": valid_count,
        "results": _records_to_list(grouped),
    }
