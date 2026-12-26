# Fantasy Library

[![tests](https://github.com/gilshtein-lang/fantasy-library-ai-qa/actions/workflows/tests.yml/badge.svg)](https://github.com/gilshtein-lang/fantasy-library-ai-qa/actions/workflows/tests.yml)

A small library service for a fantasy setting: readers borrow books and start reading
sessions with restricted grimoires, under rules that depend on the reader's level and on the
time of day. The application is deliberately small. **The point of the project is how it was
built and how it is checked.**

## An AI-driven project

All code and all tests in this repository were written by an AI (Claude). A human lead owns
the requirements, makes the decisions and approves every step. The experiment: can AI-written
code be trusted if the process around it is strict enough?

What the lead does:

- writes and approves the specification (`docs/spec.md`) and the reference list of cases
  (`docs/critical-cases.md`);
- decides everything the spec leaves open; each decision is recorded in
  `docs/decision-log.md` (70 entries), including those where the lead overrode the AI's
  recommendation (for example DEC-33: CLK-04 raised to Critical);
- freezes the documents: the AI does not edit `docs/*.md` without an explicit, one-time lift;
- reviews every batch of work and commits it.

What the process requires from the AI:

- **Red before green.** For existing behavior, temporarily break the specific check and show
  that exactly the right test fails, then revert.
- **No unverified claims.** Numbers in handoffs, document versions and "this is covered" are
  re-checked by running the suite and grepping the docs.
- **Mutation checks by hand.** One change at a time in a scratch copy; a surviving mutant is a
  finding.
- **Five full runs in a row** before a batch is delivered, to expose flaky tests.
- **Small batches** (3-5 tests on one topic), then stop and wait for review.

The AI also reviews its own work in a separate "QA Lead" mode. That is the same model, so it is
not an independent check. Independence comes from the specification, CI, the mutation checks
and the lead's review.

## The application

FastAPI + SQLAlchemy 2 + SQLite. Layers: routers (HTTP and the order of checks), pure rule
functions in `app/rules/`, row locks in `app/locks.py`, one clock in `app/clock.py`.

| Rule | Value |
|---|---|
| Reader levels | Apprentice, Mage, Archmage |
| Book limit | 2 / 5 / 10 books |
| Loan term | 7 / 14 / 21 days |
| Grimoires | Mage and Archmage only; 1 copy; a session lasts 3 hours |
| Hall hours | 10:00-20:00; the latest session start is 17:00:00 |
| Ordinary books | 2 copies each |
| Overdue loan | blocks the reader |

| Endpoint | Purpose |
|---|---|
| `POST /auth/login`, `POST /auth/logout` | token login |
| `GET /items`, `POST /items`, `DELETE /items/{item_id}` | catalog (add and remove: librarian only) |
| `PATCH /readers/{reader_id}/level` | change a level (librarian only) |
| `POST /me/loans`, `POST /me/loans/{loan_id}/return` | borrow and return a book |
| `POST /me/sessions` | start a grimoire session |
| `GET /me/status` | own loans, overdue flag, active session |

The acting user always comes from the token; no request names another user. The API contract is
`openapi.yaml`, checked by contract tests.

A minimal web page (`app/static/index.html`, served at `/`): sign in, catalog, borrow, start a
session, status, return. Rejections show the reason the API gives.

## Quality

Measured on 2026-10-23 (Linux, Python 3.12, Chromium; `pytest -n 2`, 79 s): **258 tests, all
passing** (247 API-level and 11 browser flows), coverage of `app/` **99%** by lines and branches
(one uncovered line, `app/deps.py:34`).
Coverage shows what ran, not what was checked.

| Kind | What it checks |
|---|---|
| Rule and API tests | boundaries on both sides, message content, order of checks |
| Contract tests | responses and routes match `openapi.yaml` |
| Concurrency tests | real threads and HTTP requests; the row locks are proven by removing them |
| Clock and test mode | one clock, test mode is strict (DEC-58, DEC-65) |
| UI flows (Playwright) | login and sign-out, borrow, rejection reasons, grimoire session, return, overdue mark and blocked notice, the librarian's view, failed status and catalog |

CI (`.github/workflows/tests.yml`) runs the whole suite on every push and pull request.

## The reviewer agent

`ai_work_tools/reviewer/` holds a program that does the "QA Lead" review of the UI tests
without a human in the chat. It reads the repository, runs the UI tests and page mutants in
scratch copies, and writes a report: a verdict (APPROVED / NEEDS REVISION / REJECTED), findings
with severity, and what it did not verify. It belongs to the working process, not to the
application.

- It follows the project's own prompts (`ai-prompt-core.md`, `ai-prompt-appendix-ui.md`,
  `ai-prompt-qa-lead-ui.md`, read from `ai-prompts/` at run time).
- It cannot change the repository: it has no tool that writes to it and no tool that runs an
  arbitrary command; files such as `.env`, keys and `.git` are denied. Tests and mutants run
  only in scratch copies.
- It has budgets for steps, minutes and tokens. Exit codes: 0 APPROVED, 1 NEEDS REVISION or
  REJECTED, 2 bad setup, 3 the review did not finish.
- The "Run facts" section of the report is written by the program from the real results of the
  test and mutant runs, not by the model. A warning is added when the report names results that
  no run produced.

```
python ai_work_tools/reviewer/review_ui.py --dry-run   # no model call
python ai_work_tools/reviewer/review_ui.py             # needs ANTHROPIC_API_KEY
```

A real run needs the `anthropic` package (not in `requirements.txt`). Verified: the tools, the
path protection, the budgets, the report and the API client, with a scripted stand-in model and
a local stub of the API. Not verified: the agent has not been run with a real model, so the
quality of its reviews is unknown; it was tried on Linux only. It is the same model family that
wrote the tests, so its review is not an independent check.

## Run it

```
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m pytest
```

Dependencies are pinned with `==` (DEC-70). CI runs `python -m pytest -n auto`; every worker has
its own database.

If the browser cannot be downloaded, use an installed one: `python -m pytest --browser-channel chrome`
(or `msedge`). Skip the browser tests with `python -m pytest --ignore=tests/ui`.

Run the application: `python -m uvicorn app.main:app`, then open `http://127.0.0.1:8000/`.
There is no self-registration: users and items are created directly in the database. To
use the clock fields in `users.clock_time`, start the server with `TEST_MODE=1`.

## Repository layout

```
app/            application (routers, rules, locks, clock, static page)
tests/          API, contract, concurrency and clock tests
tests/ui/       browser flows (Playwright)
docs/           spec, critical cases, design, test strategy, decision log
openapi.yaml    executable API contract
ai_work_tools/  mutant runner, its mutant list and the reviewer agent (not part of the application)
```

| Document | Version |
|---|---|
| `docs/spec.md` | v1.5 |
| `docs/critical-cases.md` | v0.3 |
| `docs/design.md` | v0.6 |
| `docs/test-strategy.md` | v0.7 |
| `docs/decision-log.md` | v0.12 |

## Known limits

- SQLite only. Docker Compose and PostgreSQL were chosen in DEC-20 but are not built; the
  locking is verified on SQLite.
- Browser tests cover eleven flows (DEC-32, DEC-69: the number is not a limit); rules are not
  repeated through the page. What the flows leave uncovered is recorded in DEC-67 and DEC-69.
- Mutation checks are run by hand in scratch copies. A runner (`ai_work_tools/run_mutants.py`)
  applies a list of mutants, but `ai_work_tools/mutants.json` holds only the mutants of the
  overdue-loan flow; the earlier list was lost and is not rebuilt yet.
- The reviewer agent (`ai_work_tools/reviewer/`) has not been run with a real model yet. A real
  run needs Linux or macOS (WSL on Windows); Windows was not tried.
- `docs/design.md` sections 9 (Docker Compose) and 10 (traceability) are still to be decided.
- Out of scope: fines, renewals, booking ahead, automatic level changes, self-registration,
  password recovery, several time zones.
