
import pandas as pd
import re


def trim_text_columns(df, columns=None):
    """去除文本字段首尾空格。"""

    cleaned_df = df.copy(deep=True)
    logs = []

    if columns is None:
        columns = cleaned_df.select_dtypes(
            include=["object", "string"]
        ).columns.tolist()

    for column in columns:
        if column not in cleaned_df.columns:
            continue

        before = cleaned_df[column].copy()

        mask = before.apply(
            lambda value: isinstance(value, str)
            and value != value.strip()
        )

        changed_count = int(mask.sum())

        if changed_count > 0:
            cleaned_df[column] = before.apply(
                lambda value: value.strip()
                if isinstance(value, str)
                else value
            )

            logs.append({
                "operation": "文本标准化",
                "column": column,
                "changed_rows": changed_count,
                "description": (
                    f"去除了字段「{column}」中 "
                    f"{changed_count} 条记录的首尾空格。"
                )
            })

    return cleaned_df, logs


def remove_exact_duplicates(df):
    """删除完全重复的记录，保留首次出现的记录。"""

    cleaned_df = df.copy(deep=True)

    duplicate_mask = cleaned_df.duplicated(
        keep="first"
    )

    removed_count = int(duplicate_mask.sum())

    if removed_count > 0:
        cleaned_df = cleaned_df.loc[
            ~duplicate_mask
        ].copy()

    logs = []

    if removed_count > 0:
        logs.append({
            "operation": "删除完全重复记录",
            "column": "全部字段",
            "changed_rows": removed_count,
            "description": (
                f"删除了 {removed_count} 条完全重复记录，"
                "保留每组记录中的第一条。"
            )
        })

    return cleaned_df, logs


def clean_city_names(df):
    """只清洗城市字段的首尾空格。"""

    if "城市" not in df.columns:
        return df.copy(deep=True), []

    return trim_text_columns(
        df,
        columns=["城市"]
    )



def preview_date_conversion(df, column):
    """预览日期转换，支持常见中文日期格式。"""

    if column not in df.columns:
        return {
            "valid": False,
            "message": "字段不存在。",
            "converted": None,
            "changed_count": 0,
            "invalid_count": 0,
            "invalid_values": []
        }

    series = df[column]
    non_null = series.notna()

    if not non_null.any():
        return {
            "valid": False,
            "message": "该字段没有非空数据。",
            "converted": None,
            "changed_count": 0,
            "invalid_count": 0,
            "invalid_values": []
        }

    def parse_date(value):
        if pd.isna(value):
            return pd.NaT

        # 已经是日期类型
        if isinstance(value, (pd.Timestamp,)):
            return value

        text = str(value).strip()

        # 中文日期：2026年9月5日
        text = (
            text.replace("年", "-")
                .replace("月", "-")
                .replace("日", "")
        )

        # 处理斜杠、点号等常见分隔符
        text = text.replace("/", "-").replace(".", "-")

        try:
            return pd.to_datetime(
                text,
                format="mixed",
                errors="coerce"
            )
        except Exception:
            return pd.to_datetime(
                text,
                errors="coerce"
            )

    parsed = series.apply(parse_date)

    invalid_mask = non_null & parsed.isna()

    invalid_values = series.loc[
        invalid_mask
    ].astype(str).tolist()

    invalid_count = len(invalid_values)

    if invalid_count > 0:
        return {
            "valid": False,
            "message": (
                f"有 {invalid_count} 条非空数据无法识别为日期，"
                "为避免信息丢失，本次不转换整列。"
            ),
            "converted": parsed,
            "changed_count": 0,
            "invalid_count": invalid_count,
            "invalid_values": invalid_values
        }

    changed_count = int(
        (
            series.astype(str).str.strip()
            != parsed.astype(str)
        ).sum()
    )

    return {
        "valid": True,
        "message": "日期格式检查通过，可以转换。",
        "converted": parsed,
        "changed_count": changed_count,
        "invalid_count": 0,
        "invalid_values": []
    }


def convert_date_column(df, column):
    """执行日期列转换。"""

    preview = preview_date_conversion(df, column)

    if not preview["valid"]:
        return df.copy(deep=True), []

    cleaned_df = df.copy(deep=True)
    cleaned_df[column] = preview["converted"]

    logs = [{
        "operation": "日期格式标准化",
        "column": column,
        "changed_rows": preview["changed_count"],
        "description": (
            f"将字段「{column}」转换为日期类型，"
            f"涉及 {preview['changed_count']} 条记录。"
        )
    }]

    return cleaned_df, logs



def preview_numeric_conversion(df, column):
    """预览数值文本转换，不允许静默丢失无法解析的数据。"""

    if column not in df.columns:
        return {
            "valid": False,
            "message": "字段不存在。",
            "converted": None,
            "changed_count": 0,
            "invalid_count": 0
        }

    series = df[column]
    non_null = series.notna()

    if not non_null.any():
        return {
            "valid": False,
            "message": "该字段没有非空数据。",
            "converted": None,
            "changed_count": 0,
            "invalid_count": 0
        }

    def parse_value(value):
        if pd.isna(value):
            return pd.NA

        if isinstance(value, str):
            value = value.strip().replace(",", "")

            if value == "":
                return pd.NA

        try:
            return float(value)
        except (ValueError, TypeError):
            return pd.NA

    converted = series.apply(parse_value)

    invalid_mask = non_null & converted.isna()
    invalid_count = int(invalid_mask.sum())

    if invalid_count > 0:
        return {
            "valid": False,
            "message": (
                f"有 {invalid_count} 条非空数据无法转换为数字，"
                "为避免信息丢失，本次不转换整列。"
            ),
            "converted": converted,
            "changed_count": 0,
            "invalid_count": invalid_count
        }

    changed_count = int(
        (
            series.astype(str).str.strip()
            != converted.astype(str)
        ).sum()
    )

    return {
        "valid": True,
        "message": "数值格式检查通过，可以转换。",
        "converted": converted,
        "changed_count": changed_count,
        "invalid_count": 0
    }


