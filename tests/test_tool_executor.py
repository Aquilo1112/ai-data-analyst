
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ai.intent_parser import parse_user_intent
from ai.tool_executor import execute_analysis


# 读取测试数据
df = pd.read_excel(
    PROJECT_ROOT / "data" / "sample_data.xlsx",
    sheet_name=0
)


test_questions = [
    "帮我计算一下销售额的总和、平均值和最大值",
    "帮我分析不同商品类别的销售额",
    "找出销售额最高的前10笔订单",
    "筛选退款金额大于100的订单",
    "帮我分析2026年每个月的销售额趋势",
    "比较新客户和老客户的平均实付金额"
]


for i, question in enumerate(test_questions, start=1):

    print("\n" + "=" * 60)
    print(f"测试 {i}：{question}")

    try:
        # 第一步：解析用户意图
        intent = parse_user_intent(
            user_question=question,
            columns=df.columns.tolist()
        )

        print("\n意图解析完成：")
        print(intent)

        # 第二步：执行对应的 Pandas 工具
        result = execute_analysis(
            df=df,
            intent=intent
        )

        print("\n工具执行结果：")
        print(result)

    except Exception as e:
        print(f"\n测试失败：{e}")
