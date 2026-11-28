# Scoring rubric: a Task or Bug description against the house style

Use this to grade a drafted Task or Bug description, and to check the skill by scoring its output against the team's
own real items. A real item is the reference for register and terseness: grade against the house style the real items
show, not a byte-for-byte match with one item that may itself be imperfect. Word count is not a criterion; concision is
judged as proportionate to the source.

## How to score

Score each of the 7 dimensions 0, 1 or 2 using the anchors below. The total is out of 14.

- **2, meets:** matches the house style; a developer could act without asking.
- **1, partial:** right idea, one clear miss.
- **0, fail:** wrong or absent.

**Gate.** All three must hold to call the description good:

1. Total of 11 or more out of 14, and
2. D1 (intent) at least 1 and D2 (no fabrication) at 2: a description that misreads the ask or invents facts fails
   whatever its total, and
3. No dimension at 0.

## Dimensions

**D1: Intent fidelity** (gated). Captures the same underlying request or problem and the core ask.
- 2: same intent, nothing essential missing. 1: intent right, a secondary ask dropped. 0: misreads or omits the point.

**D2: Factual coverage, no fabrication** (gated, must be 2). Every source fact, link, name and constraint is present,
and nothing is invented (no added scope or product names, inferred relationships, procedural steps, or acceptance
criteria absent from the source).
- 2: complete and faithful. 1: a fact or link dropped, or a minor embellishment. 0: a material omission or an invented
  fact.

**D3: Title.** A short noun phrase or short imperative that locates the work, with no stuffing (identifiers, counts,
region parentheticals, `X and Y` compounds). Bugs may name when or where.
- 2: terse and locating. 1: right intent but padded, compound or like a commit message. 0: misleading or unusable.

**D4: Shape fit.** The right shape for the work and no heavier than needed: lean (context and ask), bug (reproduction
or link), structured (As / I want / So that and Notes). No invented Given/When/Then where there is no behaviour.
- 2: the right shape family. 1: workable but over- or under-structured. 0: the wrong shape.

**D5: House conventions.** The markup the house style sets, inline links, why before what.
- 2: all honoured. 1: one slip. 0: several slips.

**D6: Concision and register.** Length and voice proportionate to the source: no scene-setting padding, no ask
restated in both prose and bullets, clipped fragments kept.
- 2: matches the source's economy. 1: noticeably padded or inflated. 0: bloated beyond recognition, or hollowed out.

**D7: Verbatim preservation** (2 when not applicable). When the source is the content it is preserved: a forwarded
outside request kept as a quote, a machine event pasted under **Event data**, named people kept named.
- 2: preserved, or not applicable. 1: partly paraphrased, or a name turned into a role. 0: the source rewritten away.

## Reading the score

- **13 to 14 and the gate:** ships as is.
- **11 to 12 and the gate:** good; minor polish.
- **Under 11, or any gate breach:** revise before use, naming the failing dimension.

When checking the skill across a sample, report the mean per dimension and the share of descriptions passing the
gate, not only an average total: a high average can hide a fabrication.