def convert_numeric_column(df, column):
    """执行数值文本转换。"""

    preview = preview_numeric_conversion(df, column)

    if not preview["valid"]:
        return df.copy(deep=True), []

    cleaned_df = df.copy(deep=True)
    cleaned_df[column] = pd.to_numeric(
        preview["converted"],
        errors="raise"
    )

    logs = [{
        "operation": "数值文本转换",
        "column": column,
        "changed_rows": preview["changed_count"],
        "description": (
            f"将字段「{column}」转换为数值类型，"
            f"涉及 {preview['changed_count']} 条记录。"
        )
    }]

    return cleaned_df, logs


def get_cleaning_summary(original_df, cleaned_df):
    """生成清洗前后对比信息。"""

    return {
        "original_rows": len(original_df),
        "cleaned_rows": len(cleaned_df),
        "removed_rows": len(original_df) - len(cleaned_df),
        "original_columns": len(original_df.columns),
        "cleaned_columns": len(cleaned_df.columns),
        "original_missing": int(
            original_df.isna().sum().sum()
        ),
        "cleaned_missing": int(
            cleaned_df.isna().sum().sum()
        ),
        "original_duplicates": int(
            original_df.duplicated().sum()
        ),
        "cleaned_duplicates": int(
            cleaned_df.duplicated().sum()
        )
    }

def preview_missing_values(df, column):
    """统计指定字段的缺失值，并生成可选处理策略。"""

    if column not in df.columns:
        return {
            "valid": False,
            "message": "字段不存在。",
            "missing_count": 0,
            "strategy_options": []
        }

    missing_count = int(df[column].isna().sum())

    if missing_count == 0:
        return {
            "valid": False,
            "message": "该字段没有缺失值。",
            "missing_count": 0,
            "strategy_options": []
        }

    if pd.api.types.is_numeric_dtype(df[column]):
        strategies = [
            "填充指定值",
            "填充均值",
            "填充中位数"
        ]
    else:
        strategies = [
            "填充指定值",
            "填充众数"
        ]

    return {
        "valid": True,
        "message": f"发现 {missing_count} 个缺失值。",
        "missing_count": missing_count,
        "strategy_options": strategies
    }


def apply_missing_value_strategy(
    df,
    column,
    strategy,
    custom_value=None
):
    """执行用户确认的缺失值填充。"""

    if column not in df.columns:
        return df.copy(deep=True), [], "字段不存在。"

    cleaned_df = df.copy(deep=True)

    missing_count = int(cleaned_df[column].isna().sum())

    if missing_count == 0:
        return cleaned_df, [], "该字段没有缺失值，无需处理。"

    if strategy == "填充指定值":

        if custom_value is None or str(custom_value).strip() == "":
            return cleaned_df, [], "请先输入指定填充值。"

        value = custom_value

        if pd.api.types.is_numeric_dtype(cleaned_df[column]):
            try:
                value = float(custom_value)
            except (ValueError, TypeError):
                return cleaned_df, [], "数值字段必须填写有效数字。"

    elif strategy == "填充均值":

        if not pd.api.types.is_numeric_dtype(cleaned_df[column]):
            return cleaned_df, [], "均值填充只适用于数值字段。"

        value = cleaned_df[column].mean()

        if pd.isna(value):
            return cleaned_df, [], "该字段无法计算均值。"

    elif strategy == "填充中位数":

        if not pd.api.types.is_numeric_dtype(cleaned_df[column]):
            return cleaned_df, [], "中位数填充只适用于数值字段。"

        value = cleaned_df[column].median()

        if pd.isna(value):
            return cleaned_df, [], "该字段无法计算中位数。"

    elif strategy == "填充众数":

        modes = cleaned_df[column].mode(dropna=True)

        if modes.empty:
            return cleaned_df, [], "该字段没有可用于计算众数的数据。"

        value = modes.iloc[0]

    else:
        return cleaned_df, [], "不支持的清洗策略。"

    cleaned_df[column] = cleaned_df[column].fillna(value)

    logs = [{
        "operation": strategy,
        "column": column,
        "changed_rows": missing_count,
        "description": (
            f"对字段「{column}」的 {missing_count} 个缺失值"
            f"执行{strategy}，填充值为：{value}。"
        )
    }]

    return cleaned_df, logs, "缺失值处理完成。"


def get_cleaning_impact(before_df, after_df, column="销售额"):
    """记录一次清洗操作前后数据规模及指定数值字段的指标变化。

    指标仅用于展示清洗影响，不代表经过业务口径筛选的营业收入。
    """

    def snapshot(df):
        result = {
            "row_count": int(len(df)),
            "missing_cells": int(df.isna().sum().sum()),
        }

        if column not in df.columns:
            result["column_exists"] = False
            return result

        values = df[column]
        if not pd.api.types.is_numeric_dtype(values):
            values = values.astype("string").str.replace(",", "", regex=False)
            values = pd.to_numeric(values, errors="coerce")
        else:
            values = pd.to_numeric(values, errors="coerce")

        valid = values.dropna()
        result.update({
            "column_exists": True,
            "column": column,
            "valid_count": int(valid.count()),
            "missing_count": int(values.isna().sum()),
            "sum": float(valid.sum()) if not valid.empty else None,
            "mean": float(valid.mean()) if not valid.empty else None,
            "max": float(valid.max()) if not valid.empty else None,
        })
        return result

    return {
        "column": column,
        "before": snapshot(before_df),
        "after": snapshot(after_df),
    }
