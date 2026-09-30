# Fantasy Library: Specification

**Status:** v1.5, approved. Changes since v1.3 are listed in section 7.

This document is the single source of truth for the application. The application is built from it, and AI-generated test design is derived from it. Every requirement is one verifiable statement with a unique ID.

---

## 1. Overview and scope

The Fantasy Library is a small library application set in a fantasy world. Readers hold a **level** (Apprentice, Mage, Archmage) that determines how many books they may borrow and for how long. Some items are **grimoires**: rare books that never leave the reading hall and can only be read in timed sessions by Mages and above.

**Form factor:** REST API plus a minimal web page (login, catalog, borrowing, grimoire session). Most checks live at the API level; the UI covers a few key flows.

**Stack:** Python (FastAPI), PostgreSQL, Docker Compose (`docker compose up` starts everything).

**Self-service model:** a reader acts on their own account. The system enforces every rule; a reader can do only what the rules allow. There is no request/approval workflow and no librarian involvement in borrowing or returning.

### Out of scope (deliberately)

- Fines, fees or any money
- Loan renewals
- Booking a grimoire for a future time
- Cursed tomes and any special penalty rules
- Automatic level promotion or demotion (levels are assigned manually)
- Self-registration, password recovery
- Multiple time zones
- Physical hand-over confirmation by a librarian

---

## 2. Glossary

| Term | Meaning |
|---|---|
| **Reader** | A user with the reader role. Has exactly one level. |
| **Librarian** | A user with the librarian role. Administers levels and the catalog. Has no level and does not borrow. |
| **Level** | Apprentice, Mage or Archmage. Set by a librarian. |
| **Ordinary book** | A catalog item that can be borrowed for home use. Each ordinary book has 2 copies. |
| **Grimoire** | A rare catalog item with exactly one copy. Cannot be borrowed; read only in the reading hall through a session. |
| **Loan** | An active borrowing of an ordinary book by a reader. Closed when the reader returns the book. |
| **Books on loan** | The number of a reader's open loans. Grimoire sessions are not counted. |
| **Due date** | Borrow date + N days (N depends on level). The last calendar day on which the book may be returned. |
| **Overdue** | A loan whose due date has passed: it becomes overdue at 00:00:00 on the day after the due date. |
| **Block** | The state of a reader with at least one overdue loan. |
| **Session** | A timed reading of a grimoire in the reading hall. |
| **Hall hours** | The opening hours of the reading hall. |
| **Now** | The current time of the reader who performs the action, as reported by the application clock (see CLK), expressed in whole seconds (CLK-07). |

---

## 3. Roles and permissions

| Action | Reader | Librarian |
|---|---|---|
| Log in | yes | yes |
| Log out | yes | yes |
| View catalog | yes | yes |
| View own status (loans, due dates, block, active session) | yes | n/a |
| Borrow an ordinary book (during hall hours only) | yes, own account only | no |
| Return an ordinary book | yes, own account only | no |
| Start a grimoire session | yes, own account only | no |
| Add / remove catalog items | no | yes |
| Change a reader's level | no | yes |

---

## 4. Parameters

All numbers live here. Requirements refer to this table rather than repeating the values.

| Parameter | Apprentice | Mage | Archmage |
|---|---|---|---|
| Max ordinary books on loan | 2 | 5 | 10 |
| Loan term (days) | 7 | 14 | 21 |
| May start grimoire sessions | no | yes | yes |

| Parameter | Value |
|---|---|
| Copies per ordinary book | 2 |
| Session length | exactly 3 hours |
| Hall hours | 10:00 to 20:00 |
| Earliest allowed session start | 10:00:00 (opening time) |
| Latest allowed session start | 17:00:00 (closing time minus session length) |
| Time resolution | 1 second; fractions of a second are discarded |
| Time zone | one fixed zone for the whole application |
| Token lifetime | 60 minutes by default; configurable |

---

## 5. Requirements

### AUTH: Login and access

- **AUTH-01.** Users are created in advance. There is no self-registration and no password recovery.
- **AUTH-02.** A user who submits a valid login and password receives a token.
- **AUTH-03.** A user who submits an invalid login or password is rejected and receives no token.
- **AUTH-04.** Every endpoint except login requires a valid token. A request without a token, or with an invalid token, is rejected as unauthenticated.
- **AUTH-05.** A request that is authenticated but outside the user's role permissions (section 3) is rejected as forbidden.
- **AUTH-06.** A reader can act only on their own account. A reader cannot borrow, return or start a session on behalf of another reader, and cannot return another reader's loan.
- **AUTH-07.** A user can log out. After logout the token is rejected as unauthenticated (AUTH-04).
- **AUTH-08.** A token is valid for a limited time (section 4). The lifetime is measured in real time, not by any reader's clock. An expired token is rejected as unauthenticated (AUTH-04).

