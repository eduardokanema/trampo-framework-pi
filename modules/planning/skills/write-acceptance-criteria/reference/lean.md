# Lean acceptance criteria

The default depth for ordinary product stories. Good lean cards look the same across teams:

- **One-line story.** `As <role>` / `I want <capability>` / `So that <reason>`. Roles are short: `As a member`, `As
  finance`, `As the billing service`.
- **One to two scenarios, three at most.** Only a compliance or reporting item, where each scenario is a distinct
  regulated output rule, needs more.
- **Exact copy quoted in `Then`.** Status labels, help text, email bodies and subject lines are pasted verbatim so a
  tester can match the string.
- **Design is a link, not a spec.** A link to the design or an embedded screenshot stands in for any layout
  description.
- **Almost no meta.** No Notes, Definition of Done, Open Decisions, personal-data or blast-radius sections. At most a
  short Requirements block of one or two terse bullets pinning a hard rule the developer could not infer.
- **Several blocks under one scenario are fine.** Two or three Given / When / Then blocks under a single `Scenario N:`
  group closely related steps without inflating the scenario count.

## The six lean rules

1. One-line story (As / I want / So that).
2. One to three scenarios: the happy path plus the single alternate that carries real risk. More than three is a sign
   it is more than one item.
3. Quote exact user-facing copy in `Then`.
4. Link the design; do not describe it.
5. Trust the developer to discover the implementation: no field names, payloads, statuses or file paths unless a hard
   rule must be pinned, and then one terse bullet.
6. Raise open questions, slicing and risk limits with people (a comment or a message), not in the description.

## Template

```
As <role>
I want <capability>
So that <reason>

<design link or screenshot, optional>

Scenario 1: <descriptive name>
Given <state>
When <single action>
Then <observable outcome, exact copy quoted>

Scenario 2: <the one alternate that carries real risk, only if warranted>
Given ...
When ...
Then ...
```

The ceiling for implementation detail on a lean card is a couple of bullets pinning a rule the developer could not
infer:

```
Requirements:
- Amounts are accepted in steps of 50 only
- Round the entered amount to the nearest 50 before checking the minimum and maximum
```

## Worked example: manual expense entry

A FULL draft of this feature ran to eleven scenarios and four meta sections. The lean card that survives trimming:

```
As a claims reviewer
I want to enter a claimant's monthly expenses by hand
So that I can assess a claim on correct figures when the bank feed is incomplete

Scenario 1: The reviewer enters expenses by hand
Given a claim whose bank feed is incomplete
When the reviewer enters the claimant's monthly expenses and saves
Then the entered figures are saved against the claim

Scenario 2: The assessment uses the entered figures even when the feed is empty
Given the reviewer has entered expenses by hand
And the bank feed returned little or no data
When the claim is assessed
Then the assessment uses the entered figures

Scenario 3: Figures are locked once the claim is assessed
Given the claim has been submitted for assessment
When the reviewer opens the expenses section
Then the entered figures are shown read-only
```

What came off (field names, the payload shape, statuses, test accounts, the unauthorised and personal-data scenarios,
the slicing, the Definition of Done) was either discoverable by the developer or belonged in a comment. The one
non-obvious rule worth keeping was "use the entered figures **even when the feed is empty**" (Scenario 2), because it is
the reason the item exists.

## When to leave lean

Go FULL (the workflow in `SKILL.md`) when the item involves money movement or a decision about a person, regulated
output, personal data newly exposed or moved, a field contract with another system, or persistence the team relies on.
Keep the extra rigour in the description only where it is a testable `Then`; push context to comments.
