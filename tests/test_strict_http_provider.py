from __future__ import annotations

import unittest
import urllib.error
from io import BytesIO
from typing import Any, Callable, Mapping
from unittest.mock import patch

from aiworkstation_osi.errors import ProviderUnavailableError, UpstreamContractError
from aiworkstation_osi.http_provider import JsonResponse
from aiworkstation_osi.strict_http_provider import (
    AIWorkstationHttpProvider,
    SafeUrllibJsonTransport,
)


class RouterTransport:
    def __init__(
        self,
        handler: Callable[[str, str, Mapping[str, Any], Mapping[str, Any]], tuple[int, Mapping[str, Any]]],
    ) -> None:
        self.handler = handler

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> JsonResponse:
        status, payload = self.handler(method, path, dict(query or {}), dict(body or {}))
        return JsonResponse(
            status=status,
            headers={},
            payload=dict(payload),
            url="https://example.test" + path,
            observed_at="2026-08-06T14:00:00Z",
        )


def project_card() -> dict[str, Any]:
    return {
        "id": "sample",
        "owner": "owner",
        "repo": "sample",
        "full_name": "owner/sample",
    }


def project_detail(
    license_name: Any,
    *,
    direct_license_evidence: bool = True,
) -> dict[str, Any]:
    sources = [
        {
            "source_label": "README",
            "source_path": "README.md",
            "section_heading": "Deployment",
            "excerpt": "Run the service with Docker.",
        }
    ]
    if direct_license_evidence:
        sources.append(
            {
                "source_label": "License",
                "source_path": "LICENSE",
                "section_heading": "License",
                "excerpt": "Licensed under the Apache License, Version 2.0.",
            }
        )
    return {
        "owner": "owner",
        "repo": "sample",
        "full_name": "owner/sample",
        "name": "Sample",
        "license": license_name,
        "deployment": ["docker"],
        "updated_at": "2026-08-05T00:00:00Z",
        "archived": False,
        "interpretation": {
            "coverage_level": "EN_L2",
            "transparency": {
                "published_at": "2026-08-05T10:00:00Z",
                "source_updated_at": "2026-08-05T09:30:00Z",
                "quality_label": "Deterministically validated and independently reviewed",
                "sources": sources,
            },
        },
    }


def detail_handler(license_name: Any, *, direct_license_evidence: bool = True):
    def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
        if path.endswith("/projects"):
            return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
        if path.endswith("/projects/sample"):
            return 200, {
                "snapshot_id": "snapshot-1",
                "item": project_detail(
                    license_name,
                    direct_license_evidence=direct_license_evidence,
                ),
            }
        raise AssertionError((method, path, query, body))

    return handler


