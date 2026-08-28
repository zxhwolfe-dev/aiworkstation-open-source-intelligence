"""Fail-closed HTTP adapter for AI Workstation's public Open Source Radar.

The adapter uses only public read endpoints. It never imports or executes code
from ``akaiagents`` and never calls maintenance or write routes.
"""

from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Any, Mapping, Protocol, Sequence

from .contracts import Evidence, Recommendation, Risk, VerifiedFact, utc_now_iso
from .errors import ProviderUnavailableError, UpstreamContractError
from .providers import ProviderOutput

DEFAULT_BASE_URL = "https://aiworkstation.cn"
PUBLIC_API_PREFIX = "/api/v1/ai/githubai"
_NO_CODE_TEXT_PATTERN = re.compile(
    r"no[ -]?code|zero[ -]?code|零代码",
    re.IGNORECASE,
)
_LOW_CODE_TEXT_PATTERN = re.compile(
    r"low[ -]?code|低代码|可视化.{0,16}(?:工作流|编排)",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class JsonResponse:
    status: int
    headers: Mapping[str, str]
    payload: Mapping[str, Any]
    url: str
    observed_at: str


class JsonTransport(Protocol):
    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> JsonResponse: ...


class UrllibJsonTransport:
    """Small standard-library JSON transport with conservative limits."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        *,
        allow_insecure_http: bool = False,
        max_response_bytes: int = 2_000_000,
        user_agent: str = "aiworkstation-open-source-intelligence/0.3.2",
    ) -> None:
        normalized = base_url.rstrip("/")
        parsed = urllib.parse.urlparse(normalized)
        localhost = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme not in {"https", "http"} or not parsed.netloc:
            raise ValueError("base_url must be an absolute HTTP(S) URL")
        if parsed.scheme != "https" and not (allow_insecure_http or localhost):
            raise ValueError("plain HTTP is allowed only for localhost or explicit test configuration")
        self.base_url = normalized
        self.max_response_bytes = max_response_bytes
        self.user_agent = user_agent
        self._ssl_context = ssl.create_default_context()

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> JsonResponse:
        encoded_query = urllib.parse.urlencode(
            [(key, value) for key, value in (query or {}).items() if value is not None],
            doseq=True,
        )
        url = self.base_url + "/" + path.lstrip("/")
        if encoded_query:
            url += "?" + encoded_query
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        headers = {
            "accept": "application/json",
            "user-agent": self.user_agent,
        }
        if data is not None:
            headers["content-type"] = "application/json"
        request = urllib.request.Request(url, data=data, method=method.upper(), headers=headers)

        try:
            response = urllib.request.urlopen(
                request,
                timeout=timeout,
                context=self._ssl_context if url.startswith("https://") else None,
            )
            try:
                status = int(response.status)
                raw_headers = {key.lower(): value for key, value in response.headers.items()}
                raw = response.read(self.max_response_bytes + 1)
            finally:
                close = getattr(response, "close", None)
                if callable(close):
                    close()
        except urllib.error.HTTPError as exc:
            status = int(exc.code)
            raw_headers = {key.lower(): value for key, value in exc.headers.items()}
            try:
                raw = exc.read(self.max_response_bytes + 1)
            finally:
                exc.close()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProviderUnavailableError("AI Workstation public Radar request failed") from exc

        # Availability errors are not response-contract evidence. Reverse proxies commonly
        # render 5xx responses as HTML, so classify them before attempting JSON decoding.
        # The provider-level status check remains as a compatibility guard for custom
        # transports that return a JsonResponse directly.
        if status >= 500:
            raise ProviderUnavailableError("AI Workstation public Radar is temporarily unavailable")
        if len(raw) > self.max_response_bytes:
            raise UpstreamContractError(
                "AI Workstation response exceeded the configured size limit",
                details={"url": url, "max_response_bytes": self.max_response_bytes},
            )
        try:
            decoded = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UpstreamContractError(
                "AI Workstation returned invalid JSON",
                details={"url": url, "status": status},
            ) from exc
        if not isinstance(decoded, Mapping):
            raise UpstreamContractError(
                "AI Workstation returned a non-object JSON payload",
                details={"url": url, "status": status},
            )
        return JsonResponse(
            status=status,
            headers=raw_headers,
            payload=dict(decoded),
            url=url,
            observed_at=_response_time(raw_headers),
        )


def _response_time(headers: Mapping[str, str]) -> str:
    date_header = str(headers.get("date") or "").strip()
    if date_header:
        try:
            parsed = parsedate_to_datetime(date_header)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        except (TypeError, ValueError, OverflowError):
            pass
    return utc_now_iso()


def _non_empty(value: Any) -> bool:
    return value not in (None, "", [], {}, ())


def _first(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        value = mapping.get(key)
        if _non_empty(value):
            return value
    return None


def _project_id(item: Mapping[str, Any]) -> str:
    direct = _first(item, "project_id", "full_name")
    if direct:
        return str(direct).strip().lower()
    owner = str(item.get("owner") or "").strip()
    repo = str(item.get("repo") or "").strip()
    if owner and repo:
        return f"{owner}/{repo}".lower()
    return str(item.get("id") or "").strip().lower()


def _coverage_level(item: Mapping[str, Any]) -> str:
    raw_interpretation = item.get("interpretation")
    interpretation: Mapping[str, Any] = (
        raw_interpretation if isinstance(raw_interpretation, Mapping) else {}
    )
    return str(
        _first(interpretation, "coverage_level")
        or _first(item, "coverage_level")
        or ""
    )


def _confidence_from_coverage(coverage: str) -> str:
    upper = coverage.upper()
    if upper.endswith("L2"):
        return "high"
    if upper.endswith("L1"):
        return "medium"
    return "low"


def _snapshot_id(payload: Mapping[str, Any], item: Mapping[str, Any] | None = None) -> str:
    candidates: list[Mapping[str, Any]] = [payload]
    for key in ("catalog_status", "retrieval_status", "publication", "release"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            candidates.append(value)
    if item:
        candidates.append(item)
        interpretation = item.get("interpretation")
        if isinstance(interpretation, Mapping):
            candidates.append(interpretation)
            transparency = interpretation.get("transparency")
            if isinstance(transparency, Mapping):
                candidates.append(transparency)
    for candidate in candidates:
        value = _first(candidate, "snapshot_id", "public_snapshot_id", "current_snapshot_id")
        if value:
            return str(value).strip()
    return ""


def _selector_projects(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[Mapping[str, Any]] = []
    if isinstance(payload.get("items"), Sequence) and not isinstance(payload.get("items"), (str, bytes)):
        rows.extend(item for item in payload["items"] if isinstance(item, Mapping))
    verified = payload.get("verified_answer")
    if isinstance(verified, Mapping) and isinstance(verified.get("project"), Mapping):
        rows.append(verified["project"])
    solution = payload.get("solution")
    if isinstance(solution, Mapping):
        for key in ("primary",):
            value = solution.get(key)
            if isinstance(value, Mapping):
                rows.append(value)
        for key in ("alternatives", "complements"):
            value = solution.get(key)
            if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
                rows.extend(item for item in value if isinstance(item, Mapping))
    roles = payload.get("project_roles")
    if isinstance(roles, Sequence) and not isinstance(roles, (str, bytes)):
        for role in roles:
            if not isinstance(role, Mapping):
                continue
            projects = role.get("projects")
            if isinstance(projects, Sequence) and not isinstance(projects, (str, bytes)):
                rows.extend(item for item in projects if isinstance(item, Mapping))
    deduplicated: dict[str, dict[str, Any]] = {}
    for row in rows:
        project_id = _project_id(row)
        if project_id:
            deduplicated.setdefault(project_id, dict(row))
    return list(deduplicated.values())


_CONSTRAINT_ALIASES = {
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
_QUERY_CONSTRAINTS = {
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
_FILTER_CONSTRAINTS = {"deployment", "category", "use_case", "resource_type", "license_name", "layer"}


def _canonical_constraint_id(value: Any) -> str:
    rendered = str(value or "").strip().lower()
    return _CONSTRAINT_ALIASES.get(rendered, rendered)


def _constraint_token(key: str, value: Any, *, polarity: str) -> str:
    rendered = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{polarity}:{key}={rendered}"


def _constraint_plan(constraints: Mapping[str, Any] | Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], list[str], list[str]]:
    """Return selector filters and query IDs without dropping preference polarity."""
    filters: dict[str, Any] = {}
    query_ids: list[str] = []
    unsupported: list[str] = []
    required_keys: set[str] = set()
    deferred_filters: dict[str, Any] = {}
    if isinstance(constraints, Mapping):
        entries = [{"id": key, "value": value, "polarity": "required"} for key, value in constraints.items()]
    else:
        entries = list(constraints)
    for entry in entries:
        raw_key = entry.get("id")
        raw_value = entry.get("value")
        key = _canonical_constraint_id(raw_key)
        status = str(entry.get("polarity") or "required").lower()
        if status in {"off", "not_required", "unspecified"}:
            status = "preferred"
        value = raw_value
        if status not in {"required", "preferred", "excluded"}:
            unsupported.append(key)
            continue
        if status == "preferred":
            query_ids.append(_constraint_token(key, value, polarity="preferred"))
            continue
        if status == "excluded":
            query_ids.append(_constraint_token(key, value, polarity="excluded"))
            continue
        if key == "self_hosted" and value is not False:
            required_keys.add("self_hosted")
        elif key == "docker":
            if value is not False:
                required_keys.add("docker")
            else:
                query_ids.append(_constraint_token(key, value, polarity="required"))
        elif key == "deployment":
            deployment = str(value if value is not True else "").strip().lower()
            if deployment in {"self-hosted", "self_hosted", "on-prem", "on_prem"}:
                deployment = "self_hosted"
            if deployment in {"local", "self_hosted", "docker"}:
                deployment = "self_hosted" if deployment == "local" else deployment
                required_keys.add(deployment)
            else:
                unsupported.append(key)
        elif key in _FILTER_CONSTRAINTS:
            if value is not True and str(value).strip():
                deferred_filters[key] = value
            else:
                unsupported.append(key)
        elif key in _QUERY_CONSTRAINTS:
            query_ids.append(key if value is True else _constraint_token(key, value, polarity="required"))
        else:
            unsupported.append(key)
    # A single deployment filter is only a narrowing hint. Preserve every
    # canonical hard ID in the deterministic query contract when requirements
    # overlap (e.g. local + docker).
    if "docker" in required_keys:
        filters["deployment"] = "docker"
    elif "self_hosted" in required_keys:
        filters["deployment"] = "local"
    query_ids.extend(sorted(required_keys))
    filters.update(deferred_filters)
    return filters, sorted(set(query_ids)), sorted(set(unsupported))


def _constraint_suffix(constraints: Mapping[str, Any] | Sequence[Mapping[str, Any]], locale: str) -> str:
    filters, query_ids, unsupported = _constraint_plan(constraints)
    if not query_ids and not filters and not unsupported:
        return ""
    labels = {
        "self_hosted": "self-hosted/local",
        "web_ui": "web UI",
        "no_code": "no-code/low-code",
        "low_code": "low-code/visual workflow",
        "privacy": "privacy",
        "chinese": "Chinese",
        "free": "free",
        "docker": "Docker",
        "python": "Python",
        "cloud_only": "cloud-only",
        "offline_only": "fully offline",
    }

    def render_token(token: str) -> str:
        body = token.split(":", 1)[1] if ":" in token else token
        key, separator, value = body.partition("=")
        label = labels.get(key, key)
        return f"{label}={value}" if separator and value not in {"true", "null"} else label

    required = [render_token(token) for token in query_ids if not token.startswith(("preferred:", "excluded:"))]
    preferred = [render_token(token) for token in query_ids if token.startswith("preferred:")]
    excluded = [render_token(token) for token in query_ids if token.startswith("excluded:")]
    rendered = ", ".join(required)
    if filters:
        rendered_parts = ([rendered] if rendered else []) + [f"{key}={value}" for key, value in sorted(filters.items())]
        rendered = ", ".join(rendered_parts)
    suffix = ("required constraints: " if locale != "zh" else "必须约束：") + rendered if rendered else ""
    if preferred:
        suffix += ("\nPreferred constraints: " if locale != "zh" else "\n偏好约束：") + ", ".join(preferred)
    if excluded:
        suffix += ("\nExcluded constraints: " if locale != "zh" else "\n排除约束：") + ", ".join(excluded)
    if unsupported:
        marker = ", ".join(unsupported)
        suffix += ("\nUnsupported required constraints: " if locale != "zh" else "\n不支持的必须约束：") + marker
    return "\n" + suffix


def _constraint_entries(
    constraints: Mapping[str, Any] | Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    if isinstance(constraints, Mapping):
        rows = [
            {"id": key, "value": value, "polarity": "required"}
            for key, value in constraints.items()
        ]
    else:
        rows = [dict(row) for row in constraints if isinstance(row, Mapping)]
    normalized: list[dict[str, Any]] = []
    for row in rows:
        identifier = _canonical_constraint_id(row.get("id"))
        value = row.get("value")
        if identifier == "deployment":
            deployment = str(value or "").strip().lower()
            if deployment in {"docker"}:
                identifier, value = "docker", True
            elif deployment in {"local", "self-hosted", "self_hosted", "on-prem", "on_prem"}:
                identifier, value = "self_hosted", True
        normalized.append(
            {
                "id": identifier,
                "value": value,
                "polarity": str(row.get("polarity") or "required").lower(),
            }
        )
    return normalized


def _request_constraints(
    request: Mapping[str, Any],
) -> Mapping[str, Any] | Sequence[Mapping[str, Any]]:
    raw = request.get("constraints")
    if isinstance(raw, Mapping):
        return raw
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes, bytearray)):
        return [dict(row) for row in raw if isinstance(row, Mapping)]
    return ()


def _project_constraint_evaluations(
    project: Mapping[str, Any],
    detail_data: Mapping[str, Any],
    constraints: Mapping[str, Any] | Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    raw_evidence_rows = detail_data.get("constraint_evidence")
    evidence_rows: Mapping[str, Any] = (
        raw_evidence_rows if isinstance(raw_evidence_rows, Mapping) else {}
    )
    raw_field_status = detail_data.get("field_evidence_status")
    field_status: Mapping[str, Any] = (
        raw_field_status if isinstance(raw_field_status, Mapping) else {}
    )
    evaluations: dict[str, dict[str, Any]] = {}
    for entry in _constraint_entries(constraints):
        identifier = str(entry["id"])
        expected = entry.get("value")
        polarity = str(entry.get("polarity") or "required")
        status = "unknown"
        evidence: list[dict[str, Any]] = []

        claim = evidence_rows.get(identifier)
        if isinstance(claim, Mapping):
            status = str(claim.get("status") or "unknown")
            if isinstance(claim.get("evidence"), Sequence) and not isinstance(
                claim.get("evidence"), (str, bytes, bytearray)
            ):
                evidence = [dict(row) for row in claim["evidence"] if isinstance(row, Mapping)]
        elif identifier == "python":
            languages = project.get("languages")
            values = languages if isinstance(languages, Sequence) and not isinstance(languages, str) else [languages]
            if any("python" in str(value or "").lower() for value in values):
                status = (
                    "verified-match"
                    if field_status.get("languages") == "verified_public_metadata"
                    else "partial"
                )
        elif identifier == "license_name":
            observed = project.get("license")
            if observed not in (None, ""):
                status = "verified-match" if str(observed).lower() == str(expected).lower() else "verified-conflict"
        elif identifier in {"category", "use_case", "resource_type", "layer"}:
            source_key = {"category": "categories", "use_case": "use_cases"}.get(identifier, identifier)
            observed = project.get(source_key)
            values = observed if isinstance(observed, Sequence) and not isinstance(observed, str) else [observed]
            if any(str(value or "").lower() == str(expected or "").lower() for value in values):
                status = "partial"

        if expected is False and status == "verified-match":
            status = "verified-conflict"
        if polarity == "excluded":
            if status == "verified-match":
                status = "verified-conflict"
            elif status == "verified-conflict" and identifier == "license_name":
                status = "verified-match"
            else:
                status = "unknown" if status == "unknown" else "partial"

        evaluations[identifier] = {
            "requested_value": expected,
            "polarity": polarity,
            "status": status,
            "evidence": evidence,
        }
    return evaluations


class AIWorkstationHttpProvider:
    """Read-only provider backed by the public AI Workstation Radar API."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        *,
        transport: JsonTransport | None = None,
        timeout: float = 30.0,
        hydrate_limit: int = 5,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.transport = transport or UrllibJsonTransport(self.base_url)
        self.timeout = timeout
        self.hydrate_limit = max(1, min(int(hydrate_limit), 5))
        self.directory_fallback_enabled = False

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> JsonResponse:
        response = self.transport.request(method, path, query=query, body=body, timeout=self.timeout)
        if response.status >= 500:
            raise ProviderUnavailableError("AI Workstation public Radar is temporarily unavailable")
        if response.status >= 400 and response.status != 404:
            raise UpstreamContractError(
                "AI Workstation rejected the public Radar request",
                details={"status": response.status, "url": response.url},
            )
        return response

    def _selector(
        self,
        query: str,
        constraints: Mapping[str, Any] | Sequence[Mapping[str, Any]],
        locale: str,
    ) -> JsonResponse:
        filters, _query_ids, unsupported = _constraint_plan(constraints)
        if unsupported:
            raise UpstreamContractError(
                "Unsupported required constraint(s)",
                details={"unsupported_constraints": unsupported},
            )
        response = self._request(
            "POST",
            f"{PUBLIC_API_PREFIX}/selector",
            body={
                "query": query + _constraint_suffix(constraints, locale),
                "filters": filters,
                "lang": locale,
                "use_model": False,
                "client_id": "aiworkstation-osi-mcp-alpha",
            },
        )
        payload = response.payload
        evidence_status = str(payload.get("evidence_status") or "").strip()
        if evidence_status not in {"available", "partial"}:
            raise UpstreamContractError(
                "Selector evidence index is not available",
                details={"evidence_status": evidence_status or "missing"},
            )
        if evidence_status == "partial" and not str(payload.get("notice") or "").strip():
            raise UpstreamContractError("Partial selector evidence is missing a public notice")
        return response

    def _resolve_project(self, requested_id: str, locale: str) -> tuple[str, str, dict[str, Any]]:
        listing = self._request(
            "GET",
            f"{PUBLIC_API_PREFIX}/projects",
            query={"lang": locale, "q": requested_id, "limit": 20, "offset": 0},
        )
        if listing.status == 404:
            return requested_id, "", {}
        snapshot = _snapshot_id(listing.payload)
        if not snapshot:
            raise UpstreamContractError("Project listing is missing snapshot_id")
        items = listing.payload.get("items")
        if not isinstance(items, Sequence) or isinstance(items, (str, bytes)):
            raise UpstreamContractError("Project listing is missing items")
        normalized = requested_id.strip().lower()
        for item in items:
            if not isinstance(item, Mapping):
                continue
            aliases = {
                _project_id(item),
                str(item.get("id") or "").strip().lower(),
                str(item.get("repo") or "").strip().lower(),
            }
            if normalized in aliases:
                route_id = str(item.get("id") or _project_id(item)).strip()
                return route_id, snapshot, dict(item)
        return requested_id, snapshot, {}

    def _detail(self, requested_id: str, locale: str) -> ProviderOutput:
        route_id, listing_snapshot, listing_item = self._resolve_project(requested_id, locale)
        encoded = urllib.parse.quote(route_id, safe="")
        response = self._request(
            "GET",
            f"{PUBLIC_API_PREFIX}/projects/{encoded}",
            query={"lang": locale},
        )
        if response.status == 404:
            return ProviderOutput(
                data={
                    "project_id": requested_id,
                    "found": False,
                    "snapshot_id": listing_snapshot,
                    "source_url": response.url,
                    "observed_at": response.observed_at,
                },
                unknowns=("The requested project is not present in the current public Radar release.",),
            )
        item = response.payload.get("item")
        if not isinstance(item, Mapping) or not item:
            raise UpstreamContractError("Project detail response is missing item")
        snapshot = _snapshot_id(response.payload, item) or listing_snapshot
        if not snapshot:
            raise UpstreamContractError("Project detail response is missing snapshot identity")
        if listing_snapshot and snapshot != listing_snapshot:
            raise UpstreamContractError(
                "Project listing and detail snapshot identities do not match",
                details={"listing_snapshot": listing_snapshot, "detail_snapshot": snapshot},
            )
        project_id = _project_id(item)
        if not project_id:
            raise UpstreamContractError("Project detail is missing a stable project identity")
        coverage = _coverage_level(item)
        confidence = _confidence_from_coverage(coverage)
        evidence = Evidence(
            source_url=response.url,
            observed_at=response.observed_at,
            source_type="aiworkstation_public_release",
            excerpt="Validated public Radar project detail.",
        )
        normalized: dict[str, Any] = {
            "project_id": project_id,
            "name": _first(item, "name", "repo"),
            "summary": _first(item, "summary", "description"),
            "repository_url": _first(item, "html_url", "repository_url", "github_url"),
            "homepage": item.get("homepage"),
            "license": _first(item, "license", "license_name", "license_label"),
            "deployment": _first(item, "deployment", "deployment_modes"),
            "languages": _first(item, "languages", "language"),
            "stars": item.get("stars"),
            "updated_at": _first(item, "updated_at", "pushed_at", "last_updated"),
            "categories": item.get("categories"),
            "use_cases": item.get("use_cases"),
            "archived": bool(item.get("archived")),
        }
        normalized = {key: value for key, value in normalized.items() if _non_empty(value) or key == "archived"}
        snapshot_mismatches: dict[str, dict[str, Any]] = {}
        for field, listing_value in (
            ("stars", listing_item.get("stars")),
            ("archived", listing_item.get("archived")),
        ):
            detail_value = normalized.get(field)
            if (
                listing_value is not None
                and detail_value is not None
                and listing_value != detail_value
            ):
                snapshot_mismatches[field] = {
                    "listing": listing_value,
                    "detail": detail_value,
                }
        for field in snapshot_mismatches:
            normalized.pop(field, None)
        verified: list[VerifiedFact] = []
        for field, value in normalized.items():
            if field not in snapshot_mismatches and (field == "archived" or _non_empty(value)):
                verified.append(
                    VerifiedFact(
                        field=field,
                        value=value,
                        confidence=confidence,  # type: ignore[arg-type]
                        evidence=(
                            Evidence(
                                source_url=evidence.source_url,
                                observed_at=evidence.observed_at,
                                source_type=evidence.source_type,
                                excerpt=evidence.excerpt,
                                supports=(field,),
                            ),
                        ),
                    )
                )
        unknowns = tuple(
            message
            for field, message in (
                ("license", "License evidence is not available in the current public detail."),
                ("deployment", "Deployment support is not verified in the current public detail."),
                ("updated_at", "Repository update time is not available in the current public detail."),
            )
            if field not in normalized
        )
        risks: list[Risk] = []
        if normalized.get("archived"):
            risks.append(Risk(code="PROJECT_ARCHIVED", message="The public Radar marks this project as archived.", severity="high"))
        if snapshot_mismatches:
            unknowns += (
                "The public listing and detail endpoints disagree on fields under the same snapshot identity: "
                + ", ".join(sorted(snapshot_mismatches)),
            )
            risks.append(
                Risk(
                    code="SNAPSHOT_FIELD_MISMATCH",
                    message="Same-snapshot public endpoints disagree; mismatched fields were not promoted to verified facts.",
                    severity="medium",
                )
            )
        interpretation = item.get("interpretation") if isinstance(item.get("interpretation"), Mapping) else {}
        transparency = interpretation.get("transparency") if isinstance(interpretation, Mapping) else {}
        license_evidence = item.get("license_evidence")
        if license_evidence in (None, "", [], {}):
            license_evidence = interpretation.get("license_evidence") if isinstance(interpretation, Mapping) else None
        if license_evidence in (None, "", [], {}) and isinstance(transparency, Mapping):
            license_evidence = transparency.get("license_evidence") or transparency.get("license_sources")
        source_updated_at = (
            str(transparency.get("source_updated_at") or "").strip()
            if isinstance(transparency, Mapping)
            else ""
        )
        published_at = (
            str(transparency.get("published_at") or "").strip()
            if isinstance(transparency, Mapping)
            else ""
        )
        return ProviderOutput(
            data={
                "project": normalized,
                "found": True,
                "snapshot_id": snapshot,
                "coverage_level": coverage,
                "transparency": dict(transparency) if isinstance(transparency, Mapping) else {},
                "license_evidence": license_evidence,
                "freshness": {
                    "response_observed_at": response.observed_at,
                    "evidence_source_updated_at": source_updated_at or None,
                    "evidence_published_at": published_at or None,
                },
                "snapshot_consistency": "partial" if snapshot_mismatches else "consistent",
                "snapshot_mismatches": snapshot_mismatches,
                "source_url": response.url,
                "observed_at": response.observed_at,
            },
            verified_facts=tuple(verified),
            unknowns=unknowns,
            risks=tuple(risks),
        )

    def _hydrate_candidates(
        self,
        candidates: Sequence[Mapping[str, Any]],
        locale: str,
        *,
        exclude: set[str] | None = None,
    ) -> tuple[
        list[dict[str, Any]],
        tuple[VerifiedFact, ...],
        tuple[str, ...],
        tuple[Risk, ...],
        str,
        dict[str, dict[str, Any]],
    ]:
        exclude_ids = {value.lower() for value in (exclude or set())}
        projects: list[dict[str, Any]] = []
        facts: list[VerifiedFact] = []
        unknowns: list[str] = []
        risks: list[Risk] = []
        snapshots: set[str] = set()
        detail_data_by_project: dict[str, dict[str, Any]] = {}
        for candidate in candidates:
            candidate_id = _project_id(candidate)
            if not candidate_id or candidate_id in exclude_ids:
                continue
            detail = self._detail(candidate_id, locale)
            if not detail.data.get("found"):
                unknowns.extend(detail.unknowns)
                continue
            snapshot = str(detail.data.get("snapshot_id") or "")
            if snapshot:
                snapshots.add(snapshot)
            project = detail.data.get("project")
            if isinstance(project, Mapping):
                projects.append(dict(project))
                detail_data_by_project[candidate_id] = dict(detail.data)
            for fact in detail.verified_facts:
                facts.append(
                    VerifiedFact(
                        field=f"projects.{candidate_id}.{fact.field}",
                        value=fact.value,
                        confidence=fact.confidence,
                        evidence=fact.evidence,
                    )
                )
            unknowns.extend(f"{candidate_id}: {value}" for value in detail.unknowns)
            risks.extend(detail.risks)
            if len(projects) >= self.hydrate_limit:
                break
        if len(snapshots) > 1:
            raise UpstreamContractError(
                "Hydrated project details do not share one public snapshot",
                details={"snapshots": sorted(snapshots)},
            )
        unique_risks: list[Risk] = []
        seen_risks: set[tuple[str, str, str]] = set()
        for risk in risks:
            key = (risk.code, risk.message, risk.severity)
            if key not in seen_risks:
                seen_risks.add(key)
                unique_risks.append(risk)
        return (
            projects,
            tuple(facts),
            tuple(dict.fromkeys(unknowns)),
            tuple(unique_risks),
            next(iter(snapshots), ""),
            detail_data_by_project,
        )

    def _directory_fallback_candidates(
        self,
        query_text: str,
        constraints: Mapping[str, Any] | Sequence[Mapping[str, Any]],
        locale: str,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Return bounded discovery candidates when the selector has no recall.

        This is deliberately deterministic and limited to recognized Radar
        filters. It never turns directory cards into verified facts; candidates
        still pass through detail hydration and hard-constraint evaluation.
        """

        if not self.directory_fallback_enabled:
            return [], {}
        lowered = query_text.lower()
        request_query: dict[str, Any] = {"lang": locale, "limit": 20, "offset": 0}
        if any(marker in lowered for marker in ("rag", "知识库", "knowledge base", "document qa")):
            request_query["category"] = "rag"
        if (
            any(marker in lowered for marker in ("企业", "enterprise", "company", "internal"))
            and any(marker in lowered for marker in ("知识库", "knowledge base", "rag"))
        ):
            request_query["collection"] = "enterprise-knowledge"
        if len(request_query) == 3:
            return [], {}

        response = self._request(
            "GET",
            f"{PUBLIC_API_PREFIX}/projects",
            query=request_query,
        )
        if response.status == 404:
            return [], {}
        items = response.payload.get("items")
        if not isinstance(items, Sequence) or isinstance(items, (str, bytes, bytearray)):
            raise UpstreamContractError("Directory fallback response is missing items")
        candidates = [dict(item) for item in items if isinstance(item, Mapping)]
        preferred_ids = {
            entry["id"]
            for entry in _constraint_entries(constraints)
            if entry.get("polarity") == "preferred" and entry.get("value") is not False
        }

        def score(item: Mapping[str, Any]) -> tuple[int, int]:
            points = 0
            if str(item.get("resource_type") or "").lower() == "application":
                points += 3
            if str(item.get("deployment") or "").lower() == "docker":
                points += 3
            if "rag" in {str(value).lower() for value in item.get("categories") or []}:
                points += 2
            if "enterprise-rag" in {str(value).lower() for value in item.get("use_cases") or []}:
                points += 2
            if "enterprise_team" in {str(value).lower() for value in item.get("audiences") or []}:
                points += 1
            summary = str(item.get("summary") or item.get("localized_summary") or "")
            if "no_code" in preferred_ids and _NO_CODE_TEXT_PATTERN.search(summary):
                points += 1
            if "low_code" in preferred_ids and (
                _LOW_CODE_TEXT_PATTERN.search(summary) or _NO_CODE_TEXT_PATTERN.search(summary)
            ):
                points += 1
            if item.get("archived") is True:
                points -= 20
            raw_stars = item.get("stars")
            stars = raw_stars if isinstance(raw_stars, int) else 0
            return points, stars

        candidates.sort(key=score, reverse=True)
        return candidates, {
            "used": True,
            "filters": {
                key: value
                for key, value in request_query.items()
                if key not in {"lang", "limit", "offset"}
            },
            "source_url": response.url,
            "observed_at": response.observed_at,
            "snapshot_id": _snapshot_id(response.payload),
        }

    def search_projects(self, request: Mapping[str, Any]) -> ProviderOutput:
        locale = str(request.get("locale") or "en")
        query_text = str(request.get("query") or "")
        constraints = _request_constraints(request)
        response = self._selector(
            query_text,
            constraints,
            locale,
        )
        candidates = _selector_projects(response.payload)
        fallback: dict[str, Any] = {}
        upstream_near_matches = response.payload.get("near_matches") or []
        if not candidates and not upstream_near_matches:
            candidates, fallback = self._directory_fallback_candidates(
                query_text,
                constraints,
                locale,
            )
        projects, facts, unknowns, risks, snapshot, detail_data = self._hydrate_candidates(candidates, locale)
        interpreted_constraints = _constraint_entries(constraints)
        evaluations: dict[str, dict[str, dict[str, Any]]] = {}
        formal_projects: list[dict[str, Any]] = []
        generated_near_matches: list[dict[str, Any]] = []
        rejected_candidates: list[dict[str, Any]] = []
        enforce_constraints = any(
            "constraint_evidence" in value for value in detail_data.values()
        )
        for project in projects:
            project_id = _project_id(project)
            project_evaluations = _project_constraint_evaluations(
                project,
                detail_data.get(project_id, {}),
                constraints,
            )
            evaluations[project_id] = project_evaluations
            blockers = [
                {"id": identifier, "status": row["status"]}
                for identifier, row in project_evaluations.items()
                if row.get("polarity") in {"required", "excluded"}
                and row.get("status") != "verified-match"
            ]
            if not enforce_constraints or not blockers:
                formal_projects.append(project)
                continue
            near_row = {
                "status": "near_match",
                "project": project,
                "blocking_constraints": blockers,
            }
            if len(generated_near_matches) < 3:
                generated_near_matches.append(near_row)
            else:
                rejected_candidates.append(
                    {
                        "project_id": project_id,
                        "blocking_constraints": blockers,
                    }
                )

        upstream_no_match_reason = str(response.payload.get("no_match_reason") or "").strip()
        no_match_reason = upstream_no_match_reason
        if enforce_constraints and projects and not formal_projects:
            no_match_reason = (
                "当前候选均至少有一个硬条件缺少直接证据。"
                if locale == "zh"
                else "Every current candidate lacks direct evidence for at least one hard requirement."
            )
        if not formal_projects and not generated_near_matches and not upstream_near_matches and not no_match_reason:
            unknowns += ("No verified candidate was returned and no public no-match reason was provided.",)
        result_kind = response.payload.get("result_kind")
        if formal_projects:
            result_kind = "verified_projects" if enforce_constraints else result_kind
            no_match_reason = ""
        elif generated_near_matches or upstream_near_matches:
            result_kind = "near_matches"
        return ProviderOutput(
            data={
                "projects": formal_projects,
                "total": len(formal_projects),
                "result_kind": result_kind,
                "upstream_result_kind": response.payload.get("result_kind"),
                "upstream_no_match_reason": upstream_no_match_reason,
                "evidence_status": response.payload.get("evidence_status"),
                "notice": response.payload.get("notice"),
                "no_match_reason": no_match_reason,
                "near_matches": generated_near_matches or upstream_near_matches,
                "constraint_evaluations": evaluations,
                "interpreted_constraints": interpreted_constraints,
                "directory_fallback": fallback,
                "rejected_candidates": rejected_candidates,
                "snapshot_id": snapshot or _snapshot_id(response.payload),
                "selector_url": response.url,
                "observed_at": response.observed_at,
            },
            verified_facts=facts,
            unknowns=unknowns,
            risks=risks,
        )

    def get_project_facts(self, request: Mapping[str, Any]) -> ProviderOutput:
        return self._detail(
            str(request.get("project_id") or ""),
            str(request.get("locale") or "en"),
        )

    def get_license_evidence(self, request: Mapping[str, Any]) -> ProviderOutput:
        detail = self._detail(
            str(request.get("project_id") or ""),
            str(request.get("locale") or "en"),
        )
        license_facts = tuple(fact for fact in detail.verified_facts if fact.field == "license")
        license_value = license_facts[0].value if license_facts else None
        return ProviderOutput(
            data={
                "project_id": str(request.get("project_id") or ""),
                "license": license_value,
                "found": bool(detail.data.get("found")),
                "snapshot_id": detail.data.get("snapshot_id"),
                "source_url": detail.data.get("source_url"),
                "observed_at": detail.data.get("observed_at"),
            },
            verified_facts=license_facts,
            unknowns=detail.unknowns if not license_facts else (),
            risks=detail.risks,
        )

    def compare_projects(self, request: Mapping[str, Any]) -> ProviderOutput:
        locale = str(request.get("locale") or "en")
        details = [self._detail(str(project_id), locale) for project_id in request.get("project_ids") or []]
        snapshots = {
            str(detail.data.get("snapshot_id") or "")
            for detail in details
            if detail.data.get("found") and detail.data.get("snapshot_id")
        }
        if len(snapshots) > 1:
            raise UpstreamContractError(
                "Compared projects do not share one public snapshot",
                details={"snapshots": sorted(snapshots)},
            )
        projects = [dict(detail.data["project"]) for detail in details if isinstance(detail.data.get("project"), Mapping)]
        facts: list[VerifiedFact] = []
        unknowns: list[str] = []
        risks: list[Risk] = []
        for detail in details:
            project = detail.data.get("project")
            project_id = _project_id(project) if isinstance(project, Mapping) else str(detail.data.get("project_id") or "unknown")
            for fact in detail.verified_facts:
                facts.append(
                    VerifiedFact(
                        field=f"projects.{project_id}.{fact.field}",
                        value=fact.value,
                        confidence=fact.confidence,
                        evidence=fact.evidence,
                    )
                )
            unknowns.extend(f"{project_id}: {value}" for value in detail.unknowns)
            risks.extend(detail.risks)
        criteria = list(request.get("criteria") or [])
        detail_by_project = {
            _project_id(detail.data["project"]): detail
            for detail in details
            if isinstance(detail.data.get("project"), Mapping)
        }

        def criterion_id(criterion: str) -> str:
            lowered = criterion.strip().lower()
            if "docker" in lowered:
                return "docker"
            if any(value in lowered for value in ("self-host", "self host", "private deploy", "自托管", "私有部署")):
                return "self_hosted"
            if any(value in lowered for value in ("web ui", "web interface", "web 界面", "网页", "浏览器")):
                return "web_ui"
            if any(value in lowered for value in ("no-code", "no code", "零代码")):
                return "no_code"
            if any(value in lowered for value in ("low-code", "low code", "低代码", "可视化编排")):
                return "low_code"
            if any(value in lowered for value in ("license", "licence", "许可证", "许可")):
                return "license"
            if "python" in lowered:
                return "python"
            return ""

        matrix: dict[str, dict[str, dict[str, Any]]] = {}
        freshness: dict[str, Any] = {}
        for project in projects:
            project_id = str(project.get("project_id") or "")
            if not project_id:
                continue
            detail = detail_by_project.get(project_id)
            detail_data = detail.data if detail is not None else {}
            raw_claims = detail_data.get("constraint_evidence")
            claims: Mapping[str, Any] = (
                raw_claims if isinstance(raw_claims, Mapping) else {}
            )
            row: dict[str, dict[str, Any]] = {}
            for criterion in criteria:
                identifier = criterion_id(criterion)
                if identifier == "license":
                    license_fact = next(
                        (
                            fact
                            for fact in (detail.verified_facts if detail is not None else ())
                            if fact.field == "license"
                        ),
                        None,
                    )
                    row[criterion] = {
                        "status": "verified-match" if license_fact is not None else "unknown",
                        "evidence": [
                            {
                                "source_url": evidence.source_url,
                                "observed_at": evidence.observed_at,
                                "source_type": evidence.source_type,
                                "excerpt": evidence.excerpt,
                                "supports": list(evidence.supports),
                            }
                            for evidence in (license_fact.evidence if license_fact is not None else ())
                        ],
                    }
                else:
                    claim = claims.get(identifier)
                    if isinstance(claim, Mapping):
                        row[criterion] = dict(claim)
                        continue
                    if identifier == "python":
                        evaluation = _project_constraint_evaluations(
                            project,
                            detail_data,
                            [{"id": "python", "value": True, "polarity": "required"}],
                        )["python"]
                        row[criterion] = {
                            "status": evaluation["status"],
                            "evidence": evaluation["evidence"],
                        }
                        continue
                    row[criterion] = {
                        "status": "unknown",
                        "evidence": [],
                        "note": "No criterion-specific verified field is available.",
                    }
            matrix[project_id] = row
            freshness[project_id] = detail_data.get("freshness")
        return ProviderOutput(
            data={
                "projects": projects,
                "criteria": criteria,
                "context": dict(request.get("context") or {}),
                "comparison_matrix": matrix,
                "snapshot_id": next(iter(snapshots), ""),
                "freshness": freshness,
            },
            verified_facts=tuple(facts),
            unknowns=tuple(unknowns),
            risks=tuple(risks),
        )

    def find_alternatives(self, request: Mapping[str, Any]) -> ProviderOutput:
        locale = str(request.get("locale") or "en")
        project_id = str(request.get("project_id") or "")
        constraints = _request_constraints(request)
        query = (
            f"找 {project_id} 的开源替代项目，并保持给定约束。"
            if locale == "zh"
            else f"Find open-source alternatives to {project_id} while preserving the given constraints."
        )
        response = self._selector(query, constraints, locale)
        candidates = _selector_projects(response.payload)
        projects, facts, unknowns, risks, snapshot, detail_data = self._hydrate_candidates(
            candidates,
            locale,
            exclude={project_id},
        )
        enforce_constraints = any(
            "constraint_evidence" in value for value in detail_data.values()
        )
        alternatives: list[dict[str, Any]] = []
        near_matches: list[dict[str, Any]] = []
        evaluations: dict[str, Any] = {}
        for project in projects:
            candidate_id = _project_id(project)
            project_evaluations = _project_constraint_evaluations(
                project,
                detail_data.get(candidate_id, {}),
                constraints,
            )
            evaluations[candidate_id] = project_evaluations
            blockers = [
                {"id": identifier, "status": row["status"]}
                for identifier, row in project_evaluations.items()
                if row.get("polarity") in {"required", "excluded"}
                and row.get("status") != "verified-match"
            ]
            if not enforce_constraints or not blockers:
                alternatives.append(project)
            elif len(near_matches) < 3:
                near_matches.append(
                    {
                        "status": "near_match",
                        "project": project,
                        "blocking_constraints": blockers,
                    }
                )
        return ProviderOutput(
            data={
                "source_project_id": project_id,
                "alternatives": alternatives,
                "total": len(alternatives),
                "no_match_reason": response.payload.get("no_match_reason"),
                "near_matches": near_matches or response.payload.get("near_matches") or [],
                "constraint_evaluations": evaluations,
                "interpreted_constraints": _constraint_entries(constraints),
                "snapshot_id": snapshot or _snapshot_id(response.payload),
            },
            verified_facts=facts,
            unknowns=unknowns,
            risks=risks,
        )

    def compose_stack(self, request: Mapping[str, Any]) -> ProviderOutput:
        locale = str(request.get("locale") or "en")
        goal = str(request.get("business_goal") or "")
        constraints = _request_constraints(request)
        existing = list(request.get("existing_stack") or [])
        query = (
            f"使用开源 AI 项目为以下目标组装可执行技术栈：{goal}"
            if locale == "zh"
            else f"Compose an implementable stack of open-source AI projects for this goal: {goal}"
        )
        if existing:
            query += ("\n现有技术栈：" if locale == "zh" else "\nExisting stack: ") + ", ".join(existing)
        response = self._selector(query, constraints, locale)
        candidates = _selector_projects(response.payload)
        projects, facts, unknowns, risks, snapshot, detail_data = self._hydrate_candidates(candidates, locale)
        constraint_evaluations = {
            _project_id(project): _project_constraint_evaluations(
                project,
                detail_data.get(_project_id(project), {}),
                constraints,
            )
            for project in projects
        }
        recommendation = Recommendation(
            summary=(
                "该方案来自公开雷达的候选组合，组件间兼容性仍需隔离验证。"
                if locale == "zh"
                else "This is a candidate composition from public Radar results; cross-project compatibility still requires isolated testing."
            ),
            assumptions=("Every component remains available in the same current public snapshot.",),
        )
        return ProviderOutput(
            data={
                "business_goal": goal,
                "components": projects,
                "solution": response.payload.get("solution") or {},
                "solution_blueprint": response.payload.get("solution_blueprint") or {},
                "project_roles": response.payload.get("project_roles") or [],
                "gaps": response.payload.get("gaps") or [],
                "constraint_evaluations": constraint_evaluations,
                "interpreted_constraints": _constraint_entries(constraints),
                "snapshot_id": snapshot or _snapshot_id(response.payload),
            },
            verified_facts=facts,
            recommendations=(recommendation,),
            unknowns=unknowns,
            risks=risks,
        )
