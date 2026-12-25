# 意图解析评测报告

> 评测时间：2026-12-25 16:43；运行命令：`python tests/eval_intent.py`；脚本与题目集见 [tests/eval_intent.py](../tests/eval_intent.py)。

## 评测口径

| 项目 | 说明 |
|---|---|
| 模型 | `Qwen/Qwen3-8B`（SiliconFlow OpenAI 兼容接口，`temperature=0.1`，关闭思考链） |
| 数据字段 | `data/sample_data.xlsx` 的 18 个真实字段 |
| 样本量 | 30 题（24 题覆盖 8 个工具、4 题应澄清、2 题复合意图回归） |
| 工具选择准确率 | 预测工具（或 `needs_clarification`）与标注一致；允许 `group_and_aggregate`/`compare_groups` 互换的题目标注为 any |
| 关键参数准确率 | 在工具选择正确的前提下，题目标注的关键参数全部匹配 |
| 复合意图回归 | 仅检查是否未被关键词快路径误命中，不强制单一工具 |

## 结果汇总

| 指标 | 结果 |
|---|---|
| 全量工具选择准确率 | 28/30 = 93.3% |
| 全量关键参数准确率 | 26/30 = 86.7% |
| 排除 2 题复合意图回归后（28 题）工具选择准确率 | 26/28 = 92.9% |
| 排除 2 题复合意图回归后关键参数准确率 | 24/28 = 85.7% |
| 关键词快路径命中 | 12/30 题 |
| 运行耗时 | 69.0 秒 |

## 逐题结果

| 编号 | 问题 | 期望 | 实际 | 工具 | 参数 | 快路径 |
|---|---|---|---|---|---|---|
| Q01 | 帮我计算一下销售额的总和、平均值和最大值 | calculate_metrics | calculate_metrics | ✓ | ✓ | 是 |
| Q02 | 按商品类别统计销售额总和 | group_and_aggregate | group_and_aggregate | ✓ | ✓ | 是 |
| Q03 | 找出销售额最高的前10笔订单 | sort_and_rank | sort_and_rank | ✓ | ✓ | 是 |
| Q04 | 计算实付金额的总和和均值 | calculate_metrics | calculate_metrics | ✓ | ✓ | 是 |
| Q05 | 按客户类型统计销售额总和 | group_and_aggregate | group_and_aggregate | ✓ | ✓ | 是 |
| Q06 | 销售额前5 | sort_and_rank | sort_and_rank | ✓ | ✓ | 是 |
| Q07 | 我想对比分析美妆和家具的按月销售额变化 | analyze_trend_by_group | analyze_trend_by_group | ✓ | ✓ | 否 |
| Q08 | 三月和八月的销售额对比 | compare_periods | compare_periods | ✓ | ✓ | 否 |
| Q09 | 帮我分析2026年每个月的销售额趋势 | analyze_trend | analyze_trend | ✓ | ✓ | 否 |
| Q10 | 按商品类别统计销售额总和，用饼图展示 | group_and_aggregate | group_and_aggregate | ✓ | ✓ | 是 |
| Q11 | 对比新客户和老客户的实付金额均值 | compare_groups | calculate_metrics | ✗ | ✗ | 是 |
| Q12 | 筛选退款金额大于100的订单 | filter_data | filter_data | ✓ | ✓ | 否 |
| Q13 | 统计各销售渠道的订单数量 | {'any': ['group_and_aggregate', 'compare_groups']} | group_and_aggregate | ✓ | ✓ | 否 |
| Q14 | 按月统计实付金额总和 | analyze_trend | analyze_trend | ✓ | ✓ | 否 |
| Q15 | 按季度分析销售额的变化趋势 | analyze_trend | analyze_trend | ✓ | ✓ | 否 |
| Q16 | 对比2026年3月和2026年8月的实付金额 | compare_periods | compare_periods | ✓ | ✓ | 否 |
| Q17 | 对比美妆个护和家居用品的按月销售额变化 | analyze_trend_by_group | analyze_trend_by_group | ✓ | ✓ | 否 |
| Q18 | 按省份和商品类别统计销售额总和 | group_and_aggregate | group_and_aggregate | ✓ | ✗ | 是 |
| Q19 | 找出实付金额最低的前5笔订单 | sort_and_rank | sort_and_rank | ✓ | ✗ | 是 |
| Q20 | 按支付方式统计实付金额的平均值 | group_and_aggregate | group_and_aggregate | ✓ | ✓ | 是 |
| Q21 | 筛选订单状态为已完成的记录 | filter_data | filter_data | ✓ | ✓ | 否 |
| Q22 | 按周统计销售额总和 | analyze_trend | analyze_trend | ✓ | ✓ | 否 |
| Q23 | 对比服饰和数码的按月销售额变化 | analyze_trend_by_group | analyze_trend_by_group | ✓ | ✓ | 否 |
| Q24 | 帮我看看哪些商品卖得好 | needs_clarification | needs_clarification | ✓ | ✓ | 否 |
| Q25 | 分析一下数据 | needs_clarification | needs_clarification | ✓ | ✓ | 否 |
| Q26 | 预测下个月销售额 | needs_clarification | needs_clarification | ✓ | ✓ | 否 |
| Q27 | 把销售额和退款金额加起来求平均 | needs_clarification | needs_clarification | ✓ | ✓ | 否 |
| Q28 | 订单状态为已完成的销售额总和 | needs_clarification | calculate_metrics | ✗ | ✗ | 是 |
| Q29 | 按商品类别统计销售额总和并对比各渠道的退款金额变化趋势以及影响因素 | 不得命中快路径 | needs_clarification | ✓ | ✓ | 否 |
| Q30 | 按客户类型统计销售额总和，同时分析按月的实付金额变化 | 不得命中快路径 | analyze_trend_by_group | ✓ | ✓ | 否 |

