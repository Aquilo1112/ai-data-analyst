"""
离线核心断言测试套件（无需 API Key）。

运行方式（项目根目录）：
    python tests/test_core_assertions.py

覆盖：工具注册表一致性、8 个 Pandas 分析工具的计算正确性、
意图标准化与后端校验、关键词快路径、执行器调度与数据范围记录。
所有用例均使用明确 assert，失败时返回非零退出码。
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ai.intent_parser import (
    TOOL_SCHEMAS,
    _keyword_intent,
    _normalize_intent,
    _validate_intent,
)
from ai.tool_executor import TOOL_REGISTRY, execute_analysis
from tools.analysis_tools import (
    _parse_period,
    _resolve_categories,
    analyze_trend,
    analyze_trend_by_group,
    calculate_metrics,
    compare_groups,
    compare_periods,
    filter_data,
    group_and_aggregate,
    sort_and_rank,
)


def make_df():
    """构造一份确定性的小型订单表，便于精确断言数值。"""
    return pd.DataFrame({
        "订单日期": [
            "2026-03-05", "2026-03-20", "2026-08-11",
            "2026-08-22", "2026-03-09",
        ],
        "商品类别": ["美妆个护", "家居用品", "美妆个护", "家居用品", "美妆个护"],
        "销售额": [100, 200, 300, 400, 500],
        "客户类型": ["新客户", "老客户", "新客户", "老客户", "新客户"],
        "备注": ["礼盒", "大件", "补货", "大件", "礼盒"],
    })


DF = make_df()
COLUMNS = list(DF.columns)
NUMERIC_COLUMNS = ["销售额"]


class TestToolRegistryConsistency(unittest.TestCase):
    def test_schema_and_registry_match(self):
        self.assertEqual(len(TOOL_SCHEMAS), 8)
        self.assertEqual(set(TOOL_SCHEMAS), set(TOOL_REGISTRY))
        self.assertEqual(len(TOOL_REGISTRY), 8)

    def test_schema_parameters_match_function_signatures(self):
        import inspect

        for name, schema in TOOL_SCHEMAS.items():
            func = TOOL_REGISTRY[name]
            params = set(inspect.signature(func).parameters) - {"df"}
            self.assertEqual(
                set(schema["parameters"]), params,
                f"{name} 的 schema 参数与函数签名不一致",
            )
            optional = set(schema.get("optional_parameters", []))
            self.assertTrue(optional.issubset(set(schema["parameters"])))


class TestAnalysisTools(unittest.TestCase):
    def test_calculate_metrics(self):
        out = calculate_metrics(DF, "销售额", ["sum", "mean", "median", "max", "min", "count"])
        self.assertEqual(out["tool"], "calculate_metrics")
        self.assertEqual(out["valid_count"], 5)
        self.assertEqual(out["results"]["sum"], 1500)
        self.assertEqual(out["results"]["mean"], 300)
        self.assertEqual(out["results"]["median"], 300)
        self.assertEqual(out["results"]["max"], 500)
        self.assertEqual(out["results"]["min"], 100)
        self.assertEqual(out["results"]["count"], 5)

    def test_calculate_metrics_rejects_bad_metric(self):
        with self.assertRaises(ValueError):
            calculate_metrics(DF, "销售额", ["sum", "unknown"])

    def test_group_and_aggregate(self):
        out = group_and_aggregate(DF, "商品类别", "销售额", "sum")
        self.assertEqual(out["results"], [
            {"商品类别": "美妆个护", "销售额": 900},
            {"商品类别": "家居用品", "销售额": 600},
        ])

    def test_sort_and_rank(self):
        out = sort_and_rank(DF, "销售额", ascending=False, top_n=2)
        self.assertEqual([r["销售额"] for r in out["results"]], [500, 400])
        out_asc = sort_and_rank(DF, "销售额", ascending=True, top_n=1)
        self.assertEqual(out_asc["results"][0]["销售额"], 100)

    def test_filter_data(self):
        out = filter_data(DF, "销售额", ">", 300)
        self.assertEqual(out["matched_count"], 2)
        # 筛选保持原始行顺序，不重新排序
        self.assertEqual([r["销售额"] for r in out["results"]], [400, 500])
        eq = filter_data(DF, "商品类别", "==", "家居用品")
        self.assertEqual(eq["matched_count"], 2)
        contains = filter_data(DF, "备注", "contains", "礼盒")
        self.assertEqual(contains["matched_count"], 2)
        with self.assertRaises(ValueError):
            filter_data(DF, "销售额", ">", "不是数字")

    def test_analyze_trend(self):
        out = analyze_trend(DF, "订单日期", "销售额", "M", "sum")
        # Pandas resample 会补齐中间无数据的月份（值为 0）
        self.assertEqual(len(out["results"]), 6)
        by_month = {row["订单日期"]: row["销售额"] for row in out["results"]}
        self.assertEqual(by_month["2026-03-31"], 800)
        self.assertEqual(by_month["2026-08-31"], 700)
        self.assertEqual(by_month["2026-04-30"], 0)

    def test_compare_groups(self):
        out = compare_groups(DF, "商品类别", "销售额", "mean")
        # 两类别均值相同，排序不保证稳定，按类别取值断言
        by_group = {row["商品类别"]: row["销售额"] for row in out["results"]}
        self.assertAlmostEqual(by_group["美妆个护"], 300)
        self.assertAlmostEqual(by_group["家居用品"], 300)

    def test_analyze_trend_by_group_with_synonyms(self):
        out = analyze_trend_by_group(
            DF, "订单日期", "商品类别", "销售额",
            frequency="M", aggregation="sum", categories=["美妆", "家具"],
        )
        self.assertEqual(out["matched_categories"], ["美妆个护", "家居用品"])
        self.assertEqual(out["category_mapping"], {"美妆": ["美妆个护"], "家具": ["家居用品"]})
        self.assertEqual(out["valid_count"], 5)
        self.assertEqual(len(out["results"]), 4)
        self.assertEqual(out["results"][0]["订单日期"], "2026-03-31")
        with self.assertRaises(ValueError) as ctx:
            analyze_trend_by_group(
                DF, "订单日期", "商品类别", "销售额", categories=["不存在的类别"],
            )
        self.assertIn("可用取值", str(ctx.exception))

    def test_compare_periods_variants(self):
        out = compare_periods(
            DF, "订单日期", "销售额", ["八月", "三月"], aggregation="sum",
        )
        self.assertEqual(out["period_label"], "月份")
        self.assertEqual(out["results"], [
            {"月份": "2026-08", "销售额": 700},
            {"月份": "2026-03", "销售额": 800},
        ])
        year_out = compare_periods(DF, "订单日期", "销售额", ["2026"], aggregation="sum")
        self.assertEqual(year_out["period_label"], "年份")
        self.assertEqual(year_out["results"], [{"年份": "2026", "销售额": 1500}])
        self.assertEqual(_parse_period("2026年8月", [2026]), "2026-08")
        self.assertIsNone(_parse_period("随便写", [2026]))

    def test_missing_column_rejected_by_all_tools(self):
        calls = [
            lambda: calculate_metrics(DF, "不存在"),
            lambda: group_and_aggregate(DF, "不存在", "销售额"),
            lambda: sort_and_rank(DF, "不存在"),
            lambda: filter_data(DF, "不存在", ">", 1),
            lambda: analyze_trend(DF, "不存在", "销售额"),
            lambda: compare_groups(DF, "不存在", "销售额"),
            lambda: analyze_trend_by_group(DF, "不存在", "商品类别", "销售额"),
            lambda: compare_periods(DF, "不存在", "销售额", ["三月"]),
        ]
        for call in calls:
            with self.assertRaises(ValueError):
                call()

    def test_resolve_categories_matching_order(self):
        matched, mapping, unmatched, all_values = _resolve_categories(
            DF["商品类别"], ["美妆个护", "家居"],
        )
        self.assertEqual(matched, ["美妆个护", "家居用品"])
        self.assertEqual(mapping, {"美妆个护": ["美妆个护"], "家居": ["家居用品"]})
        self.assertEqual(unmatched, [])
        self.assertEqual(all_values, ["美妆个护", "家居用品"])


class TestIntentNormalizationAndValidation(unittest.TestCase):
    def test_normalize_aliases(self):
        intent = _normalize_intent({
            "tool": "calculate_metrics",
            "parameters": {
                "column": "销售额",
                "metrics": ["总和", "平均值", "avg"],
                "aggregation": "求和",
                "frequency": "每月",
                "categories": "美妆",
            },
        })
        self.assertEqual(intent["parameters"]["metrics"], ["sum", "mean", "mean"])
        self.assertEqual(intent["parameters"]["aggregation"], "sum")
        self.assertEqual(intent["parameters"]["frequency"], "M")
        self.assertEqual(intent["parameters"]["categories"], ["美妆"])

    def test_valid_intent_passes_validation(self):
        intent = {
            "tool": "analyze_trend_by_group",
            "parameters": {
                "date_column": "订单日期",
                "group_by": "商品类别",
                "value_column": "销售额",
                "frequency": "M",
                "aggregation": "sum",
                "categories": ["美妆"],
            },
        }
        self.assertIs(_validate_intent(intent, COLUMNS), intent)

    def test_optional_parameter_can_be_omitted(self):
        intent = {
            "tool": "analyze_trend_by_group",
            "parameters": {
                "date_column": "订单日期",
                "group_by": "商品类别",
                "value_column": "销售额",
                "frequency": "M",
                "aggregation": "sum",
            },
        }
        self.assertEqual(_validate_intent(intent, COLUMNS), intent)

    def test_reject_unknown_tool(self):
        with self.assertRaises(ValueError):
            _validate_intent({"tool": "drop_table", "parameters": {}}, COLUMNS)

    def test_reject_unknown_parameter(self):
        intent = {
            "tool": "calculate_metrics",
            "parameters": {"column": "销售额", "metrics": ["sum"], "periods": ["三月"]},
        }
        with self.assertRaises(ValueError) as ctx:
            _validate_intent(intent, COLUMNS)
        self.assertIn("不支持参数", str(ctx.exception))

    def test_reject_missing_required_parameter(self):
        intent = {"tool": "calculate_metrics", "parameters": {"column": "销售额"}}
        with self.assertRaises(ValueError) as ctx:
            _validate_intent(intent, COLUMNS)
        self.assertIn("缺少必要参数", str(ctx.exception))

    def test_reject_fabricated_column(self):
        intent = {"tool": "calculate_metrics", "parameters": {"column": "不存在的列", "metrics": ["sum"]}}
        with self.assertRaises(ValueError) as ctx:
            _validate_intent(intent, COLUMNS)
        self.assertIn("不存在", str(ctx.exception))

    def test_reject_illegal_parameter_values(self):
        base = {"tool": "sort_and_rank", "parameters": {"column": "销售额", "ascending": False, "top_n": 5}}
        bad_cases = [
            {"top_n": 0}, {"top_n": 101}, {"top_n": True}, {"top_n": "10"},
            {"ascending": "false"},
        ]
        for override in bad_cases:
            intent = {"tool": "sort_and_rank", "parameters": {**base["parameters"], **override}}
            with self.assertRaises(ValueError):
                _validate_intent(intent, COLUMNS)

        with self.assertRaises(ValueError):
            _validate_intent({
                "tool": "analyze_trend",
                "parameters": {
                    "date_column": "订单日期", "value_column": "销售额",
                    "frequency": "Y", "aggregation": "sum",
                },
            }, COLUMNS)
        with self.assertRaises(ValueError):
            _validate_intent({
                "tool": "filter_data",
                "parameters": {"column": "销售额", "operator": "LIKE", "value": 1},
            }, COLUMNS)


class TestKeywordFastPath(unittest.TestCase):
    def test_group_aggregate_pattern(self):
        intent = _keyword_intent("按商品类别统计销售额总和", COLUMNS, NUMERIC_COLUMNS)
        self.assertEqual(intent["tool"], "group_and_aggregate")
        self.assertEqual(intent["parameters"], {
            "group_by": "商品类别", "value_column": "销售额", "aggregation": "sum",
        })
        _validate_intent(intent, COLUMNS)

    def test_metrics_pattern(self):
        intent = _keyword_intent("计算销售额的总和、平均值和最大值", COLUMNS, NUMERIC_COLUMNS)
        self.assertEqual(intent["tool"], "calculate_metrics")
        self.assertEqual(intent["parameters"]["metrics"], ["sum", "mean", "max"])
        _validate_intent(intent, COLUMNS)

    def test_rank_pattern_clamps_top_n(self):
        intent = _keyword_intent("销售额前 200 笔", COLUMNS, NUMERIC_COLUMNS)
        self.assertEqual(intent["tool"], "sort_and_rank")
        self.assertEqual(intent["parameters"]["top_n"], 100)
        _validate_intent(intent, COLUMNS)

    def test_uncertain_questions_fall_back_to_llm(self):
        for question in [
            "",
            "帮我分析一下业务",
            "三月和八月的销售额对比",
            "按商品类别统计销售额总和并对比各渠道的退款金额变化趋势以及影响因素",
        ]:
            self.assertIsNone(_keyword_intent(question, COLUMNS, NUMERIC_COLUMNS))


class TestExecutor(unittest.TestCase):
    def test_clarification_does_not_call_tool(self):
        intent = {
            "needs_clarification": True,
            "reason": "请明确要分析哪个字段",
            "tool": "calculate_metrics",
            "parameters": {"column": "销售额", "metrics": ["sum"]},
        }
        with patch.dict(TOOL_REGISTRY, {"calculate_metrics": lambda **kw: self.fail("不应调用工具")}):
            out = execute_analysis(DF, intent)
        self.assertEqual(out["success"], False)
        self.assertEqual(out["status"], "needs_clarification")

    def test_unknown_tool_rejected(self):
        with self.assertRaises(ValueError):
            execute_analysis(DF, {"tool": "delete_all_data", "parameters": {}})

    def test_empty_dataframe_rejected(self):
        with self.assertRaises(ValueError):
            execute_analysis(pd.DataFrame(), {"tool": "calculate_metrics", "parameters": {"column": "销售额", "metrics": ["sum"]}})

    def test_successful_execution_records_data_scope(self):
        intent = {
            "tool": "group_and_aggregate",
            "parameters": {"group_by": "商品类别", "value_column": "销售额", "aggregation": "sum"},
        }
        out = execute_analysis(DF, intent)
        self.assertEqual(out["success"], True)
        self.assertEqual(out["status"], "completed")
        self.assertEqual(out["tool"], "group_and_aggregate")
        self.assertEqual(out["data_scope"]["dataset_row_count"], 5)
        self.assertEqual(out["data_scope"]["dataset_column_count"], 5)
        self.assertEqual(out["data_scope"]["used_columns"], ["商品类别", "销售额"])
        self.assertNotIn("results", out["data_scope"])
        self.assertEqual(len(out["result"]["results"]), 2)

    def test_tool_error_is_wrapped(self):
        with patch.dict(TOOL_REGISTRY, {"calculate_metrics": lambda **kw: (_ for _ in ()).throw(ValueError("坏了"))}):
            with self.assertRaises(RuntimeError) as ctx:
                execute_analysis(DF, {"tool": "calculate_metrics", "parameters": {"column": "销售额"}})
        self.assertIn("执行失败", str(ctx.exception))


class TestSampleDataIntegration(unittest.TestCase):
    def test_sample_data_basic_analysis(self):
        path = PROJECT_ROOT / "data" / "sample_data.xlsx"
        if not path.exists():
            self.skipTest("示例数据不存在")
        df = pd.read_excel(path, sheet_name=0)
        self.assertEqual(df.shape, (1013, 18))
        out = execute_analysis(df, {
            "tool": "calculate_metrics",
            "parameters": {"column": "销售额", "metrics": ["sum", "mean"]},
        })
        self.assertEqual(out["success"], True)
        # 示例数据含 1 条带千分位的文本型销售额（"10,998"），
        # 未清洗时会被 coerce 为 NaN，因此有效数值记录为 1012 条
        self.assertEqual(out["result"]["valid_count"], 1012)
        self.assertGreater(out["result"]["results"]["sum"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
