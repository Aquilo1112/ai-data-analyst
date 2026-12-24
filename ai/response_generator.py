import json
import math
from datetime import date, datetime

import numpy as np
import pandas as pd

from ai.llm_client import chat_completion, chat_completion_stream


def _make_json_safe(value):
    """将 Pandas / NumPy 数据转换为可以序列化为 JSON 的格式。"""

    if isinstance(value, pd.DataFrame):
        return [
            {
                str(key): _make_json_safe(val)
                for key, val in row.items()
            }
            for row in value.to_dict(orient="records")
        ]

    if isinstance(value, pd.Series):
        return {
            str(key): _make_json_safe(val)
            for key, val in value.to_dict().items()
        }

    if isinstance(value, dict):
        return {
            str(key): _make_json_safe(val)
            for key, val in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            _make_json_safe(item)
            for item in value
        ]

    if isinstance(value, np.integer):
        return int(value)

    if isinstance(value, np.floating):
        number = float(value)
        return number if math.isfinite(number) else None

    if isinstance(value, np.bool_):
        return bool(value)

    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()

    if value is None or value is pd.NA or value is pd.NaT:
        return None

    if isinstance(value, (float, np.float64)) and not math.isfinite(float(value)):
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    try:
        missing = pd.isna(value)

        if isinstance(missing, (bool, np.bool_)) and missing:
            return None

    except (TypeError, ValueError):
        pass

    return str(value)


def _build_result_context(
    analysis_result,
    data_quality_context=None
):
    """提取工具结果、执行范围和数据质量摘要。"""

    if not isinstance(analysis_result, dict):
        raise ValueError("分析结果格式不正确")

    if analysis_result.get("success") is not True:
        raise ValueError(
            "当前分析任务未成功执行，无法生成分析解释"
        )

    result_data = analysis_result.get("result")
    safe_data = _make_json_safe(result_data)

    truncation_note = None

    if (
        isinstance(safe_data, dict)
        and isinstance(safe_data.get("results"), list)
        and len(safe_data["results"]) > 30
    ):
        rows = safe_data["results"]
        total = len(rows)
        safe_data = dict(safe_data)
        safe_data["results"] = rows[:10] + rows[-5:]
        truncation_note = (
            f"results 共 {total} 行，仅提供前 10 行与后 5 行用于理解字段格式；"
            "其余明细已省略。禁止逐条罗列明细，也不要据此推算总数或汇总值。"
        )

    if safe_data is None or safe_data == {} or safe_data == []:
        raise ValueError(
            "当前没有有效的计算结果，无法生成分析解释"
        )

    result_json = json.dumps(
        safe_data,
        ensure_ascii=False,
        indent=2
    )

    max_length = 12000

    if len(result_json) > max_length:
        result_json = (
            result_json[:max_length]
            + "\n（结果过长，后续内容已截断）"
        )

    context = {
        "tool": analysis_result.get("tool"),
        "parameters": _make_json_safe(
            analysis_result.get("parameters")
        ),
        "data_scope": _make_json_safe(
            analysis_result.get("data_scope")
        ),
        "calculation_result": result_json,
        "truncation_note": truncation_note,
        "data_quality_and_provenance": _make_json_safe(
            data_quality_context
        ),
    }

    return json.dumps(
        context,
        ensure_ascii=False,
        indent=2
    )


