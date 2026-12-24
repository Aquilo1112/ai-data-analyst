
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import ai.response_generator as response_generator


# 替换 Qwen 调用函数。
# 如果异常任务错误地调用了 Qwen，就会直接报错。
def forbidden_llm_call(*args, **kwargs):
    raise AssertionError("错误：异常任务不应该调用 Qwen")


response_generator.chat_completion = forbidden_llm_call


# ==============================
# 测试 1：分析失败
# ==============================

print("\n===== 测试 1：分析失败 =====")

failed_result = {
    "success": False,
    "status": "failed",
    "message": "分析工具执行失败"
}

try:
    response_generator.generate_analysis_response(
        user_question="分析销售额",
        analysis_result=failed_result
    )

    print("测试失败：分析失败后不应该生成报告")

except ValueError as e:
    print("测试通过：分析失败后拒绝生成报告")
    print("返回信息：", e)


# ==============================
# 测试 2：需要澄清
# ==============================

print("\n===== 测试 2：需要澄清 =====")

clarification_result = {
    "success": False,
    "status": "needs_clarification",
    "message": "请问你想分析销售额还是退款金额？"
}

try:
    response = response_generator.generate_analysis_response(
        user_question="帮我分析一下",
        analysis_result=clarification_result
    )

    assert response == "请问你想分析销售额还是退款金额？"

    print("测试通过：直接返回澄清信息，没有调用 Qwen")
    print("返回信息：", response)

except Exception as e:
    print("测试失败：", e)


# ==============================
# 测试 3：计算结果为空
# ==============================

print("\n===== 测试 3：计算结果为空 =====")

empty_result = {
    "success": True,
    "status": "completed",
    "tool": "calculate_metrics",
    "parameters": {
        "column": "销售额",
        "metrics": ["sum"]
    },
    "result": {}
}

try:
    response_generator.generate_analysis_response(
        user_question="分析销售额",
        analysis_result=empty_result
    )

    print("测试失败：空结果不应该生成报告")

except ValueError as e:
    print("测试通过：空结果被拦截，没有调用 Qwen")
    print("返回信息：", e)


print("\n===== 异常测试结束 =====")
