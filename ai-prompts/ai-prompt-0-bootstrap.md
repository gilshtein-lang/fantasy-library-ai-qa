# Prompt: new chat bootstrap — Fantasy Library

**When to use:** the first message in a new chat, if there's no Claude Project
with `ai-context.md` already attached as project knowledge (if it is there,
drop the "read the attached" phrasing — Claude will find the file itself).

**Attach to the message:** `ai-context.md`, the current project archive/zip, or
a link to the repository.

---

```
Continuing the Fantasy Library project. Read the attached ai-context.md — it's
a compressed replacement for docs.zip and the previous session note; it holds
spec/critical-cases/test-strategy, the current code and test state, and the
working rules (the default mode is "Senior Developer + QA Engineer" — see
ai-prompt-1-developer-qa-engineer.md).

Documentation freeze is in effect: docs/*.md stays untouched, work happens on
code, tests, and openapi.yaml.

[Attached: ai-context.md, the current project zip/archive, or a repository link]

Start with: [LVL / CAT / closing specific findings / other — I'll say separately].
```
