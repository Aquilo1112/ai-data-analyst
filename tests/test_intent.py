
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ai.intent_parser import parse_user_intent


# 读取测试数据
df = pd.read_excel(
    PROJECT_ROOT / "data" / "sample_data.xlsx",
    sheet_name=0
)

# 获取当前数据字段
columns = df.columns.tolist()


# 准备测试问题
test_questions = [
    "帮我计算一下销售额的总和、平均值和最大值",
    "帮我分析不同商品类别的销售额",
    "找出销售额最高的前10笔订单",
    "筛选退款金额大于100的订单",
    "帮我分析2026年每个月的销售额趋势",
    "比较新客户和老客户的平均实付金额"
]


for i, question in enumerate(test_questions, start=1):

    print("\n" + "=" * 50)
    print(f"测试 {i}：{question}")

    try:
        result = parse_user_intent(
            user_question=question,
            columns=columns
        )

        print("\n解析结果：")
        print(result)

    except Exception as e:
        print(f"\n解析失败：{e}")
