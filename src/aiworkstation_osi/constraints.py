"""Canonical typed-constraint vocabulary shared by transports and providers."""

from __future__ import annotations

from typing import Any

CONSTRAINT_ALIASES = {
    "local": "self_hosted",
    "self-hosted": "self_hosted",
    "private_deployment": "self_hosted",
    "private-deployment": "self_hosted",
    "on_prem": "self_hosted",
    "on-prem": "self_hosted",
    "webui": "web_ui",
    "web-ui": "web_ui",
    "low-code": "low_code",
}
QUERY_CONSTRAINTS = frozenset(
    {
        "self_hosted",
        "docker",
        "web_ui",
        "no_code",
        "low_code",
        "privacy",
        "chinese",
        "free",
        "python",
        "cloud_only",
        "offline_only",
    }
)
FILTER_CONSTRAINTS = frozenset(
    {"deployment", "category", "use_case", "resource_type", "license_name", "layer"}
)
CANONICAL_CONSTRAINT_IDS = QUERY_CONSTRAINTS | FILTER_CONSTRAINTS
ALLOWED_DEPLOYMENT_VALUES = (
    "docker",
    "self-hosted",
    "self_hosted",
    "local",
    "on-prem",
    "on_prem",
)


def canonical_constraint_id(value: Any) -> str:
    """Normalize a constraint alias without changing its value or polarity."""
    rendered = str(value or "").strip().lower()
    return CONSTRAINT_ALIASES.get(rendered, rendered)


def semantic_constraint_id(identifier: Any, value: Any) -> str:
    """Return the canonical condition used to detect equivalent duplicates."""
    canonical = canonical_constraint_id(identifier)
    if canonical != "deployment":
        return canonical
    deployment = str(value or "").strip().lower()
    if deployment == "docker":
        return "docker"
    if deployment in {"local", "self-hosted", "self_hosted", "on-prem", "on_prem"}:
        return "self_hosted"
    return canonical
