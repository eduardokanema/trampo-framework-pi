# Review suppressions

Classes of finding the team's people rejected again and again, dropped or downgraded in code after a reviewer writes
its findings (`review_check.py --suppressions`, and the review agent before it posts). Removing a row undoes it. A
row is added only from evidence: how many times the class was raised and how many times people rejected it. A
security finding is never suppressed or downgraded, whatever a row says.

One rule per table row: `| id | action | category | path | title | reason |`. `action` is `suppress` or
`downgrade:<BLOCKER|MAJOR|MINOR|NIT>`; `category` is a finding category or `*`; `path` is a glob or `*`; `title` is a
case-insensitive regular expression, with a literal bar written `\|`; `reason` gives the evidence. The first matching
`suppress` wins over any downgrade, and a downgrade never raises a severity.

| id | action | category | path | title | reason |
| --- | --- | --- | --- | --- | --- |
