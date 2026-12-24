
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ai.tool_executor import execute_analysis, TOOL_REGISTRY


# 构造一份简单的测试数据
df = pd.DataFrame({
    "销售额": [100, 200, 300],
    "商品类别": ["A", "B", "A"]
})


# ==============================
# 测试 1：无效工具不能执行
# ==============================

print("\n===== 测试 1：无效工具 =====")

invalid_intent = {
    "tool": "delete_all_data",
    "parameters": {}
}

try:
    result = execute_analysis(df, invalid_intent)
    print("测试失败：无效工具不应该被执行")
    print(result)

except ValueError as e:
    print("测试通过：执行器成功拒绝无效工具")
    print("错误信息：", e)


# ==============================
# 测试 2：需要澄清时不执行工具
# ==============================

print("\n===== 测试 2：需要澄清 =====")

clarification_intent = {
    "needs_clarification": True,
    "reason": "请问你想分析销售额还是退款金额？",
    "tool": "calculate_metrics",
    "parameters": {}
}

# 临时替换工具函数。
# 如果执行器错误地调用了工具，就会触发 AssertionError。
original_function = TOOL_REGISTRY["calculate_metrics"]

def forbidden_execution(*args, **kwargs):
    raise AssertionError("错误：需要澄清的问题不应该执行分析工具")

TOOL_REGISTRY["calculate_metrics"] = forbidden_execution

try:
    result = execute_analysis(df, clarification_intent)

    assert result["success"] is False
    assert result["status"] == "needs_clarification"

    print("测试通过：执行器返回澄清状态，没有调用分析工具")
    print("返回结果：", result)

except AssertionError as e:
    print("测试失败：", e)

finally:
    # 恢复原始工具函数
    TOOL_REGISTRY["calculate_metrics"] = original_function


print("\n===== 边界测试结束 =====")
