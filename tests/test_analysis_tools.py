
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from tools.analysis_tools import (
    calculate_metrics,
    group_and_aggregate,
    sort_and_rank,
    filter_data,
    analyze_trend,
    compare_groups
)


# 读取测试数据
df = pd.read_excel(
    PROJECT_ROOT / "data" / "sample_data.xlsx",
    sheet_name=0
)


print("\n===== 测试1：指标计算 =====")
print(calculate_metrics(
    df,
    column="销售额",
    metrics=["sum", "mean", "max", "min"]
))


print("\n===== 测试2：分组聚合 =====")
print(group_and_aggregate(
    df,
    group_by="商品类别",
    value_column="销售额",
    aggregation="sum"
))


print("\n===== 测试3：排序排名 =====")
print(sort_and_rank(
    df,
    column="销售额",
    top_n=10
))


print("\n===== 测试4：条件筛选 =====")
print(filter_data(
    df,
    column="退款金额",
    operator=">",
    value=100
))


print("\n===== 测试5：时间趋势 =====")
print(analyze_trend(
    df,
    date_column="订单日期",
    value_column="销售额",
    frequency="M",
    aggregation="sum"
))


print("\n===== 测试6：分组对比 =====")
print(compare_groups(
    df,
    group_by="客户类型",
    value_column="实付金额",
    aggregation="mean"
))


print("\n六项测试执行完毕！")
