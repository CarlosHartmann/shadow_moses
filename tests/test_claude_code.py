"""Tests for 0-assets/main_study/shared/claude_code.py: what is made of the command line's output. They call no model."""

import json
import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
import claude_code  # noqa: E402


def parse(answer: str) -> tuple[dict | None, str]:
    return ({"said": answer}, "") if answer else (None, "empty")


class ClaudeCodeTests(unittest.TestCase):
    OUTPUT = {"is_error": False, "result": "yes", "stop_reason": "end_turn", "num_turns": 1, "total_cost_usd": 0.01,
              "usage": {"input_tokens": 2, "cache_creation_input_tokens": 800, "cache_read_input_tokens": 50, "output_tokens": 15,
                        "output_tokens_details": {"thinking_tokens": 4}},
              "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 2, "cacheCreationInputTokens": 800, "cacheReadInputTokens": 50, "outputTokens": 15},
                             "claude-haiku-5-5": {"inputTokens": 700, "outputTokens": 20}}}

    def test_record(self):
        entry = claude_code.record("B0001", json.dumps(self.OUTPUT), parse, 1.234)
        self.assertEqual(entry, {"item": "B0001", "via": "claude-code", "model": "claude-haiku-5-5, claude-sonnet-5-5",
                                 "models": {"claude-haiku-5-5": {"read": 700, "written": 20}, "claude-sonnet-5-5": {"read": 852, "written": 15}}, "answer": "yes", "parsed": {"said": "yes"}, "problem": "",
                                 "finish_reason": "end_turn", "turns": 1, "prompt_tokens": 852, "completion_tokens": 15, "reasoning_tokens": 4,
                                 "cost": 0.01, "seconds": 1.23})
        unread = claude_code.record("B0001", json.dumps(dict(self.OUTPUT, result="")), parse, 1.0)
        self.assertEqual((unread["parsed"], unread["problem"]), (None, "empty"))  # an answer that cannot be read is stored, and asked for again

    def test_what_is_no_result(self):
        for output in ("", "Not logged in", json.dumps(dict(self.OUTPUT, is_error=True)), json.dumps({"usage": {}}), json.dumps(["x"])):
            with self.assertRaises(ValueError):
                claude_code.record("B0001", output, parse, 1.0)

    def test_the_call_gives_the_model_nothing_but_the_prompt(self):
        call = claude_code.command("claude", "claude-sonnet-5-5", "the system prompt", "low")
        self.assertEqual(call[:2], ["claude", "--print"])
        for option, value in (("--model", "claude-sonnet-5-5"), ("--system-prompt", "the system prompt"), ("--effort", "low"), ("--tools", ""),
                              ("--setting-sources", ""), ("--output-format", "json")):
            self.assertEqual(call[call.index(option) + 1], value, option)
        for option in ("--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"):
            self.assertIn(option, call)

    def test_run_name(self):
        self.assertEqual(claude_code.run_name("claude-sonnet-5-5", "low", "prompt-1234abcd"), "claude-code_claude-sonnet-5-5__effort-low__prompt-1234abcd")
        self.assertEqual(claude_code.run_name("claude-haiku-5-5", "medium"), "claude-code_claude-haiku-5-5__effort-medium")


if __name__ == "__main__":
    unittest.main()
