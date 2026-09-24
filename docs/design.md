# Fantasy Library: Application Design

**Status:** DRAFT v0.1. Sections 1 and 2 are decided. The logging decision is recorded in section 6, its fields are open. The other sections are still to be decided.

This document describes how the application in `docs/spec.md` is built. It is written section by section as decisions are made; each significant decision is recorded in `docs/decision-log.md`. The spec stays the single source of truth for behaviour: this document only says where and how each requirement is implemented.

---

## 1. Project structure

**Principle:** thin endpoints, rules as plain functions. Endpoints accept a request, load the data, get Now from the clock, and call the rules. Rules do not touch the database and do not read time themselves. They receive the loaded data and Now as parameters and return "accepted" or "rejected with a reason".

```
app/
  main.py          # startup, routers, request logging layer
  routers/         # auth, catalog, levels, loans, sessions, status, testmode
  rules/           # rule functions: LOAN, OVD, GRM, LVL (no database access)
  clock.py         # the only source of Now (CLK-01)
  db.py, models.py # connection and tables
scripts/           # reader pool, metrics
tests/
docker-compose.yml
```

**The clock and the individual reader clocks**

- `clock.py` answers one question: what time is it for the reader who performs the action. If test mode is on and that reader's clock was set, it returns the set time. Otherwise it returns the real time. In both cases fractions of a second are discarded (CLK-01, CLK-03, CLK-04, CLK-07).
- The endpoint asks `clock.py` for Now of the current user and passes it to the rules. The rules know nothing about test mode.
- `routers/testmode.py` is registered only when the environment variable is on (CLK-02). Otherwise the endpoint does not exist (CLK-04).
- Two readers on one grimoire (CLK-06, GRM-05): the grimoire is busy until the moment stored when the session started, and that moment is compared with Now of the reader who asks for the grimoire. In tests both clocks are set to the same time.

**Two lines of defence for concurrency.** The rule functions cannot see other requests, so they cannot guarantee GRM-10 alone. The guarantee comes from the database (section 7); the rules are the other line.

---

## 2. Data model

Four tables. Types are described in words; the time storage format is decided in section 5.

```
users      id, login (unique), password_hash, role (reader | librarian),
           level (empty for a librarian),
           clock_time (empty: real time; otherwise the reader's clock is fixed at this moment)
items      id, title, kind (book | grimoire), copies (2 for a book, 1 for a grimoire)
loans      id, reader_id, item_id, borrowed_at, due_date (a date without time),
           returned_at (empty while the loan is open)
sessions   id, reader_id, item_id (a grimoire), started_at, ends_at
```

**Decisions**

- **Copies are a number, not rows.** `items.copies` holds 2 for an ordinary book and 1 for a grimoire. The number of available copies is `copies` minus the number of open loans of that item. There is no table of individual copies, because the spec never needs to tell copies apart: LOAN-12 forbids two copies of one book for one reader, so an open loan is identified by the pair (reader, item).
- **No stored "busy" flag for a grimoire.** A grimoire is busy if a session exists whose `ends_at` is later than Now of the requesting reader (GRM-05, CLK-06).
- **Locking.** The row of the item is locked while the checks and the write are done. The same mechanism serves two readers on one grimoire (GRM-10) and the last free copy of a book (LOAN-13).
- **Unique login.** `users.login` is unique.
- **Due date.** `loans.due_date` is a date without time, because terms are counted in calendar days (A-03).
- **Second line of defence.** A partial unique index allows only one open loan per (reader, item) (LOAN-12). It is a safety net, not a replacement for the rule.
- **Level and loans.** A downgrade counts open loans (`returned_at` empty); sessions are not counted (A-02).
- **Access to the database.** SQLAlchemy in synchronous mode; endpoints are ordinary functions, not `async`. The tables are created from the models at application start. There are no migrations, because the database is recreated before every test run (test strategy, section 4).

---

## 3. Endpoints

To be decided.

## 4. Response and error format

To be decided.

## 5. Time and clocks

To be decided. Open points:

- the format of the test-only endpoint that sets a reader's clock; it must accept fractions of a second (test strategy, section 4);
- how moments of time are stored, and the fixed time zone (CLK-05);
- which time is used for actions of a librarian, who has no clock: CAT-04 forbids removing a grimoire that is in an active session, and the session was started by a reader's clock.

## 6. Logging

**Decided:** one JSON line per request, written to standard output by a single layer in `main.py` and read with `docker compose logs`.

- The line contains a request identifier, the acting user, the endpoint, the outcome (accepted, or rejected with the reason) and the value of Now that the application used for the request.
- Passwords and tokens are never written to the log.
- Logging is not described in the spec and is not tested (Indirect tier). Its purpose is to help classify test failures: for a rejection at 17:00:01 the log shows which clock the application used.

The exact list of fields is fixed after sections 4 and 5, because the outcome field depends on whether a response carries a reason code.

## 7. Concurrency

To be decided (how GRM-10 is guaranteed; the locking mechanism in section 2 is the starting point).

## 8. Minimal UI

To be decided.

## 9. Docker Compose

To be decided (services, the profile with test mode off, environment variables).

## 10. Traceability

To be decided (a table from each requirement to the endpoint or rule that implements it).

---

## Change history

- **v0.1:** first draft. Sections 1, 2 and the logging decision.
