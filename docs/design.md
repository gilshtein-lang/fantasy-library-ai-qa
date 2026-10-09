# Fantasy Library: Application Design

**Status:** DRAFT v0.6. Sections 1, 2, 3, 4, 5, 7 and 8 are decided. The logging decision is recorded in section 6, its fields are open. Sections 9 and 10 are still to be decided. Section 8 updated after DEC-69 (2026-10-09).

This document describes how the application in `docs/spec.md` is built. It is written section by section as decisions are made; each significant decision is recorded in `docs/decision-log.md`. The spec stays the single source of truth for behaviour: this document only says where and how each requirement is implemented.

---

## 1. Project structure

**Principle:** thin endpoints, rules as plain functions. Endpoints accept a request, load the data, get Now from the clock, and call the rules. Rules do not touch the database and do not read time themselves. They receive the loaded data and Now as parameters and return "accepted" or "rejected with a reason".

```
app/
  main.py          # startup, routers (no request logging layer yet, section 6)
  routers/         # auth, catalog, levels, loans, sessions, status
  rules/           # rule functions: LOAN, OVD, GRM, LVL (no database access)
  clock.py         # the only source of Now (CLK-01), and of real_now() (CLK-05, CLK-07)
  locks.py         # lock_reader, lock_item: the concurrency mechanism (section 7)
  security.py      # password hashing and verification, constant-time (AUTH-02, AUTH-03)
  db.py, models.py # connection and tables
tests/
```

There is no `scripts/` directory (no reader-pool or metrics script exists) and no
`docker-compose.yml` (section 9 is still undecided; tests run on SQLite, not PostgreSQL).

**The clock and the individual reader clocks**

