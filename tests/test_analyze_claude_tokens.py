import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "analyze-claude-tokens.py"


def load_module():
    spec = importlib.util.spec_from_file_location("analyze_claude_tokens", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Failed to load analyzer module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class AnalyzeClaudeTokensTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write_transcript(self, relative_path, records):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
            encoding="utf-8",
        )
        return path

    def run_cli(self, *args, env_overrides=None):
        env = os.environ.copy()
        for name in (
            "CLAUDE_HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_SESSION_DIRS", "OUTPUT_DIR",
            "REPORT_LANG", "SINCE_DATE", "SINCE_DAYS", "REDACT_PROMPTS", "WRITE_JSON",
        ):
            env.pop(name, None)
        env.update(env_overrides or {})
        return subprocess.run(
            [sys.executable, str(SCRIPT_PATH), *map(str, args)],
            cwd=self.root,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=20,
        )

    def test_parse_session_extracts_usage_and_prompt(self):
        file_path = self.root / "tmp-test-session.jsonl"
        lines = [
            {
                "type": "session_meta",
                "timestamp": "2024-04-10T12:00:00Z",
                "payload": {
                    "id": "sess-1",
                    "cwd": "C:/work/my-project",
                    "git": {"repository_url": "https://github.com/example/my-project.git"},
                    "base_instructions": {"text": "base rules"},
                },
            },
            {
                "type": "turn_context",
                "payload": {"user_instructions": "specific instruction"},
            },
            {
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "total_token_usage": {
                            "input_tokens": 1000,
                            "cached_input_tokens": 250,
                            "output_tokens": 100,
                            "reasoning_output_tokens": 30,
                            "total_tokens": 1100,
                        }
                    },
                },
            },
            {
                "type": "event_msg",
                "timestamp": "2024-04-10T12:01:00Z",
                "payload": {
                    "type": "user_message",
                    "message": "hello analyzer",
                },
            },
        ]
        file_path.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")

        session = self.mod.parse_session(file_path)
        self.assertIsNotNone(session)
        self.assertEqual(session["session_id"], "sess-1")
        self.assertEqual(session["project"], "my-project")
        self.assertEqual(session["total_tokens"], 1100)
        self.assertEqual(session["usage"]["input_tokens"], 1000)
        self.assertEqual(session["input_output_ratio"], 10.0)
        expected_cached_input_tokens = 250
        expected_output_tokens = 100
        expected_cached_input_to_output_ratio = (
            expected_cached_input_tokens / expected_output_tokens
        )
        self.assertEqual(
            session["cached_input_to_output_ratio"],
            expected_cached_input_to_output_ratio,
        )
        # Backward-compatible alias for cached_input_to_output_ratio.
        self.assertEqual(
            session["cached_output_ratio"],
            session["cached_input_to_output_ratio"],
        )
        self.assertEqual(
            self.mod.get_cached_input_to_output_ratio(session),
            expected_cached_input_to_output_ratio,
        )
        self.assertEqual(session["base_instruction_chars"], len("base rules"))
        self.assertEqual(
            session["max_user_instruction_chars"], len("specific instruction")
        )
        self.assertEqual(
            session["instruction_chars"],
            len("base rules") + len("specific instruction"),
        )
        self.assertEqual(session["prompt_count"], 1)
        self.assertEqual(session["turn_count"], 1)
        self.assertIn("prompts", session)
        self.assertTrue(session["prompts"])
        self.assertEqual(session["prompts"][0]["text"], "hello analyzer")
        self.assertEqual(session["prompts"][0]["timestamp"], "2024-04-10T12:01:00Z")

    def test_summarize_projects_aggregates_totals(self):
        projects = {
            "alpha": [
                {
                    "usage": {
                        "input_tokens": 100,
                        "cached_input_tokens": 10,
                        "output_tokens": 20,
                        "reasoning_output_tokens": 5,
                        "total_tokens": 120,
                    },
                    "is_subagent": False,
                    "total_tokens": 120,
                },
                {
                    "usage": {
                        "input_tokens": 200,
                        "cached_input_tokens": 20,
                        "output_tokens": 30,
                        "reasoning_output_tokens": 6,
                        "total_tokens": 230,
                    },
                    "is_subagent": True,
                    "total_tokens": 230,
                },
            ]
        }

        summaries = self.mod.summarize_projects(projects)
        self.assertEqual(len(summaries), 1)
        summary = summaries[0]
        self.assertEqual(summary["project"], "alpha")
        self.assertEqual(summary["sessions"], 2)
        self.assertEqual(summary["total_tokens"], 350)
        self.assertEqual(summary["subagent_count"], 1)
        self.assertEqual(summary["subagent_tokens"], 230)

    def test_normalize_prompt_for_display(self):
        normalized = self.mod.normalize_prompt_for_display(
            "# Context from my IDE setup:\n"
            "\n"
            "## Open tabs:\n- README.md\n"
            "## Active file: src/main.py\n"
            "## My request for Claude: Explain this function\n"
            "# Files mentioned by the user: src/main.py\n"
            "\n"
            "[Doc](https://example.com)"
        )
        self.assertIn("Context:", normalized)
        self.assertIn("Open tabs:", normalized)
        self.assertIn("Active file:", normalized)
        self.assertIn("User request:", normalized)
        self.assertIn("Files:", normalized)
        self.assertNotIn("[Doc](", normalized)
        self.assertIn("Doc", normalized)

    def test_normalize_prompt_for_display_empty_string(self):
        normalized = self.mod.normalize_prompt_for_display("")
        self.assertEqual(normalized, "")

    def test_normalize_prompt_for_display_without_markers(self):
        text = "Explain the function in src/main.py"
        normalized = self.mod.normalize_prompt_for_display(text)
        self.assertEqual(normalized, text)

    def test_normalize_prompt_for_display_malformed_markdown_link(self):
        text = "See [Doc](https://example.com and [broken](not-a-url"
        normalized = self.mod.normalize_prompt_for_display(text)
        self.assertIn("Doc", normalized)
        self.assertNotIn("[Doc](", normalized)
        self.assertNotIn("https://example.com", normalized)
        self.assertIn("broken", normalized)
        self.assertNotIn("[broken](", normalized)

    def test_normalize_lang_code_aliases(self):
        self.assertEqual(self.mod.normalize_lang_code("en"), "en")
        self.assertEqual(self.mod.normalize_lang_code("pt"), "pt-br")
        self.assertEqual(self.mod.normalize_lang_code("pt-PT"), "pt-pt")
        self.assertEqual(self.mod.normalize_lang_code("es-es"), "es")
        self.assertEqual(self.mod.normalize_lang_code("unsupported"), "en")

    def test_translation_fallback_and_language_switch(self):
        with patch.object(self.mod, "REPORT_LANG", "es"):
            self.assertEqual(self.mod.tr("table_project"), "Proyecto")
            self.assertEqual(
                self.mod.tr("date_range_since", date="2026-03-30"),
                "Desde 2026-03-30",
            )
        with patch.object(self.mod, "REPORT_LANG", "unsupported"):
            self.assertEqual(self.mod.tr("table_project"), "Project")

    def test_parse_optional_int_env_valid_integer(self):
        with patch.dict(os.environ, {"TEST_OPTIONAL_INT": "42"}, clear=False):
            self.assertEqual(self.mod.parse_optional_int_env("TEST_OPTIONAL_INT"), 42)

    def test_parse_optional_int_env_invalid_input_returns_none(self):
        with patch.dict(os.environ, {"TEST_OPTIONAL_INT": "not-an-int"}, clear=False):
            self.assertIsNone(self.mod.parse_optional_int_env("TEST_OPTIONAL_INT"))

    def test_parse_optional_int_env_empty_string_returns_none(self):
        with patch.dict(os.environ, {"TEST_OPTIONAL_INT": ""}, clear=False):
            self.assertIsNone(self.mod.parse_optional_int_env("TEST_OPTIONAL_INT"))

    def test_parse_optional_int_env_zero_value_returns_none(self):
        with patch.dict(os.environ, {"TEST_OPTIONAL_INT": "0"}, clear=False):
            self.assertIsNone(self.mod.parse_optional_int_env("TEST_OPTIONAL_INT"))

    def test_parse_optional_int_env_missing_var_returns_none(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(self.mod.parse_optional_int_env("TEST_OPTIONAL_INT"))

    def test_parse_session_dirs_list_parses_multiple_paths(self):
        raw = os.pathsep.join(["C:/logs/a", "C:/logs/b"])
        parsed = self.mod.parse_session_dirs_list(raw)
        self.assertEqual(len(parsed), 2)
        self.assertTrue(str(parsed[0]).replace("\\", "/").lower().endswith("c:/logs/a"))
        self.assertTrue(str(parsed[1]).replace("\\", "/").lower().endswith("c:/logs/b"))

    def test_build_session_dirs_merges_default_env_and_cli(self):
        cli_dir = Path("C:/cli-sessions")
        env_dir = Path("C:/env-sessions")
        with patch.dict(
            os.environ,
            {"CLAUDE_SESSION_DIRS": str(env_dir)},
            clear=False,
        ):
            session_dirs = self.mod.build_session_dirs(
                Path("C:/claude-home"),
                [str(cli_dir)],
            )

        normalized = {str(item).replace("\\", "/").lower() for item in session_dirs}
        self.assertIn(str(cli_dir).replace("\\", "/").lower(), normalized)
        self.assertIn(str(env_dir).replace("\\", "/").lower(), normalized)

    def test_default_output_dir_includes_language_and_timestamp(self):
        fixed_now = datetime(2026, 4, 1, 12, 34, 56)
        with patch.object(self.mod, "datetime") as mock_datetime:
            mock_datetime.now.return_value = fixed_now
            output_dir = self.mod.default_output_dir("pt-br")
        self.assertEqual(output_dir.parent.name, "reports")
        self.assertEqual(output_dir.name, "pt-br-2026-04-01_123456")

    def test_resolve_output_dir_reports_root_builds_timestamped_subfolder(self):
        output_dir = self.mod.resolve_output_dir("reports", "es")
        self.assertEqual(output_dir.parent.name, "reports")
        self.assertRegex(output_dir.name, r"^es-\d{4}-\d{2}-\d{2}_\d{6}$")

    def test_resolve_output_dir_language_subdir_builds_timestamped_subfolder(self):
        output_dir = self.mod.resolve_output_dir("reports/pt-br", "pt-br")
        self.assertEqual(output_dir.parent.name, "reports")
        self.assertRegex(output_dir.name, r"^pt-br-\d{4}-\d{2}-\d{2}_\d{6}$")

    def test_resolve_output_dir_custom_path_is_kept(self):
        output_dir = self.mod.resolve_output_dir("reports/custom-folder", "pt-br")
        self.assertEqual(output_dir, Path("reports/custom-folder"))

    def test_make_safe_filename_sanitizes_special_characters(self):
        value = self.mod.make_safe_filename("My: unsafe/file*name?.txt")
        self.assertTrue(value)
        self.assertNotIn("/", value)
        self.assertNotIn("\\", value)
        self.assertNotIn(":", value)
        self.assertNotIn("*", value)
        self.assertNotIn("?", value)

    def test_make_safe_filename_respects_limit(self):
        value = self.mod.make_safe_filename("abcdefghijklmnopqrstuvwxyz", limit=10)
        self.assertLessEqual(len(value), 10)

    def test_make_safe_filename_uses_fallback_for_empty_or_only_special_chars(self):
        self.assertEqual(self.mod.make_safe_filename(""), "unknown")
        self.assertEqual(self.mod.make_safe_filename("!!!@@@###"), "unknown")
        self.assertEqual(
            self.mod.make_safe_filename("!!!@@@###", fallback="report"),
            "report",
        )

    def test_short_session_id(self):
        self.assertEqual(self.mod.short_session_id("1234567890"), "12345678...")
        self.assertEqual(self.mod.short_session_id("12345678"), "12345678")
        self.assertEqual(self.mod.short_session_id("1234"), "1234")
        self.assertEqual(self.mod.short_session_id("1234567890", size=10), "1234567890")
        self.assertEqual(self.mod.short_session_id(""), "?")
        self.assertEqual(self.mod.short_session_id(None), "?")
        self.assertEqual(self.mod.short_session_id(1234567890), "12345678...")
        self.assertEqual(
            self.mod.short_session_id(["a", "b", "c"], size=6),
            "['a', ...",
        )
        self.assertEqual(
            self.mod.short_session_id({"k": "v"}, size=4),
            "{'k'...",
        )
        self.assertEqual(self.mod.short_session_id("1234567890", size=5), "12345...")
        self.assertEqual(self.mod.short_session_id("12345", size=5), "12345")
        self.assertEqual(self.mod.short_session_id("1234", size=5), "1234")
        self.assertEqual(self.mod.short_session_id("1234567890", size=0), "")
        with self.assertRaises(ValueError):
            self.mod.short_session_id("1234567890", size=-1)
        with self.assertRaises(TypeError):
            self.mod.short_session_id("1234567890", size=None)
        with self.assertRaises(TypeError):
            self.mod.short_session_id("1234567890", size=3.5)
        with self.assertRaises(TypeError):
            self.mod.short_session_id("1234567890", size="5")

    def test_redact_prompt_text(self):
        redacted = self.mod.redact_prompt_text("secret prompt content")
        self.assertTrue(redacted.startswith("[redacted prompt:"))
        self.assertIn(str(len("secret prompt content")), redacted)

    def test_get_first_prompt_text_with_redaction(self):
        with patch.object(self.mod, "REDACT_PROMPTS", True):
            excerpt = self.mod.get_first_prompt_text(
                {"prompts": [{"text": "secret prompt content"}]},
                limit=120,
            )
            self.assertTrue(excerpt.startswith("[redacted prompt:"))

    def test_get_first_prompt_text_without_redaction(self):
        with patch.object(self.mod, "REDACT_PROMPTS", False):
            excerpt = self.mod.get_first_prompt_text(
                {"prompts": [{"text": "secret prompt content"}]},
                limit=120,
            )
            self.assertEqual(excerpt, "secret prompt content")

    def test_compute_cached_input_to_output_ratio_with_normal_values(self):
        expected_cached_input_tokens = 250
        expected_output_tokens = 100
        expected_ratio = expected_cached_input_tokens / expected_output_tokens
        ratio = self.mod.compute_cached_input_to_output_ratio(
            {
                "usage": {
                    "cached_input_tokens": expected_cached_input_tokens,
                    "output_tokens": expected_output_tokens,
                }
            }
        )
        self.assertEqual(ratio, expected_ratio)

    def test_compute_cached_input_to_output_ratio_with_zero_output_tokens(self):
        ratio = self.mod.compute_cached_input_to_output_ratio(
            {"usage": {"cached_input_tokens": 250, "output_tokens": 0}}
        )
        self.assertIsNone(ratio)

    def test_compute_cached_input_to_output_ratio_with_zero_cached_input_tokens(self):
        ratio = self.mod.compute_cached_input_to_output_ratio(
            {"usage": {"cached_input_tokens": 0, "output_tokens": 100}}
        )
        self.assertEqual(ratio, 0.0)

    def test_compute_cached_input_to_output_ratio_with_missing_usage(self):
        ratio = self.mod.compute_cached_input_to_output_ratio({})
        self.assertIsNone(ratio)

    def test_compute_cached_input_to_output_ratio_with_missing_cached_input_tokens(self):
        ratio = self.mod.compute_cached_input_to_output_ratio(
            {"usage": {"output_tokens": 100}}
        )
        self.assertEqual(ratio, 0.0)

    def test_compute_cached_input_to_output_ratio_with_missing_output_tokens(self):
        ratio = self.mod.compute_cached_input_to_output_ratio(
            {"usage": {"cached_input_tokens": 250}}
        )
        self.assertIsNone(ratio)

    def test_get_cached_input_to_output_ratio_falls_back_to_cached_output_ratio(self):
        session = {"cached_output_ratio": 2.5}
        cached_ratio = self.mod.get_cached_input_to_output_ratio(session)
        self.assertEqual(cached_ratio, 2.5)

    def test_parse_session_uses_last_token_count_event(self):
        file_path = self.root / "tmp-test-session.jsonl"
        lines = [
            {
                "type": "session_meta",
                "timestamp": "2024-04-10T12:00:00Z",
                "payload": {
                    "id": "sess-2",
                    "cwd": "C:/work/my-project",
                    "git": {"repository_url": "https://github.com/example/my-project.git"},
                },
            },
            {
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "total_token_usage": {
                            "input_tokens": 200,
                            "cached_input_tokens": 50,
                            "output_tokens": 20,
                            "reasoning_output_tokens": 5,
                            "total_tokens": 220,
                        }
                    },
                },
            },
            {
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "info": {
                        "total_token_usage": {
                            "input_tokens": 500,
                            "cached_input_tokens": 120,
                            "output_tokens": 50,
                            "reasoning_output_tokens": 12,
                            "total_tokens": 550,
                        }
                    },
                },
            },
        ]
        file_path.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")

        session = self.mod.parse_session(file_path)
        self.assertIsNotNone(session)
        self.assertEqual(session["usage"]["input_tokens"], 500)
        self.assertEqual(session["usage"]["cached_input_tokens"], 120)
        self.assertEqual(session["usage"]["output_tokens"], 50)
        self.assertEqual(session["usage"]["reasoning_output_tokens"], 12)
        self.assertEqual(session["usage"]["total_tokens"], 550)
        expected_cached_input_tokens = 120
        expected_output_tokens = 50
        expected_cached_input_to_output_ratio = (
            expected_cached_input_tokens / expected_output_tokens
        )
        self.assertEqual(
            session["cached_input_to_output_ratio"],
            expected_cached_input_to_output_ratio,
        )
        # Backward-compatible alias for cached_input_to_output_ratio.
        self.assertEqual(
            session["cached_output_ratio"],
            session["cached_input_to_output_ratio"],
        )

    def test_parse_session_supports_claude_style_transcript(self):
        file_path = self.root / "tmp-test-claude-session.jsonl"
        lines = [
            {
                "type": "session_start",
                "timestamp": "2026-04-10T12:00:00Z",
                "session_id": "claude-sess-1",
                "cwd": "C:/work/claude-project",
            },
            {
                "type": "user",
                "timestamp": "2026-04-10T12:00:01Z",
                "message": {
                    "content": [
                        {"type": "text", "text": "hello from claude transcript"}
                    ]
                },
            },
            {
                "type": "assistant",
                "timestamp": "2026-04-10T12:00:02Z",
                "message": {"content": [{"type": "text", "text": "assistant answer"}]},
                "usage": {
                    "input_tokens": 120,
                    "cache_read_input_tokens": 30,
                    "output_tokens": 40,
                    "thinking_tokens": 10,
                },
            },
        ]
        file_path.write_text("\n".join(json.dumps(line) for line in lines), encoding="utf-8")

        session = self.mod.parse_session(file_path)
        self.assertIsNotNone(session)
        self.assertEqual(session["session_id"], "claude-sess-1")
        self.assertEqual(session["project"], "claude-project")
        self.assertEqual(session["usage"]["input_tokens"], 120)
        self.assertEqual(session["usage"]["cached_input_tokens"], 30)
        self.assertEqual(session["usage"]["output_tokens"], 40)
        self.assertEqual(session["usage"]["reasoning_output_tokens"], 10)
        self.assertEqual(session["usage"]["total_tokens"], 200)
        self.assertEqual(session["prompt_count"], 1)
        self.assertEqual(session["prompts"][0]["text"], "hello from claude transcript")


    def test_claude_counts_each_message_and_includes_both_cache_fields(self):
        path = self.write_transcript("session.jsonl", [
            {"type": "file-history-snapshot"},
            {"type": "user", "sessionId": "session-a", "cwd": r"C:\work\sample",
             "timestamp": "2026-01-02T12:30:00Z",
             "message": {"content": [{"type": "text", "text": "Line one\nLine two"}]}},
            {"type": "assistant", "message": {"id": "message-1", "usage": {
                "input_tokens": 5, "cache_creation_input_tokens": 30, "output_tokens": 1,
            }}},
            {"type": "assistant", "message": {"id": "message-1", "usage": {"output_tokens": 4}}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "content": "Tool output"},
            ]}},
            {"type": "user", "isMeta": True, "message": {"content": "Internal message"}},
            {"type": "assistant", "message": {"id": "message-2", "usage": {
                "input_tokens": 6, "cache_read_input_tokens": 35, "output_tokens": 8,
            }}, "usage": {"input_tokens": 90}},
        ])
        session = self.mod.parse_session(path)
        self.assertEqual(session["session_id"], "session-a")
        self.assertEqual(session["project"], "sample")
        self.assertEqual(session["usage"]["input_tokens"], 11)
        self.assertEqual(session["usage"]["cached_input_tokens"], 35)
        self.assertEqual(session["usage"]["cache_creation_input_tokens"], 30)
        self.assertEqual(session["usage"]["output_tokens"], 12)
        self.assertEqual(session["total_tokens"], 88)
        self.assertEqual(session["prompt_count"], 1)
        self.assertEqual(session["prompts"][0]["text"], "Line one\nLine two")

    def test_generic_cumulative_usage_takes_precedence_over_message_usage(self):
        path = self.write_transcript("rollup.jsonl", [
            {"type": "assistant", "usage": {"input_tokens": 20, "output_tokens": 9}},
            {"type": "session_usage", "total_token_usage": {"total_tokens": 40}},
            {"type": "assistant", "usage": {"input_tokens": 20, "output_tokens": 5}},
            {"type": "session_usage", "total_token_usage": {"total_tokens": 54}},
        ])
        self.assertEqual(self.mod.parse_session(path)["total_tokens"], 54)

    def test_legacy_parser_skips_malformed_rows_and_supports_utf8_bom(self):
        path = self.root / "legacy.jsonl"
        path.write_text(
            '{"type":"session_meta","payload":{"git":[],"cwd":99,'
            '"source":{"subagent":null}}}\n'
            '{"type":"turn_context","payload":null}\n'
            '{"type":"event_msg","payload":{"type":"token_count","info":[]}}\n'
            '{"type":"event_msg","payload":{"type":"token_count","info":{"total_token_usage":'
            '{"input_tokens":30,"cached_input_tokens":10,"output_tokens":4}}}}\n'
            '{"type":"event_msg","payload":',
            encoding="utf-8-sig",
        )
        session = self.mod.parse_session(path)
        self.assertEqual(session["session_id"], "legacy")
        self.assertEqual(session["total_tokens"], 34)
        self.assertIsNone(session["parent_session_id"])

    def test_nested_subagent_and_overlapping_transcript_roots(self):
        parent = self.write_transcript("logs/parent.jsonl", [
            {"type": "assistant", "sessionId": "parent", "cwd": "/work/sample",
             "usage": {"output_tokens": 10}},
        ])
        self.write_transcript("logs/copies/backup.jsonl", [
            {"type": "assistant", "sessionId": "parent", "usage": {"output_tokens": 5}},
        ])
        agent = self.write_transcript("logs/parent/subagents/agent-child.jsonl", [
            {"type": "assistant", "sessionId": "parent", "usage": {"output_tokens": 7}},
        ])
        with patch.object(self.mod, "SESSION_DIRS", [parent.parent, agent.parent]):
            files = self.mod.iter_session_files()
        self.assertEqual(len(files), 3)
        with patch.multiple(self.mod, SINCE_DATE=None, SINCE_DAYS=None):
            projects, children, sessions = self.mod.analyze_all(files)
        self.assertEqual(set(sessions), {"parent", "agent-child"})
        self.assertEqual([item["total_tokens"] for item in projects["sample"]], [10, 7])
        self.assertEqual(self.mod.compute_descendant_subagent_stats("parent", children), (1, 7))

    def test_cutoff_accepts_naive_timestamps_as_utc_and_requires_a_valid_date(self):
        cutoff = datetime(2026, 4, 10, tzinfo=timezone.utc)
        for timestamp, included in (
            ("2026-04-10T00:00:00", True),
            ("2026-04-10T00:30:00+01:00", False),
            ("2026-04-09T23:30:00-01:00", True),
            (None, False),
            ("unspecified", False),
        ):
            with self.subTest(timestamp=timestamp):
                self.assertEqual(
                    self.mod.session_in_range({"timestamp_start": timestamp}, cutoff), included
                )

    def test_cli_generates_utf8_reports_and_isolates_redacted_reruns(self):
        sample_prompt = "Pergunta de exemplo 🐝\nSegunda linha"
        for index, project in enumerate(("A|B", "a/b", "CON"), start=1):
            self.write_transcript(f"logs/{index}.jsonl", [
                {"type": "user", "project": project, "timestamp": "2026-04-10T00:00:00",
                 "message": {"content": sample_prompt}},
                {"type": "assistant", "usage": {"input_tokens": 10, "output_tokens": 5,
                                               "cache_creation_input_tokens": 3}},
            ])
        out = self.root / "export"
        options = ("--only-session-dirs", "--session-dir", "logs", "--output-dir", out, "--lang", "pt-br")
        result = self.run_cli(*options, "--since-days", 0, env_overrides={"SINCE_DATE": "2099-01-01"})
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((out / "token_report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["metadata"]["analyzer_version"], self.mod.VERSION)
        self.assertEqual(report["totals"]["total_tokens"], 54)
        self.assertEqual(report["totals"]["cache_creation_input_tokens"], 9)
        self.assertIn("Totais Gerais", (out / "token_report.md").read_text(encoding="utf-8"))
        prompt_files = list((out / "prompts").glob("*.md"))
        self.assertEqual(len(prompt_files), 3)
        for path in prompt_files:
            prompt_report = path.read_text(encoding="utf-8")
            self.assertIn("    Pergunta de exemplo 🐝\n    Segunda linha", prompt_report)

        rerun = self.run_cli(*options, "--redact-prompts", "--no-json")
        self.assertEqual(rerun.returncode, 0, rerun.stderr)
        self.assertNotIn("Pergunta de exemplo", rerun.stdout)
        run_dir, = out.glob("pt-br-*")
        self.assertFalse((run_dir / "token_report.json").exists())
        reports = list(run_dir.rglob("*.md"))
        self.assertEqual(len(reports), 4)
        for path in reports:
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("Pergunta de exemplo", content)
            self.assertIn("redacted prompt", content)
        self.assertTrue((out / "token_report.json").exists())

        json_rerun = self.run_cli(
            "--only-session-dirs", "--session-dir", "logs", "--output-dir", "redacted",
            "--redact-prompts", "--json",
        )
        self.assertEqual(json_rerun.returncode, 0, json_rerun.stderr)
        json_content = (self.root / "redacted" / "token_report.json").read_text(encoding="utf-8")
        self.assertNotIn("Pergunta de exemplo", json_content)
        self.assertIn("redacted prompt", json_content)

    def test_cli_reports_invalid_filters_and_output_paths(self):
        for option, value in (
            ("--since-date", "2026-2-01"), ("--since-date", "2026-02-30"),
            ("--since-days", "-1"), ("--since-days", "1000000000"),
        ):
            with self.subTest(value=value):
                result = self.run_cli(option, value)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(option, result.stderr)
        path = self.root / "file"
        path.touch()
        result = self.run_cli("--only-session-dirs", "--session-dir", "logs", "--output-dir", path)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Error", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
