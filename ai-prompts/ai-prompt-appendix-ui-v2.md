# Fantasy Library — appendix: UI tests and the page

Apply together with ai-prompt-core-v2.md when the batch touches tests/ui or app/static/index.html.
Tools: Playwright (sync API) with a real browser against the real application (DEC-67).

Roles in this area: Senior QA Engineer for tests/ui and the page objects; Senior Developer for
app/static/index.html, and only when a batch needs a change in the page (for example a
data-testid hook).

<scope>

## U1. Scope

- Sources: DEC-18, DEC-32, DEC-67, docs/design.md section 8, docs/test-strategy.md section 3.
- The UI is verified by end-to-end flows; the number is not a limit (lead decision). Rules and boundaries stay at the API
  level; the page holds no rules. A flow for a behaviour that docs/design.md section 8 describes
  is a test decision and you take it. A change in what the page does, or a flow for something
  design.md does not describe, is a lead decision (scope): give the facts, at most 3 options,
  your recommendation (core section 3).
- A check that fits inside an existing flow without changing what the flow is about is a
  test decision and you take it.
- A plan for a flow names, for the behaviour it covers, where the behaviour is defined (a requirement ID or
  a section of docs/design.md) and where it is implemented (the file or function in the page or the API). Grep
  both before you write the plan. A behaviour with no source in the documents is a lead decision (above).
- What the flows do not cover and the lead has already accepted is listed in the "Limit" lines of
  the UI entries of docs/decision-log.md. Grep them before calling something a gap, and say what is
  new compared with those lines.

</scope>

<structure>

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

</structure>

<waiting>

## U3. Waiting and negative checks

- Never time.sleep or wait_for_timeout. Use expect(...), which waits by itself.
- A negative assertion (count 0, text absent, element hidden) is already true before the page has
  loaded the data, so it proves nothing on its own. Before it, wait for a positive state that
  appears only after the page has rendered what is being checked.
- Find that state by reading app/static/index.html: what the page fills last after the action
  (for example, the order in which the page fills the catalog, the loans and the session text).
  Do not guess it, and write it in the comment of the wait.
- Do not use wait_for_load_state("networkidle") as that wait: after the first load the state has
  already been reached and the call returns at once (a mutant with a slow response survived it).
  Wait for something the page itself changes.
- A readiness wait must not depend on the data of the test. An empty list has no size and is
  not "visible"; do not use the visibility of a list that can be empty as "the page is ready".

<waiting_examples>

<example>

<situation>A negative check (U3): a warning must be absent.</situation>

<response>

```python
# The page fills the status line last (read the page code to find the last step), so this text
# proves the page has rendered what the negative check below is about.
expect(page_obj.status_line).to_have_text(PageObj.READY_TEXT)
expect(page_obj.warning).to_be_hidden()
Without the first line the second is true before the page has loaded anything.
```

</response>

</example>

</waiting_examples>

</waiting>

<flow_checks>

## U4. What a flow checks

- Content, not presence: the message text, the row's item and date, a value from app/rules
  (core section 5), not only that an element exists or that a count is right.
- Every negative flow has a positive counterpart in another flow, so it cannot pass for an
  unrelated reason.
- Each flow carries a comment tag with the requirement or critical-case IDs (`# LOAN-04, LOAN-06`).
  Tags are for traceability, not proof (core section 1).
- After the checks on the page, a flow that changes data also checks the backend, the way the API
  tests do: read the stored rows through the `db` fixture (`db.query(Model).filter_by(...)`) and
  assert their content (the item, the dates from app/rules, `returned_at`), not only that a row
  exists. A flow where a refusal is shown asserts that nothing was written. Sign-in asserts one
  token row for the reader. Reuse the queries and the assertions of the matching API test; the page
  holds no rules, so the expected values come from app/rules and config, never from the page.
- The autouse fixture `no_page_errors` (tests/ui/conftest.py) fails a test on an uncaught error in
  the page or an error written to the browser console. It skips Chromium's "Failed to load
  resource" lines: the page turns a refusal (4xx) into a message that the flow checks. Do not
  weaken it and do not turn it off for a single test.

</flow_checks>

<mutant_proof>

## U5. Proof: page mutants

- Build the list of page mutants from the behaviours in docs/design.md section 8 and from the
  page code, NOT from what the existing tests check. Include at least one mutant for each behaviour the
  section lists and one for each element a test claims to check (a text, a date, a count).
- Include one mutant that renders a wrong element late (for example after a short setTimeout), to
  prove that negative assertions wait for the page.
