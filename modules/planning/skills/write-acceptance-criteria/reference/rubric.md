# Acceptance criteria rubric

Score each metric 0 to 10 (0 absent or wrong, 3 weak, 7 good, 10 exemplary). The total is the sum, out of 100. On top
sits a pass or fail house-style gate.

| # | Metric | What it measures | Grounded in |
|---|--------|------------------|-------------|
| 1 | INVEST | The story is Independent, Negotiable, Valuable, Estimable, Small, Testable | INVEST |
| 2 | Gherkin syntax | Given / When / Then / And in the right order and use | The Gherkin reference |
| 3 | Atomicity | One behaviour per scenario; one rule per Given / When / Then block | Single responsibility |
| 4 | Testability | Specific, measurable assertions; exact copy and numbers quoted | SMART criteria |
| 5 | Clarity and concision | Plain language, no vague terms, short steps | Plain-language writing |
| 6 | Declarative and observable | Hides implementation and UI mechanics; `Then` asserts observable outcomes | Declarative Gherkin practice |
| 7 | Edge and failure coverage | Happy path plus boundary, failure and negative cases | Boundary-value analysis, equivalence partitioning |
| 8 | Completeness | The criteria fully define the change; nothing material is implicit | Criteria as the contract |
| 9 | Format decision | Behaviour gets scenarios, content or UI gets text and a diagram; no fabricated scenarios | The decision rule in `SKILL.md` |
| 10 | Business value | The So that states real user or business value | Jobs to be done |

House-style gate (pass or fail): follows the Purpose, design link, Scenario, Notes skeleton (or the house style's own)
with quoted copy, explicit negatives and system side effects. A fail is discarded whatever its score.
