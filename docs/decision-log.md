# Decision Log

**Status:** v0.5, approved.

This project is built by an AI assistant under the direction of a human QA Lead. This log records every significant decision: the options considered, what the AI recommended, what the lead decided, and why. The lead makes each decision; the AI proposes, explains trade-offs and writes files only after the lead's go-ahead.

## How to read this log

- **AI recommended** is the option the AI suggested at that moment, or "none" if it presented options without a preference.
- **Lead decided** is the final choice. Where it differs from the AI's recommendation, the row is marked **Different**.
- **Reasoning** is either the lead's own words (translated from Russian) or, where the lead accepted the AI's recommendation without comment, the AI's reasoning that the lead accepted.
- **Affects** lists the requirement IDs in `docs/spec.md`.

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
  - a partial unique index that allows one open loan per reader and item, as a safety net for LOAN-12.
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
- Tooling for API and UI tests, and the size of the reader pool.
- The rest of the design document (`docs/design.md`): endpoints, response and error format, time and clocks (including the clock endpoint format and the time used for a librarian's actions, CAT-04), the fields of the log, concurrency, the minimal UI, Docker Compose, traceability.
- Implementation of the metrics script and the exact set of metrics.
- Format of the release summary.
