
import json
import re

from ai.llm_client import chat_completion


# 当前系统允许调用的 8 个分析工具
TOOL_SCHEMAS = {
    "calculate_metrics": {
        "description": "计算某个数值字段的统计指标",
        "parameters": ["column", "metrics"],
    },
    "group_and_aggregate": {
        "description": "按照一个或多个字段分组并进行聚合",
        "parameters": ["group_by", "value_column", "aggregation"],
    },
    "sort_and_rank": {
        "description": "按照指定字段排序并返回前 N 条记录",
        "parameters": ["column", "ascending", "top_n"],
    },
    "filter_data": {
        "description": "根据条件筛选数据",
        "parameters": ["column", "operator", "value"],
    },
    "analyze_trend": {
        "description": "按照时间周期分析数值变化趋势",
        "parameters": [
            "date_column",
            "value_column",
            "frequency",
            "aggregation",
        ],
    },
    "compare_groups": {
        "description": "比较不同分组之间的数值指标",
        "parameters": ["group_by", "value_column", "aggregation"],
    },
    "analyze_trend_by_group": {
        "description": "按时间周期和分组字段交叉统计数值指标，用于对比多个类别随时间的趋势变化",
        "parameters": [
            "date_column",
            "group_by",
            "value_column",
            "frequency",
            "aggregation",
            "categories",
        ],
        "optional_parameters": ["categories"],
    },
    "compare_periods": {
        "description": "对比指定月份或年份的数值指标（如三月和八月的销售额对比）",
        "parameters": [
            "date_column",
            "value_column",
            "periods",
            "aggregation",
        ],
    },
}


def _extract_json(text):
    """
    从模型返回内容中提取 JSON。
    兼容模型在 JSON 前后附带解释文字的情况。
    """

    text = text.strip()

    # 去除 Markdown JSON 代码块
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取第一个完整 JSON 对象
    match = re.search(r"\{.*\}", text, re.DOTALL)

    if not match:
        raise ValueError("模型没有返回有效的 JSON 对象")

    try:
        return json.loads(match.group())
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 解析失败：{str(e)}")



def _normalize_intent(intent):
    """
    统一模型返回的参数表达，
    将中文、英文自然语言别名转换为标准参数。
    """

    if not isinstance(intent, dict):
        return intent

    parameters = intent.get("parameters", {})

    if not isinstance(parameters, dict):
        return intent

    parameters = parameters.copy()

    # 1. 统计指标标准化
    metric_aliases = {
        "总和": "sum",
        "总计": "sum",
        "求和": "sum",
        "平均值": "mean",
        "平均数": "mean",
        "均值": "mean",
        "最大值": "max",
        "最高值": "max",
        "最小值": "min",
        "最低值": "min",
        "中位数": "median",
        "数量": "count",
        "计数": "count",

        "average": "mean",
        "avg": "mean",
        "maximum": "max",
        "minimum": "min",
        "total": "sum",
        "number": "count",
    }

    if "metrics" in parameters:
        metrics = parameters["metrics"]

        if isinstance(metrics, list):
            parameters["metrics"] = [
                metric_aliases.get(
                    str(metric).strip().lower(),
                    str(metric).strip().lower()
                )
                for metric in metrics
            ]

    # 2. 聚合方式标准化
    aggregation_aliases = {
        **metric_aliases,
    }

    if "aggregation" in parameters:
        aggregation = str(
            parameters["aggregation"]
        ).strip().lower()

        parameters["aggregation"] = (
            aggregation_aliases.get(
                aggregation,
                aggregation
            )
        )

    # 3. 时间频率标准化
    frequency_aliases = {
        "天": "D",
        "每日": "D",
        "日": "D",
        "day": "D",
        "daily": "D",

        "周": "W",
        "每周": "W",
        "week": "W",
        "weekly": "W",

        "月": "M",
        "每月": "M",
        "月份": "M",
        "month": "M",
        "monthly": "M",
        "me": "M",

        "季度": "Q",
        "每季度": "Q",
        "季": "Q",
        "quarter": "Q",
        "quarterly": "Q",
        "qe": "Q",
    }

    if "frequency" in parameters:
        frequency = str(
            parameters["frequency"]
        ).strip().lower()

        parameters["frequency"] = (
            frequency_aliases.get(
                frequency,
                parameters["frequency"]
            )
        )

    # 4. 类别筛选词标准化为列表
    if "categories" in parameters:
        categories = parameters["categories"]

        if categories is None:
            parameters["categories"] = None
        elif isinstance(categories, str):
            stripped = categories.strip()
            parameters["categories"] = [stripped] if stripped else None
        elif isinstance(categories, list):
            cleaned = [
                str(item).strip()
                for item in categories
                if str(item).strip()
            ]
            parameters["categories"] = cleaned or None

    intent["parameters"] = parameters

    return intent


