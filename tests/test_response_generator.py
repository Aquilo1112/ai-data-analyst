
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ai.tool_executor import execute_analysis
from ai.response_generator import generate_analysis_response


# 读取测试数据
df = pd.read_excel(
    PROJECT_ROOT / "data" / "sample_data.xlsx",
    sheet_name=0
)


# 构造一个明确的分析任务
intent = {
    "tool": "calculate_metrics",
    "parameters": {
        "column": "销售额",
        "metrics": ["sum", "mean", "max"]
    }
}


# 第一步：Pandas 执行真实计算
print("\n===== 第一步：执行数据分析 =====")

analysis_result = execute_analysis(
    df=df,
    intent=intent
)

print("Pandas 计算结果：")
print(analysis_result)


# 第二步：Qwen 解释真实结果
print("\n===== 第二步：AI 解释分析结果 =====")

try:
    response = generate_analysis_response(
        user_question="帮我总结一下销售额的总体情况。",
        analysis_result=analysis_result
    )

    print("\nAI 分析报告：")
    print(response)

except Exception as e:
    print("\nAI 解释生成失败：")
    print(e)
