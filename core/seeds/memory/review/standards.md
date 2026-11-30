# Review standards

The team's own standards a review checks every change against. A finding that breaks one cites its id at the start
of its body (`std-01: ...`) and takes the standard's severity when it names one. A standard is added when a person
agrees to it, often from an accepted candidate in `memory/review/lessons.md`.

    ## std-01 <the rule, in one line>
    **Why:** what goes wrong when it is broken.
    **Evidence:** how often findings of this class were raised, and what people did with them.
    **Applies to:** the paths or kinds of change it covers.
    **Severity:** the severity a finding under it takes, or the rubric's.
    **How to apply:** what a reviewer looks for.

## std-01 A comment says why, never what (seed)
**Why:** a comment that restates the code rots: the next edit changes the logic and leaves the prose asserting the old behaviour.
**Evidence:** none yet; the team records how often findings under it are raised and kept.
**Applies to:** every changed or added comment.
**Severity:** the rubric's.
**How to apply:** default to no comment; keep one only for a constraint, a partner's documented behaviour or a race being defended. Flag change narration and any comment that restates a condition. When an edit falsifies a comment, fix or delete it in the same edit.
