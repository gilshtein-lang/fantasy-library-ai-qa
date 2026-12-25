"""The tools the reviewer may use.

The reviewer is read-only. It has no tool that writes into the repository and no tool that runs an
arbitrary command. What it can do:

  list_tree, read_file, grep    read the repository (paths are checked, secrets are denied)
  run_ui_tests                  run tests/ui in a scratch COPY of the repository
  run_mutants                   run page mutants through ai_work_tools/run_mutants.py (scratch copies)

Every path argument is relative to the repository root, is resolved (symlinks included) and must
stay inside the repository. Tool output is clipped. Calls are counted and limited. Real results of
test and mutant runs are kept in `Sandbox.facts` so that the program, not the model, reports them.

POSIX only (process groups are used to stop a run that exceeds its time).

Not run: this file was written without being executed.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

SKIP_DIRS = frozenset({".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", ".mypy_cache"})
COPY_IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", ".mypy_cache",
    ".env*", "*.pem", "*.key", "*.p12", "*.pfx",
)
DENIED_PREFIXES = (".env", "id_rsa", "id_ed25519", "secrets")
DENIED_SUFFIXES = (".pem", ".key", ".p12", ".pfx")
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")
MUTANT_ID = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
ONLY_LIST = re.compile(r"^[A-Za-z0-9_.,-]*$")
PYTEST_SUMMARY = re.compile(r"\d+ (passed|failed|errors?|skipped|deselected)")
GREP_CHILD = """\
import json, re, sys
data = json.load(sys.stdin)
regex = re.compile(data["pattern"])
limit = data["limit"]
matches = []
for path, rel in data["files"]:
    with open(path, "rb") as handle:
        raw = handle.read()
    if b"\\0" in raw[:4096]:
        continue
    for number, line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), 1):
        if regex.search(line):
            matches.append("%s:%d: %s" % (rel, number, line.strip()[:200]))
            if len(matches) >= limit:
                break
    if len(matches) >= limit:
        break
