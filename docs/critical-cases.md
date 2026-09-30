# Reference List of Critical Cases

**Status:** v0.3, approved.

## Purpose and rules

This list is a completeness check for the AI's test design (see `docs/test-strategy.md`, section 5). It is **not** a test design: it names the cases that must exist, not how the tests are written.

- The AI drafts the list from `docs/spec.md`; the lead approves it before any test design starts.
- Every case is tied to a requirement ID and to a number in the parameters table of the spec.
- The list covers the **Critical** requirements only.
- The list can only grow. Each addition is recorded in the intervention log.
- One row may become one or two tests. Rows with "/" hold a boundary pair, one side on each side of the boundary. Boundary pairs differ by one second (CLK-07).

**Conventions.** Times are hall-local times in whole seconds, set through the acting reader's clock. Unless a row says otherwise: the reader has no overdue loans, the grimoire is free, copies are available, and the time is 12:00:00. In tests with two readers, both clocks are set to the same time (CLK-06).

**Parameters used.** Limits 2 / 5 / 10 books; terms 7 / 14 / 21 days (Apprentice / Mage / Archmage); session 3 hours; hall hours 10:00 to 20:00; latest session start 17:00:00; 2 copies per ordinary book.

---

## GRM: Grimoires and sessions

| ID | Req | Case | Expected | Basis |
|---|---|---|---|---|
| CC-01 | GRM-01 | An Apprentice starts a session | Rejected: level too low | Apprentice has no access |
| CC-02 | GRM-01 | A Mage starts a session | Accepted | Mage has access |
| CC-03 | GRM-01 | An Archmage starts a session | Accepted | Archmage has access |
| CC-04 | GRM-02 | A Mage starts a session at 12:00:00 | The session ends at 15:00:00 | Session length 3 h |
| CC-05 | GRM-02 | Look for any way to end, pause or shorten an active session | No such operation exists | No "finish" action |
| CC-06 | GRM-03 | A Mage starts a session at 09:59:59 | Rejected: hall closed | Opening 10:00:00 |
| CC-07 | GRM-03 | A Mage starts a session at 10:00:00 | Accepted | Opening 10:00:00 |
| CC-08 | GRM-03 | A Mage starts a session at 17:00:00 | Accepted | Closing 20:00:00 minus 3 h |
| CC-09 | GRM-03 | A Mage starts a session at 17:00:01 | Rejected; the message explains that a session cannot be interrupted or shortened | Latest start 17:00:00 |
| CC-10 | GRM-03 | A Mage starts a session at 20:00:00 | Rejected | Closing 20:00:00 |
| CC-11 | GRM-04, GRM-05 | Mage A starts a session on grimoire G1 at 12:00:00. Mage B tries G1 at 12:01:00 | B rejected; the message states 15:00:00 | One reader per grimoire |
| CC-12 | GRM-04, GRM-05 | Same setup. Mage B tries G1 at 14:59:59 | B rejected; the message states 15:00:00 | A's session ends at 15:00:00 |
| CC-13 | GRM-05 | Same setup. Mage B tries G1 at 15:00:00 | Accepted | Free from the exact end moment |
| CC-14 | GRM-04 | Same setup. Mage B tries a different grimoire G2 at 12:01:00 | Accepted | The limit is per grimoire |
| CC-15 | GRM-03, GRM-05 | Mage A starts G1 at 14:00:00 (ends 17:00:00). Mage B tries G1 at 16:59:59 / 17:00:00 | 16:59:59 rejected as busy; 17:00:00 accepted | Grimoire free at 17:00:00; latest start 17:00:00 |
| CC-16 | GRM-07, OVD-05 | A Mage with an overdue loan starts a session | Rejected: blocked | Block covers sessions |
| CC-17 | GRM-07, OVD-07 | The same Mage returns the overdue book, then starts a session | Accepted | Block lifted |
| CC-18 | GRM-07, OVD-03 | A Mage whose only loan is due today starts a session | Accepted | Not overdue until the next day |
| CC-19 | GRM-10 | Two Mages send a start request for the same free grimoire at the same instant; repeated several times | Each time exactly one accepted and one rejected as busy | Race on one copy |

