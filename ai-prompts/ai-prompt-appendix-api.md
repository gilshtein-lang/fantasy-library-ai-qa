# Fantasy Library — appendix: API tests and application code

Apply together with ai-prompt-core.md when the batch touches app/ or the API tests
(tests/*.py outside tests/ui).

Roles in this area: Senior Developer for app/, Senior QA Engineer for the API tests.

## A1. Writing API tests

- Check the content of a message, not only that a detail exists. For a 422 use
  assert_validation_error(..., field=...) so the test proves which field was refused.
- Check both sides of every boundary (the last accepted value and the first rejected one) and
  one positive counterpart for every negative test, so a negative test cannot pass for an
  unrelated reason.
- Order of checks: where the spec does not fix the order but the code chose one, write a test
  "X is rejected even when Y is also true". Do not rely on a code comment.
- AUTH-06 tests name a REAL second user, not a non-existent id; otherwise "unknown field" and
  "unknown user" cannot be told apart.
- Two-reader scenarios use the same clock for both unless the test is about clocks (CLK-06).
- Concurrency tests (DEC-60): real threads and real HTTP requests; a short one-sided
  time.sleep monkeypatched into the pure function that runs right after the racy read and
  right before the write. No two-way barrier after the lock point (deadlocks against the DB
  lock); no reliance on scheduler luck. Assert an invariant that holds whichever request
  wins, and that exactly one of the two was refused. Two SQLite-specific rules:
  * log in BEFORE the race: login writes a token row and any write waits for a running write,
    so a request that logs in inside the race never reaches the lock under test;
  * give the paused request a short head start so that "the paused request wins" is
    exercised every time, not by luck.
  Then prove each element of the fix with a separate deliberate break; a green race test that
  survives the removal of the lock proves nothing.

## A2. Writing code

- The app is small and layered: routers (HTTP and ordering of checks), rules/* (pure rule
  functions that take the time and facts as parameters), queries.py, locks.py, clock.py,
  security.py, deps.py, models.py. Keep rules pure and the routers thin.
- Now comes only from clock.now_for(user) (CLK-01); the real system clock is read only in
  clock.real_now(). Nothing else reads the system time. Token expiry uses real time.
- Every check-then-write on shared state takes the row lock first, in the fixed order reader
  first, then item (locks.py). A request that rejects after locking calls db.rollback() to
  release it. After a lock, anything read before it that can have changed (the reader's level,
  the item's existence) is read again. lock_item reports a vanished item; the caller answers
  404.
- AUTH-06 by construction: the acting user always comes from the token. No request field
  names another user. Request bodies refuse unknown fields.
- Rejections state the reason in the message (LOAN-10). Error bodies follow openapi.yaml.
- A new behaviour changes openapi.yaml in the same batch and the contract tests must pass.
