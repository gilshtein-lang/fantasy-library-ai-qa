# Test Strategy

**Status:** v0.7. The account of the clock and of CLK-02 to CLK-04 corrected after DEC-65; approved as corrected. Section 3 updated after DEC-66 (2026-10-03). Sections 3 and 6 updated after DEC-67 (UI test tooling). Section 3 updated after DEC-69 (2026-10-09).

A short strategy for verifying the Fantasy Library against `docs/spec.md`. Decisions behind it are recorded in `docs/decision-log.md`. CI, quality gates and defect seeding are out of this version (see section 6).

---

## 1. Goals and scope

- Verify that the application implements every requirement in `docs/spec.md`.
- Put the depth of checking where the risk is: time boundaries, rule interactions and access rights.
- Show measurably that an AI team, directed by a human QA Lead, produces reliable results, and let the lead's oversight decrease only as evidence accumulates.

Functional correctness matters more than interface depth. Rules and boundaries are verified at the API level; the UI is verified only by a few end-to-end flows.

---

## 2. Risk priorities

| Priority | Requirements | Depth |
|---|---|---|
| **Critical** | GRM-01, GRM-02, GRM-03, GRM-04, GRM-05, GRM-07, GRM-10, LOAN-02, LOAN-11, OVD-01 to OVD-05, OVD-07, LVL-05, LVL-06, AUTH-05, AUTH-06, CLK-04 | Every boundary from both sides; positive and negative cases |
| **High** | LOAN-01, LOAN-03, LOAN-04, LOAN-06, LOAN-07, LOAN-08, LOAN-12, LOAN-13, GRM-06, GRM-08, GRM-09, OVD-06, CAT-03, CAT-04, LVL-03, LVL-07, CLK-03, CLK-05, CLK-06, CLK-07, AUTH-08 | One positive case and one or two negative cases |
| **Normal** | AUTH-02 to AUTH-04, AUTH-07, CAT-01, CAT-02, CAT-05, CAT-06, LVL-01, LVL-02, LVL-04, LOAN-09 | A "works" check and one negative case |
| **Indirect** | AUTH-01, CLK-01, CLK-02, LOAN-05, LOAN-10, OVD-08 | Not tested on their own: setup, design review, or asserted inside other tests (every negative test checks that a reason is stated, LOAN-10) |

The depth depends on the nature of the rule, not only on its priority. A binary rule stays short even when it is Critical. Example: CLK-04 needs one or two checks: with test mode off a stored reader clock is ignored, and nothing in the application can set a clock (DEC-65).

AUTH-07 and AUTH-08 (logout and token lifetime) were added to `docs/spec.md` after this table was first written (DEC-46) and are placed here rather than in a table revision, to avoid re-approving the whole table for two rows.

---

## 3. Test levels