### CAT: Catalog

- **CAT-01.** A catalog item is either an ordinary book or a grimoire.
- **CAT-02.** Any authenticated user can view the catalog.
- **CAT-03.** Only a librarian can add an item to the catalog.
- **CAT-04.** Only a librarian can remove an item from the catalog. Removal is rejected if any copy of the item is on loan or, for a grimoire, if it is in an active session.
- **CAT-05.** A grimoire has exactly one copy. Each ordinary book has 2 copies (section 4). A copy is either available or on loan.
- **CAT-06.** A reader can view their own status: open loans with due dates, block state and active session (if any).

### LVL: Levels

- **LVL-01.** There are exactly three levels: Apprentice, Mage, Archmage. Their limits and terms are defined in section 4.
- **LVL-02.** Every reader has exactly one level at all times.
- **LVL-03.** Only a librarian can change a reader's level. A reader cannot change any level, including their own.
- **LVL-04.** Upgrading a reader's level is always allowed.
- **LVL-05.** Downgrading is allowed if the reader's books on loan is less than or equal to the new level's limit.
- **LVL-06.** Downgrading is rejected if the reader's books on loan exceeds the new level's limit. The message states the new limit and the current number of books on loan.
- **LVL-07.** A level change does not alter the due dates of existing loans.

### LOAN: Borrowing and returning

- **LOAN-01.** A reader can borrow an ordinary book only if all of the following hold: the hall is open (LOAN-11), a copy is available (LOAN-13), the reader does not already have a copy of the same book on loan (LOAN-12), the reader is below the level limit, and the reader is not blocked (OVD-04).
- **LOAN-02.** A borrow that would take the reader above the level limit is rejected. The message states the limit. Borrowing with (limit minus 1) books on loan succeeds; borrowing with exactly (limit) books on loan is rejected.
- **LOAN-03.** A grimoire cannot be borrowed. Such an attempt is rejected.
- **LOAN-04.** On a successful borrow, the due date is the borrow date plus the loan term of the reader's level at the moment of borrowing.
- **LOAN-05.** All rules are evaluated at the moment of the action, using Now.
- **LOAN-06.** A reader can return an ordinary book they have on loan. The loan is closed and the copy becomes available.
- **LOAN-07.** Returning a book that is not on loan to this reader is rejected.
- **LOAN-08.** Returning is allowed regardless of block state, including for overdue loans. Returning is not restricted to hall hours.
- **LOAN-09.** There is no renewal action. A loan cannot be extended.
- **LOAN-10.** Every rejection returns a message that states the reason.
- **LOAN-11.** Borrowing is possible only during hall hours. A borrow at 10:00:00 is accepted and at 09:59:59 is rejected. A borrow at 19:59:59 is accepted and at 20:00:00 is rejected. The message states the hall hours.
- **LOAN-12.** A reader cannot have two copies of the same book on loan at the same time. Such a borrow is rejected.
- **LOAN-13.** If no copy of the book is available, the borrow is rejected and the message states that all copies are on loan.

### OVD: Overdue and block

- **OVD-01.** A book may be returned at any time up to the end of its due date (23:59:59 of that day).
- **OVD-02.** A loan becomes overdue at 00:00:00 on the day after its due date.
- **OVD-03.** A book returned on its due date is not overdue. A book still not returned at 00:00:00 on the next day is overdue.
- **OVD-04.** While a reader has at least one overdue loan, they cannot borrow ordinary books.
- **OVD-05.** While a reader has at least one overdue loan, they cannot start a grimoire session.
- **OVD-06.** The block is checked at the moment a session starts. A session that is already active is never interrupted. (An overdue state begins at 00:00:00, which is always outside hall hours, so it cannot begin during a session.)
- **OVD-07.** The block is lifted when the reader's last overdue loan is returned. Returning one of several overdue loans keeps the block.
- **OVD-08.** The application has no fines, fees or other monetary penalties.

### GRM: Grimoires and sessions

