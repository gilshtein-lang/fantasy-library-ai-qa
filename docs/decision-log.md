# Decision Log

**Status:** DRAFT v0.1, not yet approved.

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

---

## 4. Assumptions proposed by the AI and accepted without objection

The AI stated these as consequences of earlier decisions and asked the lead to object if they disagreed. The lead did not object. They are recorded here so they are not mistaken for explicit decisions.

- "Cannot be interrupted" means no pause and no early finish (DEC-10).
- A session in progress is not interrupted when the reader is downgraded (DEC-17).
- The library uses one fixed time zone (DEC-21).
- The due date is the borrow date plus the term, and the last return day is the due date itself (DEC-25).
- A reader has at most one active session, and a session ends by itself after 3 hours (DEC-25).
- Librarians have no level. Returning is allowed while blocked. Every rejection states its reason. Two simultaneous requests for one grimoire produce exactly one success. These four were added by the AI while writing the spec and flagged for review (DEC-26).

---

## 5. Not decided yet

- Whether defects are deliberately seeded in the app, and how they are documented.
- Test strategy and the split between API and UI tests.
- Tooling for UI tests, reporting and the CI pipeline, and the quality gates.
- The format of the lead's intervention log and the AI metrics.