## LOAN: Borrowing limits and hall hours

| ID | Req | Case | Expected | Basis |
|---|---|---|---|---|
| CC-20 | LOAN-02 | An Apprentice with 1 book on loan borrows / with 2 books borrows | 2nd accepted / 3rd rejected; the message states the limit 2 | Limit 2 |
| CC-21 | LOAN-02 | A Mage with 4 books borrows / with 5 books borrows | 5th accepted / 6th rejected; the message states the limit 5 | Limit 5 |
| CC-22 | LOAN-02 | An Archmage with 9 books borrows / with 10 books borrows | 10th accepted / 11th rejected; the message states the limit 10 | Limit 10 |
| CC-23 | LOAN-02 | An Apprentice at the limit returns one book, then borrows again | Accepted | Only open loans count |
| CC-24 | LOAN-11 | A reader borrows at 09:59:59 | Rejected; the message states the hall hours | Opening 10:00:00 |
| CC-25 | LOAN-11 | A reader borrows at 10:00:00 | Accepted | Opening 10:00:00 |
| CC-26 | LOAN-11 | A reader borrows at 19:59:59 | Accepted | Closing 20:00:00 |
| CC-27 | LOAN-11 | A reader borrows at 20:00:00 | Rejected | Closing 20:00:00 |

## OVD: Due date, overdue and block

In these rows, D is the borrow date. The reader's own status (CAT-06) shows the overdue and block state.

| ID | Req | Case | Expected | Basis |
|---|---|---|---|---|
| CC-28 | OVD-01, OVD-02 | An Apprentice borrows on D. Check status on D+7 at 23:59:59 / D+8 at 00:00:00 | Not overdue and not blocked / overdue and blocked | Term 7 days |
| CC-29 | OVD-01, OVD-02 | A Mage borrows on D. Check status on D+14 at 23:59:59 / D+15 at 00:00:00 | Not overdue / overdue and blocked | Term 14 days |
| CC-30 | OVD-01, OVD-02 | An Archmage borrows on D. Check status on D+21 at 23:59:59 / D+22 at 00:00:00 | Not overdue / overdue and blocked | Term 21 days |
| CC-31 | OVD-02 | An Archmage borrows on 25 Dec 2026. Check status on 15 Jan 2027 at 23:59:59 / 16 Jan at 00:00:00 | Not overdue / overdue | Due date crosses month and year (21 days) |
| CC-32 | OVD-02 | An Apprentice borrows on 25 Feb 2028 and another on 25 Feb 2027 | Due dates 3 Mar 2028 and 4 Mar 2027 | Leap day, 7 days |
| CC-33 | OVD-04 | A reader with an overdue loan borrows a new book | Rejected; the message states the reason | Block covers borrowing |
| CC-34 | OVD-03, OVD-04 | A reader whose only loan is due today borrows a new book | Accepted | Not overdue until the next day |
| CC-35 | OVD-07 | A reader with two overdue loans returns one, then tries to borrow | Rejected: still blocked | Block stays while any loan is overdue |
| CC-36 | OVD-07 | The same reader returns the second overdue loan, then borrows | Accepted | Block lifted with the last one |
| CC-37 | OVD-01, OVD-03 | Return on the due date at 23:59:59 / return on the next day at 00:00:00 | Accepted, reader never blocked / accepted, reader blocked until that moment | Return allowed to the end of the due date |

## LVL: Downgrade

Every rejected downgrade leaves the level unchanged.

| ID | Req | Case | Expected | Basis |
|---|---|---|---|---|
| CC-38 | LVL-05 | A librarian downgrades a Mage with 2 books to Apprentice | Allowed | Books equal the limit 2 |
| CC-39 | LVL-06 | A librarian downgrades a Mage with 3 books to Apprentice | Rejected; the message states the limit 2 and the count 3 | Books exceed the limit 2 |
| CC-40 | LVL-05 | A librarian downgrades an Archmage with 5 books to Mage | Allowed | Books equal the limit 5 |
| CC-41 | LVL-06 | A librarian downgrades an Archmage with 6 books to Mage | Rejected; the message states the limit 5 and the count 6 | Books exceed the limit 5 |