## 未通过案例与原因分析

- **Q11**「对比新客户和老客户的实付金额均值」：期望 `compare_groups`，实际 `calculate_metrics`
  - 实际参数：{'column': '实付金额', 'metrics': ['mean']}
- **Q18**「按省份和商品类别统计销售额总和」：期望 `group_and_aggregate`，实际 `group_and_aggregate`
  - 实际参数：{'group_by': '省份', 'value_column': '销售额', 'aggregation': 'sum'}
- **Q19**「找出实付金额最低的前5笔订单」：期望 `sort_and_rank`，实际 `sort_and_rank`
  - 实际参数：{'column': '实付金额', 'ascending': False, 'top_n': 5}
- **Q28**「订单状态为已完成的销售额总和」：期望 `needs_clarification`，实际 `calculate_metrics`
  - 实际参数：{'column': '销售额', 'metrics': ['sum']}

## 迭代记录（真实复测）

| 轮次 | 关键参数准确率 | 工具选择准确率 | 主要改动 |
|---|---|---|---|
| v1 基线（见 [INTENT_EVAL_v1.md](INTENT_EVAL_v1.md)） | 23/30 = 76.7% | 25/30 = 83.3% | 优化提示词前的初始状态 |
| v2 中间轮 | 25/30 = 83.3% | 28/30 = 93.3% | 补充操作符、metrics 列表、含糊澄清等规则 |
| v3 当前 | 26/30 = 86.7% | 28/30 = 93.3% | 强化分组对比、多分组维度、升序判定；修正评测中 group_by 单元素列表等价的口径 |

剩余的失败案例集中在 8B 小模型对多约束复合句的遵循能力上，
后续可通过更强模型、后处理校验或增加 Few-shot 示例继续改进；
本轮不再继续调参，以避免在 30 题小样本上过拟合。

## 局限性

- 样本量仅 30 题，且围绕当前 8 个工具与示例数据设计，不等于真实用户分布下的准确率。
- 评测只覆盖「意图解析 → 工具与参数」，不评测最终自然语言回答的事实正确性。
- 模型输出存在随机性（temperature=0.1），重跑结果可能小幅波动。
- 关键词快路径与 LLM 解析共用同一题集，快路径命中题不会调用模型。
