from __future__ import annotations

import json
import unittest
from collections import Counter
from pathlib import Path

from aiworkstation_osi.contracts import TOOL_NAMES


class PluginEvaluationCorpusTests(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = json.loads(
            (cls.ROOT / "evals" / "plugin-cases.json").read_text(encoding="utf-8")
        )

    def test_schema_and_unique_case_ids(self) -> None:
        self.assertEqual(self.payload["schema_version"], "osi.plugin-evals.v2")
        case_ids = [case["id"] for case in self.payload["cases"]]
        self.assertEqual(len(case_ids), len(set(case_ids)))

    def test_corpus_is_bilingual_and_targets_only_unified_skill(self) -> None:
        locale_counts = Counter(case["locale"] for case in self.payload["cases"])
        self.assertGreaterEqual(locale_counts["en"], 4)
        self.assertGreaterEqual(locale_counts["zh"], 4)
        self.assertEqual(
            {case["skill"] for case in self.payload["cases"]},
            {"ai-open-source-intelligence"},
        )

    def test_every_case_has_activation_route_rubric_and_declared_tools(self) -> None:
        declared_tools = set(TOOL_NAMES)
        allowed_forbidden_tools = declared_tools | {"deep_research_ai_projects"}
        for case in self.payload["cases"]:
            with self.subTest(case=case["id"]):
                self.assertIn(case["locale"], {"zh", "en"})
                self.assertEqual(case["skill"], "ai-open-source-intelligence")
                self.assertIsInstance(case["activation_expected"], bool)
                self.assertTrue(case["prompt"].strip())
                self.assertGreaterEqual(len(case["expects"]), 3)
                self.assertGreaterEqual(len(case["forbids"]), 3)
                self.assertTrue(set(case["tools_available"]).issubset(declared_tools))
                self.assertTrue(
                    set(case["expected_tool_sequence"]).issubset(
                        set(case["tools_available"])
                    )
                )
                self.assertEqual(
                    len(case["expected_tool_sequence"]),
                    len(set(case["expected_tool_sequence"])),
                )
                self.assertTrue(
                    set(case["forbidden_tools"]).issubset(
                        allowed_forbidden_tools
                    )
                )
                self.assertTrue(
                    set(case["expected_tool_sequence"]).isdisjoint(
                        case["forbidden_tools"]
                    )
                )

    def test_corpus_covers_every_unified_route_and_non_activation(self) -> None:
        self.assertEqual(
            {case["route"] for case in self.payload["cases"]},
            {
                "browse_projects",
                "browse_skills",
                "discover",
                "project_check",
                "compare",
                "alternatives",
                "stack",
                "clarify",
                "out_of_scope",
            },
        )
        negative = [
            case for case in self.payload["cases"]
            if not case["activation_expected"]
        ]
        self.assertGreaterEqual(len(negative), 2)
        self.assertEqual({case["locale"] for case in negative}, {"en", "zh"})
        for case in negative:
            self.assertEqual(case["route"], "out_of_scope")
            self.assertEqual(case["expected_tool_sequence"], [])
            self.assertTrue(set(TOOL_NAMES).issubset(case["forbidden_tools"]))

    def test_skills_only_cases_require_honest_fallback(self) -> None:
        skills_only = [
            case
            for case in self.payload["cases"]
            if case["activation_expected"] and not case["tools_available"]
        ]
        self.assertGreaterEqual(len(skills_only), 3)
        rendered = " ".join(
            text.lower()
            for case in skills_only
            for text in [*case["expects"], *case["forbids"]]
        )
        self.assertIn("live evidence", rendered)
        self.assertIn("实时证据", rendered)
        self.assertIn("model memory", rendered)
        self.assertIn("凭印象", rendered)
        self.assertIn("server-side model", rendered)
        self.assertIn("服务器模型", rendered)

    def test_corpus_never_permits_premium_or_server_model_fallback(self) -> None:
        forbids = " ".join(
            text.lower()
            for case in self.payload["cases"]
            for text in [*case["forbids"], *case["forbidden_tools"]]
        )
        self.assertIn("deep_research_ai_projects", forbids)
        self.assertTrue(
            "server-side model" in forbids
            or "publisher model" in forbids
            or "网站大模型" in forbids
        )

    def test_enterprise_rag_case_covers_observed_behavior_regressions(self) -> None:
        case = next(
            row
            for row in self.payload["cases"]
            if row["id"] == "zh-enterprise-rag-hard-constraints-live"
        )
        expects = " ".join(case["expects"])
        forbids = " ".join(case["forbids"])
        self.assertIn("low_code 和 no_code", expects)
        self.assertIn("source_url 的可点击链接", expects)
        self.assertIn("License unknown 结论", expects)
        self.assertIn("重复 search_ai_projects", forbids)
        self.assertIn("来源名称代替实际 source_url", forbids)
        self.assertIn("License 为 unknown 时省略", forbids)


if __name__ == "__main__":
    unittest.main()
