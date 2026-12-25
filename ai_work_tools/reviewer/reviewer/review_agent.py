"""The reviewer agent loop.

The model asks for tools, the program runs them and returns the results, until the model calls
submit_report or a budget runs out. The program, not the model, writes the "Run facts" section of
the report from the real results of the test and mutant runs, and warns when the report names
results that no run produced.

Budgets: model steps, wall-clock minutes, total tokens. Exit codes (see ReviewResult.exit_code):
  0  APPROVED
  1  NEEDS REVISION, REJECTED, or a report without a recognisable verdict
  3  the review did not finish (a budget ran out, or the model gave no report)

Not run: this file was written without an API key and has not been executed.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from review_llm import LLMClient, LLMResponse
from review_tools import Sandbox, ToolError, clip

VERDICT = re.compile(r"\b(APPROVED|NEEDS REVISION|REJECTED)\b")
KEEP_FULL_TOOLS = frozenset({"run_ui_tests", "run_mutants"})  # their results are never clipped
KEEP_RECENT_RESULTS = 4  # of the other tools, the model sees this many latest results in full


@dataclass
class AgentConfig:
    max_steps: int = 25
    max_minutes: float = 20.0
    max_total_tokens: int = 500_000  # input + output summed over all steps (the context is sent again at every step)
    max_output_tokens: int = 6000


@dataclass
class ReviewResult:
    report: str
    verdict: str  # APPROVED / NEEDS REVISION / REJECTED / UNKNOWN / INCOMPLETE
    exit_code: int
    steps: int
    input_tokens: int
    output_tokens: int
    minutes: float


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line
    return ""


def find_verdict(report: str) -> str:
    match = VERDICT.search(first_line(report))
    return match.group(1) if match else "UNKNOWN"


class ReviewAgent:
    def __init__(
        self,
        llm: LLMClient,
        sandbox: Sandbox,
        system_prompt: str,
        config: AgentConfig,
        model_name: str,
        transcript_path: Path | None = None,
    ) -> None:
        self.llm = llm
        self.sandbox = sandbox
        self.system_prompt = system_prompt
        self.config = config
        self.model_name = model_name
        self.transcript_path = transcript_path
        self.calls: list[str] = []
        self._tool_names: dict[str, str] = {}  # tool_use id -> tool name
        self._started = time.monotonic()

    # ---- logging --------------------------------------------------------------------------

    def _log(self, event: dict[str, Any]) -> None:
        if self.transcript_path is None:
            return
        event = {"t": round(time.monotonic() - self._started, 1), **event}
        with open(self.transcript_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")

    # ---- the loop -------------------------------------------------------------------------

    def run(self, task: str) -> ReviewResult:
        self._started = time.monotonic()
        messages: list[dict[str, Any]] = [{"role": "user", "content": task}]
        steps = input_tokens = output_tokens = cutoffs = 0
        report: str | None = None
        note = ""
        verdict_retry_used = False
        self._log({"event": "task", "text": task})

        while report is None:
            stop = self._exhausted(steps, input_tokens + output_tokens)
            if stop:
                return self._incomplete(stop, steps, input_tokens, output_tokens)
            try:
                response = self.llm.create(
                    system=self.system_prompt,
                    messages=self._compact(messages),
                    tools=self.sandbox.schemas(),
                    max_tokens=self.config.max_output_tokens,
                )
            except Exception as error:  # an API or network failure ends the review; it must not crash the run
                reason = "the model API call failed: %s: %s" % (type(error).__name__, str(error)[:200])
                self._log({"event": "model_error", "error": reason})
                return self._incomplete(reason, steps, input_tokens, output_tokens)
            steps += 1
            input_tokens += response.input_tokens
            output_tokens += response.output_tokens
            self._log({"event": "model", "stop_reason": response.stop_reason, "content": response.content,
                       "input_tokens": response.input_tokens, "output_tokens": response.output_tokens})
            for block in response.content:
                if block["type"] == "tool_use":
                    self._tool_names[block["id"]] = block["name"]
            messages.append({"role": "assistant", "content": self._storable(response)})

            if response.stop_reason == "max_tokens":
                cutoffs += 1
                if cutoffs >= 3:
                    return self._incomplete("the model output was cut off three times", steps, input_tokens, output_tokens)
                messages.append({"role": "user", "content": (
                    "Your last answer was cut off. Use shorter tool calls and, when you are ready, "
                    "call submit_report with a shorter report.")})
                continue

            uses = [block for block in response.content if block["type"] == "tool_use"]
            if not uses:
                text = "\n".join(b["text"] for b in response.content if b["type"] == "text").strip()
                if response.stop_reason == "end_turn" and text:
                    report, note = text, "the model ended its turn without calling submit_report"
                    break
                messages.append({"role": "user", "content": "Use a tool, or call submit_report with the final report."})
                continue

            results: list[dict[str, Any]] = []
            submitted: str | None = None
            for use in uses:
                if use["name"] == "submit_report":
                    arguments = use["input"] if isinstance(use["input"], dict) else {}
                    text = arguments.get("report")
                    problem = self._report_problem(text)
                    if problem and not verdict_retry_used:
                        verdict_retry_used = True
                        results.append(self._result(use["id"], "error: " + problem, True))
                        continue
                    submitted = text if isinstance(text, str) else ""
                    break
                output, is_error = self._execute(use)
                results.append(self._result(use["id"], output, is_error))
            if submitted is not None:
                report = submitted
                break
            messages.append({"role": "user", "content": results})

        if not report.strip():
            return self._incomplete("the model submitted an empty report", steps, input_tokens, output_tokens)
        return self._complete(report, note, steps, input_tokens, output_tokens)

    # ---- what the model sees --------------------------------------------------------------

    def _compact(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The messages as the model sees them: old results of the reading tools are clipped.

        The last KEEP_RECENT_RESULTS results of list_tree, read_file and grep stay in full; older
        ones become a one-line note. Results of run_ui_tests and run_mutants are never clipped.
        The stored history and the transcript keep the full text.
        """
        clippable: list[tuple[int, int]] = []
        for message_index, message in enumerate(messages):
            if message["role"] != "user" or not isinstance(message["content"], list):
                continue
            for block_index, block in enumerate(message["content"]):
                if block.get("type") == "tool_result" and self._tool_names.get(block["tool_use_id"]) not in KEEP_FULL_TOOLS:
                    clippable.append((message_index, block_index))
        old = set(clippable[:-KEEP_RECENT_RESULTS]) if len(clippable) > KEEP_RECENT_RESULTS else set()
        if not old:
            return messages
        view: list[dict[str, Any]] = []
        for message_index, message in enumerate(messages):
            if not any(position[0] == message_index for position in old):
                view.append(message)
                continue
            blocks: list[dict[str, Any]] = []
            for block_index, block in enumerate(message["content"]):
                if (message_index, block_index) in old:
                    note = "[older result clipped: %d characters]" % len(str(block["content"]))
                    blocks.append({**block, "content": note})
                else:
                    blocks.append(block)
            view.append({"role": message["role"], "content": blocks})
        return view

    # ---- one tool call --------------------------------------------------------------------

    @staticmethod
    def _result(tool_use_id: str, content: str, is_error: bool) -> dict[str, Any]:
        return {"type": "tool_result", "tool_use_id": tool_use_id, "content": content, "is_error": is_error}

    def _execute(self, use: dict[str, Any]) -> tuple[str, bool]:
        name, arguments = use["name"], use["input"]
        self.calls.append(clip("%s(%s)" % (name, json.dumps(arguments, ensure_ascii=False)), 160))
        try:
            output, is_error = self.sandbox.call(name, arguments), False
        except ToolError as error:
            output, is_error = "error: %s" % error, True
        except Exception as error:  # a bug in a tool must not end the review
            output, is_error = "tool failed: %s: %s" % (type(error).__name__, error), True
        self._log({"event": "tool", "name": name, "input": arguments, "is_error": is_error, "output": output})
        return output, is_error

    @staticmethod
    def _storable(response: LLMResponse) -> list[dict[str, Any]]:
        """The assistant turn as it goes back to the API: no empty text, no cut-off tool call."""
        blocks = [
            b for b in response.content
            if (b["type"] == "text" and b["text"].strip()) or b["type"] == "tool_use"
        ]
        if response.stop_reason == "max_tokens":
            blocks = [b for b in blocks if b["type"] == "text"]
        return blocks or [{"type": "text", "text": "(no output)"}]

    @staticmethod
    def _report_problem(text: Any) -> str:
        if not isinstance(text, str) or not text.strip():
            return "the report must be a non-empty string. Call submit_report again."
        if not VERDICT.search(first_line(text)):
            return ("the first non-empty line of the report must contain the verdict: APPROVED, "
                    "NEEDS REVISION or REJECTED. Call submit_report again.")
        return ""

    # ---- budgets and the end --------------------------------------------------------------

    def _minutes(self) -> float:
        return (time.monotonic() - self._started) / 60

    def _exhausted(self, steps: int, tokens: int) -> str:
        if steps >= self.config.max_steps:
            return "the step budget (%d) ran out" % self.config.max_steps
        if self._minutes() >= self.config.max_minutes:
            return "the time budget (%.0f minutes) ran out" % self.config.max_minutes
        if tokens >= self.config.max_total_tokens:
            return "the token budget (%d) ran out" % self.config.max_total_tokens
        return ""

    def _incomplete(self, reason: str, steps: int, input_tokens: int, output_tokens: int) -> ReviewResult:
        body = "NEEDS REVISION: the review is INCOMPLETE (%s).\n\nNo verdict on the tests was reached; " \
               "the facts below are all that this run produced." % reason
        report = body + self._facts_section(steps, input_tokens, output_tokens, "")
        return ReviewResult(report, "INCOMPLETE", 3, steps, input_tokens, output_tokens, round(self._minutes(), 1))

    def _complete(self, report: str, note: str, steps: int, input_tokens: int, output_tokens: int) -> ReviewResult:
        verdict = find_verdict(report)
        full = report.strip() + self._facts_section(steps, input_tokens, output_tokens, note)
        exit_code = 0 if verdict == "APPROVED" else 1
        return ReviewResult(full, verdict, exit_code, steps, input_tokens, output_tokens, round(self._minutes(), 1))

    def _facts_section(self, steps: int, input_tokens: int, output_tokens: int, note: str) -> str:
        facts = self.sandbox.facts
        lines = [
            "", "", "---", "",
            "## Run facts (written by the program from the real tool results, not by the model)", "",
            "- model: %s; steps: %d; tokens in/out: %d/%d; minutes: %.1f"
            % (self.model_name, steps, input_tokens, output_tokens, self._minutes()),
        ]
        if note:
            lines.append("- NOTE: %s" % note)
        test_runs = [f for f in facts if f["tool"] == "run_ui_tests"]
        mutant_runs = [f for f in facts if f["tool"] == "run_mutants"]
        for fact in test_runs:
            lines.append("- UI tests, workers=%d: exit code %d, %.1f s, %s"
                         % (fact["workers"], fact["exit_code"], fact["seconds"], fact["summary"] or "no summary line"))
        for fact in mutant_runs:
            counts = ", ".join("%s %d" % item for item in sorted(fact["counts"].items())) or "no results"
            lines.append("- mutants (%s): exit code %s, run trusted: %s, source files unchanged: %s, controls: %s; %s"
                         % (fact["source"], fact["exit_code"], fact["trusted"], fact["untouched"],
                            ", ".join(str(c) for c in fact["controls"]) or "none", counts))
            for item in fact["results"]:
                if item["result"] != "KILLED":
                    lines.append("    %s %s %s" % (item["id"], item["result"], item["note"] or item["test"]))
        lines.append("- tool calls (%d): %s" % (len(self.calls), "; ".join(self.calls) or "none"))
        warnings = []
        if not test_runs:
            warnings.append("No UI test run was made in this review: statements about passing or failing tests are unverified.")
        if not mutant_runs:
            warnings.append("No mutant run was made in this review: any statement about KILLED or SURVIVED mutants is unverified.")
        for fact in mutant_runs:
            if fact["trusted"] is not True or fact["untouched"] is not True:
                warnings.append("A mutant run was not trusted or changed repository files: its results are not reliable.")
                break
        for warning in warnings:
            lines.append("- WARNING: %s" % warning)
        return "\n".join(lines) + "\n"
