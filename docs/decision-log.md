# Decision Log

**Status:** v0.12. DEC-01 to DEC-44 are approved (v0.5). DEC-45 to DEC-61 were added on 2026-09-28. DEC-62 to DEC-64 were added on 2026-09-29, closing findings from the QA Lead review. DEC-65 was added on 2026-09-30. DEC-66 was added on 2026-10-03. DEC-67 and DEC-68 were added on 2026-10-06; DEC-69 and DEC-70 on 2026-10-09; the status of each is stated in its entry and in the summary table. The Limit lines of DEC-67 and DEC-69 were brought up to date on 2026-10-23 (a one-time update on the lead's word, no new decision).

This project is built by an AI assistant under the direction of a human QA Lead. This log records every significant decision: the options considered, what the AI recommended, what the lead decided, and why. The lead makes each decision; the AI proposes, explains trade-offs and writes files only after the lead's go-ahead.

## How to read this log

- **AI recommended** is the option the AI suggested at that moment, or "none" if it presented options without a preference.
- **Lead decided** is the final choice. Where it differs from the AI's recommendation, the row is marked **Different**.
- **Reasoning** is either the lead's own words (translated from Russian) or, where the lead accepted the AI's recommendation without comment, the AI's reasoning that the lead accepted.
- **Affects** lists the requirement IDs in `docs/spec.md`.
- **Made in code** (DEC-47 to DEC-57) marks a decision that the AI took while writing code, without asking the lead first. These break the rule above that the lead makes each decision, so they are recorded here as they stand in the code and are **not yet reviewed by the lead**. Where the reasoning is given, it comes from comments in the code or from the project note, not from the lead. Options are listed only where the project note or the code names the alternative.

---

## 1. Summary

| ID | Topic | AI recommended | Lead decided | Compared to AI |
|---|---|---|---|---|
| DEC-01 | Project concept | Quality Platform (showcasing QA skills) | AI team working under a human lead | Different |
| DEC-02 | Way of working | Offered to create the app | Decide together, step by step, no building ahead | Different |
| DEC-03 | System under test | Own small app | Own small app | Same |
| DEC-04 | Domain | Neutral between two | Fantasy book library | n/a |
| DEC-05 | Fantasy flavour | Light world-embedded rules | Light world-embedded rules | Same |
| DEC-06 | Rule set | Guilds, grimoires, cursed tomes | Levels, grimoires; no cursed tomes | Different |
| DEC-07 | How a level is obtained | None | Assigned by a librarian | n/a |
| DEC-08 | Grimoire access | Mage and above | Mage and above | Same |
| DEC-09 | Reading a grimoire | Timed sessions | Timed sessions | Same |
| DEC-10 | Late start of a session | Shorten the session | Refuse | Different |
| DEC-11 | Readers per grimoire | One at a time | One at a time | Same |
| DEC-12 | Grimoire is busy | Simple refusal | Simple refusal | Same |
| DEC-13 | Overdue consequence | Daily fines with a cap | Block only, no money | Different |
| DEC-14 | Scope of the block | Full block | Full block | Same |
| DEC-15 | Moment of overdue | By date | By date | Same |
| DEC-16 | Renewals | One renewal per book | No renewals | Different |
| DEC-17 | Downgrade over the limit | Allow | Forbid | Different |
| DEC-18 | Application form | API plus minimal UI | API plus minimal UI | Same |
| DEC-19 | Language and framework | Python (FastAPI) | Python (FastAPI) | Same |
| DEC-20 | Runtime and database | SQLite, no Docker at first | Docker Compose plus PostgreSQL | Different |
| DEC-21 | Source of time | Controllable clock | Controllable clock | Same |
| DEC-22 | Authentication | Login and password with token | Login and password with token | Same |
| DEC-23 | Who performs actions | Options offered (see entry) | Self-service; system enforces rules | Different |
| DEC-24 | Returning a book | Reader returns | Reader returns | Same |
| DEC-25 | Numbers (limits, terms, hours) | Proposed table | Accepted as proposed | Same |
| DEC-26 | Repository and documents | Spec first, numbering by group | Same; English; GitHub | Same |
| DEC-27 | Spec clarifications | Proposals on 6 of 8 points | See entry | Different on 1 point |
| DEC-28 | Format of this log | Full entries plus summary table | Full entries plus summary table | Same |
| DEC-29 | Scope of the test strategy | Short strategy now | Short strategy now | Same |
| DEC-30 | Parallel tests and time | Data-reset endpoint, then a stack per worker | Clocks per reader; no stack per worker | Different |
| DEC-31 | Test users | A test endpoint that creates users | A pool of users created in advance | Different |
| DEC-32 | Split between API and UI tests | API for rules, 3 to 5 UI flows | Same | Same |
| DEC-33 | Risk priorities | Three-tier table | Accepted; CLK-04 raised to Critical | Different |
| DEC-34 | Oversight of AI work | Depth by risk priority | Same, reached gradually | Same |
| DEC-35 | How confidence in AI is built | Measured; seeded defects later | Same | Same |
| DEC-36 | Thresholds on the oversight ladder | 2 clean batches per step | 1 batch for step 0 to 1, 2 for step 1 to 2 | Different at first, then agreed |
| DEC-37 | Automatic retries of failed tests | None | None | Same |
| DEC-38 | Reference list of critical cases | AI drafts; lead approves and adds some | AI drafts; lead approves; adding is optional | Different |
| DEC-39 | Format of the intervention log | CSV | CSV | Same |
| DEC-40 | Time resolution | Compare to the second; discard fractions; new requirement | Whole seconds everywhere, fractions discarded; new general requirement CLK-07 | Same; the lead widened it to a general rule |
| DEC-41 | Application logging | One JSON line per request, including Now | Same | Same |
| DEC-42 | Project structure | Thin endpoints, rules as plain functions | Same | Same |
| DEC-43 | Storage of copies | A number of copies in the catalog, no table of copies | Same | Same |
| DEC-44 | Access to the database | SQLAlchemy, synchronous | Same | Same |
| DEC-45 | (number not recovered) | n/a | n/a | n/a |
| DEC-46 | Logout and token lifetime | Not recovered | Added to the spec (v1.4) | n/a |
| DEC-47 | Documentation freeze | Not recorded | Freeze on `docs/*.md`; `openapi.yaml` exempt | n/a |
| DEC-48 | HTTP status codes | Made in code | Not yet reviewed | n/a |
| DEC-49 | Endpoints and response format | Made in code | Not yet reviewed | n/a |
| DEC-50 | AUTH-06 by construction | Made in code | Not yet reviewed | n/a |
| DEC-51 | Order of checks | Made in code | Not yet reviewed | n/a |
| DEC-52 | Row lock for races | Made in code | Not yet reviewed | n/a |
| DEC-53 | Level change endpoint | Made in code | Not yet reviewed | n/a |
| DEC-54 | Catalog endpoints | Made in code | Not yet reviewed | n/a |
| DEC-55 | Time used for a librarian's actions | Made in code | Not yet reviewed | n/a |
| DEC-56 | History of removed items | Made in code | Not yet reviewed | n/a |
| DEC-57 | OpenAPI version and null convention | Made in code | Not yet reviewed | n/a |
| DEC-58 | Reader clocks set in the database, no test-mode endpoint | Not recorded | Accepted | n/a |
| DEC-59 | Test data created directly in the database | API-created items (test strategy) | Direct database inserts | Different |
| DEC-60 | Technique for concurrency tests | Not recorded | Settled in session | n/a |
| DEC-61 | Automatic guard against duplicated test helpers | AI wrote and verified it | Declined | Different |
| DEC-62 | Same-reader races (C3) | Row lock on the item only (DEC-43, DEC-52) | Also lock the reader's row, fixed order | Amends DEC-43, DEC-52 |
| DEC-63 | Library time zone (CLK-05) | Machine's local zone, unconfigured | `LIBRARY_TIME_ZONE`, default `Asia/Jerusalem` | Different |
| DEC-64 | Login timing side channel | Not recorded | Closed (constant-time check) | n/a |
| DEC-65 | Test mode kept as a strict switch, no endpoint | Rewrite the requirements to match the code (option 1) | A strict environment-variable switch (option 3) | Different |
| DEC-66 | Level change, item removal and return take locks (F1) | Not recorded | Same lock mechanism as DEC-52 and DEC-62 | Amends DEC-52, DEC-62 |
| DEC-67 | UI test tooling | Playwright with a real browser (option 1) | Same | Same |
| DEC-68 | Test client dependency: `httpx2` instead of `httpx` | First: remove `httpx2` as unused (wrong); after the CI warning: `httpx2` instead of `httpx` | `httpx2` instead of `httpx` | Same |
| DEC-69 | UI: the librarian's view, failures, number of flows | Counter for both roles; B for the failed status; `page.route` accepted (no other way to get a 5xx) | As recommended, extended: no way to go on when the role is unknown; a failing catalog the same; the number of flows is not a limit | Same |
| DEC-70 | Pinned dependency versions | B: all direct dependencies with `==` | B | Same |

---

## 2. Decisions

### DEC-01. Project concept
- **Options:** (a) a "Quality Platform" that shows the candidate's own test automation, strategy and metrics; (b) a project showing an AI team doing the QA work under the direction of a human QA Lead.
- **AI recommended:** (a) first. After the lead's correction, the AI reframed the project as (b).
- **Lead decided:** (b).
- **Reasoning:** "I want to show how AI does everything under my leadership."
- **Planned shape:** requirements to test cases, test cases to automation, failure triage, bug reports and a release summary, each with human approval gates; a log of the lead's interventions; metrics on AI output.
- **Affects:** the whole project.

### DEC-02. Way of working
- **Context:** the AI asked whether it should also create the application.
- **Lead decided:** nothing is created until the lead asks. Every decision is taken together, one at a time.
- **Reasoning:** "Don't run ahead so fast. I haven't asked you to create anything yet. We will do this together."
- **Affects:** process. Files are drafted only after a go-ahead and enter the repository only after approval.

### DEC-03. System under test
- **Options:** (a) a public demo app; (b) a small app written together; (c) an existing open-source project with real bugs.
- **AI recommended:** (b), because it allows realistic edge cases, chosen deliberately.
- **Lead decided:** (b), after asking about cost. The AI's answer: no money is needed, and the app is about a tenth of the total effort.
- **Reasoning (AI's, accepted):** a purpose-built app can contain the tricky logic where AI is likely to err and the lead can catch it. Stated risks: bloating the app, and too little logic.
- **Affects:** whole project.

### DEC-04. Domain
- **Options:** a fantasy book library; a film library; a compromise of fantasy films and series.
- **AI recommended:** none. It described the film library as slightly more work-like and the book library as more memorable.
- **Lead decided:** fantasy book library.
- **Reasoning:** "I liked it more. I did not want to imitate Netflix." Considerations the AI raised: memorability against resemblance to real streaming work.
- **Affects:** all requirements.

### DEC-05. Fantasy flavour
- **Options:** (a) an ordinary library that happens to hold fantasy books; (b) a library inside a fantasy world with a few special rules.
- **AI recommended:** (b), lightly.
- **Lead decided:** (b), lightly.
- **Reasoning (AI's, accepted):** special rules add business logic and interesting boundaries while keeping the app small.

### DEC-06. Rule set
- **Options offered:** (1) guilds with different limits; (2) rare grimoires that cannot leave the hall; (3) cursed tomes with a faster-growing penalty and a lock-out.
- **AI recommended:** all three in a light form.
- **Lead decided:** rules 1 and 2, with **levels instead of guilds**. Cursed tomes are dropped.
- **Reasoning:** "I don't like fines, and I wanted simpler rules." (Rule 3 included a faster-growing fine.) The AI noted that dropping rule 3 also keeps the app's boundaries tighter. The lead confirmed that this is the same principle as in DEC-17.
- **Affects:** LVL-01 to LVL-06, GRM group.

### DEC-07. How a level is obtained
- **Options:** (a) assigned by a librarian; (b) grows automatically after on-time returns and drops after overdue.
- **AI recommended:** none. It noted (b) offers richer boundary cases.
- **Lead decided:** (a).
- **Reasoning:** "Simpler rules." Consequence accepted: the librarian role exists to assign levels.
- **Affects:** LVL-03, roles in section 3 of the spec.

### DEC-08. Grimoire access
- **Options:** all levels; from a certain level. Then the threshold: Mage and above, or Archmage only.
- **AI recommended:** level-based access, threshold Mage and above.
- **Lead decided:** level-based, Mage and above.
- **Reasoning (AI's, accepted):** the boundary between Apprentice and Mage gives natural, easily tested cases.
- **Affects:** GRM-01.

### DEC-09. Reading a grimoire
- **Options:** (a) simple ban on borrowing; (b) timed reading sessions inside the hall's opening hours.
- **AI recommended:** (b).
- **Lead decided:** (b).
- **Reasoning (AI's, accepted):** (a) would make the rule almost decorative; (b) brings in time, hours and boundary cases.
- **Affects:** GRM-02, GRM-03, GRM-06.

### DEC-10. Late start of a session
- **Options:** (a) refuse if the full session does not fit before closing; (b) start and shorten the session to closing time.
- **AI recommended:** (b), for richer logic.
- **Lead decided:** (a).
- **Reasoning:** "It cannot be interrupted and it cannot be finished earlier."
- **Consequence:** the last allowed start is 17:00 with a 3-hour session and closing at 20:00.
- **Affects:** GRM-02, GRM-03.

### DEC-11. Readers per grimoire
- **Options:** one reader at a time; unlimited readers.
- **AI recommended:** one at a time.
- **Lead decided:** one at a time.
- **Reasoning (AI's, accepted):** it creates time conflicts, where errors are most likely.
- **Affects:** GRM-04, GRM-10.

### DEC-12. Grimoire is busy
- **Options:** (a) simple refusal with the time it becomes free; (b) advance booking.
- **AI recommended:** (a). Booking stays a possible extension if time allows.
- **Lead decided:** (a).
- **Reasoning (AI's, accepted):** it keeps the app small; time conflicts already exist.
- **Affects:** GRM-05.

### DEC-13. Overdue consequence
- **Options:** (a) a fine per day with a cap; (b) no money, only a block on new loans until the overdue book is returned.
- **AI recommended:** (a), for its many boundary cases (rounding, cap, day counting).
- **Lead decided:** (b).
- **Reasoning:** As in DEC-06: the lead does not like fines and wanted simpler rules. The lead confirmed the link to the principle in DEC-17.
- **Affects:** OVD-04 to OVD-08.

### DEC-14. Scope of the block
- **Options:** (a) block only borrowing; (b) block borrowing and starting grimoire sessions.
- **AI recommended:** (b), because it links two mechanisms, and joins are where bugs hide.
- **Lead decided:** (b).
- **Affects:** OVD-05, GRM-07.

### DEC-15. Moment of overdue
- **Options:** (a) by date: overdue from 00:00 on the day after the due date; (b) by exact time of day.
- **AI recommended:** (a).
- **Lead decided:** (a).
- **Reasoning (AI's, accepted):** with (a) an overdue state can never begin during a session, because hall hours end before midnight. The app stays simpler.
- **Affects:** OVD-01 to OVD-03, OVD-06.

### DEC-16. Renewals
- **Options:** (a) none; (b) one renewal per book.
- **AI recommended:** (b), for extra boundary cases and another interaction with the block.
- **Lead decided:** (a).
- **Reasoning:** As in DEC-06: the lead wanted simpler rules. The lead confirmed the link to the principle in DEC-17.
- **Affects:** LOAN-09.

### DEC-17. Downgrade with too many books on loan
- **Options:** (a) forbid the downgrade until books on loan fit the new limit; (b) allow it and block new loans until the reader is under the limit.
- **AI recommended:** (b), while saying (a) was also reasonable.
- **Lead decided:** (a).
- **Reasoning:** "I don't want to bloat the application and the tests."
- **Consequence stated by the AI, not objected to:** if a reader is downgraded during an active session, the session runs to its end.
- **Affects:** LVL-05, LVL-06, GRM-08.

### DEC-18. Application form
- **Options:** API only; API plus a very simple web page.
- **AI recommended:** API plus a minimal page.
- **Lead decided:** API plus a minimal page.
- **Reasoning (AI's, accepted):** allows both API and UI tests. Most checks stay at the API level; UI tests cover a few key flows.

### DEC-19. Language and framework
- **Options:** Python (FastAPI); TypeScript (Node.js).
- **AI recommended:** Python, for compact code and the built-in API documentation page. It noted the lead's own proficiency should outweigh this.
- **Lead decided:** Python (FastAPI).

### DEC-20. Runtime and database
- **Options:** SQLite; in-memory storage; PostgreSQL in Docker.
- **AI recommended:** SQLite without Docker at first, with a Dockerfile added at the end.
- **Course of the decision:** the lead asked why SQLite rather than other databases, then asked whether the app would be in Docker, then pointed out that Docker can hold both the app and PostgreSQL. The AI agreed that this removed its main objection (extra setup) and revised its recommendation.
- **Lead decided:** Docker Compose with PostgreSQL from the start. Docker is installed on the lead's machine.
- **Reasoning:** one command runs everything; the environment is the same locally and in CI; races on a grimoire can be tested honestly.
- **Affects:** GRM-10.

### DEC-21. Source of time
- **Options:** (a) a controllable clock with a test-mode endpoint that sets the time; (b) the real clock only.
- **AI recommended:** (a). Testability is influenced by design. The test endpoint exists only when an environment variable enables it.
- **Lead decided:** (a).
- **Amended by DEC-30:** the clock is per reader, not per application.
- **Affects:** CLK group.

### DEC-22. Authentication
- **Options:** (a) login and password with a token, pre-created users; (b) user id in a header.
- **AI recommended:** (a), without registration or password recovery.
- **Lead decided:** (a).
- **Affects:** AUTH group.

### DEC-23. Who performs actions
- **AI's first options:** the librarian does everything; or the reader acts and the librarian confirms returns and administers.
- **Lead's response:** did not understand. A reader should be able to choose a book; the librarian gives it or not according to the rules.
- **AI's second proposal:** request and approval workflow, rules applied by the system at the moment of issue.
- **Lead decided:** no librarian in the process. The system alone applies the rules, and the reader can take only what is allowed. The librarian only administers levels and the catalog.
- **Reasoning:** "I think the librarian isn't needed in the process, only the system."
- **Affects:** AUTH-05, AUTH-06, roles in section 3, LOAN-05.

### DEC-24. Returning a book
- **Options:** (a) the reader returns it themselves; (b) a librarian confirms the return.
- **AI recommended:** (a).
- **Lead decided:** (a).
- **Reasoning:** "There is no need for two users, a librarian and a reader, to be in the system at the same time."
- **Affects:** LOAN-06 to LOAN-08.

### DEC-25. Numbers
- **AI proposed** a table: 2/5/10 books and 7/14/21 days for Apprentice/Mage/Archmage; 3-hour sessions; hall hours 10:00 to 20:00; last start 17:00; grimoires do not count toward the limit.
- **Lead decided:** accepted as proposed. Later, the lead added 2 copies per ordinary book (DEC-27).
- **Amended by DEC-40:** time is evaluated in whole seconds, so the boundary times are written with seconds (last start 17:00:00).
- **Affects:** section 4 of the spec.

### DEC-26. Repository and documents
- **Where things live:** a public GitHub repository. The AI drafts files and the lead commits them; the AI has no access to GitHub.
- **Order:** specification first, as numbered requirements. The AI recommended this. The lead did not object and proceeded.
- **Numbering:** by group (AUTH, CAT, LVL, LOAN, OVD, GRM, CLK), chosen by the lead over sequential numbering, as the AI recommended.
- **Language:** the lead chose English for all repository documents.
- **Reasoning (AI's, accepted):** group prefixes show what a rule is about, and coverage gaps become visible per group.

### DEC-27. Spec clarifications
The AI listed eight points left open in the first draft of the spec. The lead answered:

| # | Question | AI proposed | Lead decided | Affects |
|---|---|---|---|---|
| 1 | Copies of ordinary books | none | Several, 2 per book; none free means refusal | CAT-05, LOAN-13 |
| 2 | Removing an item that is in use | none | Not allowed | CAT-04 |
| 3 | Due dates after a level change | Unchanged | Unchanged | LVL-07 |
| 4 | Session before 10:00 | Not allowed | Not allowed | GRM-03 |
| 5 | Grimoire free at the exact end of a session | Yes | Yes | GRM-05 |
| 6 | Clock after being set | Stays fixed | Stays fixed | CLK-03 |
| 7 | Same book borrowed twice | none | Not allowed | LOAN-12 |
| 8 | Borrowing and hall hours | Borrowing at any time | **Borrowing only during hall hours** | LOAN-11 |

Follow-ups from point 8, both confirmed by the lead: borrowing at exactly 20:00 is rejected, and returning is not limited to hall hours (LOAN-11, LOAN-08).

The lead's reasoning: for points 2 and 8, "more realistic"; for point 7, "if you took a book, return it first" and simpler rules.

### DEC-28. Format of this log
- **Options:** full entries plus a summary table; a table only.
- **AI recommended:** full entries, because the log should show reasoning, not only results.
- **Lead decided:** full entries plus a summary table.

### DEC-29. Scope of the test strategy
- **Context:** the lead asked what a test strategy would give us at this point.
- **Options:** a short strategy now; or a skeleton of the application first.
- **AI recommended:** a short strategy of one to two pages, because it settles decisions that affect the app (test data, test-only functions), the split between test levels, risk priorities and the lead's role. CI and quality gates are left for later.
- **Lead decided:** a short strategy.
- **Affects:** `docs/test-strategy.md`.

### DEC-30. Parallel tests and time
- **Course of the decision:** the AI first proposed a test-only endpoint that resets the data before tests. The lead asked how that works with parallel tests. The AI acknowledged it works only sequentially, and that the shared application clock (DEC-21) has the same problem. It proposed sequential runs and, if scale ever mattered, a separate application stack for each worker. The lead rejected the stacks and proposed a clock for each reader. The AI agreed this is stronger: a test moves only its own reader's time.
- **Lead decided:** clocks per reader in test mode. No stack per worker. No reset of the whole database, because each test uses its own data. Tests run sequentially by default.
- **Reasoning:** "I don't like the approach of a worker being a separate application instance. It would make the run very heavy. Test clocks can be created for each reader."
- **Consequences:** tests with two readers on one grimoire set both clocks to the same time. The spec is updated (v1.1).
- **Affects:** CLK-01, CLK-03, CLK-04, CLK-06.

### DEC-31. Test users
- **Options:** (a) a test-only endpoint that creates users; (b) tests write to PostgreSQL directly; (c) a pool of users created in advance by a script.
- **AI recommended:** (a), trimmed to one endpoint after the lead asked how much complexity it would add.
- **Lead decided:** (c), proposed by the lead: create the test users up front for all tests. Each test takes its own reader from the pool. Each test creates its own books and grimoires through the librarian API, with unique titles.
- **Reasoning:** the lead asked how much (a) would complicate the code, then proposed (c); no further reasoning was given. The AI's arguments in favour: the application has no user-creation endpoint, AUTH-01 needs no exception, and the script reuses the application's password hashing.
- **Costs accepted:** the pool can run out; the database must be recreated between runs; a test that needs a special state prepares it through the reader's clock.
- **Affects:** AUTH-01, `docs/test-strategy.md` section 4.

### DEC-32. Split between API and UI tests
- **Options:** (a) all rules and boundaries through the API, and 3 to 5 end-to-end UI flows; (b) UI tests for every requirement group.
- **AI recommended:** (a).
- **Lead decided:** (a).
- **Reasoning:** "Deep UI checking is not very important to us. Checking the functionality is more important, and it is better done at the API level."
- **Amended by:** DEC-69 (the number of UI flows is no longer a limit).

### DEC-33. Risk priorities
- **AI proposed** a three-tier table (Critical, High, Normal) based on cost of error and on where AI most often errs: time boundaries, rule interactions and access rights.
- **Lead's change:** CLK-04 belongs in Critical, but needs only a very small set of checks.
- **Reasoning:** "CLK-04 is critical, but I don't see a big set of tests: either it exists or it doesn't."
- **Result:** CLK-04 moved to Critical. The strategy records that depth of checking depends on the nature of the rule as well as the priority. One extra application instance with test mode off (a separate Docker Compose profile) serves this check.
- **Note:** the earlier table listed 31 of the 55 requirements. The AI placed the other 24 in the strategy draft; this placement awaits the lead's review.
- **Amended by DEC-40:** CLK-07 is placed in the High tier.
- **Affects:** `docs/test-strategy.md` section 2.

### DEC-34. Oversight of AI work
- **Options:** (a) two gates: test design and go/no-go; (b) the lead approves everything; (c) depth of review follows risk priority.
- **AI recommended:** (c).
- **Lead decided:** (c) as the target, reached gradually.
- **Reasoning:** "Variant 3 is the main target, but I have to gradually gain confidence that the AI works at a high level of quality."
- **Affects:** `docs/test-strategy.md` section 5.

### DEC-35. How confidence in AI is built
- **Options:** (a) by the lead's judgement; (b) by measurement: an intervention log, a reference list of critical cases and thresholds set in advance; (c) (b) plus deliberately seeded defects.
- **AI recommended:** (b) now, and (c) considered later once tests exist. The AI noted that its own claim of good work is not evidence.
- **Lead decided:** (b) now; seeded defects postponed.
- **Reasoning (AI's, accepted):** it gives evidence to show an employer without much work, and the seeding question does not depend on the present decision.

### DEC-36. Thresholds on the oversight ladder
- **Options:** 2, 3 or 5 clean batches per step.
- **AI recommended:** 2 clean batches per step, so that the ladder is reachable within seven requirement groups.
- **Lead's response:** "I would pick 2, but it will be very slow for me. Maybe 1 batch?"
- **AI's revised proposal:** 1 clean batch for step 0 to 1 (only quick review of Normal is affected), 2 in a row for step 1 to 2 (High becomes sampling and the cost of error is higher). Any missed critical defect moves the stage down one step.
- **Lead decided:** the revised proposal.
- **Reasoning:** the threshold depends on the cost of the error.
- **Affects:** `docs/test-strategy.md` section 5.

### DEC-37. Automatic retries of failed tests
- **Options:** (a) no retries; (b) one automatic retry, with tests that pass on retry marked as flaky.
- **AI recommended:** (a), because the suite is small, stability comes from isolation, and flaky tests are wanted as a metric.
- **Lead decided:** (a).
- **Reasoning:** "I agree with your reasoning. I see no reason for failing tests if there is no bug."
- **Consequence:** every failure is classified as a product bug, a test defect or an environment issue.

### DEC-38. Reference list of critical cases
- **Purpose:** a list checked against the AI's test design to verify completeness, prepared before the test design.
- **Options:** (a) the lead writes it; (b) the AI drafts it and the lead reviews and approves.
- **AI recommended:** (b), on the condition that the lead adds at least a few cases of their own.
- **Lead decided:** (b), without the condition.
- **Reasoning:** "Variant 2, but I don't consider it mandatory to add anything. I hope there will be no need."
- **Safeguard:** each case is tied to a requirement ID and a number in the parameters table, so the lead checks it against the spec. The list can only grow, and additions are recorded in the intervention log.

### DEC-39. Format of the intervention log
- **Options:** (a) a Markdown table; (b) a CSV file, with metrics computed by a script.
- **AI recommended:** (b).
- **Lead decided:** (b).
- **Reasoning:** "Agree with 2. Automatic calculation of the metric is very important."
- **Affects:** `docs/interventions.csv`, the metrics script.

### DEC-40. Time resolution
- **Course of the decision:** the spec gave boundaries in whole minutes but did not say what happens at a time such as 17:00:30. The AI first proposed comparing to the second (17:00:00 accepted, anything later rejected). The lead pointed out that minutes and seconds are both a rounding, and asked for a general agreement about clocks: time is rounded to seconds or to minutes everywhere, not only at one boundary.
- **Options:** (a) whole minutes; (b) whole seconds. For whole seconds: (c) discard fractions of a second; (d) round to the nearest second. For the wording: (e) a new requirement; (f) an addition to CLK-01.
- **AI recommended:** (c) for the fractions, because it matches what a person sees on a clock. It also keeps every boundary unambiguous: rounding to the nearest second would turn 19:59:59.6 into 20:00:00 and reject it, although the clock still shows 19:59:59. The AI recommended (e), because the source of the time (CLK-01) and its resolution are checked in different ways and a requirement is one statement.
- **Lead decided:** whole seconds everywhere (b), fractions discarded (c), written as a new requirement (e). The reference list of critical cases is changed so that every boundary pair differs by one second.
- **Reasoning:** for seconds: "Seconds are more practical: less noticeable to a person." For the new requirement: "A new requirement; it is general." The choice between (c) and (d) was accepted from the AI without comment, so the reasoning above is the AI's.
- **Risk tier of CLK-07:** options (a) Critical, with every boundary checked from both sides; (b) High, with one positive and one or two negative cases; (c) Indirect, not tested on its own. The AI recommended (b): all Critical boundaries are already checked in whole seconds, and "discard, not round" is the only new logic, so it needs a pair of checks. With (c) that logic would stay unchecked, because tests would set only whole seconds; (a) would be excessive for a single rule. Cost of (b): the test-only clock endpoint must accept fractions of a second. **Lead decided:** (b). **Reasoning:** "B will be enough."
- **Consequences:** spec v1.2 (CLK-07, a time resolution row in section 4, boundary times written with seconds in LOAN-11, GRM-03 and GRM-05) and v1.3 ("00:00" written as "00:00:00" in OVD-03 and OVD-06, at the lead's request); `docs/critical-cases.md` v0.2; `docs/test-strategy.md` v0.2 (CLK-07 in the High tier, a CLK-07 check, second-level boundary examples, the clock endpoint accepts fractions of a second).
- **Affects:** CLK-07, LOAN-11, GRM-03, GRM-05, OVD-02, section 4 of the spec.

### DEC-41. Application logging
- **Course of the decision:** while the lead was approving the outline of the design document, the lead asked about logs, which the AI had left out. The AI took this to mean application logs; logs of tests and CI belong to the CI decision.
- **Options:** (a) standard server logs only; (b) one JSON line per request with the acting user, the endpoint, the outcome and the value of Now the application used; (c) detailed logs that trace the internal steps of the rules.
- **AI recommended:** (b). With a clock for each reader, a rejection at 17:00:01 is easy to misread unless the log shows which time the application used, and this helps to classify a failure as a product bug, a test defect or an environment issue. It needs one layer of code. (a) does not show Now; (c) is too much code.
- **Lead decided:** (b).
- **Reasoning:** the lead gave none beyond the choice; the AI's reasoning above was accepted.
- **Constraints:** passwords and tokens are never logged. Logging is not in the spec and is not tested (Indirect). The exact fields are fixed after the sections on response format and on time.
- **Affects:** `docs/design.md` section 6.

### DEC-42. Project structure
- **Options:** (a) thin endpoints and a separate module of rule functions that have no database access; (b) three layers: endpoints, services, repositories; (c) a few large files without a separate layer of rules.
- **AI recommended:** (a). The strategy says rules receive time as a parameter and only its source differs, and functions without database access are built exactly that way. They are easy to read next to the spec. (b) adds a repository layer that gives little at this size; (c) mixes rules with queries and makes a requirement hard to trace.
- **Lead decided:** (a).
- **Reasoning:** "I think A is enough."
- **Follow-up from the lead:** the lead asked whether the individual clocks were taken into account. The AI answered with how the clock works in this structure: `clock.py` returns Now for the acting reader; the endpoint passes it to the rules, which know nothing about test mode; the test endpoint is registered only when test mode is on. While answering, the AI found a gap in the spec: a librarian has no clock, but CAT-04 depends on time (a grimoire in an active session cannot be removed). This is left as an open point in section 5 of the design document.
- **Costs accepted:** the rules cannot guarantee GRM-10 alone, so the guarantee also comes from the database; endpoints get a little glue code that loads the data for the rules.
- **Affects:** CLK-01 to CLK-07, GRM-10, `docs/design.md` section 1.

### DEC-43. Storage of copies
- **Options:** (a) a table with a row for every copy; (b) a number of copies in the catalog record, with availability counted as that number minus open loans; (c) as (b), plus a stored "available" counter.
- **AI recommended:** (b). The spec never needs to tell copies apart, because LOAN-12 forbids two copies of one book for one reader. There are fewer tables, and locking the item's row serves both the last free copy of a book and two readers on one grimoire (GRM-10).
- **Lead decided:** (b).
- **Reasoning:** "B looks simpler."
- **Accepted together with it:**
  - a `clock_time` column in the users table (empty means real time), which follows from DEC-30;
  - a unique login;
  - the due date stored as a date without time (A-03);
  - ~~a partial unique index that allows one open loan per reader and item, as a safety net for LOAN-12~~ — never built; superseded by DEC-62, which closes the same gap (and two others) with a lock instead.
- **Costs accepted:** the application cannot say which copy a reader holds; availability is counted, not read; whether a grimoire is busy is not stored but found by comparing the end of the session with the Now of the reader who asks (CLK-06).
- **Affects:** CAT-05, LOAN-12, LOAN-13, GRM-05, GRM-10, CLK-03, CLK-06, `docs/design.md` section 2.

### DEC-44. Access to the database
- **Options:** (a) SQLAlchemy in synchronous mode; (b) SQLAlchemy in asynchronous mode; (c) plain SQL without an ORM.
- **AI recommended:** (a). Asynchronous code adds complexity and gives nothing at this load, and the row lock needed for GRM-10 is simpler in synchronous code. The models also serve as code that describes the tables.
- **Lead decided:** (a).
- **Reasoning:** the lead gave none beyond the choice; the AI's reasoning above was accepted.
- **Assumption, accepted by the lead:** the tables are created from the models at application start, with no migrations, because the database is recreated before every run (test strategy, section 4). The lead wrote: "I accept the assumption; I agree with your description."
- **Costs accepted:** an ORM layer to know; requests are served by threads, not by an event loop, which is enough at this size.
- **Affects:** `docs/design.md` section 2.

### DEC-45. Number not recovered
- **Status:** the spec (v1.4) refers to DEC-46, but the v0.5 file supplied for this update ended at DEC-44. DEC-45 was not in that file and is not mentioned in the spec, the test strategy, the reference list or the project note.
- **Action:** if DEC-45 exists in another copy of the log, it is to be inserted here. Otherwise the number stays unused so that the reference to DEC-46 in the spec remains correct.

### DEC-46. Logout and token lifetime
- **Status:** written from the spec (v1.4, approved by the lead). The options, the AI's recommendation and the lead's reasoning were not in the supplied files and are not recovered.
- **Outcome:** the first versions of the spec did not cover logout or the lifetime of a token. AUTH-07 (any user can log out; the token is then rejected as unauthenticated) and AUTH-08 (a token is valid for a limited time, measured in real time, never by a reader's clock) were added. CLK-01 was amended. The spec fixes the default lifetime at 60 minutes and says it is configurable.
- **In code:** the lifetime is read from `TOKEN_LIFETIME_MINUTES` (default 60) each time a token is issued; expiry is compared with the real time of the machine (`datetime.now()`).
- **Affects:** AUTH-07, AUTH-08, CLK-01, sections 3 and 4 of the spec.

### DEC-47. Documentation freeze
- **Decision:** the documents in `docs/*.md` are not changed without an explicit unfreezing by the lead. `openapi.yaml` is not a frozen document: it is an executable contract, edited together with code and tests.
- **Source:** the working agreement in the project note. Who proposed it, the options and the lead's reasoning are not recorded.
- **On 2026-09-28** the lead lifted the freeze for this file only, to bring the log up to date, and said it is restored afterwards. `docs/spec.md`, `docs/design.md`, `docs/test-strategy.md` and `docs/critical-cases.md` were not touched.
- **Consequence:** the decisions in DEC-48 to DEC-57 exist only in code and in this log; `docs/design.md` (draft v0.1) does not describe them yet.

### DEC-48. HTTP status codes
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decision:**
  - **401**: missing, malformed, unknown, expired or logged-out token; wrong login or password (one message for both, so the response does not say which was wrong).
  - **403**: never allowed for this actor: wrong role, a level without grimoire access, the overdue block (loans and sessions).
  - **409**: not allowed right now: outside hall hours (both for borrowing and for starting a session), the reader already holds this book, the loan limit is reached, no free copy, the grimoire is busy, the reader is already in a session, a downgrade over the limit, removing an item that is in use.
  - **404**: the thing does not exist, including a loan that belongs to someone else or is already returned, and a grimoire asked for as a book or the other way round.
  - **422**: a request that is malformed (wrong type, a missing or an unknown field).
- **Reasoning (from the code and the project note):** 403 means the answer will not change with time; 409 means it may. A 404 never reveals whether an id belongs to someone else (AUTH-06).
- **Affects:** AUTH-03 to AUTH-06, LOAN-03, LOAN-07, LOAN-11 to LOAN-13, OVD-04, OVD-05, GRM-01 to GRM-07, LVL-06, CAT-04. Closes the open point "Response and error format" of `docs/design.md` (section 4).

### DEC-49. Endpoints and response format
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Endpoints (10 operations):**
  - `POST /auth/login`, `POST /auth/logout`
  - `POST /me/loans`, `POST /me/loans/{loan_id}/return`
  - `POST /me/sessions`
  - `GET /me/status`
  - `PATCH /readers/{reader_id}/level`
  - `POST /items`, `GET /items`, `DELETE /items/{item_id}`
- **Format:** an error is `{"detail": "<message>"}` with a text that states the reason. Creation returns 201, actions and reads 200, logout 204. The due date of a loan is returned as `due_at`, a date without time (A-03). A reader's own actions live under `/me/...`; the level change is the only route that names another user.
- **Reasoning:** a reader acts only on their own account (DEC-23), so the path never carries a reader id except where a librarian acts on a reader.
- **Affects:** every requirement with an endpoint; closes `docs/design.md` sections 3 and 4. The contract is in `openapi.yaml`.

### DEC-50. AUTH-06 by construction
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decision:** the acting reader always comes from the token. No request body has a field naming another reader, and all request bodies reject unknown fields (`extra="forbid"`, answered with 422). Returning a loan that belongs to someone else gives the same 404 as a loan that does not exist.
- **Consequence:** the requirement is met by the shape of the API, not by a check that could be forgotten. Tests check that the extra field is rejected and that nothing changes.
- **Affects:** AUTH-06, LOAN-07.

### DEC-51. Order of checks
- **Status:** made in code by the AI, not yet reviewed by the lead. The spec does not fix these orders.
- **Starting a session (`POST /me/sessions`):** role, then the item exists and is a grimoire, then level (GRM-01), then the overdue block (GRM-07, OVD-05), then hall hours, then the reader is already in a session (GRM-06), then the row lock, then the grimoire is busy (GRM-05).
- **Borrowing (`POST /me/loans`):** role, then the item exists and is a book, then the overdue block (OVD-04), then hall hours (LOAN-11), then the reader already holds this book (LOAN-12), then the loan limit (LOAN-02), then the row lock, then availability (LOAN-13).
- **Level change and removal:** the role is checked before the lookup of the reader or the item, so a reader gets 403 even for an id that does not exist (CC-43).
- **Chosen orders that matter:** GRM-01 before OVD-05 (an Apprentice who is also overdue is told about the level); GRM-06 before GRM-05 (a reader who is already in a session is told that, not that the grimoire is busy).
- **Consequence:** each of these orders has its own test ("X is rejected even when Y is also true"), so a change of order is caught.
- **Affects:** GRM-01, GRM-05 to GRM-07, OVD-04, OVD-05, LOAN-02, LOAN-11 to LOAN-13, LVL-03, CAT-03, CAT-04.

### DEC-52. Row lock for races
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Options:** `SELECT ... FOR UPDATE` (the mechanism `docs/design.md` section 2 names); a dummy `UPDATE` of the item row.
- **Decision:** a dummy `UPDATE items SET title = title WHERE id = ...`, run right before the check that can race (grimoire busy, free copy). SQLite ignores `SELECT ... FOR UPDATE`; the `UPDATE` takes a real write lock there and has the same effect on PostgreSQL. The lock is on one item's row, so different items still run in parallel (CC-14). When the check fails, the endpoint rolls back at once to release the lock.
- **Limit:** the mechanism was tested only on SQLite. It has never been run against a real PostgreSQL, although DEC-20 chose PostgreSQL. SQLite takes a write lock on the whole database for any `UPDATE`, so a test that only checks two different items both succeed cannot tell a per-row lock apart from a global one; nothing here was in fact proof of per-row granularity (QA Lead review, 2026-09-28, finding M2).
- **Gap found:** the lock was only ever taken on the item's row. Two requests from the *same reader* for two *different* items both passed every per-reader check side by side, because nothing serialized them (QA Lead review, 2026-09-28, finding C3). Closed by DEC-62.
- **Affects:** GRM-04, GRM-10, LOAN-13, CC-14, CC-19. Fills `docs/design.md` section 7.
- **Amended by DEC-66 (2026-10-03):** the item lock is also taken when an item is removed, and `lock_item` reports an item that vanished while the request waited.

### DEC-53. Level change endpoint
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decisions:**
  - the route is `PATCH /readers/{reader_id}/level`, the first route that acts on another user;
  - the target must be a reader: a librarian's id gets the same 404 as an unknown id;
  - a rejected downgrade (LVL-06) is 409, and the message states the new limit and the number of books on loan;
  - "changing" to the same level is allowed. Reasoning from the project note: a reader can never hold more books than their own level's limit, so the case cannot break LVL-05;
  - grimoire sessions are not counted as books on loan (A-02).
- **Affects:** LVL-03 to LVL-07, GRM-08.

### DEC-54. Catalog endpoints
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decisions:**
  - `POST /items` takes only `title` (not empty) and `kind`. `copies` is set from the kind (book 2, grimoire 1) and cannot be sent in the request (CAT-05); an unknown field is 422.
  - `DELETE /items/{id}` returns **200 with a body** (`item_id`, `title`, `kind`), not 204, like every other action endpoint. The check for an open loan and for an active session runs for every item, with no branch on the kind.
  - `GET /items` returns the total number of copies only, with no count of available copies. Not required by the spec, and for a grimoire the count would depend on the viewer's clock.
- **Affects:** CAT-01 to CAT-05.

### DEC-55. Time used for a librarian's actions
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decision:** the librarian's Now is `now_for(librarian)`: the real time, unless a `clock_time` is set for that user. This closes the open point in `docs/design.md` section 5 and in DEC-42 (CAT-04 needs a time, and a librarian has no clock).
- **Consequence:** a reader whose clock is set into the past looks "already finished" to a librarian on the real clock. Tests that check the boundaries of CAT-04 therefore set the librarian's `clock_time` explicitly.
- **Affects:** CAT-04, CLK-01, CLK-06.

### DEC-56. History of removed items
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decision:** the tables have no foreign keys and no cascade. Removing an item leaves its old loans (returned) and finished sessions in place. Removal is only possible when nothing is open (CAT-04), so no open record can point at a removed item.
- **Consequence:** the history is kept, and the database does not check that an item exists. Nothing in the spec asks for either.
- **Affects:** CAT-04, `docs/design.md` section 2.

### DEC-57. OpenAPI version and null convention
- **Status:** made in code by the AI, not yet reviewed by the lead.
- **Decision:** `openapi.yaml` is OpenAPI 3.0.3. An object that may be null (the active session in the status response) is written `nullable: true` together with `enum: [null]`, with no `type: "null"`. This is accepted by both `openapi-spec-validator` and the plain `jsonschema` library that the tests use.
- **Affects:** the contract in `openapi.yaml`.

### DEC-58. Reader clocks set in the database, no test-mode endpoint
- **Context:** DEC-21 and DEC-30 planned a test-mode endpoint that sets the clock of one reader (CLK-02 to CLK-04). The code has no such endpoint and no test-mode switch.
- **Lead decided:** accepted. Tests write `clock_time` for a reader (or a librarian) straight into the database, and this is treated as sufficient. The project note records it as accepted, without the lead's own words.
- **Consequences:** CLK-02, CLK-03 and CLK-04 have no tests, and neither have CC-49 and CC-50, because they are not testable in this architecture. CLK-01, CLK-06 and CLK-07 are exercised indirectly by the rule tests. The separate Docker Compose profile for the CLK-04 check (DEC-33) does not exist either.
- **Amends:** DEC-21 and DEC-30 in part (the per-reader clock stays; the endpoint to set it is not built).
- **Amended by:** DEC-65, which adds a strict test-mode switch. The consequences above no longer hold: CLK-02 to CLK-04, CC-49 and CC-50 now have tests.
- **Affects:** CLK-02 to CLK-04, CC-49, CC-50.

### DEC-59. Test data created directly in the database
- **Options:** (a) create books and grimoires through `POST /items`, as the test strategy suggests; (b) insert readers, librarians, books and grimoires directly into the database.
- **AI recommended:** (a), following `docs/test-strategy.md`.
- **Lead decided:** (b), on 2026-09-28. The shared factories `make_reader`, `make_librarian`, `make_book` and `make_grimoire` in `tests/conftest.py` insert directly. Items are created through the API only in the tests where the catalog endpoint is the subject (`tests/test_catalog.py`).
- **Reasoning:** a broken API must not break unrelated tests.
- **Amends:** DEC-31 in part. The reader pool from a script and "books through the librarian API" are replaced by these factories.
- **Costs accepted:** the tests do not check that a book made by the API behaves like one made by the factory, except in `tests/test_catalog.py`.

### DEC-60. Technique for concurrency tests
- **Status:** settled in the 2026-09-28 session and recorded in the project note. The note does not say who proposed which option.
- **Decision:** real threads with real HTTP requests, plus a short one-sided `time.sleep` patched into the pure rule function that runs right after the racy read and right before the insert.
- **Ruled out, after measurement:** a two-way `threading.Barrier` after the lock point (it deadlocks against the database lock), reliance on operating-system scheduling luck, and `sys.setswitchinterval` (both flaky).
- **Affects:** GRM-10, LOAN-13, CC-14, CC-19.

### DEC-61. Automatic guard against duplicated test helpers
- **Context:** a QA Lead review found the same schema-lookup helper written seven times in different test files. The AI closed the finding by moving the helpers into `tests/conftest.py`.
- **Options:** (a) rely on a written rule (before writing a helper, open `conftest.py` and search the tests for a similar one); (b) add a test, `tests/test_meta_conventions.py`, that scans the sources and fails if the contract is parsed or the helpers are redefined outside `conftest.py`.
- **AI recommended:** (b). The AI wrote it and showed it red and then green (98 of 98 tests, five runs).
- **Lead decided:** (a). The lead declined the test and had its addition reverted.
- **Reasoning:** not recorded beyond the choice. The class of duplication is watched by hand: the written rule and a periodic QA Lead review.
- **Note:** the same test is not to be proposed again without a new reason.

### DEC-62. Same-reader races locked, not just item races
- **Context:** a QA Lead review (2026-09-28) found that DEC-43's planned partial unique index was never built, and that DEC-52's item-row lock does nothing for two requests of the *same reader* racing for *different* items: nothing stopped a reader from passing LOAN-02, LOAN-12 or GRM-06 twice at once (finding C3). Demonstrated with three failing tests before any fix (borrowing one book twice, two books at the limit, two grimoire sessions).
- **Options:** (a) treat it as out of scope and record it as a known limitation; (b) build the partial unique index DEC-43 always planned, covering only LOAN-12; (c) lock the reader's row the same way the item's row is already locked (DEC-52), in `POST /me/loans` and `POST /me/sessions`, covering LOAN-02, LOAN-12 and GRM-06 with one mechanism.
- **Lead decided:** (c), on 2026-09-29, because it allows moving onto PostgreSQL and closes all three gaps at once, not only LOAN-12.
- **Decision:** `app/locks.py` holds both locks side by side: `lock_reader` and `lock_item`, the same dummy-`UPDATE` technique as DEC-52. They are always taken **reader first, then item**, in every endpoint that takes both, so two requests can never wait on each other in the opposite order (a deadlock risk that only shows up on PostgreSQL, not on SQLite). A request that is rejected after locking calls `db.rollback()` at once, same as DEC-52.
- **Consequence:** the partial unique index from DEC-43 is not built; this mechanism supersedes it.
- **Limit:** proved on SQLite with three tests that race the same reader against themselves (borrow same book, borrow two books at the limit, start two sessions) and confirmed red on the code before this decision. Like DEC-52, the per-row behaviour itself is unverified on PostgreSQL.
- **Affects:** LOAN-02, LOAN-12, GRM-06, CC-14, CC-19. Amends DEC-43 (drops the unique index), amends DEC-52 (adds the reader lock and the fixed lock order). Fills `docs/design.md` sections 2 and 7.
- **Amended by DEC-66 (2026-10-03):** the reader lock is also taken by the level change and by the return, not only in `POST /me/loans` and `POST /me/sessions`.

### DEC-63. Library time zone made configurable
- **Context:** CLK-05 (spec v1.3) requires all dates and hall hours to be evaluated in one fixed, configured time zone. The code read `datetime.now()` with no zone at all: whatever zone the machine happened to be in (a QA Lead review, 2026-09-28, finding M4, alongside CLK-01 being bypassed directly in `auth.py` and `deps.py`).
- **Options:** (a) a time zone hardcoded as a constant in `app/clock.py`; (b) an environment variable, `LIBRARY_TIME_ZONE`, read at each call, with a default; (c) leave it as a known limitation.
- **Lead decided:** (a to close, but as a variable, not a constant), on 2026-09-29: environment variable `LIBRARY_TIME_ZONE`, default `Asia/Jerusalem` (the lead's own time zone, changeable later).
- **Decision:** `app/clock.py` gains `real_now()`, the one remaining place that reads the system clock; it returns the time in the configured zone, with the zone info stripped (every stored moment is already hall-local, per CLK-05) and fractions of a second discarded (CLK-07). `auth.py` (token issue) and `deps.py` (token expiry) no longer call `datetime.now()` directly; both go through `real_now()` now, closing the CLK-01 gap the same review found. An unresolvable zone name raises a `RuntimeError` naming the setting and the likely fix (a missing `tzdata` install), rather than the process failing on the first request with a bare `ZoneInfoNotFoundError`.
- **Consequence:** `tzdata` added to `requirements.txt`, needed for `zoneinfo` to find named zones on Windows and in slim Docker images; without it the application fails at first use of the clock, not at startup, so `pip install -r requirements.txt` must be re-run after pulling this change.
- **Affects:** CLK-01, CLK-05, AUTH-08. Fills part of `docs/design.md` section 5.

### DEC-64. Login timing side channel closed
- **Context:** a QA Lead review (2026-09-28, finding L7) noted that `POST /auth/login` short-circuited on an unknown login (`user is None or not verify_password(...)`), so a request for a login that does not exist returns faster than a request for a real login with the wrong password: the PBKDF2 hashing in `verify_password` (200,000 iterations) is skipped entirely when there is no user to check against. A timing measurement could be used to find out which logins exist, ahead of guessing passwords.
- **Decision:** `app/security.py` gains `DUMMY_HASH`, a fixed, valid-format hash with no real password behind it. `verify_password` is now called unconditionally, against the real user's hash or against `DUMMY_HASH` when the login is unknown, so the same PBKDF2 work runs either way.
- **Reasoning:** the cheapest fix that closes the channel without touching the login flow's shape or its error message (AUTH-03 already gives one message for both cases).
- **Verified:** a test measures the median response time over 15 requests for a wrong password against a real login and for an unknown login, and asserts they are within a factor of 10 of each other — wide enough not to flake, narrow enough that the original unconditional short-circuit (measured about the same wall-clock ratio as the PBKDF2 cost itself, well past 10x) still fails it.
- **Affects:** AUTH-02, AUTH-03.

### DEC-65. Test mode kept as a strict switch, without an endpoint
- **Context:** DEC-58 accepted that no test-mode endpoint exists and that tests write `clock_time` into the database. That left the application honouring a stored `clock_time` in every deployment, so the second sentence of CLK-04 ("outside test mode all readers use the real time") was not true of the code, and CLK-04, a Critical requirement (DEC-33), had no test.
- **Options:** (1) rewrite CLK-02 to CLK-04 and CC-49 and CC-50 to match the code and cover them with structural tests (no route or field sets a clock); (2) keep the wording and add a note pointing at DEC-58; (3) add a strict environment-variable switch so that a stored clock is honoured only in test mode, without any endpoint.
- **AI recommended:** (1), with (3) as a strengthening if the lead wanted the application not to trust a stored clock at all.
- **Lead decided:** (3), on 2026-09-30, and allowed a one-time update of the documents to match.
- **Reasoning:** the lead's own words, translated: "Option 3: a hard protection is needed."
- **Decision:** `app/clock.py` reads the variable `TEST_MODE` at every call, and test mode is on only when its value is exactly `1`. `now_for(user)` returns the stored `clock_time` only in test mode; otherwise it returns the real time and ignores the stored value. The application has no endpoint and no field that sets a clock, in any mode. The shared test setup switches test mode on for every test; the tests about the mode itself change it one test at a time.
- **Why strict:** a misspelt or half-meant value (`true`, `yes`, ` 1`) must never switch stored clocks on in a real deployment. The variable is read at every call, so the off state is tested in the same instance and no second application instance is needed.
- **Verified:** `tests/test_test_mode.py` (40 tests): off when the variable is missing and for every other value; a stored clock of 11:00 ignored when the real time is 03:00, for borrowing and for starting a session; the same setup honoured in test mode; no route or contract field about clocks; a clock named in a body refused with a 422 that points at the field; a clock in the query string never used. Each check was proven red by deliberately breaking the code.
- **Amends:** DEC-58 (in part: the switch is added and CLK-02 to CLK-04, CC-49 and CC-50 are now tested), DEC-21 (CLK-02 stands as written in the requirement).
- **Affects:** CLK-02, CLK-03, CLK-04, CC-49, CC-50.

### DEC-66. Level change, item removal and return take locks
- **Status:** made in code by the AI on 2026-09-30, closing finding F1 of the QA Lead review of that date; written into the log on 2026-10-03 under a one-time lift of the freeze. The options, the AI's recommendation and the lead's reasoning for the change itself were not in the supplied files and are not recovered.
- **Context:** the review found three more check-then-write races beside those DEC-52 and DEC-62 cover: a level change racing a borrow by the same reader (LVL-05, LVL-06); the removal of an item racing a borrow or a session start on that item (CAT-04); the same loan returned twice at once (LOAN-07). Each was shown failing on the old code before the fix.
- **Decision:** the same mechanism as DEC-52 and DEC-62 (a dummy `UPDATE`, reader first and then item, rollback at once on a rejection). The level change (`/readers/{reader_id}/level`) locks the reader whose level changes before it reads anything. Removing an item locks the item before it reads anything. A return locks the returning reader before it looks up the loan, so the second of two returns finds the loan already returned. In the borrow, the reader's row is re-read after its lock, so a level change committed while the request waited counts. `lock_item` returns False when the item was removed while the request waited, and the borrow and the session start then answer 404 and create nothing.
- **Verified:** `tests/test_concurrency.py`, real threads and real requests (DEC-60): four new cases (downgrade against a borrow, removal of a book against a borrow, removal of a grimoire against a session start, the same loan returned twice), ten cases in all. Six deliberate breaks of the fix were each caught.
- **Limit:** SQLite only, as for DEC-52 and DEC-62. The lead accepted on 2026-10-03 that on SQLite either `lock_reader` or `lock_item` alone keeps the last-copy race test (`POST /me/loans`) green and only removing both is caught, because SQLite takes one write lock for the whole database. DEC-60's rule to prove each element of the fix separately cannot be met for that pair on SQLite; only a run on PostgreSQL would settle it.
- **Amends:** DEC-52 and DEC-62 (where the locks are taken).
- **Affects:** LVL-05, LVL-06, CAT-04, LOAN-07, GRM-10, LOAN-13. Fills `docs/design.md` section 7 and `docs/test-strategy.md` section 3.

### DEC-67. UI tests with Playwright
- **Context:** DEC-18 and DEC-32 call for a minimal page and 3 to 5 end-to-end UI flows. The page did not exist and the tooling was listed as not decided (section 5 of this log, section 6 of `docs/test-strategy.md`).
- **Options:** (1) Playwright with a real browser; (2) jsdom through npm; (3) the page only, UI test tooling later. In all three the page is one static HTML file with plain JavaScript over the existing API.
- **AI recommended:** (1). The AI advised against (2): a second toolchain in a Python repository for weaker evidence, because jsdom is an emulation and not a browser.
- **Lead decided:** (1).
- **Reasoning:** no reason stated by the lead; the AI's reasoning for (1), accepted: the flows check what the reader sees, in a real browser, in the same way on the lead's machine and in CI.
- **Decision:** `app/static/index.html`, served at `GET /` and not part of `openapi.yaml` (`docs/design.md` section 8). `tests/ui/test_flows.py` holds five flows: login and catalog; borrowing; a rejection with its reason shown; a grimoire session; returning a loan. Expected values come from `app/rules`, and setup goes straight to the database (DEC-59). `tests/ui/conftest.py` runs the real application in the same process on a free port (fixture `base_url`). `pytest-playwright` is in `requirements.txt`; CI installs Chromium before the tests; locally `python -m playwright install chromium`, or `--browser-channel chrome` (or `msedge`) to use an installed browser.
- **Verified:** 252 tests (247 and the 5 flows), three full runs in a row green. The flows passed on Linux with Chromium (the AI's container), on Windows with Chrome (the lead's machine) and in CI (reported by the lead; the AI did not see the log). Six deliberate breaks of the page (no title, no due date, no rejection text, no session end, no refresh after a return, the borrow button posting to the wrong route) were each caught by the intended test, in a scratch copy.
- **Limit:** CI runs one browser on one system. Playwright is pinned (DEC-70). The librarian's view, signing out and a wrong password have flows since DEC-69 and the later UI batches (flows 6, 9 and 10 of `tests/ui/test_flows.py`); what is still uncovered is in the Limit of DEC-69.
- **Limit updated:** 2026-10-23, a one-time update on the lead's word. The earlier text (Playwright not pinned; no flow for a wrong password, signing out or the librarian's view) is in the git history.
- **Affects:** DEC-18, DEC-32. Fills `docs/design.md` section 8 and `docs/test-strategy.md` sections 3 and 6.
- **Amended by:** DEC-69 (eight flows instead of five; the librarian's view is covered) and DEC-70 (Playwright is pinned); the later UI batches (flows 9 to 11) cover signing out, a wrong password, the overdue mark and the blocked notice.

### DEC-68. `httpx2` instead of `httpx` for the Starlette test client
- **Context:** `requirements.txt` listed `httpx` and `httpx2` side by side. The AI took `httpx2` for unused, because nothing in the repository imports it, and recommended removing it; the lead removed it. CI then reported a `StarletteDeprecationWarning`: `starlette.testclient` (behind FastAPI's `TestClient`) deprecates `httpx` and asks for `httpx2`.
- **Options:** (1) `httpx` only (the warning stays); (2) both; (3) `httpx2` instead of `httpx`.
- **AI recommended:** first, removing `httpx2` (wrong: the check looked only at the repository's own imports, not at what the libraries in use require); after the warning, (3).
- **Lead decided:** (3).
- **Decision:** `requirements.txt` has `httpx2` and no `httpx`. Nothing in `app/` or `tests/` imports either directly; `httpx2` is used only through `TestClient`.
- **Verified:** in a clean environment with `httpx2` and no `httpx`, 247 tests passed with no warning (one run); in the lead's CI the warning is gone and the run is green.
- **Affects:** `requirements.txt`, the whole test suite.

### DEC-69. UI: the librarian's view, failed requests, number of flows
- **Context:** the review of the UI tests (verdict NEEDS REVISION) found that the page took a failed `GET /me/status` for a librarian and silently dropped the reader's buttons (reproduced); a probe showed that a failing `GET /items` threw inside `refresh()` with no message; the librarian's view had no flow (DEC-67 Limit); the documents spoke of five flows.
- **Options:** (1) the wait for a librarian's page: (a) the refresh counter goes up for a librarian too, (b) `page.expect_response` then `expect(...)`, (c) wait for a catalog row; (2) a failed status: (A) keep and note it in the Limit, (B) 403 means a librarian and any other failure shows an error, (C) take the role from the sign-in or a new endpoint (an API change); (3) the number of flows: strict 3 to 5, or not a limit; (4) how to get a 5xx in a flow: `page.route`, or no flow.
- **AI recommended:** (1a), advising against (1b) (a race: the answer arrives before the page renders it) and (1c) (the wait would depend on the data of the test); (2B), advising against (2C); for (4), `page.route`, because there is no real way to make a signed-in reader's request fail with a server error.
- **Lead decided:** (1a); (2B), extended: when the role is unknown the page shows a visible error and no way to go on working, Sign out stays; a failing catalog is handled the same way; buttons that do not belong to a librarian are not shown to a librarian; the number of flows is not a strict limit; `page.route` is accepted.
- **Reasoning:** no reason stated by the lead beyond the above; the AI's reasoning for (1a) and (2B), accepted: one wait serves both roles, and a failure must not look like another role.
- **Decision:** `app/static/index.html`: the status is asked first (ok: reader; 403: librarian; anything else: role unknown), then the catalog; a failure of either shows the error through one path and leaves only Sign out; `data-refreshes` goes up in every case; `api()` survives an answer that is not JSON and no answer; Borrow and Start session are rendered for readers only. `tests/ui/test_flows.py` holds eight flows: the five of DEC-67, the librarian's view, a failed status, a failed catalog; each checks the backend after the page (`db`). `page.route` (`LoginPage.fail_request`) is the one answer that does not come from the real backend. A mutant counts as killed only when a check (`expect`, `assert`) catches it, not an action timeout (written into the working prompts for the UI, not into a project document). Actions time out after 5 s (`tests/ui/conftest.py`).
- **Verified:** full suite once, 255 passed (247 API and 8 UI), Linux, Python 3.12.3, Chromium (the AI's container); UI tests 5 times in a row and once with `-n 2`. Page mutants (around `refresh()`: roles, buttons, failures, the refresh counter) are killed by a check, none by a timeout; a control run of the unchanged suite under the same load passed.
- **Limit:** no flow covers: the join of 422 messages, a request that gets no answer, a failure of the status or the catalog on a LATER refresh (an old list or status block would stay: two mutants survive, equivalent on the first refresh). The AI did not see CI or a second browser or system for this change; the full suite was run once, not five times.
- **Limit updated:** 2026-10-23, a one-time update on the lead's word. The overdue mark and the blocked notice (flow 11), signing out with its effects (flow 9) and a wrong password (flow 10) are covered by flows and were removed from the list above. One point stays outside: the page variable that holds the token is not observed after sign-out, and the mutant that keeps it is equivalent (nothing uses the old token afterwards). The earlier text is in the git history.
- **Affects:** DEC-18, DEC-32, DEC-67. Fills `docs/design.md` section 8 and `docs/test-strategy.md` section 3.

### DEC-70. Pinned dependency versions
- **Context:** `requirements.txt` listed packages without versions (only `sqlalchemy>=2.0`), so CI installed the latest versions on every run. DEC-68 was already a break caused by a newer dependency, and the UI tests' server overrides an internal method of uvicorn (0.54.0).
- **Options:** (A) pin only uvicorn and the Playwright packages; (B) pin every direct dependency with `==`; (C) a lock file with the transitive packages too.
- **AI recommended:** (B), advising against (C): a new tool nobody asked for.
- **Lead decided:** (B).
- **Reasoning:** no reason stated by the lead; the AI's reasoning, accepted: CI and the lead's machine run the same versions the suite passed with.
- **Decision:** `requirements.txt`: fastapi 0.142.4, uvicorn 0.54.0, sqlalchemy 2.1.4, httpx2 2.13.1 (DEC-68), pytest 9.1.1, pyyaml 6.0.3, jsonschema 4.26.0, openapi-spec-validator 0.9.0, pytest-xdist 3.8.0, pytest-playwright 0.9.0, playwright 1.56.0, tzdata 2026.5.
- **Verified:** the full suite passed once with these versions (255 tests); `pip check` reports no broken requirements.
- **Limit:** transitive packages (for example starlette 1.7.0, pydantic 2.13.5) are not pinned; the pins are the versions of the AI's container (Linux, Python 3.12.3), not checked on the lead's machine or in CI; updates are made by hand.
- **Affects:** DEC-67 (its Limit says Playwright is not pinned), DEC-68.

---

## 3. Where the lead changed course

These are the moments where the lead's decision differed from the AI's recommendation or reshaped its proposal.

- **DEC-01:** redirected the whole concept from "my test automation" to "an AI team under my lead".
- **DEC-06:** narrowed the AI's three rules to two and swapped guilds for levels.
- **DEC-10:** refused late starts instead of shortening sessions, on the principle that a session cannot be interrupted or ended early.
- **DEC-13 and DEC-16:** removed fines and renewals.
- **DEC-17:** forbade risky downgrades, to avoid bloating the app and its tests.
- **DEC-20:** pointed out that Docker Compose can hold PostgreSQL too, which changed the AI's recommendation.
- **DEC-23:** replaced the AI's request-and-approval workflow with self-service and a system that enforces the rules.
- **DEC-27, point 8:** limited borrowing to hall hours, where the AI had proposed borrowing at any time.
- **DEC-30:** rejected a separate application stack for each worker and proposed a clock for each reader instead.
- **DEC-31:** proposed creating test users up front, replacing the AI's test-only endpoint.
- **DEC-33:** raised CLK-04 to Critical while keeping its checks minimal.
- **DEC-36:** asked for a lower threshold, which produced two different thresholds for the two steps.
- **DEC-38:** dropped the AI's condition that the lead adds cases of their own.
- **DEC-40:** noticed that the AI's proposal was one more rounding rule for one boundary, and asked for a general agreement on the resolution of time for the whole application.
- **DEC-41:** asked about logs, which the AI had left out of the design outline.
- **DEC-42:** asked whether the individual clocks were taken into account, which made the AI show how they work in the chosen structure and led to the gap about the librarian's time.
- **DEC-59:** chose direct database inserts for test data, against the API-created items that the test strategy suggests, so that a broken API cannot break unrelated tests.
- **DEC-61:** declined a mechanical guard against duplicated test helpers that the AI had already written and verified.
- **DEC-62:** chose to lock the reader's row as well as the item's, rather than build the partial unique index DEC-43 had always planned, once a review showed the index would only have covered one of the three gaps found.
- **DEC-65:** chose a strict environment-variable switch for stored clocks, over the AI's recommendation to only rewrite the requirements, because the application should not trust a stored clock at all outside test mode.

---

## 4. Assumptions proposed by the AI and accepted without objection

The AI stated these as consequences of earlier decisions and asked the lead to object if they disagreed. The lead did not object. They are recorded here so they are not mistaken for explicit decisions. The lead reviewed this section and confirmed the assumptions below.

- "Cannot be interrupted" means no pause and no early finish (DEC-10).
- A session in progress is not interrupted when the reader is downgraded (DEC-17).
- The library uses one fixed time zone (DEC-21).
- The due date is the borrow date plus the term, and the last return day is the due date itself (DEC-25).
- A reader has at most one active session, and a session ends by itself after 3 hours (DEC-25).
- Librarians have no level. Returning is allowed while blocked. Every rejection states its reason. Two simultaneous requests for one grimoire produce exactly one success. These four were added by the AI while writing the spec and flagged for review (DEC-26).
- A reader whose clock was never set uses the real time (DEC-30, CLK-03). Added by the AI while updating the spec.
- The oversight ladder steps, the definitions of a clean batch and a substantive edit, the log fields and the error categories were proposed by the AI in the strategy draft and have not been reviewed in detail (DEC-34 to DEC-36, DEC-39).
- The first batch is the GRM group, and test runs are sequential by default. Both were proposed by the AI in the strategy draft.
- The placement of 24 requirements in risk tiers (DEC-33).
- In the reference list, the boundary sides are one second apart, and times that are not boundaries are written with zero seconds (DEC-40). Added by the AI while updating the list.

---

## 5. Not decided yet

- Whether defects are deliberately seeded in the app, and how they are documented (postponed until tests exist, DEC-35).
- CI pipeline and quality gates.
- Implementation of the metrics script and the exact set of metrics.
- Format of the release summary.
- Sections of `docs/design.md` still open: the fields of the request log (DEC-41: `main.py` has no logging layer yet), Docker Compose and the run on PostgreSQL (DEC-20: not in the supplied files; tests run on SQLite, so the locking in DEC-52 and DEC-62 has never met PostgreSQL), the traceability table.
- Review by the lead of DEC-48 to DEC-57, DEC-62 to DEC-66.
- The source of DEC-45 (see its entry).

---

## 6. Change history

- **v0.12 (2026-10-23):** the Limit lines of DEC-67 and DEC-69 brought up to date (flows 6, 9, 10 and 11 cover the librarian's view, signing out, a wrong password, the overdue mark and the blocked notice; Playwright is pinned); the "Amended by" line of DEC-67 corrected. No new decision. The lead lifted the documentation freeze once, for this file only, for these points; the freeze is back.
- **v0.11 (2026-10-09):** DEC-69 (UI: the librarian's view, failed requests, number of flows) and DEC-70 (pinned dependency versions) added; DEC-32 and DEC-67 carry a pointer to them. The lead lifted the documentation freeze once, for this file, `docs/design.md` (v0.6) and `docs/test-strategy.md` (v0.7), for this change only. `docs/critical-cases.md` and `docs/spec.md` were not changed.
- **v0.10 (2026-10-06):** DEC-67 (UI tests with Playwright) and DEC-68 (`httpx2` instead of `httpx`) added; "Tooling for UI tests" and the minimal UI removed from section 5. The lead lifted the documentation freeze once, for `docs/design.md` (v0.5), `docs/test-strategy.md` (v0.6) and this file, for this change only. `docs/critical-cases.md` and `docs/spec.md` were not changed.
- **v0.9 (2026-10-03):** DEC-66 added (finding F1); DEC-52 and DEC-62 carry a pointer to it. The bullet in section 5 saying that `docs/test-strategy.md` still describes a test-mode clock endpoint, a script-built reader pool and one concurrency test was removed: it had been wrong since test-strategy v0.3 and v0.4, and the concurrency list is brought up to date by this update. DEC-66 added to the bullet that lists decisions awaiting the lead's review. The lead lifted the documentation freeze once, for this file, `docs/design.md` (v0.4) and `docs/test-strategy.md` (v0.5), for this change only.
- **v0.8 (2026-09-30):** DEC-65 added; DEC-58 annotated as amended by it. The lead lifted the documentation freeze once, for `docs/spec.md` (v1.5), `docs/critical-cases.md` (v0.3), this file, `docs/test-strategy.md` (v0.4) and `docs/design.md` (v0.3), for this change only.
- **v0.7 (2026-09-29):** DEC-62 to DEC-64 added, closing findings C3, M2 (partly, by amending DEC-52's own text), and M4 and L7 from the QA Lead review of 2026-09-28. DEC-43 and DEC-52 amended in place rather than only cross-referenced, so a reader of either entry sees the correction without following a link. "Not decided yet" brought in line with the code again: the design-document sections these three decisions fill are noted as still needing `docs/design.md` itself updated, and a new bullet flags that `docs/test-strategy.md` has fallen behind the same way `docs/design.md` had in v0.6. The lead lifted the documentation freeze for `docs/design.md` and `docs/test-strategy.md` in addition to this file, for this update (see their own change histories).
- **v0.6 (2026-09-28):** DEC-45 to DEC-61 added; DEC-46 written from spec v1.4; the section "Not decided yet" brought in line with the code; this history added. The lead lifted the documentation freeze for this file only, for this update. No other document was changed.
