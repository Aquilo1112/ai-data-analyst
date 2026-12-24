
import pandas as pd
import numpy as np


# ==============================
# 数据质量检测规则
# ==============================

NUMERIC_COLUMNS = [
    "销售数量",
    "商品单价",
    "销售额",
    "折扣金额",
    "实付金额",
    "退款金额",
]

VALID_ORDER_STATUS = {
    "已完成",
    "已取消",
    "退款中",
    "部分退款",
}


def excel_rows(df, mask):
    """将 DataFrame 行索引转换成 Excel 行号（第 1 行为表头）"""
    return [int(index) + 2 for index in df.index[mask]]


def to_numeric_series(series):
    """将数值字段安全转换为数字，兼容千分位逗号"""
    cleaned = series.astype("string").str.replace(",", "", regex=False)
    return pd.to_numeric(cleaned, errors="coerce")


def add_issue(
    issues,
    category,
    name,
    rows,
    description,
    suggestion,
    severity="warning"
):
    """统一记录检测结果"""
    if not rows:
        return

    issues.append({
        "category": category,
        "name": name,
        "count": len(rows),
        "rows": rows,
        "description": description,
        "suggestion": suggestion,
        "severity": severity,
    })


# ==============================
# 1. 缺失值检测
# ==============================

def check_missing_values(df, issues):

    for column in df.columns:

        mask = df[column].isna()

        rows = excel_rows(df, mask)

        add_issue(
            issues,
            "缺失值",
            f"{column}存在缺失",
            rows,
            f"字段「{column}」存在空值，可能影响统计和分析。",
            "根据业务规则回填；无法可靠还原时保留缺失，并在分析中明确说明。",
            "warning"
        )


# ==============================
# 2. 重复数据检测
# ==============================

def check_duplicates(df, issues):

    # 完全重复记录
    exact_mask = df.duplicated(keep="first")

    exact_rows = excel_rows(df, exact_mask)

    add_issue(
        issues,
        "重复数据",
        "完全重复记录",
        exact_rows,
        "发现所有字段完全相同的重复记录。",
        "建议保留首次出现的记录，删除后续完全重复行。",
        "warning"
    )

    # 疑似重复订单
    if "订单ID" in df.columns:

        # 先排除完全重复行，再识别订单 ID 重复
        unique_df = df.loc[~exact_mask]

        duplicate_id_mask = unique_df["订单ID"].notna() & (
            unique_df["订单ID"].duplicated(keep="first")
        )

        duplicate_rows = excel_rows(
            unique_df,
            duplicate_id_mask
        )

        add_issue(
            issues,
            "重复数据",
            "疑似重复订单ID",
            duplicate_rows,
            "不同记录使用了相同订单ID，但其他字段可能存在差异。",
            "按订单ID查看所有相关记录，比较日期、商品、数量、金额和状态后再决定合并或保留。",
            "danger"
        )


# ==============================
# 3. 数值异常检测
# ==============================

