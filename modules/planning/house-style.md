# House style for work items (default)

The planning skills read this file unless the project's CLAUDE.md or AGENTS.md names the team's own, in a line such
as `House style for work items: docs/house-style.md`. To change a default, copy this file into the project, edit it,
and add that line. The team's file wins over these defaults and over the skills.

## Item types

- **Story:** builds a behaviour a named person can see.
- **Task:** everything else: a removal, a chore, a release, a spike, a config or data change (even one a user
  notices), a change no user sees.
- **Bug:** something already built behaves wrong.
- **Epic:** a bundle of items that serve one reason. It has no iteration, no points and no assignee.

## Planning window

An item is created only when it can start in the current iteration or one of the next two. Anything later is listed
under "Later" with the date or decision it waits for, and joins its epic when it can be scheduled.

## Points

- Scale: 0.5, 1, 2, 3. A 5 is not a size: it means "split required" and blocks the item until it is split.
- The target for every item is 3 or less.
- Bugs get no points.
- Points measure complexity, uncertainty and surface, never time.

## Reference items

The team's own sized items, two or three per bucket, for the estimate to compare against. Add a row when an item is
done and the team agrees its size was right. An empty table means the estimate names no nearest item.

| Points | Item | What it did |
| --- | --- | --- |

## Markup

- Descriptions are Markdown: `-` bullets, `**bold**` section labels, no `#` headings inside a description.
- Technical detail (file paths, line numbers, query output, root-cause traces) goes last, under a **Technical detail**
  label, collapsed when the tracker can collapse a section.
- The story frame is `As <actor>` / `I want <capability>` / `So that <reason>`.
- Link the real source: the dashboard, the document, the endpoint, the crash report.

## Acceptance criteria

- LEAN is the default depth: a one-line story, one to three scenarios, exact copy quoted, the design linked.
- FULL is for money movement, a decision about a person (approve, decline, refer), regulated output, personal data
  newly exposed or moved, a field contract with another system, or persistence the team relies on.
- Each class of mistake found in the team's own items (at a premise check, in a review) is added here as one rule,
  and every draft keeps it.

## Drafts

Drafts are written as files in the repository where the work is tracked, at the path the person names. With no path
given, ask once.