- **GRM-01.** Only Mage and Archmage readers can start a session. An Apprentice is rejected.
- **GRM-02.** A session lasts exactly 3 hours. It cannot be paused, interrupted or shortened, and it ends by itself. There is no "finish" action.
- **GRM-03.** A session can start only if the hall is open and the session ends at or before closing time. The allowed start window is 10:00:00 to 17:00:00 inclusive. A start before 10:00:00 is rejected because the hall is closed. A start at 17:00:00 is accepted. A start at 17:00:01 or later is rejected, including at exactly 20:00:00. The message for a late start explains that a session cannot be interrupted or shortened, so it must fit fully before closing.
- **GRM-04.** A grimoire can be in at most one active session at a time.
- **GRM-05.** If the grimoire is in use, the attempt is rejected and the message states the time at which the grimoire becomes free. The grimoire is free from the exact moment a session ends: after a session from 12:00:00 to 15:00:00, a new session can start at 15:00:00.
- **GRM-06.** A reader can have at most one active session at a time.
- **GRM-07.** A session start is rejected if the reader is blocked (OVD-05).
- **GRM-08.** If a reader is downgraded to Apprentice during an active session, the session continues to its end. The reader cannot start a new session afterwards.
- **GRM-09.** A grimoire session does not count toward the ordinary book limit.
- **GRM-10.** If two readers try to start a session on the same grimoire at the same time, exactly one succeeds and the other is rejected under GRM-05.

### CLK: Controllable clock (test mode)

- **CLK-01.** The application obtains Now only from a single clock component, which supplies the time for the acting reader. No other part of the code reads the system time directly. The lifetime of a token (AUTH-08) is measured with the real time supplied by the same component.
- **CLK-02.** Test mode is enabled only through the environment variable `TEST_MODE`, and only when its value is exactly `1`. It is off by default: a missing variable, or any other value, leaves it off.
- **CLK-03.** In test mode, the clock of a reader can be set. The application offers no way to do this; the test setup sets it directly in the database. After being set, that reader's time stays fixed until it is set again. A reader whose clock was never set uses the real time.
- **CLK-04.** Outside test mode, every stored reader clock is ignored: all readers use the real time. In no mode does the application offer any way to set or change a clock.
- **CLK-05.** All dates and hall hours are evaluated in one fixed time zone configured for the application.
- **CLK-06.** In test mode, every rule is evaluated using the clock of the reader who performs the action. This includes the time until which a grimoire is busy (GRM-05): it is compared with the requesting reader's time.
- **CLK-07.** Now is always expressed in whole seconds; fractions of a second are discarded, not rounded. Every comparison with a boundary (hall hours, session end, due date, overdue) uses this value.

---

## 6. Assumptions

- **A-01.** Librarians have no level and do not borrow books.
- **A-02.** Grimoire sessions are not counted in the books-on-loan limit.
- **A-03.** The due date is calculated in calendar days, not in 24-hour intervals.
- **A-04.** Reader and librarian accounts, and the initial catalog, are created by test data setup, not through the application.

---

## 7. Change history

- **v1.5:** CLK-02, CLK-03 and CLK-04 amended (decisions DEC-58 and DEC-65 in `docs/decision-log.md`). The test-only endpoint that sets a reader's clock is removed from the requirements: the clock is set directly in the database by the test setup. Test mode stays, as a strict environment-variable switch that decides whether a stored clock is honoured at all; outside test mode every stored clock is ignored. The application offers no way to set a clock in any mode. Status line updated.
- **v1.4:** logout and token lifetime added (decision DEC-46 in `docs/decision-log.md`), because the first versions of the spec did not cover them. AUTH-07 and AUTH-08 added; CLK-01 amended; a "Log out" row added to section 3 and a "Token lifetime" row to section 4. Status line updated.
- **v1.3:** OVD-03 and OVD-06 aligned with CLK-07: "00:00" written as "00:00:00". No change in meaning.
- **v1.2:** time is evaluated in whole seconds, fractions discarded (decision DEC-40 in `docs/decision-log.md`). CLK-07 added. Boundary times in LOAN-11, GRM-03 and GRM-05 and in the parameters table written with seconds; glossary terms "Now" and "Overdue" and OVD-02 amended. Status line updated to approved.
- **v1.1:** the clock is per reader instead of per application (decision DEC-30 in `docs/decision-log.md`). CLK-01, CLK-03 and CLK-04 amended, CLK-06 added, glossary term "Now" amended.
- **v1.0:** first approved version.
