# Testability pitfalls: worked before and after

Two gaps survive review more often than any other, and both cause rework: a **persistence requirement that never
becomes a `Then`**, and a **scenario gated on a vague state class**. Both read fine to a person but leave the
implementer guessing, and the guess is where the bug lands.

---

## Pitfall 1: persistence left out of the `Then`s

The brief says some data must be stored. It is mentioned in Requirements or Notes, and the scenario asserts only the
visible or alerting effect. The implementer then has no contract for where the data lives, invents a fragile
mechanism, and it silently does nothing.

**Bad:** persistence implied in Notes, never asserted.

```
Scenario: A renewal that keeps failing is stopped and alerted after the last retry
Given a subscription renewal that failed on its final permitted retry
When that final retry is processed
Then the renewal status is set to "failed"
And an alert is raised that includes the retry count and the last cause

Notes:
- Only the attempt count and the last cause are stored (not the raw response).
```

Where it breaks: "are stored" on what record, in which field? A tester cannot test it, and the implementer writes the
cause onto an object that has no such field, where it stays empty forever. Nothing fails loudly.

**Good:** persistence is a `Then` naming the record and the field.

```
Scenario: A renewal that keeps failing is stopped and alerted after the last retry
Given a subscription renewal that failed on its final permitted retry
When that final retry is processed
Then the renewal record status is set to "failed"
And the renewal record stores "retryCount" set to the total number of attempts
And the renewal record stores "lastErrorCause" set to the last categorised cause
And an alert is raised that includes the retry count and the last cause
```

Rule: if the brief says **store, record, persist or track**, there is a `Then` that names the record and the field.
Notes carry context, never the testable contract.

---

## Pitfall 2: a scenario gated on a vague state class

A scenario aborts, rejects or proceeds "if the record is still in the right state". The class ("processing",
"active", "pending", "resolved") is never resolved to concrete values, so the implementer picks a predicate, and picks
wrong for a status the author never listed.

**Bad:** an untestable state class, and no coverage of the in-progress case.

```
Scenario: A retry is abandoned if the renewal is no longer pending
Given a renewal scheduled for an automatic retry
And before the retry runs its status is no longer in the error or processing state
When the scheduled retry runs
Then no further attempt is made
```

Where it breaks: "no longer in the error or processing state" is implemented as "status is not error". That also fires
for a renewal whose status is "retrying" (a processing state the author lumped in), so a legitimate retry is silently
abandoned and the renewal hangs.

**Good:** the exact states listed, in-progress states excluded, the concurrent case covered.

```
Scenario: A retry proceeds while the renewal is still in progress
Given a renewal scheduled for an automatic retry
And its status is "error" or "retrying"
When the scheduled retry runs
Then a further charge attempt is made

Scenario: A retry is abandoned once the renewal is resolved (concurrent change)
Given a renewal scheduled for an automatic retry
And its status is one of "paid", "cancelled", "refunded"
When the scheduled retry runs
Then no further attempt is made
And the renewal record and the subscription status are left unchanged
```

Rule: name the exact state values on both sides of the branch. List the states that **proceed** and the states that
**abort**, and add a scenario for every existing related state the feature touches, especially an already resolved
record (concurrency) and one part-way through.

---

## Where the other rework comes from (not an AC problem)

When a handed-over item still needs many review rounds, most of the remaining causes are not about the criteria: the
criteria are deliberately behavioural and say nothing about infrastructure. These belong in the developer-facing
technical note, not in the scenarios:

- the exact files and framework to change (name them: a repository often carries two ways of doing one thing);
- literal resource identifiers (queue, topic or table names, with or without an environment suffix), not
  descriptions;
- the existing control flow being rewritten (for example an error handler that sets a result and then falls through),
  documented so it is preserved;
- no half-prescribed mechanism ("reuse the existing counter"): either specify the robust design fully or say nothing
  about the mechanism. A half-steer reliably produces the bug it half-warned about.

Keep these in the technical note. Putting them in `Then` steps breaks "do not scope to implementation details".
