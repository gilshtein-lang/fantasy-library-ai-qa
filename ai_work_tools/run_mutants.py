#!/usr/bin/env python3
"""Run page mutants against the UI tests, each in its own scratch copy of the repository.

The repository is never changed: every mutant is applied in a copy under the scratch directory
(default /tmp/mut). The runner hashes the mutated source files before and after and says so.

Mutants are data, a JSON list in a file (default: ai_work_tools/mutants.json, or pass --mutants):

    [
      {"id": "M01", "file": "app/static/index.html",
       "old": "exact text that occurs exactly once", "new": "its replacement",
       "note": "what the mutant models (optional)"},
      {"id": "CONTROL"}
    ]

An entry with no "old" is a control: nothing is changed and the suite must pass. The runner adds
a control at the start and at the end of every run by itself (--no-control turns this off).

Result per mutant (UI rule U5 of the project):
  KILLED                  a check failed (expect(...) "Locator expected ...", an AssertionError)
  SURVIVED                the suite passed
  SURVIVED (timeout only) only action timeouts failed (click, fill, goto), no check did
  ERROR                   the anchor does not occur exactly once, or the suite could not run
A control that does not pass, or a failure of --load-control, means the load gives false
failures: the run is not trusted.

Usage (from the repository root):
    python ai_work_tools/run_mutants.py --mutants mutants.json --workers 3
    python ai_work_tools/run_mutants.py --only M07,M08
    python ai_work_tools/run_mutants.py --load-control 3     # N copies of the unchanged suite at once

Needs only the Python standard library. One CPU: keep --workers small (3 to 4) and check that
the control passes.
"""

import argparse
import concurrent.futures
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", ".mypy_cache"
)
SECTION = re.compile(r"^_{3,} (\S+) _{3,}$", re.MULTILINE)
CHECK_MARKERS = ("AssertionError", "Locator expected", "Page expected", "expected to")
TIMEOUT_MARKERS = ("TimeoutError", "Timeout ")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_text(path: Path) -> str:
    with open(path, newline="", encoding="utf-8") as handle:
        return handle.read()


