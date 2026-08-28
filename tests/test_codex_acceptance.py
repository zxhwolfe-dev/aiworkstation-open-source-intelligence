from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from aiworkstation_osi.codex_acceptance import (
    SERVER_NAME,
    acceptance_prompt,
    build_codex_command,
    evaluate_ledger,
    main,
    retry_acceptance_prompt,
)
from aiworkstation_osi.contracts import TOOL_NAMES
from aiworkstation_osi.telemetry import emit_tool_event


class CodexAcceptanceTests(unittest.TestCase):
    def test_command_is_ephemeral_read_only_and_enables_exact_tool_set(self) -> None:
        root = Path("/tmp/osi-repo")
        ledger = Path("/tmp/osi-ledger.jsonl")
        command = build_codex_command(
            codex_bin="/usr/bin/codex",
            root=root,
            mcp_command="/tmp/osi-repo/.venv/bin/osi-mcp",
            ledger_path=ledger,
            provider="http",
            base_url="https://aiworkstation.cn",
        )

        self.assertEqual(command[:2], ["/usr/bin/codex", "exec"])
        self.assertIn("--ephemeral", command)
        self.assertIn("--sandbox", command)
        self.assertIn("read-only", command)
        rendered = "\n".join(command)
        self.assertIn('approval_policy="never"', rendered)
        self.assertNotIn("--ask-for-approval", command)
        self.assertIn(f"mcp_servers.{SERVER_NAME}.required=true", rendered)
        self.assertIn(
            f'mcp_servers.{SERVER_NAME}.default_tools_approval_mode="approve"',
            rendered,
        )
        self.assertIn("OSI_ACCEPTANCE_LEDGER_PATH", rendered)
        self.assertIn("AIWORKSTATION_RADAR_BASE_URL", rendered)
        for tool in TOOL_NAMES:
            self.assertIn(tool, rendered)

    def test_acceptance_prompt_names_every_public_tool(self) -> None:
        prompt = acceptance_prompt()
        self.assertIn("each of its nine tools", prompt.lower())
        for tool in TOOL_NAMES:
            self.assertIn(tool, prompt)

    def test_retry_prompt_targets_only_missing_tools(self) -> None:
        prompt = retry_acceptance_prompt(["find_alternatives"])
        self.assertIn("find_alternatives", prompt)
        self.assertIn("at least one successful tool result", prompt)
        for tool in TOOL_NAMES:
            if tool != "find_alternatives":
                self.assertNotIn(f". {tool}:", prompt)

    def test_ledger_requires_success_from_all_nine_tools(self) -> None:
        events = [
            {
                "schema_version": "osi.codex-acceptance-ledger.v1",
                "tool": tool,
                "outcome": "success",
            }
            for tool in TOOL_NAMES
        ]
        report = evaluate_ledger(events)
        self.assertTrue(report["ok"])
        self.assertEqual(report["missing_tools"], [])
        self.assertEqual(set(report["successful_tools"]), set(TOOL_NAMES))

        incomplete = evaluate_ledger(events[:-1])
        self.assertFalse(incomplete["ok"])
        self.assertEqual(incomplete["missing_tools"], [TOOL_NAMES[-1]])

    def test_acceptance_ledger_records_success_even_when_info_stderr_is_suppressed(self) -> None:
        stream = io.StringIO()
        with tempfile.TemporaryDirectory() as temp_dir:
            ledger = Path(temp_dir) / "acceptance.jsonl"
            with patch.dict(
                os.environ,
                {
                    "OSI_ACCEPTANCE_LEDGER_PATH": str(ledger),
                    "OSI_LOG_LEVEL": "WARNING",
                },
                clear=False,
            ), redirect_stderr(stream):
                emit_tool_event(
                    level="INFO",
                    tool="search_ai_projects",
                    outcome="success",
                    duration_ms=3.5,
                    request_id="private-request-id",
                    extra={
                        "result_count": 2,
                        "query": "SECRET QUERY MUST NOT APPEAR",
                    },
                )

            self.assertEqual(stream.getvalue(), "")
            payload = json.loads(ledger.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema_version"], "osi.codex-acceptance-ledger.v1")
            self.assertEqual(payload["tool"], "search_ai_projects")
            self.assertEqual(payload["outcome"], "success")
            rendered = ledger.read_text(encoding="utf-8")
            self.assertNotIn("private-request-id", rendered)
            self.assertNotIn("SECRET QUERY MUST NOT APPEAR", rendered)
            self.assertNotIn("result_count", payload)

    def test_relative_acceptance_ledger_path_is_ignored(self) -> None:
        with patch.dict(
            os.environ,
            {"OSI_ACCEPTANCE_LEDGER_PATH": "relative-ledger.jsonl", "OSI_LOG_LEVEL": "OFF"},
            clear=False,
        ):
            emit_tool_event(
                level="INFO",
                tool="search_ai_projects",
                outcome="success",
                duration_ms=1,
            )
        self.assertFalse(Path("relative-ledger.jsonl").exists())

    def test_dirty_worktree_fails_before_codex_is_started(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output = root / "ignored" / "report.json"
            stream = io.StringIO()
            with patch(
                "aiworkstation_osi.codex_acceptance._git_head",
                return_value="a" * 40,
            ), patch(
                "aiworkstation_osi.codex_acceptance._git_worktree_clean",
                return_value=False,
            ), patch(
                "aiworkstation_osi.codex_acceptance._resolve_executable"
            ) as resolve, redirect_stdout(stream):
                returncode = main(
                    [
                        "--root",
                        str(root),
                        "--provider",
                        "mock",
                        "--output",
                        str(output),
                    ]
                )

            payload = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(returncode, 1)
        resolve.assert_not_called()
        self.assertFalse(payload["ok"])
        self.assertFalse(payload["worktree_clean"])
        self.assertEqual(payload["error"]["code"], "DIRTY_WORKTREE")
        self.assertEqual(payload["codex_attempts"], [])

    def test_candidate_change_during_run_invalidates_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output = root / "ignored" / "report.json"
            stream = io.StringIO()
            completed = subprocess.CompletedProcess(
                args=["codex"],
                returncode=0,
                stdout="",
                stderr="",
            )
            with patch(
                "aiworkstation_osi.codex_acceptance._git_head",
                side_effect=["a" * 40, "b" * 40],
            ), patch(
                "aiworkstation_osi.codex_acceptance._git_worktree_clean",
                side_effect=[True, False],
            ), patch(
                "aiworkstation_osi.codex_acceptance._resolve_executable",
                return_value="/bin/true",
            ), patch(
                "aiworkstation_osi.codex_acceptance._codex_version",
                return_value="codex test",
            ), patch(
                "aiworkstation_osi.codex_acceptance.subprocess.run",
                return_value=completed,
            ), redirect_stdout(stream):
                returncode = main(
                    [
                        "--root",
                        str(root),
                        "--provider",
                        "mock",
                        "--mcp-command",
                        "/bin/true",
                        "--output",
                        str(output),
                    ]
                )

            payload = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(returncode, 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["commit_after"], "b" * 40)
        self.assertFalse(payload["worktree_clean_after"])
        self.assertEqual(payload["error"]["code"], "CANDIDATE_COMMIT_CHANGED")


if __name__ == "__main__":
    unittest.main()