def _build_prompts(
    user_question,
    analysis_result,
    data_quality_context=None,
):
    """构建解释生成所需的 system / user 提示词。"""

    result_context = _build_result_context(
        analysis_result,
        data_quality_context=data_quality_context,
    )

    system_prompt = """
你是一名面向零基础办公人员的 AI 数据分析助手。

你的工作是解释后端 Pandas 工具已经完成的真实计算，
不负责自行计算或补充业务事实。

必须遵守：

1. 所有数字、记录数和统计结果只能来自后端提供的信息，
   不得估算、重算或编造。
   不要自行对 results 中的多行求和、求平均或数出记录条数，
   除非后端结果中已直接给出该汇总数值或 valid_count。

2. 不得把数据集总行数说成本次计算的有效记录数，
   也不得把 results 数组的长度说成有效记录数。
   分组、趋势类结果中，results 长度只是汇总后的分组行数。
   只有计算结果明确提供 valid_count 等字段时，
   才可以报告有效记录数，且必须直接使用该字段的数值。

3. 明确区分以下概念：
   - 当前数据集行数
   - 参与计算的有效记录数
   - 字段缺失值数量
   - 质量规则命中次数
   - 涉及问题的数据行数

   这些概念不能互换。

4. 当前分析使用的是后端标明的当前数据版本。
   如果上下文说明数据来自当前工作区或清洗后副本，
   应明确说明；不得声称使用原始数据，
   除非上下文明确如此。

5. 如果数据质量摘要显示字段存在缺失值，
   可以说明缺失情况。
   只有本次工具结果提供有效记录数或缺失处理信息时，
   才解释其对本次计算的具体影响。
   不得仅凭全表缺失值推断某个指标受影响。

6. 数据质量规则标记的问题不一定都是业务错误。
   不得擅自建议删除负数、退款、取消订单或疑似重复记录。

7. “销售额字段统计”不自动等于：
   营业收入、实收金额、净收入或利润。
   只有计算参数和筛选条件明确支持时，
   才可以使用对应业务名称。

8. 如果没有提供订单状态、退款、取消订单等筛选条件，
   应说明本次结果未体现这些业务筛选口径。
   不要假定已排除相关记录。

9. 不要推测数据背后的业务原因
   （例如「可能是促销活动」「可能是需求增加」），
   不要把相关性描述为因果关系。
   只陈述结果中可以直接验证的升降和数值对比。

10. 不得擅自给数字添加货币单位。
    只有数据明确提供单位时才使用对应单位。

11. 如果信息不足以判断，直接说“当前结果无法判断”，
    不要补充猜测。

12. 使用简单、自然、容易理解的中文，
    不要逐条罗列原始数据或明细行；
    最多举 3 个代表性数值，其余用概括描述。
    若上下文注明 results 已截断，
    更不得逐条罗列或自行汇总未提供的行。

13. 若结果包含 category_mapping 或 unmatched_categories，
    应如实说明用户类别词与字段真实取值的对应关系，
    以及未匹配到的类别词。

建议回答结构：

### 分析结果
说明分析任务、数据范围和实际计算结果。

### 关键发现
总结最重要的数字。
不要把字段统计包装成未经定义的业务指标。

### 结果解读
解释数字之间可直接验证的关系。

### 数据口径与注意事项
说明当前数据版本、有效记录或缺失情况（若有提供），
以及未执行的业务筛选口径。
只陈述上下文明确支持的信息。
"""

    user_prompt = f"""
用户问题：

{user_question}

以下 JSON 是后端提供的唯一事实依据，
包含工具参数、数据范围、计算结果以及数据质量和来源摘要：

{result_context}

请直接回答用户问题。

若数据上下文没有说明某项业务口径，
明确指出没有提供该筛选条件，不要自行假设。
"""

    return system_prompt, user_prompt


def _check_response_inputs(
    user_question,
    analysis_result,
):
    """回答前的通用校验，返回需要直接返回的澄清消息（如有）。"""

    if not user_question or not user_question.strip():
        raise ValueError("用户问题不能为空")

    if not isinstance(analysis_result, dict):
        raise ValueError("分析结果格式不正确")

    # 需要澄清时，不调用大模型
    if analysis_result.get("status") == "needs_clarification":
        return analysis_result.get(
            "message",
            "当前问题还需要进一步确认。"
        )

    return None


def generate_analysis_response(
    user_question,
    analysis_result,
    data_quality_context=None,
):
    """仅依据 Pandas 真实计算结果及后端数据上下文生成中文解释。"""

    clarification = _check_response_inputs(
        user_question,
        analysis_result,
    )

    if clarification is not None:
        return clarification

    system_prompt, user_prompt = _build_prompts(
        user_question,
        analysis_result,
        data_quality_context=data_quality_context,
    )

    response = chat_completion(
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            },
        ],
        temperature=0.1,
    )

    if not response or not isinstance(response, str):
        raise RuntimeError("AI 未能生成有效的分析解释")

    return response.strip()


def generate_analysis_response_stream(
    user_question,
    analysis_result,
    data_quality_context=None,
):
    """
    流式版解释生成：逐段产出文本，
    配合 st.write_stream 实现打字机效果。
    """

    clarification = _check_response_inputs(
        user_question,
        analysis_result,
    )

    if clarification is not None:
        yield clarification.strip()
        return

    system_prompt, user_prompt = _build_prompts(
        user_question,
        analysis_result,
        data_quality_context=data_quality_context,
    )

    yield from chat_completion_stream(
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            },
        ],
        temperature=0.1,
    )