def _validate_intent(intent, columns):
    """
    在后端校验模型生成的分析任务。
    不允许模型调用未定义的工具或使用不存在的字段。
    """

    if not isinstance(intent, dict):
        raise ValueError("意图解析结果必须是 JSON 对象")

    tool = intent.get("tool")
    parameters = intent.get("parameters")

    if tool not in TOOL_SCHEMAS:
        raise ValueError(f"不支持的分析工具：{tool}")

    if not isinstance(parameters, dict):
        raise ValueError("parameters 必须是 JSON 对象")

    schema = TOOL_SCHEMAS[tool]

    # 拒绝未定义的参数，防止模型把某工具的参数串到别的工具上
    unknown_parameters = [
        key for key in parameters
        if key not in schema["parameters"]
    ]

    if unknown_parameters:
        raise ValueError(
            f"工具 {tool} 不支持参数：{', '.join(unknown_parameters)}"
        )

    # 检查必要参数（可选参数可省略）
    optional_parameters = set(schema.get("optional_parameters", []))

    missing_parameters = [
        key for key in schema["parameters"]
        if key not in parameters and key not in optional_parameters
    ]

    if missing_parameters:
        raise ValueError(
            f"缺少必要参数：{', '.join(missing_parameters)}"
        )

    # 检查字段是否真实存在
    field_parameters = {
        "column",
        "group_by",
        "value_column",
        "date_column",
    }

    for key in field_parameters:
        if key not in parameters:
            continue

        value = parameters[key]

        if isinstance(value, list):
            for field in value:
                if field not in columns:
                    raise ValueError(
                        f"字段「{field}」不存在于当前数据中"
                    )
        else:
            if value not in columns:
                raise ValueError(
                    f"字段「{value}」不存在于当前数据中"
                )

    # 检查聚合方式
    if "aggregation" in parameters:
        if parameters["aggregation"] not in [
            "sum", "mean", "count", "max", "min", "median"
        ]:
            raise ValueError("不支持该聚合方式")

    # 检查指标类型
    if "metrics" in parameters:
        if not isinstance(parameters["metrics"], list):
            raise ValueError("metrics 必须是列表")

        allowed_metrics = [
            "sum", "mean", "median", "max", "min", "count"
        ]

        if not all(
            metric in allowed_metrics
            for metric in parameters["metrics"]
        ):
            raise ValueError("metrics 包含不支持的指标")

    # 检查排序参数
    if "ascending" in parameters:
        if not isinstance(parameters["ascending"], bool):
            raise ValueError("ascending 必须是布尔值")

    if "top_n" in parameters:
        top_n = parameters["top_n"]

        if isinstance(top_n, bool) or not isinstance(top_n, int):
            raise ValueError("top_n 必须是整数")

        if not 1 <= top_n <= 100:
            raise ValueError("top_n 必须在 1 到 100 之间")

    # 检查筛选操作符
    if "operator" in parameters:
        if parameters["operator"] not in [
            ">", ">=", "<", "<=", "==", "!=", "contains"
        ]:
            raise ValueError("不支持该筛选操作符")

    # 检查时间频率
    if "frequency" in parameters:
        if parameters["frequency"] not in ["D", "W", "M", "Q"]:
            raise ValueError("frequency 仅支持 D、W、M、Q")

    # 检查类别词
    if "categories" in parameters:
        categories = parameters["categories"]

        if categories is not None:
            if not isinstance(categories, list) or not all(
                isinstance(item, str) for item in categories
            ):
                raise ValueError("categories 必须是字符串列表或 null")

    return intent