## AUTH: Rights and acting for others

| ID | Req | Case | Expected | Basis |
|---|---|---|---|---|
| CC-42 | AUTH-05 | A reader tries to add a catalog item | Forbidden | Librarian-only |
| CC-43 | AUTH-05 | A reader tries to change a level, their own or another reader's | Forbidden; the level is unchanged | Librarian-only |
| CC-44 | AUTH-05 | A librarian tries to borrow a book | Forbidden | Reader-only |
| CC-45 | AUTH-05 | A librarian tries to start a session | Forbidden | Reader-only |
| CC-46 | AUTH-06 | Reader A tries to borrow a book on behalf of reader B | Rejected; B has no new loan | Own account only |
| CC-47 | AUTH-06 | Reader A tries to start a session on behalf of Mage B | Rejected; the grimoire stays free | Own account only |
| CC-48 | AUTH-06 | Reader A tries to return reader B's loan | Rejected; the loan stays open | Own account only |

## CLK: Stored clocks are ignored when test mode is off

These run in one application instance. Test mode is switched by the environment variable, one test at a time.

| ID | Req | Case | Expected | Basis |
|---|---|---|---|---|
| CC-49 | CLK-04 | Test mode off; a reader's stored clock shows 11:00 (hall open) while the real time is 03:00 (hall closed); the reader borrows a book, and separately starts a session | Both rejected as outside hall hours; the stored clock is ignored | Test mode off |
| CC-50 | CLK-04 | Test mode on; a request names a clock (`clock_time` in the body or the query string); the routes and the contract are searched for anything that sets a clock | A body naming it is refused (422); no stored clock changes; no route or field for setting a clock exists | No clock can be changed through the application |

---

## Coverage of Critical requirements

| Requirement | Cases |
|---|---|
| GRM-01 | CC-01 to CC-03 |
| GRM-02 | CC-04, CC-05 |
| GRM-03 | CC-06 to CC-10, CC-15 |
| GRM-04 | CC-11, CC-12, CC-14 |
| GRM-05 | CC-11 to CC-13, CC-15 |
| GRM-07 | CC-16 to CC-18 |
| GRM-10 | CC-19 |
| LOAN-02 | CC-20 to CC-23 |
| LOAN-11 | CC-24 to CC-27 |
| OVD-01 | CC-28 to CC-30, CC-37 |
| OVD-02 | CC-28 to CC-32 |
| OVD-03 | CC-18, CC-34, CC-37 |
| OVD-04 | CC-33, CC-34 |
| OVD-05 | CC-16 |
| OVD-07 | CC-17, CC-35, CC-36 |
| LVL-05 | CC-38, CC-40 |
| LVL-06 | CC-39, CC-41 |
| AUTH-05 | CC-42 to CC-45 |
| AUTH-06 | CC-46 to CC-48 |
| CLK-04 | CC-49, CC-50 |

---

## Observations from drafting

- **CC-05** depends on how the API is designed: it checks that no operation for ending or pausing a session is offered.

---

## Change history

- **v0.3:** CC-49 and CC-50 rewritten for the amended CLK-02 to CLK-04 (decisions DEC-58 and DEC-65 in `docs/decision-log.md`): the second application instance and the test-only endpoint are gone, the cases now check that a stored clock is ignored when test mode is off and that nothing in the application can set a clock. No case added or removed.
- **v0.2:** time is evaluated in whole seconds (CLK-07, decision DEC-40 in `docs/decision-log.md`). Boundary times rewritten with seconds, one-second differences on each side of every boundary. No case added or removed. The observation about time precision removed. Status updated to approved.
- **v0.1:** first draft, approved by the lead.
