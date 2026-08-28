from __future__ import annotations

import unittest
from typing import Any, Mapping

from aiworkstation_osi.full_radar_provider import FullRadarHttpProvider
from aiworkstation_osi.http_provider import JsonResponse
from aiworkstation_osi.tools import ToolRegistry


class RecordingTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> JsonResponse:
        method_upper = method.upper()
        query_dict = dict(query or {})
        body_dict = dict(body or {})
        self.calls.append((method_upper, path, query_dict, body_dict))
        status = 200
        if method_upper == "POST" and path.endswith("/selector/tasks"):
            self.assert_selector_body(body_dict)
            status = 202
            payload: dict[str, Any] = {"task_id": "task123", "status": "queued"}
        elif method_upper == "GET" and path.endswith("/selector/tasks/task123"):
            payload = {
                "task_id": "task123",
                "status": "completed",
                "result": {
                    "evidence_status": "available",
                    "result_kind": "project_list",
                    "items": [
                        {
                            "id": "ragflow",
                            "owner": "infiniflow",
                            "repo": "ragflow",
                            "full_name": "infiniflow/ragflow",
                        }
                    ],
                    "near_matches": [],
                },
            }
        elif method_upper == "GET" and path.endswith("/projects"):
            payload = {
                "snapshot_id": "snapshot-1",
                "items": [
                    {
                        "id": "ragflow",
                        "owner": "infiniflow",
                        "repo": "ragflow",
                        "full_name": "infiniflow/ragflow",
                    }
                ],
            }
        elif method_upper == "GET" and path.endswith("/projects/ragflow"):
            payload = {
                "snapshot_id": "snapshot-1",
                "item": {
                    "id": "ragflow",
                    "owner": "infiniflow",
                    "repo": "ragflow",
                    "full_name": "infiniflow/ragflow",
                    "name": "RAGFlow",
                    "stars": 100,
                    "updated_at": "2026-08-08T00:00:00Z",
                    "archived": False,
                    "interpretation": {
                        "coverage_level": "EN_L2",
                        "transparency": {},
                    },
                },
            }
        else:
            raise AssertionError((method, path, query_dict, body_dict, timeout))
        return JsonResponse(
            status=status,
            headers={"content-type": "application/json"},
            payload=payload,
            url="https://example.test" + path,
            observed_at="2026-08-09T00:00:00Z",
        )

    @staticmethod
    def assert_selector_body(body: Mapping[str, Any]) -> None:
        if body.get("use_model") is not False:
            raise AssertionError("selector must keep publisher model disabled")
        if not str(body.get("query") or "").strip():
            raise AssertionError("selector query is required")


