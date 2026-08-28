from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from aiworkstation_osi.remote_smoke import (
    _expected_tool_names,
    _tool_annotations_ok,
    _validate_endpoint,
    main,
)


class RemoteSmokeEndpointTests(unittest.TestCase):
    def test_https_remote_endpoint_is_allowed(self) -> None:
        self.assertEqual(
            _validate_endpoint(
                "https://mcp.example.com/mcp",
                allow_http_localhost=True,
            ),
            "https://mcp.example.com/mcp",
        )

    def test_localhost_http_is_allowed_for_development(self) -> None:
        for url in (
            "http://localhost:8000/mcp",
            "http://127.0.0.1:8000/mcp",
            "http://[::1]:8000/mcp",
        ):
            with self.subTest(url=url):
                self.assertEqual(_validate_endpoint(url, allow_http_localhost=True), url)

    def test_remote_plain_http_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            _validate_endpoint("http://mcp.example.com/mcp", allow_http_localhost=True)

    def test_canonical_mcp_path_is_required(self) -> None:
        for url in (
            "https://mcp.example.com",
            "https://mcp.example.com/",
            "https://mcp.example.com/api/mcp",
            "https://mcp.example.com/sse",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                _validate_endpoint(url, allow_http_localhost=True)

    def test_credentials_query_fragment_invalid_port_and_non_http_schemes_are_rejected(self) -> None:
        for url in (
            "https://user:pass@mcp.example.com/mcp",
            "https://mcp.example.com/mcp?token=secret",
            "https://mcp.example.com/mcp#fragment",
            "https://mcp.example.com:99999/mcp",
            "file:///tmp/mcp",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                _validate_endpoint(url, allow_http_localhost=True)

    def test_public_hosted_profile_is_exactly_the_standard_nine_tools(self) -> None:
        standard = _expected_tool_names("standard")
        public_hosted = _expected_tool_names("hosted-public")
        self.assertEqual(public_hosted, standard)
        self.assertEqual(len(public_hosted), 9)

    def test_only_standard_read_only_annotations_are_accepted(self) -> None:
        standard = SimpleNamespace(
            name="search_ai_projects",
            annotations=SimpleNamespace(
                read_only_hint=True,
                destructive_hint=False,
                idempotent_hint=True,
                open_world_hint=True,
            ),
        )
        self.assertTrue(_tool_annotations_ok(standard, "hosted-public"))

    def test_hosted_profile_rejects_dirty_worktree_before_network_call(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            stream = io.StringIO()
            with patch(
                "aiworkstation_osi.remote_smoke._git_head",
                return_value="a" * 40,
            ), patch(
                "aiworkstation_osi.remote_smoke._git_worktree_clean",
                return_value=False,
            ), patch("aiworkstation_osi.remote_smoke.asyncio.run") as run, redirect_stdout(stream):
                returncode = main(
                    [
                        "--profile",
                        "hosted-public",
                        "--url",
                        "https://mcp.example.com/mcp",
                        "--root",
                        str(root),
                    ]
                )

        payload = json.loads(stream.getvalue())
        self.assertEqual(returncode, 1)
        run.assert_not_called()
        self.assertIn("clean candidate worktree", payload["error"]["message"])


if __name__ == "__main__":
    unittest.main()