def _keyword_intent(user_question, columns, numeric_columns=None):
    """
    常见问法的关键词快速解析（跳过大模型，节省 3-5 秒）。
    只在高度确定时返回意图；有任何不确定都返回 None，
    交回大模型兜底，宁可慢一点也不错拆任务。
    """

    question = user_question.strip()

    if not question or len(question) > 60:
        return None

    # 复合意图（一句话里还要做别的分析）一律交回大模型，
    # 避免只解析了前半句而漏掉后半句的任务。
    compound_markers = [
        "同时", "并且", "并对比", "并分析", "以及", "而且", "另外", "此外",
    ]
    if any(marker in question for marker in compound_markers):
        return None

    numeric_set = set(numeric_columns or [])

    mentioned = [
        column for column in columns
        if column and str(column) in question
    ]

    if not mentioned:
        return None

    mentioned_numeric = [
        column for column in mentioned
        if column in numeric_set
    ]

    mentioned_categorical = [
        column for column in mentioned
        if column not in numeric_set
    ]

    group_words = [
        "按", "根据", "每个", "各", "分组", "分别", "不同"
    ]

    is_group = any(word in question for word in group_words)

    metric_patterns = [
        ("总和", "sum"),
        ("总计", "sum"),
        ("求和", "sum"),
        ("平均值", "mean"),
        ("平均数", "mean"),
        ("均值", "mean"),
        ("最大值", "max"),
        ("最高值", "max"),
        ("最小值", "min"),
        ("最低值", "min"),
        ("中位数", "median"),
    ]

    metrics = list(dict.fromkeys(
        metric
        for keyword, metric in metric_patterns
        if keyword in question
    ))

    rank_match = (
        re.search(r"前\s*(\d+)", question)
        or re.search(r"[Tt]op\s*(\d+)", question)
    )

    is_rank = (
        bool(rank_match)
        or "排名" in question
        or "排行" in question
    )

    # 模式 1：分组聚合 —— 「按 X 统计 Y（总和）」
    if is_group and mentioned_categorical and mentioned_numeric:

        return {
            "tool": "group_and_aggregate",
            "parameters": {
                "group_by": mentioned_categorical[0],
                "value_column": mentioned_numeric[0],
                "aggregation": metrics[0] if metrics else "sum",
            },
            "needs_clarification": False,
            "reason": "关键词快速匹配：按分组字段统计数值字段。",
        }

    # 模式 2：指标计算 —— 「计算 X 的总和、平均值和最大值」
    if (
        not is_group
        and not is_rank
        and mentioned_numeric
        and metrics
    ):

        return {
            "tool": "calculate_metrics",
            "parameters": {
                "column": mentioned_numeric[0],
                "metrics": metrics,
            },
            "needs_clarification": False,
            "reason": "关键词快速匹配：对数值字段计算统计指标。",
        }

    # 模式 3：排名 —— 「销售额前 10」「按销售额排名」
    if is_rank and mentioned_numeric and not is_group:

        top_n = int(rank_match.group(1)) if rank_match else 10

        return {
            "tool": "sort_and_rank",
            "parameters": {
                "column": mentioned_numeric[0],
                "ascending": False,
                "top_n": min(top_n, 100),
            },
            "needs_clarification": False,
            "reason": "关键词快速匹配：按数值字段排序取前 N。",
        }

    return None