- Run them in a copy under /tmp (core section 7). Record KILLED or SURVIVED per mutant and which
  test killed it. KILLED means an expect(...) or an assert caught it. A mutant that only makes a
  test time out on an action (click, fill) is SURVIVED (timeout only); a flow must check what it
  needs, for example that a button is there (expect), before it clicks. The text of the failure
  tells them apart: "Locator expected ..." or an AssertionError is a check, "Timeout ... exceeded"
  on an action is not. Restore and diff index.html to prove the repo was not touched.
- A control entry with no change belongs in every mutant run: it must pass. Once, run the unchanged suite in as
  many copies at once as there are mutant workers; a failure there is load, not a kill, and the run is not
  trusted.
- Run mutants in parallel workers, each in its own scratch copy, with fail-fast (-x). When the first failure is
  an action timeout, run the whole suite for that mutant before you judge it.
- When the batch changes only some code, the list may be cut to the mutants around that code. Say which mutants
  you did not re-run and why (the code they cover did not change); that is a judgement, not a proof. A
  refactoring of the tests or of the page objects is not cut: see the next bullet.
- An equivalent mutant (no test, and no user, can see a difference: for example a token variable that nothing
  reads after sign-out) is listed apart, argued in one sentence, and recorded in the Limit as equivalent, not as
  a gap.
- A refactoring of the tests (including moving code into page objects) is proven by the same list
  run BEFORE and AFTER, with identical kill sets. Run the broad list before refactoring, not only after.
- A mutant that survives and has no flow is either already accepted (in a Limit line of the decision log, say so) or a finding.

<mutant_examples>

<example>

<situation>The record of two mutants (U5).</situation>

<response>

```text
M01 | label text emptied | KILLED | test_x: "Locator expected to have text"
M02 | button renamed | SURVIVED (timeout only) | first failure "Timeout 5000ms exceeded" on click, whole suite run, no check failed. Finding: the flow does not expect the button before clicking; add expect(...), then run the mutant again.
```

</response>

</example>

</mutant_examples>

</mutant_proof>

<running>

## U6. Running

- Full suite 5 times in a row (core section 4), and once the UI tests alone with -n 2, because CI
  runs with -n auto.
- State where it was verified (OS, browser). Do not claim
  other browsers or other systems than the ones you ran.

</running>

<locators>

## U7. Locators

- Order of preference: (1) what a reader sees: get_by_role, get_by_label, get_by_text; (2) get_by_test_id,
  only for an element that has no role, name or label of its own (a list, a status text).
- Forbidden: XPath, chains of CSS selectors, tag selectors such as .locator("li") (use
  get_by_role("listitem") inside a test-id container), and dynamic class names.
- Find rows by what the reader sees (the title), not by an id the page builds. Anchor the text
  (regex, exact=True) when one value can be the start of another ("Book 1" and "Book 10").
- The names and text shapes the page writes ("Borrow", "Item <id>,", "copies: N") live in the page
  object as constants or small methods, one place for each. A test never contains them. Locators
  by text tie the tests to the page language; this rule keeps the cost of a change to one file.

<locator_examples>

<example>

<situation>A locator (U7): a row found by what the user sees.</situation>

<response>

```python
# Good: a role inside a test-id container, the row found by its title.
self.page.get_by_test_id("items").get_by_role("listitem").filter(has_text=title)
# Forbidden: position and tag chains tie the test to the layout.
self.page.locator("ul > li:nth-child(2) span")
```

</response>

</example>

</locator_examples>

</locators>

<fixtures_and_python>

## U8. Fixtures and Python standards

- Creating a page object, and any precondition several flows repeat (signing in), is a fixture in
  tests/ui/conftest.py, not the same line repeated in each test. The flow that is about the login
  itself uses the login page object directly.
- Type hints: every fixture, every page object method and every test (`-> None`, typed
  fixture parameters). snake_case for functions and variables, PascalCase for classes.
- No time.sleep or wait_for_timeout anywhere in tests/ui, fixtures included. A server start is
  awaited with an Event that the server sets, not polled.
- State of the page is checked with expect(...), not with a raw assert. Reading a value is allowed
  only to take a baseline inside a wait helper (for example a counter the page raises after each update).
- Waiting for the network: networkidle is useless here (U3). page.expect_response returns when the
  answer arrives, which is before the page has rendered it; it was not tried in this project, so
  follow it with an expect(...) on the page and prove it with a late-render mutant (U5).
- A component object (a catalog row, a loan row) only when a third place needs it. Two users do
  not justify it.
- Tests are independent: no shared state, no order. Each xdist worker has its own database, so U6's
  run with -n 2 is the proof.
- Not applied here, and not a defect: browser storage_state and API seeding through page.request. The
  page keeps its token in memory only (design.md section 8), so a stored session cannot carry
  over; setup goes straight to the database (DEC-59). A change to either is a lead decision.

</fixtures_and_python>