def check_numeric_anomalies(df, issues):

    numeric_data = {}

    for column in NUMERIC_COLUMNS:

        if column in df.columns:
            numeric_data[column] = to_numeric_series(df[column])

    # 销售数量小于或等于 0
    if "销售数量" in numeric_data:

        mask = numeric_data["销售数量"].le(0)

        rows = excel_rows(df, mask.fillna(False))

        add_issue(
            issues,
            "异常数值",
            "销售数量小于或等于0",
            rows,
            "正常销售订单的销售数量通常应为正整数。",
            "检查订单状态、退货和冲销情况，不要未经核实直接删除。",
            "danger"
        )

    # 商品单价异常：与同一商品ID的中位数比较
    if "商品单价" in numeric_data and "商品ID" in df.columns:

        temp = pd.DataFrame({
            "商品ID": df["商品ID"],
            "商品单价": numeric_data["商品单价"]
        }, index=df.index)

        product_median = temp.groupby("商品ID")[
            "商品单价"
        ].transform("median")

        high_mask = (
            numeric_data["商品单价"] > product_median * 3
        )

        low_mask = (
            numeric_data["商品单价"] < product_median * 0.25
        )

        high_rows = excel_rows(
            df,
            high_mask.fillna(False)
        )

        low_rows = excel_rows(
            df,
            low_mask.fillna(False)
        )

        add_issue(
            issues,
            "异常数值",
            "商品单价疑似异常偏高",
            high_rows,
            "该商品单价明显高于同一商品ID的常见价格。",
            "与商品标准价目表核对后再修正，不要仅凭统计异常自动改价。",
            "danger"
        )

        add_issue(
            issues,
            "异常数值",
            "商品单价疑似异常偏低",
            low_rows,
            "该商品单价明显低于同一商品ID的常见价格。",
            "检查是否存在录入错误、促销或特殊定价。",
            "danger"
        )

    # 折扣金额超过销售额
    if "折扣金额" in numeric_data and "销售额" in numeric_data:

        mask = (
            numeric_data["折扣金额"]
            > numeric_data["销售额"]
        )

        rows = excel_rows(df, mask.fillna(False))

        add_issue(
            issues,
            "异常数值",
            "折扣金额大于销售额",
            rows,
            "折扣金额超过了商品销售金额。",
            "检查优惠规则和金额录入，修正前需要业务确认。",
            "danger"
        )

    # 退款金额超过实付金额
    if "退款金额" in numeric_data and "实付金额" in numeric_data:

        mask = (
            numeric_data["退款金额"]
            > numeric_data["实付金额"]
        )

        rows = excel_rows(df, mask.fillna(False))

        add_issue(
            issues,
            "异常数值",
            "退款金额大于实付金额",
            rows,
            "退款金额超过了订单实际支付金额。",
            "核对退款记录和支付流水，不要直接自动封顶。",
            "danger"
        )


# ==============================
# 4. 格式问题检测
# ==============================

def check_format_issues(df, issues):

    # 日期格式不统一
    if "订单日期" in df.columns:

        date_mask = df["订单日期"].apply(
            lambda value: isinstance(value, str)
            and value.strip() != ""
        )

        rows = excel_rows(df, date_mask)

        add_issue(
            issues,
            "格式问题",
            "订单日期以文本形式保存",
            rows,
            "部分订单日期以文本形式保存，可能无法直接进行时间序列分析。",
            "先统一解析日期格式，并对无法识别的日期保留异常标记。",
            "warning"
        )

    # 城市名称前后空格
    if "城市" in df.columns:

        city_mask = df["城市"].apply(
            lambda value: isinstance(value, str)
            and value != value.strip()
        )

        rows = excel_rows(df, city_mask)

        add_issue(
            issues,
            "格式问题",
            "城市名称存在前后空格",
            rows,
            "城市名称包含多余空格，可能导致同一城市被识别为不同类别。",
            "去除字符串首尾空格，再进行城市分组统计。",
            "warning"
        )

    # 订单状态不统一
    if "订单状态" in df.columns:

        def invalid_status(value):

            if not isinstance(value, str):
                return False

            cleaned = value.strip()

            return (
                value != cleaned
                or cleaned not in VALID_ORDER_STATUS
            )

        status_mask = df["订单状态"].apply(invalid_status)

        rows = excel_rows(df, status_mask)

        add_issue(
            issues,
            "格式问题",
            "订单状态表达不统一",
            rows,
            "订单状态存在空格、英文或其他非标准表达。",
            "建立状态映射字典，将状态统一映射到标准业务分类；无法确认的状态交由用户核实。",
            "warning"
        )

    # 数值字段以文本形式保存
    for column in NUMERIC_COLUMNS:

        if column not in df.columns:
            continue

        text_mask = df[column].apply(
            lambda value: (
                isinstance(value, str)
                and value.strip() != ""
                and pd.notna(
                    pd.to_numeric(
                        value.replace(",", ""),
                        errors="coerce"
                    )
                )
            )
        )

        rows = excel_rows(df, text_mask)

        add_issue(
            issues,
            "格式问题",
            f"{column}以文本形式保存",
            rows,
            f"字段「{column}」中存在可转换为数字的文本值。",
            "去除千分位分隔符并转换为数值类型，转换前保留原始数据。",
            "warning"
        )


