# Fantasy Library — appendix: UI tests and the page

Apply together with ai-prompt-core.md when the batch touches tests/ui or app/static/index.html.
Tools: Playwright (sync API) with a real browser against the real application (DEC-67).

Roles in this area: Senior QA Engineer for tests/ui and the page objects; Senior Developer for
app/static/index.html, and only when a batch needs a change in the page (for example a
data-testid hook).

## U1. Scope

- Sources: DEC-18, DEC-32, DEC-67, docs/design.md section 8, docs/test-strategy.md section 3.
- The UI is verified by 3 to 5 end-to-end flows. Rules and boundaries stay at the API level;
  the page holds no rules. Adding a flow, or a check that needs a new flow, is a lead
  decision (scope): give the facts, at most 3 options, your recommendation (core section 3).
- A check that fits inside an existing flow without changing what the flow is about is a
  test decision and you take it.
- What the flows do not cover and the lead has already accepted is listed in the "Limit" line of
  DEC-67. Grep it before calling something a gap, and say what is new compared with that line.

## U2. Structure: Page Object Model

- Selectors, clicks, form filling and the page's readiness wait live in tests/ui/pages. Tests
  contain no get_by_test_id, .click() or .fill().
- Page objects expose locators and actions. They do not assert about rules or values; the
  expectation stays in the test, so the test shows what it checks. The only check allowed
  inside a page object is the readiness wait of an entry method, and its comment says what it waits for.
- Fixtures that build page objects live in tests/ui/conftest.py. Setup of readers, items and
  clocks goes straight to the database (DEC-59, DEC-58); the page is used only for what the test is about.
- Before adding a page object method or a locator: open tests/ui/pages and tests/ui/conftest.py and
  grep for an existing one. Reuse it.

## U3. Waiting and negative checks

- Never time.sleep or wait_for_timeout. Use expect(...), which waits by itself.
- A negative assertion (count 0, text absent, element hidden) is already true before the page has
  loaded the data, so it proves nothing on its own. Before it, wait for a positive state that
  appears only after the page has rendered what is being checked.
- Find that state by reading app/static/index.html: what the page fills last after the action
  (for example, the order in which refresh() fills the catalog, the loans and the session text).
  Do not guess it, and write it in the comment of the wait.
- A readiness wait must not depend on the data of the test. An empty list has no size and is
  not "visible"; do not use the visibility of a list that can be empty as "the page is ready".

## U4. What a flow checks

- Content, not presence: the message text, the row's item and date, a value from app/rules
  (core section 5), not only that an element exists or that a count is right.
- Every negative flow has a positive counterpart in another flow, so it cannot pass for an
  unrelated reason.
- Each flow carries a comment tag with the requirement or critical-case IDs (`# LOAN-04, LOAN-06`).
  Tags are for traceability, not proof (core section 1).
- An uncaught page error or an error in the browser console must fail the test. If no fixture does
  that yet, say so in the delivery and propose it; do not add it unasked inside an unrelated batch.

## U5. Proof: page mutants

- Build the list of page mutants from the behaviours in docs/design.md section 8 and from the
  page code, NOT from what the existing tests check. Include at least one mutant for each behaviour the
  section lists and one for each element a test claims to check (a text, a date, a count).
- Include one mutant that renders a wrong element late (for example after a short setTimeout), to
  prove that negative assertions wait for the page.
- Run them in a copy under /tmp (core section 7). Record KILLED or SURVIVED per mutant and which
  test killed it. Restore and diff index.html to prove the repo was not touched.
- A refactoring of the tests (including moving code into page objects) is proven by the same list
  run BEFORE and AFTER, with identical kill sets. Run the broad list before refactoring, not only after.
- A mutant that survives and has no flow is either already accepted (DEC-67 Limit, say so) or a finding.

## U6. Running

- Full suite 5 times in a row (core section 4), and once the UI tests alone with -n 2, because CI
  runs with -n auto.
- State where it was verified (OS, browser). Playwright is not pinned (DEC-67 Limit); do not claim
  other browsers or other systems.