def parse_user_intent(
    user_question,
    columns,
    numeric_columns=None,
    category_values=None,
):
    """
    将用户自然语言问题转换为结构化分析任务。

    参数：
    user_question: 用户输入的问题
    columns: 当前 DataFrame 的字段名称列表
    numeric_columns: 数值字段列表（用于关键词快速解析）
    category_values: 低基数字段的实际取值示例，用于理解口语类别词

    返回：
    经过后端校验的分析任务
    """

    if not user_question or not user_question.strip():
        raise ValueError("请输入分析问题")

    if not columns:
        raise ValueError("当前数据没有可用字段")

    # =====================================
    # 快路径：常见问法直接关键词解析，不调用大模型
    # =====================================

    fast_intent = _keyword_intent(
        user_question,
        columns,
        numeric_columns=numeric_columns,
    )

    if fast_intent is not None:
        try:
            fast_intent = _normalize_intent(fast_intent)
            fast_intent = _validate_intent(fast_intent, columns)

            print("\n===== 关键词快速解析命中 =====")
            print(fast_intent)

            return fast_intent

        except (ValueError, KeyError, TypeError):
            # 校验不通过则回退大模型解析
            pass

    tool_descriptions = "\n".join(
        [
            f"- {name}: {info['description']}；"
            f"参数：{', '.join(info['parameters'])}"
            + (
                f"（可选：{', '.join(info['optional_parameters'])}）"
                if info.get("optional_parameters")
                else ""
            )
            for name, info in TOOL_SCHEMAS.items()
        ]
    )

    category_hint = ""
    if category_values:
        sample = {
            str(column): [str(value) for value in values[:20]]
            for column, values in category_values.items()
            if values
        }
        if sample:
            category_hint = (
                "\n部分字段的实际取值示例（仅供理解用户提到的具体类别，"
                "不要编造其他取值）：\n"
                f"{json.dumps(sample, ensure_ascii=False)}\n"
            )

    system_prompt = f"""
你是一个严谨的数据分析任务解析器。

你的任务是理解用户的问题，并选择一个最合适的分析工具。

当前可用工具：
{tool_descriptions}

当前数据字段：
{json.dumps(columns, ensure_ascii=False)}
{category_hint}
请遵守以下规则：

1. 只能选择上面列出的工具。
2. 字段名称必须严格使用当前数据中的真实字段名称。
3. 不允许编造字段、数据或分析结果。
4. 只能输出 JSON，不要输出 Markdown 或额外解释。
5. parameters 中必须包含所选工具要求的全部参数。
6. 如果用户同时要求按时间周期（按月、按天、按季度等）
   和按类别/分组对比变化趋势，必须使用 analyze_trend_by_group，
   并把用户提到的具体类别词填入 categories（字符串列表）。
   例：「对比美妆和家具的按月销售额变化」→
   date_column=订单日期, group_by=商品类别, value_column=销售额,
   frequency=M, aggregation=sum, categories=["美妆", "家具"]。
7. 如果用户对比指定的月份或年份（如「三月和八月的销售额对比」），
   必须使用 compare_periods，把月份词填入 periods，
   aggregation 默认 sum；严禁按「订单日期」逐日分组输出明细。
   例：「三月和八月的销售额对比」→
   date_column=订单日期, value_column=销售额, periods=["三月", "八月"],
   aggregation=sum。
8. 如果只要求按时间周期汇总全量数据，使用 analyze_trend；
   如果只要求按类别对比、没有时间维度，使用 compare_groups
   或 group_and_aggregate。
9. 如果用户的问题无法明确映射到工具，或者缺少必要信息，
   不要猜测，请返回 needs_clarification=true。
10. 每个工具的 parameters 只能包含该工具 schema 中列出的参数，
    不得给其他工具塞入 categories、periods 等参数。
11. 用户提到数据中某个分类字段的具体取值并做指标对比（如「新客户和老客户
    的实付金额均值」「美妆和家具的销售额」）时，即使句子里有「对比」二字，
    也必须按对应分类字段分组（compare_groups 或 group_and_aggregate），
    把分组字段填入 group_by，绝不能忽略分组直接做全量指标计算
    （calculate_metrics）。
12. group_by 支持字段列表；用户提到多个分组维度时必须全部列入，
    例如「按省份和商品类别统计」→ group_by=["省份", "商品类别"]，
    不能只填其中一个字段。
13. 排序方向由「最高/最低」决定，而不是由「前 N」决定：
    「最低/最小/最差/倒数/从低到高」即使用「最低的前5笔」也是升序
    ascending=true；只有「最高/最大/最好/Top N/从高到低」才是降序
    ascending=false。
14. filter_data 的 operator 只能是 >、>=、<、<=、==、!=、contains；
    「等于」必须用 ==，「包含」用 contains。metrics 必须是字符串列表
    （如 ["mean"]），不能是单个字符串。
15. 当前不支持跨列运算（如「把销售额和退款金额加起来」），也不支持
    「先筛选再聚合/分组」（如「订单状态为已完成的销售额总和」）等复合任务；
    遇到这类问题必须返回 needs_clarification=true 并说明受限原因，
    不得忽略其中任何条件。
16. 业务表述含糊、指标或分组口径不明确时（如「哪些商品卖得好」未说明
    按销售额还是销量、按商品还是类别），返回 needs_clarification=true，
    不要自行假设口径。

输出格式：

{{
    "tool": "工具名称",
    "parameters": {{
        "参数名称": "参数值"
    }},
    "needs_clarification": false,
    "reason": "选择该工具的原因"
}}

如果需要澄清，输出：

{{
    "tool": null,
    "parameters": {{}},
    "needs_clarification": true,
    "reason": "需要向用户确认的信息"
}}
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": user_question
        }
    ]

    response = chat_completion(
        messages,
        temperature=0.1
    )

    intent = _extract_json(response)

    if intent.get("needs_clarification") is True:
        return intent

    if intent.get("needs_clarification") is not False:
        raise ValueError("模型没有明确说明是否需要澄清")

    print("\n===== 模型原始输出 =====")
    print(intent)

    intent = _normalize_intent(intent)

    print("\n===== 参数标准化后 =====")
    print(intent)

    intent = _validate_intent(intent, columns)

    return intent
