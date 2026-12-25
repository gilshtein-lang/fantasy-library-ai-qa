#!/usr/bin/env python3
"""Reviewer agent for the UI tests: reviews tests/ui and the page, writes a report.

The agent reads the repository, runs the UI tests and page mutants in scratch copies, and writes a
review report (verdict, findings, what it did not verify). It follows the project's own prompts
(ai-prompt-core.md, ai-prompt-appendix-ui.md, ai-prompt-qa-lead-ui.md) read at run time. It cannot
change the repository: it has no tool that writes to it.

Usage, from the repository root:

    python ai_work_tools/reviewer/review_ui.py                       # needs ANTHROPIC_API_KEY
    python ai_work_tools/reviewer/review_ui.py --out review-report.md --model <model id>
    python ai_work_tools/reviewer/review_ui.py --dry-run             # no model call, shows what would run
    python ai_work_tools/reviewer/review_ui.py --dry-run --print-prompt

Exit codes: 0 APPROVED; 1 NEEDS REVISION or REJECTED (or no verdict word); 2 bad setup or arguments;
3 the review did not finish (a budget ran out or the model gave no report).

Needs the `anthropic` package for a real run (pin the version you tested in your requirements);
the standard library is enough for --dry-run. POSIX only.

Not run: this file was written without an API key and has not been executed.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from review_agent import AgentConfig, ReviewAgent  # noqa: E402
from review_llm import AnthropicClient  # noqa: E402
from review_prompts import PROMPT_FILES, TASK, load_prompts, preamble  # noqa: E402
from review_tools import Sandbox, TOOL_SCHEMAS, ToolLimits  # noqa: E402

DEFAULT_MODEL = "claude-sonnet-5-6"  # a placeholder default: check the id against your account, or pass --model
PROTECTED_OUTPUT_DIRS = ("app", "tests", "docs")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    here = Path(__file__).resolve().parent
    tools_dir = here.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--repo", type=Path, default=tools_dir.parent, help="repository root (default: two folders up)")
    parser.add_argument("--out", type=Path, default=Path("review-report.md"), help="the report file")
    parser.add_argument("--transcript", type=Path, default=None,
                        help="JSONL log of the whole run (default: next to the report)")
    parser.add_argument("--model", default=os.environ.get("REVIEWER_MODEL", DEFAULT_MODEL))
    parser.add_argument("--prompts-dir", type=Path, default=None, help="where the three prompt files are")
    parser.add_argument("--runner", type=Path, default=tools_dir / "run_mutants.py")
    parser.add_argument("--mutants", type=Path, default=tools_dir / "mutants.json",
                        help="the project's mutant list (used when the agent passes none)")
    parser.add_argument("--max-steps", type=int, default=25)
    parser.add_argument("--max-minutes", type=float, default=20.0)
    parser.add_argument("--max-total-tokens", type=int, default=500_000)
    parser.add_argument("--max-output-tokens", type=int, default=6000)
    parser.add_argument("--dry-run", action="store_true", help="check the setup and show what would run; no model call")
    parser.add_argument("--print-prompt", action="store_true", help="with --dry-run: print the whole system prompt")
    return parser.parse_args(argv)


def setup_problems(args: argparse.Namespace, repo: Path) -> list[str]:
    problems: list[str] = []
    if not (repo / "tests" / "ui").is_dir():
        problems.append("%s has no tests/ui folder" % repo)
    if not (repo / "app" / "static" / "index.html").is_file():
        problems.append("%s has no app/static/index.html" % repo)
    if not args.runner.is_file():
        problems.append("the mutant runner is not found: %s" % args.runner)
    out = args.out.resolve()
    for name in PROTECTED_OUTPUT_DIRS:
        if out.is_relative_to(repo / name):
            problems.append("the report must not be written inside %s/ (give --out another place)" % name)
    return problems


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo = args.repo.resolve()
    problems = setup_problems(args, repo)
    if problems:
        for problem in problems:
            print("setup problem: %s" % problem, file=sys.stderr)
        return 2

    limits = ToolLimits()
    header = preamble(limits.max_test_runs, limits.max_mutant_runs, limits.max_mutants_per_run,
                      args.max_steps, args.max_minutes)
    try:
        system_prompt, used = load_prompts(repo, args.prompts_dir, header)
    except FileNotFoundError as error:
        print("setup problem: %s" % error, file=sys.stderr)
        return 2

    if args.dry_run:
        print("dry run: no model call is made")
        print("repository:  %s" % repo)
        print("runner:      %s" % args.runner)
        print("mutant list: %s (%s)" % (args.mutants, "found" if args.mutants.is_file() else "not found"))
        for name, path in zip(PROMPT_FILES, used):
            print("prompt:      %s (%d characters)" % (path, len(path.read_text(encoding="utf-8"))))
        print("system prompt: %d characters" % len(system_prompt))
        print("tools:       %s" % ", ".join(tool["name"] for tool in TOOL_SCHEMAS))
        print("budgets:     %d steps, %.0f minutes, %d total tokens, %d output tokens per step"
              % (args.max_steps, args.max_minutes, args.max_total_tokens, args.max_output_tokens))
        print("model:       %s" % args.model)
        print("report:      %s" % args.out)
        if args.print_prompt:
            print("\n" + system_prompt)
        return 0

    try:
        llm = AnthropicClient(args.model)
    except RuntimeError as error:
        print("setup problem: %s" % error, file=sys.stderr)
        return 2

    transcript = args.transcript or args.out.with_suffix(".transcript.jsonl")
    if transcript.exists():
        transcript.unlink()
    sandbox = Sandbox(repo, args.runner, args.mutants, limits)
    config = AgentConfig(args.max_steps, args.max_minutes, args.max_total_tokens, args.max_output_tokens)
    agent = ReviewAgent(llm, sandbox, system_prompt, config, args.model, transcript)
    result = agent.run(TASK)

    args.out.write_text(result.report, encoding="utf-8", newline="\n")
    print("verdict: %s (%d steps, %d/%d tokens in/out, %.1f minutes)"
          % (result.verdict, result.steps, result.input_tokens, result.output_tokens, result.minutes))
    print("report: %s" % args.out)
    print("transcript: %s" % transcript)
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