json.dump(matches, sys.stdout)
"""
MUTANT_DENIED_TOP_DIRS = ("tests", "docs")  # a mutant changes the application, never the tests or documents


class ToolError(Exception):
    """A tool call that is reported to the model as an error (not a crash)."""


@dataclass
class ToolLimits:
    max_output_chars: int = 6000
    max_file_bytes: int = 1_000_000
    max_test_runs: int = 3
    max_mutant_runs: int = 2
    max_mutants_per_run: int = 12
    test_timeout_s: int = 120
    mutant_timeout_s: int = 300
    grep_timeout_s: int = 5


def clip(text: str, limit: int) -> str:
    """Keep the head and the tail of a long text."""
    if len(text) <= limit:
        return text
    half = limit // 2
    return "%s\n... [clipped %d characters] ...\n%s" % (text[:half], len(text) - limit, text[-half:])


def clean_env() -> dict[str, str]:
    """The environment for child processes, without anything that looks like a secret."""
    return {
        name: value
        for name, value in os.environ.items()
        if not any(word in name.upper() for word in SECRET_WORDS)
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "list_tree",
        "description": "List files and folders under a path of the repository (default: the root).",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative to the repository root."},
                "max_depth": {"type": "integer", "description": "1 to 6, default 3."},
            },
        },
    },
    {
        "name": "read_file",
        "description": "Read a text file with line numbers. Use start_line and max_lines to page through a long file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "start_line": {"type": "integer", "description": "First line to show, from 1."},
                "max_lines": {"type": "integer", "description": "1 to 400, default 200."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "grep",
        "description": "Search text files with a regular expression. Returns path:line: text.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Python regular expression, up to 300 characters."},
                "path": {"type": "string", "description": "A file or a folder, default the root."},
                "glob": {"type": "string", "description": "File name pattern, default *."},
                "max_results": {"type": "integer", "description": "1 to 200, default 100."},
            },
            "required": ["pattern"],
        },
    },
    {
        "name": "run_ui_tests",
        "description": (
            "Run the UI tests (tests/ui) once in a scratch copy of the repository and return the exit code "
            "and the clipped output. workers=2 runs them in parallel (-n 2). The number of runs is limited."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"workers": {"type": "integer", "description": "1 (default) or 2."}},
        },
    },
    {
        "name": "run_mutants",
        "description": (
            "Run page mutants against the UI tests. Each mutant is applied in its own scratch copy; the "
            "repository is never changed. Pass your own list in `mutants` (build it from the page code and "
            "the design document, not from the tests). Omit `mutants` to run the project's own list. "
            "The program adds two unchanged control runs by itself. A mutant is KILLED only when a check "
            "(an expect or an assert) fails; an action timeout alone is SURVIVED (timeout only). "
            "A mutant may change application files only, not tests or documents. The number of runs is limited."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "mutants": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string", "description": "Letters, digits, _ . - ; up to 24."},
                            "file": {"type": "string", "description": "Relative path of the file to change."},
                            "old": {"type": "string", "description": "Exact text that occurs exactly once."},
                            "new": {"type": "string", "description": "Its replacement."},
                            "note": {"type": "string", "description": "What the mutant models."},
                        },
                        "required": ["id", "file", "old", "new"],
                    },
                },
                "only": {"type": "string", "description": "Comma-separated mutant ids to run."},
                "workers": {"type": "integer", "description": "1 to 3, default 3."},
            },
        },
    },
    {
        "name": "submit_report",
        "description": (
            "Submit the final review report (markdown) and end the review. The first non-empty line must "
            "contain the verdict: APPROVED, NEEDS REVISION or REJECTED."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"report": {"type": "string"}},
            "required": ["report"],
        },
    },
]


class Sandbox:
    """Executes the tools. `facts` collects the real results of test and mutant runs."""

    def __init__(
        self,
        repo: Path,
        runner: Path,
        mutants_file: Path | None,
        limits: ToolLimits | None = None,
        python: str | None = None,
    ) -> None:
        self.repo = repo.resolve()
        self.runner = runner.resolve()
        self.mutants_file = mutants_file.resolve() if mutants_file else None
        self.limits = limits or ToolLimits()
        self.python = python or sys.executable
        self.facts: list[dict[str, Any]] = []
        self._test_runs = 0
        self._mutant_runs = 0
        self._handlers: dict[str, Callable[..., str]] = {
            "list_tree": self.list_tree,
            "read_file": self.read_file,
            "grep": self.grep,
            "run_ui_tests": self.run_ui_tests,
            "run_mutants": self.run_mutants,
        }

    # ---- dispatch -------------------------------------------------------------------------

    def schemas(self) -> list[dict[str, Any]]:
        return TOOL_SCHEMAS

    def call(self, name: str, arguments: Any) -> str:
        handler = self._handlers.get(name)
        if handler is None:
            raise ToolError("unknown tool: %s" % name)
        if not isinstance(arguments, dict):
            raise ToolError("the arguments must be an object")
        try:
            return handler(**arguments)
        except TypeError as error:
            raise ToolError("bad arguments: %s" % error) from error

    # ---- paths ----------------------------------------------------------------------------

    def rel(self, path: Path) -> str:
        return "." if path == self.repo else str(path.relative_to(self.repo))

    def _denied(self, path: Path) -> bool:
        if path == self.repo:
            return False
        try:
            parts = path.relative_to(self.repo).parts
        except ValueError:
            return True
        for part in parts:
            lowered = part.lower()
            if part == ".git" or lowered.startswith(DENIED_PREFIXES) or lowered.endswith(DENIED_SUFFIXES):
                return True
        return False

    def resolve(self, relative: Any) -> Path:
        if not isinstance(relative, str) or not relative:
            raise ToolError("path must be a non-empty string")
        candidate = (self.repo / relative).resolve()
        if candidate != self.repo and not candidate.is_relative_to(self.repo):
            raise ToolError("the path is outside the repository: %s" % relative)
        if self._denied(candidate):
            raise ToolError("access to this path is denied: %s" % relative)
        return candidate

    @staticmethod
    def _int(value: Any, low: int, high: int, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ToolError("%s must be an integer" % name)
        return max(low, min(high, value))

    def _walk_files(self, root: Path) -> list[Path]:
        found: list[Path] = []
        for current, directories, names in os.walk(root, followlinks=False):
            directories[:] = sorted(
                d for d in directories if d not in SKIP_DIRS and not self._denied(Path(current) / d)
            )
            for name in sorted(names):
                file = Path(current) / name
                if file.is_symlink() or self._denied(file):
                    continue
                found.append(file)
        return found

    # ---- reading tools --------------------------------------------------------------------

    def list_tree(self, path: str = ".", max_depth: int = 3) -> str:
        root = self.resolve(path)
        if not root.is_dir():
            raise ToolError("not a directory: %s" % path)
        depth_limit = self._int(max_depth, 1, 6, "max_depth")
        lines: list[str] = []
        truncated = False

        def walk(directory: Path, depth: int) -> None:
            nonlocal truncated
            for entry in sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name)):
                if truncated:
                    return
                if entry.is_symlink() or entry.name in SKIP_DIRS or self._denied(entry):
                    continue
                if len(lines) >= 400:
                    truncated = True
                    return
                lines.append("%s%s%s" % ("  " * depth, entry.name, "/" if entry.is_dir() else ""))
                if entry.is_dir() and depth + 1 < depth_limit:
                    walk(entry, depth + 1)

        walk(root, 0)
        if truncated:
            lines.append("... (listing truncated at 400 entries; list a deeper path)")
        return clip("\n".join(lines) or "(empty)", self.limits.max_output_chars)

    def read_file(self, path: str, start_line: int = 1, max_lines: int = 200) -> str:
        target = self.resolve(path)
        if not target.is_file():
            raise ToolError("not a file: %s" % path)
        if target.stat().st_size > self.limits.max_file_bytes:
            raise ToolError("the file is larger than %d bytes" % self.limits.max_file_bytes)
        data = target.read_bytes()
        if b"\0" in data[:4096]:
            raise ToolError("binary file")
        lines = data.decode("utf-8", errors="replace").splitlines()
        first = self._int(start_line, 1, max(len(lines), 1), "start_line")
        count = self._int(max_lines, 1, 400, "max_lines")
        chunk = lines[first - 1 : first - 1 + count]
        header = "%s: %d lines, showing %d-%d" % (self.rel(target), len(lines), first, first + len(chunk) - 1)
        body = "\n".join("%d\t%s" % (first + index, line) for index, line in enumerate(chunk))
        return clip(header + "\n" + body, self.limits.max_output_chars)

    def grep(self, pattern: str, path: str = ".", glob: str = "*", max_results: int = 100) -> str:
        if not isinstance(pattern, str) or not pattern or len(pattern) > 300:
            raise ToolError("pattern must be a string of 1 to 300 characters")
        if not isinstance(glob, str) or not glob:
            raise ToolError("glob must be a non-empty string")
        try:
            regex = re.compile(pattern)
        except re.error as error:
            raise ToolError("bad regular expression: %s" % error) from error
        root = self.resolve(path)
        limit = self._int(max_results, 1, 200, "max_results")
        files = [root] if root.is_file() else self._walk_files(root)
        candidates = [
            [str(file), self.rel(file)]
            for file in files
            if fnmatch.fnmatch(file.name, glob) and file.stat().st_size <= self.limits.max_file_bytes
        ]
        matches = self._search_in_child(pattern, candidates, limit)
        if len(matches) >= limit:
            matches.append("(stopped at %d results)" % limit)
        return clip("\n".join(matches) or "no matches", self.limits.max_output_chars)

    def _search_in_child(self, pattern: str, files: list[list[str]], limit: int) -> list[str]:
        """Match in a separate process: a pattern that backtracks without end is stopped, not left hanging."""
        payload = json.dumps({"pattern": pattern, "files": files, "limit": limit})
        process = subprocess.Popen(
            [self.python, "-c", GREP_CHILD],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=clean_env(),
            start_new_session=True,
        )
        try:
            output, error = process.communicate(payload, timeout=self.limits.grep_timeout_s)
        except subprocess.TimeoutExpired:
            self._kill(process)
            raise ToolError(
                "the search took longer than %d seconds: use a simpler pattern or a narrower path"
                % self.limits.grep_timeout_s
            ) from None
        if process.returncode != 0:
            raise ToolError("the search failed: %s" % clip((error or "").strip(), 300))
        return json.loads(output)

    # ---- running tools --------------------------------------------------------------------

    @staticmethod
    def _kill(process: subprocess.Popen) -> None:
        """Stop a child and everything it started."""
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            process.kill()
        process.communicate()

    def _run(self, command: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=clean_env(),
            start_new_session=True,
        )
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            self._kill(process)
            raise ToolError("the run exceeded %d seconds and was stopped" % timeout) from None
        return process.returncode, output or ""

    def run_ui_tests(self, workers: int = 1) -> str:
        if self._test_runs >= self.limits.max_test_runs:
            raise ToolError("limit reached: %d UI test runs" % self.limits.max_test_runs)
        self._test_runs += 1
        count = self._int(workers, 1, 2, "workers")
        scratch = Path(tempfile.mkdtemp(prefix="reviewer-tests-"))
        try:
            copy = scratch / "repo"
            shutil.copytree(self.repo, copy, ignore=COPY_IGNORE)
            command = [self.python, "-m", "pytest", "tests/ui", "-q", "-p", "no:cacheprovider", "--tb=short"]
            if count > 1:
                command += ["-n", str(count)]
            started = time.monotonic()
            code, output = self._run(command, copy, self.limits.test_timeout_s)
            seconds = time.monotonic() - started
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        summary = ""
        for line in output.splitlines():
            if PYTEST_SUMMARY.search(line):
                summary = line.strip()
        self.facts.append(
            {"tool": "run_ui_tests", "workers": count, "exit_code": code,
             "seconds": round(seconds, 1), "summary": summary}
        )
        return clip("exit code %d, %.1f s\n%s" % (code, seconds, output), self.limits.max_output_chars)

    def _validated_mutants(self, mutants: Any) -> list[dict[str, str]]:
        if not isinstance(mutants, list) or not mutants:
            raise ToolError("mutants must be a non-empty list")
        if len(mutants) > self.limits.max_mutants_per_run:
            raise ToolError("at most %d mutants per run" % self.limits.max_mutants_per_run)
        checked: list[dict[str, str]] = []
        seen: set[str] = set()
        for entry in mutants:
            if not isinstance(entry, dict):
                raise ToolError("every mutant must be an object")
            mutant_id, file, old, new = (entry.get(key) for key in ("id", "file", "old", "new"))
            if not isinstance(mutant_id, str) or not MUTANT_ID.match(mutant_id):
                raise ToolError("bad mutant id: %r" % (mutant_id,))
            if mutant_id in seen:
                raise ToolError("duplicate mutant id: %s" % mutant_id)
            seen.add(mutant_id)
            if not isinstance(old, str) or not old or not isinstance(new, str):
                raise ToolError("%s: old must be a non-empty string and new a string" % mutant_id)
            if len(old) > 2000 or len(new) > 2000 or old == new:
                raise ToolError("%s: old and new must differ and be at most 2000 characters" % mutant_id)
            target = self.resolve(file)
            parts = target.relative_to(self.repo).parts
            if not target.is_file() or (parts and parts[0] in MUTANT_DENIED_TOP_DIRS):
                raise ToolError("%s: a mutant changes an existing application file, not tests or docs" % mutant_id)
            with open(target, newline="", encoding="utf-8") as handle:
                found = handle.read().count(old)
            if found != 1:
                raise ToolError("%s: the anchor occurs %d times in %s (needs exactly 1)" % (mutant_id, found, file))
            note = entry.get("note", "")
            checked.append(
                {"id": mutant_id, "file": self.rel(target), "old": old, "new": new,
                 "note": note[:200] if isinstance(note, str) else ""}
            )
        return checked

    def run_mutants(self, mutants: list | None = None, only: str = "", workers: int = 3) -> str:
        if self._mutant_runs >= self.limits.max_mutant_runs:
            raise ToolError("limit reached: %d mutant runs" % self.limits.max_mutant_runs)
        if not self.runner.is_file():
            raise ToolError("the mutant runner is not found: %s" % self.runner)
        if not isinstance(only, str) or not ONLY_LIST.match(only):
            raise ToolError("only must be a comma-separated list of mutant ids")
        count = self._int(workers, 1, 3, "workers")
        scratch = Path(tempfile.mkdtemp(prefix="reviewer-mutants-"))
        try:
            if mutants is not None:
                mutants_file = scratch / "mutants.json"
                mutants_file.write_text(json.dumps(self._validated_mutants(mutants)), encoding="utf-8")
                source = "the reviewer's own list (%d mutants)" % len(mutants)
            elif self.mutants_file and self.mutants_file.is_file():
                mutants_file = self.mutants_file
                source = "the project's list (%s)" % self.rel(mutants_file) if mutants_file.is_relative_to(self.repo) else "the project's list"
            else:
                raise ToolError("there is no project mutant list; pass `mutants`")
            self._mutant_runs += 1
            out_file = scratch / "results.json"
            command = [
                self.python, str(self.runner), "--repo", str(self.repo), "--mutants", str(mutants_file),
                "--workers", str(count), "--scratch", str(scratch / "work"), "--out", str(out_file),
            ]
            if only:
                command += ["--only", only]
            started = time.monotonic()
            code, output = self._run(command, scratch, self.limits.mutant_timeout_s)
            seconds = time.monotonic() - started
            payload: dict[str, Any] = {}
            if out_file.is_file():
                payload = json.loads(out_file.read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

        results = [r for r in payload.get("results", []) if not str(r.get("id", "")).startswith(("CONTROL", "LOAD"))]
        controls = [r for r in payload.get("results", []) if str(r.get("id", "")).startswith("CONTROL")]
        counts: dict[str, int] = {}
        for item in results:
            counts[item["result"]] = counts.get(item["result"], 0) + 1
        self.facts.append(
            {
                "tool": "run_mutants",
                "source": source,
                "exit_code": code,
                "seconds": round(seconds, 1),
                "trusted": payload.get("trusted"),
                "untouched": payload.get("untouched"),
                "controls": [c.get("result") for c in controls],
                "counts": counts,
                "results": [
                    {"id": r["id"], "result": r["result"], "test": r.get("test", ""), "note": r.get("note", "")}
                    for r in sorted(results, key=lambda r: r["id"])
                ],
            }
        )
        if not payload:
            return clip("exit code %d, no results file.\n%s" % (code, output), self.limits.max_output_chars)
        lines = [
            "source: %s" % source,
            "exit code %d, %.1f s, run trusted: %s, repo source files unchanged: %s"
            % (code, seconds, payload.get("trusted"), payload.get("untouched")),
            "controls: %s" % ", ".join(str(c.get("result")) for c in controls),
            "counts: %s" % (", ".join("%s %d" % item for item in sorted(counts.items())) or "none"),
        ]
        for item in sorted(results, key=lambda r: r["id"]):
            lines.append("%-10s %-24s %s" % (item["id"], item["result"], item.get("test", "")))
        return clip("\n".join(lines), self.limits.max_output_chars)