- **API tests** carry all rules and boundaries. Time-dependent boundaries (for example 09:59:59, 10:00:00, 17:00:00, 17:00:01, 20:00:00) are checked by setting the reader's clock. The two sides of a boundary differ by one second (CLK-07).
- **CLK-07** is checked with a time that carries fractions of a second: for example, 17:00:00.9 is treated as 17:00:00 and a session start is accepted, while 17:00:01.0 is rejected.
- **UI tests** cover a few end-to-end flows; their number is not a limit (DEC-69): login and the catalog, borrowing a book, a rejection with the reason shown on the page, a grimoire session, returning a book, the librarian's view, a failed status and a failed catalog. UI tests do not repeat boundary checks. They run in a real browser with Playwright (DEC-67).
- **Concurrency tests:** two simultaneous requests, exactly one succeeds. Originally planned as one test (GRM-10: two sessions for the same grimoire); in the event ten cases are needed, all in one parametrized test in `tests/test_concurrency.py`. The item-only lock first built for GRM-10 does not by itself stop one reader racing themselves across two different items, so LOAN-13, GRM-06, LOAN-02 and LOAN-12 each need their own (DEC-62). DEC-66 adds four: a level change against a borrow (LVL-05, LVL-06), the removal of a book against a borrow and of a grimoire against a session start (CAT-04), and the same loan returned twice (LOAN-07). One more case, two readers on two different grimoires, checks that the lock does not hold up unrelated items (GRM-04). All ten run on SQLite only; see the limit recorded against DEC-52 and DEC-62 in `docs/decision-log.md`.
- **CLK-04 is checked in one application instance** (amending this section's original plan of a second instance, test mode off, started by a separate Docker Compose profile). Test mode is an environment variable read at every call (DEC-65), so a test switches it off for itself and no second instance is needed. The checks are in `tests/test_test_mode.py`.

---

## 4. Test data and environment

- **The application runs against SQLite in tests, not PostgreSQL** (amending this section's original plan; DEC-20 is still undecided, see `docs/decision-log.md` section 5). There is no Docker Compose file.
- **Time:** there is no test-only endpoint (DEC-58, amending this section's original plan). Test mode is the environment variable `TEST_MODE`, on only for the exact value `1` (DEC-65); the shared test setup switches it on for every test. Any user's clock — reader or librarian — is set by writing `clock_time` directly into the database, and without test mode the stored value is ignored; the value carries fractions of a second, so CLK-07 can be checked exactly as planned. Rules receive the time as a parameter; only its source differs. Tests with two readers on one grimoire (GRM-05, GRM-10) set both clocks to the same time.
- **Users:** there is no pre-built pool and no script (DEC-59, amending this section's original plan). Shared factories in `tests/conftest.py` (`make_reader`, `make_librarian`) insert a fresh user directly into the database for each test that needs one, using the application's own password-hashing function. The application has no endpoint for creating users.
- **Books and grimoires:** mostly inserted directly into the database (`make_book`, `make_grimoire` in `tests/conftest.py`, DEC-59), with unique titles. Created through the librarian API (CAT-03) only in the tests where a catalog endpoint is itself the thing under test (`tests/test_catalog.py`), so a broken catalog endpoint cannot fail unrelated tests. Assertions look up items by id or title and never rely on counts of catalog records.
- **Clean state between runs:** the database is recreated before each run (in CI it is new every time; locally `docker compose down -v`). If the pool is exhausted, the run fails with a clear message. The pool is sized with a reserve.
- **Execution:** sequential by default. Isolation by reader, clock and data would allow parallel runs in a single instance, but this is not needed at this size. Separate stacks per worker are rejected as too heavy.
- **No automatic retries.** A failed test is always investigated.
- **Failure classification:** every failure is classified as a product bug, a test defect or an environment issue. A flaky test counts as a test defect or an environment issue and is recorded as a metric.

---

## 5. AI and lead: oversight and confidence

### Pipeline
Test design (test cases from the spec), test code, failure triage, bug reports, and the release summary. The lead always owns the final go/no-go decision.

### Oversight ladder
The lead's depth of review is set by a ladder that is tracked separately for each stage (test design, code, triage, bug reports).

| Step | What the lead reviews in detail |
|---|---|
| **0 (start)** | Everything |
| **1** | Critical and High in detail; Normal quickly |
| **2 (target)** | Critical in detail; High by sampling; Normal quickly |

Critical items are always reviewed in detail, on every step.

### Moving between steps
- Work is done in **batches**, one requirement group at a time (AUTH, CAT, LVL, LOAN, OVD, GRM, CLK). The first batch is GRM: it has the most critical rules and is the fairest test of the AI.
- A batch is **clean** if it has no substantive edits on Critical items. A **substantive edit** changes a check, a boundary or an expected result. Formatting, naming and comments do not count.
- **Step 0 to step 1:** one clean batch. **Step 1 to step 2:** two clean batches in a row. The threshold is higher for the second move because the cost of an error is higher.
- Any missed critical defect moves the affected stage down one step.

### Reference list of critical cases
Before test design, the AI drafts a list of critical cases (mostly boundary values), each tied to a requirement ID and to a number in the parameters table. The lead approves the list before any test design starts. After the test design, completeness is checked against the list. The list can only grow. Every addition is recorded in the intervention log.

### Intervention log and metrics
Every correction by the lead is recorded in `docs/interventions.csv`: date, stage, batch, requirement ID, what the AI produced, what was changed, error category, and whether the edit was substantive. Categories: missed requirement, wrong boundary, weak check, invented behaviour, wrong requirement reference, environment or data problem, other.

A script computes the metrics automatically: the share of test cases accepted without changes, interventions by category and stage, the rate of substantive edits, flaky tests, and coverage of the reference list.

The AI writes the entries from the lead's corrections, and the lead confirms them at review. The risk that the AI understates its own errors is handled this way: the source of every entry is the lead's correction, and the lead checks that the log is complete.

---

## 6. Not covered in this version

- CI pipeline and quality gates
- Deliberately seeded defects (to be decided once tests exist)
- Format of the release summary
- A real PostgreSQL run: the locking in DEC-52 and DEC-62 is only proved correct on SQLite, which cannot tell a per-row lock apart from a global one (finding M2, 2026-09-28 QA Lead review).

---

## 7. Change history

- **v0.7 (2026-10-09):** section 3: the UI flows listed after DEC-69, the number of flows no longer a limit.
- **v0.6 (2026-10-06):** UI tests run with Playwright (DEC-67): section 3 says so, and "Tooling for UI tests" is removed from section 6.
- **v0.5 (2026-10-03):** section 3: the list of concurrency tests brought in line with DEC-66 (ten cases instead of five).
- **v0.4 (2026-09-30):** CLK-02 to CLK-04 and CC-49, CC-50 are no longer a gap: DEC-65 adds a strict test-mode switch and `tests/test_test_mode.py` covers them. Sections 2, 3 and 6 corrected accordingly.
- **v0.3 (2026-09-29):** sections 2 to 4 corrected to match the code, which departed from this strategy's original plan in three places recorded in `docs/decision-log.md` (DEC-58: no test-mode clock endpoint; DEC-59: no reader-pool script, mostly direct database inserts instead of the librarian API; DEC-20 still undecided: SQLite, not PostgreSQL, and no Docker Compose file). AUTH-07 and AUTH-08 added to the risk table. Concurrency testing corrected from one test to five (DEC-62). CLK-02 to CLK-04 and CC-49, CC-50 moved to section 6 as an accepted gap, and the PostgreSQL run added there as an open item. The lead lifted the documentation freeze for this file for this update.
- **v0.2:** time is evaluated in whole seconds (CLK-07, decision DEC-40 in `docs/decision-log.md`). CLK-07 placed in the High tier; boundary examples in section 3 written with seconds; a check of CLK-07 added; the time-setting endpoint must accept fractions of a second. Status updated to approved.
- **v0.1:** first draft, approved by the lead.