class FullRadarSelectorTaskTests(unittest.TestCase):
    def test_search_uses_task_api_and_hides_ephemeral_task_id(self) -> None:
        transport = RecordingTransport()
        provider = FullRadarHttpProvider(
            "https://example.test",
            transport=transport,
            timeout=30,
            hydrate_limit=3,
        )
        result = ToolRegistry(provider).invoke(
            "search_ai_projects",
            {"query": "Find RAG", "constraints": {}, "locale": "en"},
        )

        paths = [path for _method, path, _query, _body in transport.calls]
        self.assertIn("/api/v1/ai/githubai/selector/tasks", paths)
        self.assertIn("/api/v1/ai/githubai/selector/tasks/task123", paths)
        self.assertNotIn("/api/v1/ai/githubai/selector", paths)
        self.assertEqual(result.data["total"], 1)
        self.assertEqual(result.data["projects"][0]["project_id"], "infiniflow/ragflow")
        self.assertEqual(
            result.data["selector_url"],
            "https://example.test/api/v1/ai/githubai/selector/tasks",
        )
        self.assertNotIn("task123", result.data["selector_url"])

    def test_no_match_uses_directory_fallback_and_revalidates_hard_requirements(self) -> None:
        class FallbackTransport:
            def request(
                self,
                method: str,
                path: str,
                *,
                query: Mapping[str, Any] | None = None,
                body: Mapping[str, Any] | None = None,
                timeout: float = 30.0,
            ) -> JsonResponse:
                query_data = dict(query or {})
                if method == "POST" and path.endswith("/selector/tasks"):
                    payload: dict[str, Any] = {"task_id": "fallback123", "status": "queued"}
                    status = 202
                elif method == "GET" and path.endswith("/selector/tasks/fallback123"):
                    payload = {
                        "status": "completed",
                        "result": {
                            "evidence_status": "available",
                            "result_kind": "no_match",
                            "items": [],
                            "near_matches": [],
                            "no_match_reason": "No selector match.",
                            "snapshot_id": "snapshot-1",
                        },
                    }
                    status = 200
                elif method == "GET" and path.endswith("/projects"):
                    card = {
                        "id": "owner-sample",
                        "owner": "owner",
                        "repo": "sample",
                        "full_name": "owner/sample",
                        "name": "owner/sample",
                        "resource_type": "application",
                        "categories": ["rag"],
                        "use_cases": ["enterprise-rag"],
                        "audiences": ["enterprise_team"],
                    }
                    payload = {
                        "snapshot_id": "snapshot-1",
                        "items": [card],
                        "total": 1,
                    }
                    status = 200
                elif method == "GET" and path.endswith("/projects/owner-sample"):
                    payload = {
                        "snapshot_id": "snapshot-1",
                        "item": {
                            "full_name": "owner/sample",
                            "owner": "owner",
                            "repo": "sample",
                            "name": "Sample",
                            "summary": "Enterprise RAG application with visual workflows.",
                            "archived": False,
                            "interpretation": {
                                "coverage_level": "EN_L2",
                                "transparency": {
                                    "source_updated_at": "2026-08-08T00:00:00Z",
                                    "sources": [
                                        {
                                            "source_label": "README",
                                            "source_path": "README.md",
                                            "excerpt": "Run the self-hosted service with Docker Compose.",
                                        },
                                        {
                                            "source_label": "README",
                                            "source_path": "README.md",
                                            "excerpt": "Open http://localhost:3000 in your browser.",
                                        },
                                        {
                                            "source_label": "README",
                                            "source_path": "README.md",
                                            "excerpt": "Build applications with a low-code visual workflow.",
                                        },
                                    ],
                                },
                            },
                        },
                    }
                    status = 200
                else:
                    raise AssertionError((method, path, query_data, body, timeout))
                return JsonResponse(
                    status=status,
                    headers={"content-type": "application/json"},
                    payload=payload,
                    url="https://example.test" + path,
                    observed_at="2026-08-09T00:00:00Z",
                )

        provider = FullRadarHttpProvider(
            "https://example.test",
            transport=FallbackTransport(),
            timeout=30,
            hydrate_limit=3,
        )
        result = ToolRegistry(provider).invoke(
            "search_ai_projects",
            {
                "query": "Find an enterprise RAG knowledge base",
                "constraints": [
                    {"id": "self_hosted", "value": True, "polarity": "required"},
                    {"id": "docker", "value": True, "polarity": "required"},
                    {"id": "web_ui", "value": True, "polarity": "required"},
                    {"id": "low_code", "value": True, "polarity": "preferred"},
                ],
                "locale": "en",
            },
        )

        self.assertEqual(result.data["result_kind"], "verified_projects")
        self.assertEqual(result.data["upstream_result_kind"], "no_match")
        self.assertEqual(result.data["upstream_no_match_reason"], "No selector match.")
        self.assertEqual(result.data["no_match_reason"], "")
        self.assertTrue(result.data["directory_fallback"]["used"])
        self.assertEqual(result.data["projects"][0]["project_id"], "owner/sample")
        evaluation = result.data["constraint_evaluations"]["owner/sample"]
        self.assertEqual(evaluation["self_hosted"]["status"], "verified-match")
        self.assertEqual(evaluation["docker"]["status"], "verified-match")
        self.assertEqual(evaluation["web_ui"]["status"], "verified-match")
        self.assertEqual(evaluation["low_code"]["status"], "verified-match")


if __name__ == "__main__":
    unittest.main()
