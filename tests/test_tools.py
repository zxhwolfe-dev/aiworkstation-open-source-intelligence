from __future__ import annotations

import unittest

from aiworkstation_osi.app import create_default_registry, invoke_tool
from aiworkstation_osi.errors import InvalidInputError, UnknownToolError
from aiworkstation_osi.tools import (
    MAX_STRUCTURED_CONTAINER_ITEMS,
    MAX_STRUCTURED_DEPTH,
    MAX_STRUCTURED_STRING_LENGTH,
)


class ToolRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = create_default_registry()

    def test_registry_exposes_exact_public_tool_set(self) -> None:
        self.assertEqual(
            [spec.name for spec in self.registry.specs],
            [
                "search_ai_projects",
                "get_project_facts",
                "get_license_evidence",
                "compare_ai_projects",
                "find_alternatives",
                "compose_ai_stack",
                "get_radar_overview",
                "browse_radar_projects",
                "browse_radar_skills",
            ],
        )

    def test_search_returns_contract_envelope_and_mock_warning(self) -> None:
        payload = invoke_tool(
            "search_ai_projects",
            {
                "query": "self-hosted RAG with Docker and web UI",
                "constraints": [{"id": "deployment", "value": "self-hosted", "polarity": "required"}],
                "request_id": "search-1",
            },
        )

        self.assertEqual(payload["tool"], "search_ai_projects")
        self.assertEqual(payload["request_id"], "search-1")
        self.assertGreaterEqual(payload["data"]["total"], 1)
        self.assertEqual(payload["verified_facts"], [])
        self.assertIn("fixture data", payload["unknowns"][0])
        self.assertEqual(payload["risks"][0]["code"], "MOCK_DATA")

    def test_constraints_reject_alias_and_semantic_duplicates(self) -> None:
        for constraints in (
            [
                {"id": "web_ui", "value": True, "polarity": "required"},
                {"id": "web-ui", "value": True, "polarity": "required"},
            ],
            [
                {"id": "docker", "value": True, "polarity": "required"},
                {"id": "deployment", "value": "docker", "polarity": "required"},
            ],
        ):
            with self.subTest(constraints=constraints):
                with self.assertRaises(InvalidInputError) as raised:
                    self.registry.invoke(
                        "search_ai_projects",
                        {"query": "enterprise RAG", "constraints": constraints},
                    )
                self.assertIn("semantically duplicate", raised.exception.message)

    def test_required_deployment_rejects_free_form_value_before_provider(self) -> None:
        with self.assertRaises(InvalidInputError) as raised:
            self.registry.invoke(
                "search_ai_projects",
                {
                    "query": "enterprise RAG",
                    "constraints": [{"id": "deployment", "value": "Docker or Docker Compose", "polarity": "required"}],
                },
            )
        self.assertEqual(raised.exception.code, "INVALID_INPUT")
        self.assertIn("docker", raised.exception.details["allowed_deployment_values"])

    def test_radar_overview_exposes_navigation_dimensions(self) -> None:
        payload = invoke_tool("get_radar_overview", {"locale": "en"})
        self.assertEqual(payload["tool"], "get_radar_overview")
        self.assertTrue(payload["data"]["rankings"])
        self.assertTrue(payload["data"]["collections"])
        self.assertTrue(payload["data"]["categories"])
        self.assertTrue(payload["data"]["scenarios"])
        self.assertIn("MOCK_DATA", {risk["code"] for risk in payload["risks"]})

    def test_radar_project_browser_filters_and_paginates(self) -> None:
        payload = invoke_tool(
            "browse_radar_projects",
            {
                "category": "rag",
                "deployment": "docker",
                "limit": 1,
                "offset": 0,
                "locale": "en",
            },
        )
        self.assertEqual(payload["tool"], "browse_radar_projects")
        self.assertEqual(len(payload["data"]["items"]), 1)
        self.assertGreaterEqual(payload["data"]["total"], 1)
        self.assertEqual(payload["data"]["limit"], 1)

    def test_radar_skills_browser_searches_mock_library(self) -> None:
        payload = invoke_tool(
            "browse_radar_skills",
            {"query": "comparison", "limit": 10, "locale": "en"},
        )
        self.assertEqual(payload["tool"], "browse_radar_skills")
        self.assertEqual(payload["data"]["total"], 1)
        self.assertEqual(payload["data"]["items"][0]["id"], "open-source-project-comparison")

    def test_browse_tools_bound_pagination_and_fields(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke("browse_radar_projects", {"limit": 51})
        with self.assertRaises(InvalidInputError):
            self.registry.invoke("browse_radar_skills", {"offset": -1})
        with self.assertRaises(InvalidInputError):
            self.registry.invoke("browse_radar_projects", {"private_admin": True})

    def test_license_tool_always_marks_legal_boundary(self) -> None:
        payload = invoke_tool(
            "get_license_evidence",
            {"project_id": "infiniflow/ragflow"},
        )

        codes = {risk["code"] for risk in payload["risks"]}
        self.assertIn("NOT_LEGAL_ADVICE", codes)
        self.assertIn("MOCK_DATA", codes)

    def test_comparison_requires_two_unique_projects(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke(
                "compare_ai_projects",
                {"project_ids": ["langgenius/dify", "langgenius/dify"]},
            )

    def test_unknown_tool_is_rejected(self) -> None:
        with self.assertRaises(UnknownToolError):
            self.registry.invoke("delete_repository", {})

    def test_stack_planner_keeps_analysis_out_of_verified_facts(self) -> None:
        payload = invoke_tool(
            "compose_ai_stack",
            {
                "business_goal": "Build an internal document question-answering system",
                "constraints": [{"id": "deployment", "value": "self-hosted", "polarity": "required"}],
            },
        )

        self.assertEqual(payload["verified_facts"], [])
        self.assertTrue(payload["recommendations"])
        self.assertIn("INTEGRATION_NOT_VERIFIED", {risk["code"] for risk in payload["risks"]})

    def test_search_rejects_invalid_locale_and_removed_source_mode(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke("search_ai_projects", {"query": "RAG", "locale": "fr"})
        with self.assertRaises(InvalidInputError):
            self.registry.invoke("search_ai_projects", {"query": "RAG", "source_mode": "sometimes"})

    def test_tools_reject_undeclared_fields(self) -> None:
        with self.assertRaises(InvalidInputError) as context:
            self.registry.invoke(
                "get_project_facts",
                {"project_id": "langgenius/dify", "execute_repository": True},
            )
        self.assertIn("execute_repository", context.exception.details["unsupported_fields"])

    def test_arguments_must_be_an_object(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke("search_ai_projects", ["RAG"])  # type: ignore[arg-type]

    def test_request_id_is_not_silently_truncated(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke(
                "search_ai_projects",
                {"query": "RAG", "request_id": "x" * 129},
            )

    def test_nested_json_compatible_constraints_are_accepted(self) -> None:
        result = self.registry.invoke(
            "search_ai_projects",
            {
                "query": "private RAG",
                "constraints": [{"id": "use_case", "value": {"required": ["docker", "self-hosted"]}, "polarity": "preferred"}, {"id": "budget", "value": 1000, "polarity": "preferred"}, {"id": "offline", "value": True, "polarity": "excluded"}],
            },
        )
        self.assertEqual(result.tool, "search_ai_projects")

    def test_structured_inputs_reject_excessive_depth(self) -> None:
        value: object = "leaf"
        for index in range(MAX_STRUCTURED_DEPTH + 2):
            value = {f"level_{index}": value}
        with self.assertRaises(InvalidInputError) as context:
            self.registry.invoke(
                "search_ai_projects",
                {"query": "RAG", "constraints": [{"id": "nested", "value": value, "polarity": "required"}]},
            )
        self.assertIn("nesting depth", context.exception.message)

    def test_structured_inputs_reject_oversized_strings_and_arrays(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke(
                "search_ai_projects",
                {
                    "query": "RAG",
                    "constraints": [{"id": "note", "value": "x" * (MAX_STRUCTURED_STRING_LENGTH + 1), "polarity": "required"}],
                },
            )
        with self.assertRaises(InvalidInputError):
            self.registry.invoke(
                "search_ai_projects",
                {
                    "query": "RAG",
                    "constraints": [{"id": "targets", "value": list(range(MAX_STRUCTURED_CONTAINER_ITEMS + 1)), "polarity": "required"}],
                },
            )

    def test_structured_inputs_reject_non_json_and_non_finite_values(self) -> None:
        with self.assertRaises(InvalidInputError) as non_json:
            self.registry.invoke(
                "compare_ai_projects",
                {
                    "project_ids": ["one/project", "two/project"],
                    "context": {"unsupported": {"set-value"}},
                },
            )
        self.assertIn("JSON-compatible", non_json.exception.message)

        with self.assertRaises(InvalidInputError) as non_finite:
            self.registry.invoke(
                "search_ai_projects",
                {"query": "RAG", "constraints": [{"id": "weight", "value": float("nan"), "polarity": "required"}]},
            )
        self.assertIn("non-finite", non_finite.exception.message)

    def test_structured_inputs_reject_invalid_keys(self) -> None:
        with self.assertRaises(InvalidInputError):
            self.registry.invoke(
                "search_ai_projects",
                {"query": "RAG", "constraints": [{"id": "bad\nkey", "value": "value", "polarity": "required"}]},
            )


if __name__ == "__main__":
    unittest.main()
