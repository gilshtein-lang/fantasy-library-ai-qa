# Test Strategy

**Status:** v0.2, approved.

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
| **High** | LOAN-01, LOAN-03, LOAN-04, LOAN-06, LOAN-07, LOAN-08, LOAN-12, LOAN-13, GRM-06, GRM-08, GRM-09, OVD-06, CAT-03, CAT-04, LVL-03, LVL-07, CLK-03, CLK-05, CLK-06, CLK-07 | One positive case and one or two negative cases |
| **Normal** | AUTH-02 to AUTH-04, CAT-01, CAT-02, CAT-05, CAT-06, LVL-01, LVL-02, LVL-04, LOAN-09 | A "works" check and one negative case |
| **Indirect** | AUTH-01, CLK-01, CLK-02, LOAN-05, LOAN-10, OVD-08 | Not tested on their own: setup, design review, or asserted inside other tests (every negative test checks that a reason is stated, LOAN-10) |

The depth depends on the nature of the rule, not only on its priority. A binary rule stays short even when it is Critical. Example: CLK-04 needs one or two checks (the time-setting endpoint does not exist outside test mode).

---

## 3. Test levels

- **API tests** carry all rules and boundaries. Time-dependent boundaries (for example 09:59:59, 10:00:00, 17:00:00, 17:00:01, 20:00:00) are checked by setting the reader's clock. The two sides of a boundary differ by one second (CLK-07).
- **CLK-07** is checked with a time that carries fractions of a second: for example, 17:00:00.9 is treated as 17:00:00 and a session start is accepted, while 17:00:01.0 is rejected.
- **UI tests** cover only 3 to 5 end-to-end flows: login, borrowing a book, a rejection with the reason shown on the page, a grimoire session, and returning a book. UI tests do not repeat boundary checks.
- **One concurrency test** (GRM-10): two simultaneous session requests for the same grimoire, exactly one succeeds.
- **One extra application instance with test mode off,** started by a separate Docker Compose profile, used only to check CLK-04. It is one instance for the whole run, not one per worker.

---

## 4. Test data and environment

- The application and PostgreSQL run in Docker Compose.
- **Time:** in test mode every reader has their own clock, set through a test-only endpoint. The endpoint must accept a time with fractions of a second, so that CLK-07 can be checked; its exact format is decided at API design. Rules receive the time as a parameter; only its source differs. Tests with two readers on one grimoire (GRM-05, GRM-10) set both clocks to the same time.
- **Users:** a script creates a pool of readers (spread across the three levels) and librarians in advance. The script uses the application's own password-hashing function. Each test takes its own reader from the pool and uses it once. The application has no endpoint for creating users.
- **Books and grimoires:** each test creates its own through the librarian API (CAT-03), with unique titles. Assertions look up items by title and never rely on counts of catalog records.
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
- Tooling for API and UI tests, and the size of the reader pool
- Format of the release summary

---

## 7. Change history

- **v0.2:** time is evaluated in whole seconds (CLK-07, decision DEC-40 in `docs/decision-log.md`). CLK-07 placed in the High tier; boundary examples in section 3 written with seconds; a check of CLK-07 added; the time-setting endpoint must accept fractions of a second. Status updated to approved.
- **v0.1:** first draft, approved by the lead.