class StrictHttpProviderTests(unittest.TestCase):
    def test_readme_claims_become_constraint_specific_verified_facts(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(detail_handler("Apache-2.0")),
        )
        output = provider.get_project_facts({"project_id": "owner/sample", "locale": "en"})

        self.assertEqual(output.data["constraint_evidence"]["docker"]["status"], "verified-match")
        self.assertEqual(output.data["constraint_evidence"]["self_hosted"]["status"], "verified-match")
        self.assertEqual(output.data["constraint_evidence"]["web_ui"]["status"], "unknown")
        fields = {fact.field for fact in output.verified_facts}
        self.assertIn("docker", fields)
        self.assertIn("self_hosted", fields)
        self.assertNotIn("web_ui", fields)
        self.assertFalse(any(value.startswith("Deployment support") for value in output.unknowns))

    def test_negated_readme_claims_never_become_verified_matches(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/projects"):
                return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
            if path.endswith("/projects/sample"):
                item = project_detail("Apache-2.0")
                item["deployment"] = []
                item["interpretation"]["transparency"]["sources"][0]["excerpt"] = (
                    "Docker is not supported. This is not a self-hosted service, has no Web UI, "
                    "and is not a low-code or no-code platform."
                )
                return 200, {"snapshot_id": "snapshot-1", "item": item}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.get_project_facts({"project_id": "owner/sample", "locale": "en"})

        for field in ("docker", "self_hosted", "web_ui", "no_code", "low_code"):
            self.assertNotEqual(
                output.data["constraint_evidence"][field]["status"],
                "verified-match",
            )
            self.assertFalse(any(fact.field == field for fact in output.verified_facts))

    def test_direct_license_source_becomes_verified_fact_with_official_url(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(detail_handler("Apache-2.0")),
        )
        output = provider.get_license_evidence({"project_id": "owner/sample", "locale": "en"})

        self.assertEqual(output.data["license"], "Apache-2.0")
        self.assertEqual(output.data["evidence_status"], "verified")
        self.assertEqual(output.data["evidence_count"], 1)
        self.assertEqual(len(output.verified_facts), 1)
        fact = output.verified_facts[0]
        self.assertEqual(fact.field, "license")
        self.assertEqual(fact.evidence[0].source_type, "official_license_source")
        self.assertEqual(
            fact.evidence[0].source_url,
            "https://github.com/owner/sample/blob/HEAD/LICENSE",
        )
        self.assertEqual(fact.evidence[0].observed_at, "2026-08-05T09:30:00Z")

    def test_license_label_without_direct_source_is_downgraded_to_unknown(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(
                detail_handler("Apache-2.0", direct_license_evidence=False)
            ),
        )
        detail = provider.get_project_facts({"project_id": "owner/sample", "locale": "en"})
        license_output = provider.get_license_evidence(
            {"project_id": "owner/sample", "locale": "en"}
        )

        self.assertNotIn("license", detail.data["project"])
        self.assertFalse(any(fact.field == "license" for fact in detail.verified_facts))
        self.assertEqual(detail.data["license_evidence_status"], "unknown")
        self.assertIsNone(license_output.data["license"])
        self.assertEqual(license_output.data["evidence_status"], "unknown")
        self.assertTrue(any("direct License evidence" in value for value in license_output.unknowns))
        self.assertIn("LICENSE_UNVERIFIED", {risk.code for risk in license_output.risks})

    def test_dedicated_license_evidence_contract_is_supported(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/projects"):
                return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
            if path.endswith("/projects/sample"):
                item = project_detail("Apache-2.0", direct_license_evidence=False)
                item["license_evidence"] = {
                    "sources": [
                        {
                            "kind": "license",
                            "path": "LICENSE",
                            "target_ref": "abc123def456",
                            "excerpt": "Licensed under the Apache License, Version 2.0.",
                            "observed_at": "2026-08-05T09:30:00Z",
                        }
                    ]
                }
                return 200, {"snapshot_id": "snapshot-1", "item": item}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.get_license_evidence({"project_id": "owner/sample", "locale": "en"})

        self.assertEqual(output.data["license"], "Apache-2.0")
        self.assertEqual(output.data["evidence_status"], "verified")
        self.assertEqual(
            output.verified_facts[0].evidence[0].source_url,
            "https://github.com/owner/sample/blob/abc123def456/LICENSE",
        )

    def test_cross_repository_evidence_url_is_not_trusted(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/projects"):
                return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
            if path.endswith("/projects/sample"):
                item = project_detail("Apache-2.0", direct_license_evidence=False)
                item["license_evidence"] = {
                    "sources": [
                        {
                            "kind": "license",
                            "path": "LICENSE",
                            "source_url": "https://github.com/unrelated/repository/blob/main/LICENSE",
                            "excerpt": "Licensed under the Apache License, Version 2.0.",
                        }
                    ]
                }
                return 200, {"snapshot_id": "snapshot-1", "item": item}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.get_license_evidence({"project_id": "owner/sample", "locale": "en"})

        self.assertIsNone(output.data["license"])
        self.assertEqual(output.data["evidence_status"], "unknown")
        self.assertFalse(output.verified_facts)

    def test_required_constraints_are_rechecked_after_selector_hydration(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/selector"):
                return 200, {
                    "evidence_status": "available",
                    "result_kind": "project_list",
                    "items": [project_card()],
                    "near_matches": [],
                }
            if path.endswith("/projects"):
                return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
            if path.endswith("/projects/sample"):
                return 200, {"snapshot_id": "snapshot-1", "item": project_detail("Apache-2.0")}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.search_projects(
            {
                "query": "RAG",
                "constraints": [
                    {"id": "docker", "value": True, "polarity": "required"},
                    {"id": "web_ui", "value": True, "polarity": "required"},
                ],
                "locale": "en",
            }
        )

        self.assertEqual(output.data["projects"], [])
        self.assertEqual(output.data["result_kind"], "near_matches")
        blockers = output.data["near_matches"][0]["blocking_constraints"]
        self.assertEqual(blockers, [{"id": "web_ui", "status": "unknown"}])

    def test_same_snapshot_field_mismatch_is_not_promoted(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/projects"):
                return 200, {
                    "snapshot_id": "snapshot-1",
                    "items": [{**project_card(), "stars": 999}],
                }
            if path.endswith("/projects/sample"):
                item = project_detail("Apache-2.0")
                item["stars"] = 123
                return 200, {"snapshot_id": "snapshot-1", "item": item}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.get_project_facts({"project_id": "owner/sample", "locale": "en"})

        self.assertNotIn("stars", output.data["project"])
        self.assertEqual(output.data["snapshot_consistency"], "partial")
        self.assertEqual(output.data["snapshot_mismatches"]["stars"], {"listing": 999, "detail": 123})
        self.assertFalse(any(fact.field == "stars" for fact in output.verified_facts))
        self.assertIn("SNAPSHOT_FIELD_MISMATCH", {risk.code for risk in output.risks})

    def test_comparison_matrix_uses_criterion_specific_evidence_states(self) -> None:
        cards = {
            "owner/sample": project_card(),
            "owner/other": {
                "id": "other",
                "owner": "owner",
                "repo": "other",
                "full_name": "owner/other",
            },
        }

        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/projects"):
                requested = str(query.get("q") or "")
                return 200, {"snapshot_id": "snapshot-1", "items": [cards[requested]]}
            if path.endswith("/projects/sample"):
                return 200, {"snapshot_id": "snapshot-1", "item": project_detail("Apache-2.0")}
            if path.endswith("/projects/other"):
                item = project_detail("MIT")
                item.update({"full_name": "owner/other", "repo": "other", "name": "Other"})
                return 200, {"snapshot_id": "snapshot-1", "item": item}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.compare_projects(
            {
                "project_ids": ["owner/sample", "owner/other"],
                "criteria": ["Docker", "Web UI", "License", "Enterprise fit"],
                "context": {"use_case": "internal knowledge base"},
                "locale": "en",
            }
        )

        row = output.data["comparison_matrix"]["owner/sample"]
        self.assertEqual(row["Docker"]["status"], "verified-match")
        self.assertEqual(row["Web UI"]["status"], "unknown")
        self.assertEqual(row["License"]["status"], "verified-match")
        self.assertEqual(row["Enterprise fit"]["status"], "unknown")
        self.assertTrue(row["Docker"]["evidence"])
        self.assertEqual(output.data["context"], {"use_case": "internal knowledge base"})

    def test_unknown_license_sentinel_is_not_promoted_to_verified_fact(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(detail_handler("NOASSERTION")),
        )
        output = provider.get_license_evidence({"project_id": "owner/sample", "locale": "en"})

        self.assertIsNone(output.data["license"])
        self.assertEqual(output.data["observed_license_label"], "NOASSERTION")
        self.assertEqual(output.data["evidence_status"], "unknown")
        self.assertFalse(output.verified_facts)
        self.assertTrue(any("License evidence" in value for value in output.unknowns))
        self.assertIn("LICENSE_UNVERIFIED", {risk.code for risk in output.risks})

    def test_mapping_license_is_normalized_and_non_standard_label_is_flagged(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(detail_handler({"spdx_id": "OTHER", "name": "Custom terms"})),
        )
        output = provider.get_license_evidence({"project_id": "owner/sample", "locale": "en"})

        self.assertEqual(output.data["license"], "OTHER")
        self.assertEqual(output.verified_facts[0].value, "OTHER")
        self.assertIn("NON_STANDARD_LICENSE", {risk.code for risk in output.risks})

    def test_license_tool_does_not_leak_unrelated_detail_unknowns(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/projects"):
                return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
            if path.endswith("/projects/sample"):
                item = project_detail("Apache-2.0")
                item.pop("deployment", None)
                item.pop("updated_at", None)
                return 200, {"snapshot_id": "snapshot-1", "item": item}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.get_license_evidence({"project_id": "owner/sample", "locale": "en"})

        self.assertEqual(output.data["license"], "Apache-2.0")
        self.assertEqual(output.unknowns, ())

    def test_retryable_http_status_is_provider_unavailable(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(lambda *_args: (429, {"detail": "rate limited"})),
        )
        with self.assertRaises(ProviderUnavailableError) as context:
            provider.get_project_facts({"project_id": "owner/sample", "locale": "en"})
        self.assertTrue(context.exception.retryable)

    def test_redirect_status_from_any_transport_fails_closed(self) -> None:
        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(lambda *_args: (302, {"detail": "moved"})),
        )
        with self.assertRaises(UpstreamContractError) as context:
            provider.get_project_facts({"project_id": "owner/sample", "locale": "en"})
        self.assertIn("redirect", context.exception.message.lower())

    def test_same_project_cannot_be_formal_and_near_match(self) -> None:
        same_project = project_card()

        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/selector"):
                return 200, {
                    "evidence_status": "available",
                    "items": [same_project],
                    "near_matches": [
                        {
                            "status": "near_match",
                            "project": same_project,
                            "blocking_constraints": [
                                {"id": "license", "status": "unverified"}
                            ],
                        }
                    ],
                }
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        with self.assertRaises(UpstreamContractError):
            provider.search_projects({"query": "RAG", "constraints": {}, "locale": "en"})

    def test_selector_internal_publication_fields_fail_closed(self) -> None:
        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/selector"):
                return 200, {
                    "evidence_status": "available",
                    "items": [],
                    "no_match_reason": "No exact match.",
                    "source_hash": "must-not-leak",
                }
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        with self.assertRaises(UpstreamContractError) as context:
            provider.search_projects({"query": "RAG", "constraints": {}, "locale": "en"})
        self.assertIn("source_hash", context.exception.details["fields"])

    def test_alternative_source_alias_is_resolved_before_exclusion(self) -> None:
        alternative_card = {
            "id": "alternative",
            "owner": "owner",
            "repo": "alternative",
            "full_name": "owner/alternative",
        }
        alternative_detail = {
            **project_detail("Apache-2.0"),
            "repo": "alternative",
            "full_name": "owner/alternative",
            "name": "Alternative",
        }

        def handler(method: str, path: str, query: Mapping[str, Any], body: Mapping[str, Any]):
            if path.endswith("/selector"):
                return 200, {
                    "evidence_status": "available",
                    "items": [project_card(), alternative_card],
                }
            if path.endswith("/projects"):
                requested = str(query.get("q") or "")
                if requested in {"sample", "owner/sample"}:
                    return 200, {"snapshot_id": "snapshot-1", "items": [project_card()]}
                if requested == "owner/alternative":
                    return 200, {"snapshot_id": "snapshot-1", "items": [alternative_card]}
            if path.endswith("/projects/sample"):
                return 200, {"snapshot_id": "snapshot-1", "item": project_detail("MIT")}
            if path.endswith("/projects/alternative"):
                return 200, {"snapshot_id": "snapshot-1", "item": alternative_detail}
            raise AssertionError((method, path, query, body))

        provider = AIWorkstationHttpProvider(
            "https://example.test",
            transport=RouterTransport(handler),
        )
        output = provider.find_alternatives(
            {"project_id": "sample", "constraints": {}, "locale": "en"}
        )

        self.assertEqual(output.data["source_project_id"], "owner/sample")
        self.assertEqual(output.data["total"], 1)
        self.assertEqual(output.data["alternatives"][0]["project_id"], "owner/alternative")
        self.assertFalse(
            any(fact.field.startswith("projects.owner/sample.") for fact in output.verified_facts)
        )

    def test_hydration_limit_is_not_silently_clamped(self) -> None:
        with self.assertRaises(ValueError):
            AIWorkstationHttpProvider("https://example.test", hydrate_limit=0)
        with self.assertRaises(ValueError):
            AIWorkstationHttpProvider("https://example.test", hydrate_limit=6)

    def test_html_404_is_normalized_to_empty_not_found_payload(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test/missing",
            404,
            "Not Found",
            None,
            BytesIO(b"<html>not found</html>"),
        )
        transport = SafeUrllibJsonTransport("https://example.test")
        with patch.object(transport, "_open", side_effect=error):
            response = transport.request("GET", "/missing")
        self.assertEqual(response.status, 404)
        self.assertEqual(response.payload, {})

    def test_safe_transport_rejects_redirect_without_following_it(self) -> None:
        error = urllib.error.HTTPError(
            "https://example.test/projects",
            302,
            "Found",
            {"Location": "https://redirect.invalid/elsewhere"},
            BytesIO(b"{}"),
        )
        transport = SafeUrllibJsonTransport("https://example.test")
        with patch.object(transport, "_open", side_effect=error):
            with self.assertRaises(UpstreamContractError) as context:
                transport.request("GET", "/projects")
        self.assertIn("redirect", context.exception.message.lower())
        self.assertEqual(context.exception.details["status"], 302)
        self.assertTrue(context.exception.details["location_present"])


if __name__ == "__main__":
    unittest.main()