# ==============================
# 5. 业务逻辑检测
# ==============================

def check_business_rules(df, issues):

    numeric_data = {
        column: to_numeric_series(df[column])
        for column in NUMERIC_COLUMNS
        if column in df.columns
    }

    # 销售额是否等于数量 × 单价
    required = ["销售数量", "商品单价", "销售额"]

    if all(column in numeric_data for column in required):

        expected_sales = (
            numeric_data["销售数量"]
            * numeric_data["商品单价"]
        )

        actual_sales = numeric_data["销售额"]

        mask = (
            actual_sales.notna()
            & expected_sales.notna()
            & ~np.isclose(
                actual_sales,
                expected_sales,
                rtol=0,
                atol=0.01
            )
        )

        rows = excel_rows(df, mask)

        add_issue(
            issues,
            "业务逻辑",
            "销售额与数量乘单价不一致",
            rows,
            "销售额与销售数量乘商品单价的结果不一致。",
            "核对订单明细、商品单价和销售数量；如果存在特殊计价规则，应以业务口径为准。",
            "danger"
        )

    # 实付金额是否等于销售额减折扣
    required = ["销售额", "折扣金额", "实付金额"]

    if all(column in numeric_data for column in required):

        expected_paid = (
            numeric_data["销售额"]
            - numeric_data["折扣金额"]
        )

        actual_paid = numeric_data["实付金额"]

        mask = (
            actual_paid.notna()
            & expected_paid.notna()
            & ~np.isclose(
                actual_paid,
                expected_paid,
                rtol=0,
                atol=0.01
            )
        )

        rows = excel_rows(df, mask)

        add_issue(
            issues,
            "业务逻辑",
            "实付金额与销售额减折扣不一致",
            rows,
            "实付金额与销售额减去折扣金额的结果不一致。",
            "检查优惠、支付和退款口径，确认后再修正。",
            "danger"
        )

    # 已取消订单仍有实付金额
    if "订单状态" in df.columns and "实付金额" in numeric_data:

        status = df["订单状态"].astype("string").str.strip()

        mask = (
            status.isin(["已取消", "cancelled"])
            & numeric_data["实付金额"].gt(0)
        )

        rows = excel_rows(df, mask.fillna(False))

        add_issue(
            issues,
            "业务逻辑",
            "已取消订单仍有实付金额",
            rows,
            "订单状态为已取消，但实付金额大于0。",
            "核实是否已退款、订单状态是否更新，不能直接将实付金额改为0。",
            "danger"
        )

    # 已完成订单仍有退款金额
    if (
        "订单状态" in df.columns
        and "退款金额" in numeric_data
    ):

        status = df["订单状态"].astype("string").str.strip()

        mask = (
            status.eq("已完成")
            & numeric_data["退款金额"].gt(0)
        )

        rows = excel_rows(df, mask.fillna(False))

        add_issue(
            issues,
            "业务逻辑",
            "已完成订单存在退款金额",
            rows,
            "订单状态为已完成，但退款金额大于0。",
            "核对退款记录和订单状态，确认是否属于部分退款或状态未更新。",
            "warning"
        )


# ==============================
# 6. 统一检测入口
# ==============================

def detect_data_quality(df):

    issues = []

    if df is None or df.empty:
        return {
            "issues": [],
            "issue_count": 0,
            "affected_rows": 0,
            "category_summary": {}
        }

    check_missing_values(df, issues)
    check_duplicates(df, issues)
    check_numeric_anomalies(df, issues)
    check_format_issues(df, issues)
    check_business_rules(df, issues)

    # 按问题类别统计
    category_summary = {}

    for issue in issues:

        category = issue["category"]

        category_summary[category] = (
            category_summary.get(category, 0)
            + issue["count"]
        )

    # 统计至少被一个规则命中的不同数据行
    affected_rows = set()

    for issue in issues:
        affected_rows.update(issue["rows"])

    return {
        "issues": issues,
        "issue_count": sum(
            issue["count"] for issue in issues
        ),
        "affected_rows": len(affected_rows),
        "category_summary": category_summary
    }