def write_text(path: Path, text: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        handle.write(text)


def run_suite(cwd: Path, tests: str, fail_fast: bool, timeout: int) -> tuple[int, str]:
    command = [sys.executable, "-m", "pytest", tests, "-q", "-p", "no:cacheprovider", "--tb=short"]
    if fail_fast:
        command.append("-x")
    try:
        done = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return 124, "runner: the suite exceeded %d s" % timeout
    return done.returncode, done.stdout + done.stderr


def failures(output: str) -> list[tuple[str, str]]:
    """Split the pytest output into (test name, failure text) sections."""
    parts = SECTION.split(output)
    # parts = [before, name1, text1, name2, text2, ...]
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def is_check(text: str) -> bool:
    # A plain `assert x == y` shows as "E   assert ..." in the short traceback, without the word AssertionError.
    return any(marker in text for marker in CHECK_MARKERS) or re.search(r"^E\s+assert\b", text, re.MULTILINE) is not None


def classify(output: str, code: int) -> tuple[str, str]:
    """Return (result, test) from one run. result may be 'NEEDS FULL RUN'."""
    if code == 0:
        return "SURVIVED", ""
    if code not in (1,):
        return "ERROR", "pytest exit code %d" % code
    sections = failures(output)
    if not sections:
        return "ERROR", "failed, but no failure section found"
    for name, text in sections:
        if is_check(text):
            return "KILLED", name
    if any(marker in text for _, text in sections for marker in TIMEOUT_MARKERS):
        return "NEEDS FULL RUN", sections[0][0]
    return "ERROR", "failure is neither a check nor a timeout: " + sections[0][0]


def work_copy(repo: Path, scratch: Path, name: str) -> Path:
    target = scratch / name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(repo, target, ignore=IGNORE)
    return target


def run_one(entry: dict, repo: Path, scratch: Path, tests: str, timeout: int, keep: bool) -> dict:
    mutant_id = entry["id"]
    started = time.time()
    result = {"id": mutant_id, "note": entry.get("note", ""), "result": "ERROR", "test": ""}
    copy = work_copy(repo, scratch, mutant_id.replace("/", "_"))
    try:
        if "old" in entry:
            target = copy / entry["file"]
            text = read_text(target)
            found = text.count(entry["old"])
            if found != 1:
                result["test"] = "anchor occurs %d times (needs exactly 1)" % found
                return result
            write_text(target, text.replace(entry["old"], entry["new"], 1))
        code, output = run_suite(copy, tests, True, timeout)
        outcome, test = classify(output, code)
        if outcome == "NEEDS FULL RUN":
            # First failure was an action timeout: judge the mutant on the whole suite.
            code, output = run_suite(copy, tests, False, timeout)
            killer = next((n for n, t in failures(output) if is_check(t)), "")
            outcome, test = ("KILLED", killer) if killer else ("SURVIVED (timeout only)", test)
        if "old" not in entry:
            outcome = "PASS" if code == 0 else "FAIL"
        result.update(result=outcome, test=test)
        return result
    finally:
        result["seconds"] = round(time.time() - started, 1)
        if not keep:
            shutil.rmtree(copy, ignore_errors=True)


def main() -> int:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--repo", type=Path, default=here.parent, help="repository root (default: parent of this folder)")
    parser.add_argument("--mutants", type=Path, default=here / "mutants.json")
    parser.add_argument("--tests", default="tests/ui")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--scratch", type=Path, default=Path("/tmp/mut"))
    parser.add_argument("--timeout", type=int, default=300, help="seconds per suite run")
    parser.add_argument("--only", default="", help="comma-separated mutant ids")
    parser.add_argument("--no-control", action="store_true")
    parser.add_argument("--load-control", type=int, default=0, metavar="N")
    parser.add_argument("--out", type=Path, default=None, help="write the results as JSON")
    parser.add_argument("--keep", action="store_true", help="keep the scratch copies")
    args = parser.parse_args()

    repo = args.repo.resolve()
    entries = json.loads(read_text(args.mutants)) if args.mutants.exists() else []
    if args.only:
        wanted = set(args.only.split(","))
        entries = [e for e in entries if e["id"] in wanted]
    if not entries and not args.load_control:
        print("no mutants (file: %s)" % args.mutants)
        return 2
    args.scratch.mkdir(parents=True, exist_ok=True)

    files = sorted({e["file"] for e in entries if "file" in e})
    before = {f: sha(repo / f) for f in files}
    results: list[dict] = []
    trusted = True

    if args.load_control:
        names = ["LOAD%d" % i for i in range(args.load_control)]
        with concurrent.futures.ThreadPoolExecutor(args.load_control) as pool:
            loads = list(pool.map(
                lambda n: run_one({"id": n}, repo, args.scratch, args.tests, args.timeout, args.keep), names))
        for load in loads:
            print("load control %s: %s (%.1f s)" % (load["id"], load["result"], load["seconds"]))
        if any(load["result"] != "PASS" for load in loads):
            trusted = False
        results += loads

    if not args.no_control:
        control = run_one({"id": "CONTROL-start"}, repo, args.scratch, args.tests, args.timeout, args.keep)
        results.append(control)
        print("control (start): %s" % control["result"])
        trusted = trusted and control["result"] == "PASS"

    mutants = [e for e in entries if "old" in e]
    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(run_one, e, repo, args.scratch, args.tests, args.timeout, args.keep): e for e in mutants}
        for future in concurrent.futures.as_completed(futures):
            done = future.result()
            results.append(done)
            print("%-8s %-24s %s (%.1f s)" % (done["id"], done["result"], done["test"], done["seconds"]), flush=True)

    if not args.no_control:
        control = run_one({"id": "CONTROL-end"}, repo, args.scratch, args.tests, args.timeout, args.keep)
        results.append(control)
        print("control (end): %s" % control["result"])
        trusted = trusted and control["result"] == "PASS"

    after = {f: sha(repo / f) for f in files}
    untouched = before == after
    mutant_results = [r for r in results if r["id"] in {e["id"] for e in mutants}]
    summary = {}
    for r in mutant_results:
        summary[r["result"]] = summary.get(r["result"], 0) + 1
    print("\nsummary:", ", ".join("%s %d" % (k, v) for k, v in sorted(summary.items())) or "no mutants")
    for r in sorted(mutant_results, key=lambda r: r["id"]):
        if r["result"].startswith(("SURVIVED", "ERROR")):
            print("  %s %s %s" % (r["id"], r["result"], r["note"] or r["test"]))
    print("repo source files unchanged: %s" % ("yes" if untouched else "NO - CHECK THE REPO"))
    print("run trusted (controls and load passed): %s" % ("yes" if trusted else "NO"))
    if args.out:
        write_text(args.out, json.dumps({"trusted": trusted, "untouched": untouched, "results": results}, indent=2))
    if not args.keep:
        shutil.rmtree(args.scratch, ignore_errors=True)
    return 0 if trusted and untouched else 1


if __name__ == "__main__":
    sys.exit(main())