- `clock.py` answers one question: what time is it for the user who performs the action, reader or librarian alike (`now_for(user)`, DEC-55). If test mode is on (the `TEST_MODE` environment variable is exactly `1`, DEC-65) and that user's `clock_time` is set, it returns that. Otherwise, and always outside test mode, it returns `real_now()`: the real time, in the zone named by the `LIBRARY_TIME_ZONE` environment variable (default `Asia/Jerusalem`), with the zone information stripped and fractions of a second discarded (CLK-01, CLK-05, CLK-07, DEC-63). An unresolvable zone name raises a clear error naming the setting and the likely fix, rather than failing obscurely on first use.
- The endpoint asks `clock.py` for Now of the current user and passes it to the rules. The rules know nothing about how that Now was obtained.
- There is no endpoint that sets a clock (DEC-58, amending this section's original plan). `clock_time` can be written on any user, reader or librarian, directly in the database, and it takes effect only in test mode, which is on only when `TEST_MODE` is exactly `1` (DEC-65). Tests do exactly that; nothing in the running application ever writes it.
- Two readers on one grimoire (CLK-06, GRM-05): the grimoire is busy until the moment stored when the session started, and that moment is compared with Now of the reader who asks for the grimoire. In tests both clocks are set to the same time.
- A librarian has no clock of their own in the sense a reader does, but `now_for(librarian)` is still real time unless a test sets `clock_time` on that row too (DEC-55). This matters for CAT-04: a reader's session can look already finished to a librarian acting on the real clock while the reader's own clock still shows it running.

**Two lines of defence for concurrency.** The rule functions cannot see other requests, so they cannot guarantee GRM-10, LOAN-13, LOAN-02, LOAN-12, GRM-06, LOAN-07, LVL-06 or CAT-04 alone. The guarantee comes from the database (section 7); the rules are the other line.

---

## 2. Data model

Four tables. Types are described in words; the time storage format is decided in section 5.

```
users      id, login (unique), password_hash, role (reader | librarian),
           level (empty for a librarian),
           clock_time (empty: real time; otherwise, in test mode only, the reader's clock is fixed at this moment)
items      id, title, kind (book | grimoire), copies (2 for a book, 1 for a grimoire)
loans      id, reader_id, item_id, borrowed_at, due_date (a date without time),
           returned_at (empty while the loan is open)
sessions   id, reader_id, item_id (a grimoire), started_at, ends_at
```

**Decisions**

- **Copies are a number, not rows.** `items.copies` holds 2 for an ordinary book and 1 for a grimoire. The number of available copies is `copies` minus the number of open loans of that item. There is no table of individual copies, because the spec never needs to tell copies apart: LOAN-12 forbids two copies of one book for one reader, so an open loan is identified by the pair (reader, item).
- **No stored "busy" flag for a grimoire.** A grimoire is busy if a session exists whose `ends_at` is later than Now of the requesting reader (GRM-05, CLK-06).
- **Locking.** The row of the item is locked while the checks and the write are done, and in `POST /me/loans` and `POST /me/sessions` the reader's row is locked first, then the item's, in that fixed order (section 7, DEC-62). The item lock serves two readers on one grimoire (GRM-10) and the last free copy of a book (LOAN-13); the reader lock serves one reader racing themselves across two different items (LOAN-02, LOAN-12, GRM-06). Three more operations take a lock of their own (DEC-66): a level change locks the reader whose level changes (LVL-05, LVL-06), removing an item locks the item (CAT-04), and a return locks the returning reader (LOAN-07). After its locks, a borrow re-reads the reader's row, and a borrow or a session start whose item was removed while it waited answers 404 and creates nothing.
- **Unique login.** `users.login` is unique.
- **Due date.** `loans.due_date` is a date without time, because terms are counted in calendar days (A-03).
- **Second line of defence.** The lock in the bullet above *is* the second line: DEC-43 originally planned a partial unique index for this instead, but it was never built once the lock was shown to cover LOAN-12 and two requirements the index never would have (LOAN-02, GRM-06). There is no unique constraint in the schema for this.
- **Level and loans.** A downgrade counts open loans (`returned_at` empty); sessions are not counted (A-02).
- **Access to the database.** SQLAlchemy in synchronous mode; endpoints are ordinary functions, not `async`. The tables are created from the models at application start. There are no migrations, because the database is recreated before every test run (test strategy, section 4).

---

## 3. Endpoints

**Decided (DEC-49).** Ten operations, all under `/auth`, `/me`, `/items` or `/readers`:

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/login` | AUTH-02 |
| POST | `/auth/logout` | AUTH-07 |
| POST | `/me/loans` | LOAN-01 (borrow) |
| POST | `/me/loans/{loan_id}/return` | LOAN-08 (return) |
| POST | `/me/sessions` | GRM-01 (start a grimoire session) |
| GET | `/me/status` | CAT-06 |
| PATCH | `/readers/{reader_id}/level` | LVL-03 |
| POST | `/items` | CAT-01 |
| GET | `/items` | CAT-02 |
| DELETE | `/items/{item_id}` | CAT-04 |

A reader acts only on their own account (DEC-23), so every path is under `/me/...`
except the level change, the one route that names another user by id. The exact
contract, including request and response bodies, is `openapi.yaml`.

## 4. Response and error format

**Decided (DEC-48, DEC-49).**

- An error body is `{"detail": "<message>"}`, with a message that states the reason (LOAN-10). There is no separate machine-readable error code.
- Status codes: 401 for anything wrong with authentication (a missing, malformed, unknown, expired or logged-out token, or a wrong login or password); 403 for something that will never be allowed for this actor regardless of timing (wrong role, a level without access, the overdue block); 409 for something not allowed right now but that could change (hall hours, availability, a limit, a busy grimoire); 404 for something that does not exist, including a loan or an id that belongs to someone else, so AUTH-06 is never betrayed by the status code; 422 for a malformed request body (wrong type, a missing or an unknown field — unknown fields are rejected, not ignored, closing AUTH-06 by construction, DEC-50).
- Creation returns 201, an action or a read returns 200, logout returns 204.
- A loan's due date is returned as `due_at`, a date without a time component (A-03).

## 5. Time and clocks

**Decided (DEC-55, DEC-58, DEC-63, DEC-65).**

- There is no test-only endpoint (amending this section's original plan, DEC-58). Test mode is a strict switch, the `TEST_MODE` environment variable with the exact value `1`, read at every call (DEC-65). In test mode a `clock_time` on any user, reader or librarian, takes effect the moment it is written; outside test mode it is ignored. The application itself never writes it.
- Every stored and compared moment is a plain value with no time zone attached, and is understood to already be in the library's one fixed zone (CLK-05): the real-time clock (`real_now()` in `app/clock.py`) reads the zone from the `LIBRARY_TIME_ZONE` environment variable, defaulting to `Asia/Jerusalem`, and strips the zone information before returning. Fractions of a second are always discarded (CLK-07).
- A librarian's Now is `now_for(librarian)`: real time unless that librarian's own `clock_time` is set (DEC-55). This is what CAT-04 uses to compare against a session's `ends_at` when a librarian tries to remove a grimoire; a reader whose clock is set into the past can look "already finished" to a librarian acting on the real clock.

## 6. Logging

**Decided:** one JSON line per request, written to standard output by a single layer in `main.py` and read with `docker compose logs`.

- The line contains a request identifier, the acting user, the endpoint, the outcome (accepted, or rejected with the reason) and the value of Now that the application used for the request.
- Passwords and tokens are never written to the log.
- Logging is not described in the spec and is not tested (Indirect tier). Its purpose is to help classify test failures: for a rejection at 17:00:01 the log shows which clock the application used.

The exact list of fields is fixed after sections 4 and 5, because the outcome field depends on whether a response carries a reason code.

## 7. Concurrency

**Decided (DEC-52, DEC-62).**

- A dummy `UPDATE ... SET column = column WHERE id = ...` takes a real write lock on a row that a plain `SELECT` cannot get on SQLite, and has the same effect on PostgreSQL as `SELECT ... FOR UPDATE`. `app/locks.py` holds two such locks: `lock_item` (item races: GRM-10, LOAN-13) and `lock_reader` (same-reader races: LOAN-02, LOAN-12, GRM-06). By DEC-66, `lock_item` is also taken when an item is removed (CAT-04) and returns False when the item no longer exists; `lock_reader` is also taken by the level change (LVL-05, LVL-06) and by the return (LOAN-07).
- In `POST /me/loans` and `POST /me/sessions`, the reader's row is locked **before** the item's, and always in that order everywhere both are taken, so two requests can never wait on each other in opposite orders (a deadlock risk on PostgreSQL that a fixed order rules out).
- A request that is rejected after taking a lock calls `db.rollback()` immediately, releasing it rather than holding it until the connection closes.
- **Limit:** proved with real threads and a short delay patched into the rule function right after the racy read (DEC-60), on SQLite only. SQLite takes a write lock on the whole database for any `UPDATE`, so a test with two *different* items both succeeding does not, by itself, prove the lock is per-row rather than global; only running against PostgreSQL (still not done, section 9) would tell the two apart.

## 8. Minimal UI

**Decided (DEC-18, DEC-67):** one static page, `app/static/index.html`, plain HTML and JavaScript over the existing API. There is no build step, no framework, no template engine and no new dependency. `main.py` serves the page at `GET /` with `include_in_schema=False`, so the page is not part of the API contract in `openapi.yaml`.

- **What the page does:** sign in; show the catalog; borrow a book or start a grimoire session; show the reader's open loans (with the due date and an overdue mark), the notice that the reader is blocked, and the active session; return a loan; sign out. A librarian can sign in and see the catalog; the status block is hidden, because `GET /me/status` is refused for a librarian. The Borrow and Start session buttons are shown to a reader only; a librarian's catalog has none.
- **Token:** kept in a JavaScript variable only, never in browser storage, so a reload signs the reader out.
- **Errors:** the page shows the message the API returns (`detail`; for a 422, the messages of the fields), so a rejection reaches the reader with its reason (LOAN-10).
- **Role and failures:** the page asks `GET /me/status` first. A successful answer means a reader; a 403 means a librarian (the catalog without the status block and without buttons). Any other answer, or no answer, or an answer that is not JSON, leaves the role unknown. A failing `GET /items` is treated the same way. Then the page shows the error message, hides the catalog and the status block, offers no action, and keeps only Sign out.
- **Test hooks:** every element a test uses carries a `data-testid`; `<main data-testid="app">` also carries `data-refreshes`, a counter of finished refreshes (a reader's, a librarian's and a failed one), so a test can wait for the page to have rendered.
- **Tests:** eight browser flows in `tests/ui/` (DEC-32, DEC-67, DEC-69); the number is not a limit. The page holds no rules; boundaries are tested through the API. One answer in them does not come from the real backend: the failure of a request, made with `page.route` (DEC-69).

## 9. Docker Compose

To be decided (services, the profile with test mode off, environment variables).

## 10. Traceability

To be decided (a table from each requirement to the endpoint or rule that implements it).

---

## Change history

- **v0.1:** first draft. Sections 1, 2 and the logging decision.
- **v0.6 (2026-10-09):** section 8 brought in line with DEC-69: buttons for readers only, the role and failure handling, the `data-refreshes` hook, eight flows.
- **v0.5 (2026-10-06):** section 8 written from DEC-18 and DEC-67: the minimal page, its behaviour, the token and the test hooks. The status line says that sections 1 to 5, 7 and 8 are decided.
- **v0.4 (2026-10-03):** sections 3 and 7 and the "two lines of defence" paragraph brought in line with DEC-66: which operations lock, what `lock_item` returns, the re-read of the reader in the borrow.
- **v0.3 (2026-09-30):** the clock (sections 3, 4 and 5) brought in line with DEC-65: test mode is a strict `TEST_MODE` switch, and a stored `clock_time` is ignored outside it.
- **v0.2 (2026-09-29):** sections 3, 4, 5 and 7 filled in from decisions already standing in the code (DEC-48, DEC-49, DEC-55, DEC-58, DEC-52), and from two decisions made during this update (DEC-62, DEC-63). Section 1's clock description and project-structure diagram corrected to match the code (no test mode, no `scripts/`, no `docker-compose.yml`; `locks.py` and `security.py` added). Section 2's locking and "second line of defence" bullets corrected: the reader's row is locked too, in a fixed order, and the partial unique index was never built. The lead lifted the documentation freeze for this file for this update.
