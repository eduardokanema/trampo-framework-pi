# Story-point definitions

The full rules behind `SKILL.md`: terms, drivers, the bucket lists, heavy items, split triggers, split lines and
tie-breaks. A point measures complexity, uncertainty and surface, read from the item's text, comments included. The
team's reference items live in its house style, not here.

## Terms

- **Behaviour:** one distinct Given/When/Then outcome or one distinct screen state. Static copy or image sections built
  from a design count as one behaviour in total. The listed cases of one pure function (input to output, no UI, no
  stored state: a URL builder, a formatter, a mapping) count as one behaviour in total. A form's field list is one
  behaviour, and variants of one form (the same form reached from two buttons, a version with one extra field, a
  prefilled confirm version) count as one behaviour each, not one per field. A form's validation rules (lengths,
  formats and error messages, even when they differ per state or document type) are one behaviour with the form.
  Closing or dismissing a pop-up (Cancel, X, "Got it", tap outside) is part of that pop-up, not a behaviour of its own.
  Panels and alerts built in an existing dashboard tool over existing metrics are one behaviour in total. A change
  listed outside the scenarios (a Note, "also rename X") is a behaviour. On a release item (its only change is turning
  on a toggle or releasing work built in other items), the list of things to re-check counts as one behaviour in total:
  see tie-break 6.
- **Reuse:** when the item says the mechanism already exists ("same logic as", "the endpoint already exists", "via the
  same API", "existing script", "the backend already has it", "existing functionality"), the reused part adds no
  driver and no new part. **Reuse removes drivers, never behaviours:** a scenario the item lists as acceptance criteria
  counts toward D4 and H2 even when marked "existing functionality", because it is retested.
- **Deployable:** a separately deployed app, repository, service or site domain.
- **Drivers** (read from the item's text):
  - **D1 New external integration:** code that calls a partner or vendor the product does not call yet: the item sets
    up access (an account, credentials, an SDK, a sandbox) or says the partner is new. Not D1: a new call, a new field
    or a new webhook event on a partner the product already calls (its client, credentials or webhook endpoint exist;
    treat a named partner as already integrated unless the item sets up access or says it is new); score its
    behaviours, plus one driver (D1, never H1) when the product does something different for each of 3 or more of that
    partner's statuses or results. Not D1 either: connecting two hosted tools through their built-in integration (build
    status to a chat channel, a webhook URL pasted into a vendor console); that is a config change, 0.5.
  - **D2 New persisted shape:** a new table, an entity with its own lifecycle, a service, a generated file or report, or
    stored state (a lockout period, a cache store, a per-user hidden list). One added field, column or status value on
    an existing record or form is not D2.
  - **D3 Coordinated change in two deployables:** one behaviour that needs matching changes in two deployables: an API
    contract between them, data that must stay identical in both, or a session that crosses them. Not D3: the same copy
    on two sites, independent small fixes in two places, or an app release whose server side is one value.
  - **D4 Many behaviours:** 4 to 8 behaviours. More than 8 is heavy (H2).
  - **D5 Production data operation:** a script or bulk run that creates or changes production records, or a production
    infrastructure change. Not D5: re-triggering an existing admin action (resend, retry, rerun) with no data
    preparation, or a schema change shipped through the app's normal migrations.
  - **D6 Open cause or open approach:** the item asks to investigate, describes several symptoms without a cause, or
    proposes the approach loosely ("something more dynamic like", "we should design a solution", "find a way to", "we
    need a way to"). Adds one bucket to the likely fix (step 10 of the decision procedure).
- **Never a driver:** a flagged or blocked status, waiting on design, content or a partner to deliver something, retest
  effort, or release choreography (store submission, manual release, forced update, toggle turn-on). These describe
  scheduling, not size. They also never fire the single-pass limb of a 5; see the tie-breaks. Nor is a capability that
  already exists in code but is inactive in production (a flag that is off, a feature or integration not enabled)
  unless the item turns it on: it adds no driver and no behaviour, even when the item's change sits beside it.

## 0: no impact on the product or internal processes

Internal tooling items with no product or process effect.

## 0.5

A one-liner that is really easy to test, like a quick config change. The item gives the whole change and the engineer
chooses nothing beyond one obvious value. Any of:

- An exact text, link, image, style class, colour or list entries supplied in the item, on one page or component, or
  the same text on up to 3 pages or sites. Different texts on 2 or more screens is 1.
- A text, link or promo block placed on one page or component where the item names the place and the target but not
  the final copy: still 0.5, the copy is supplied later and moves nothing.
- One config value in one place (a timeout, a limit, a period, an alarm setting), even when the item only says "too
  low" or "too high".
- A fixed change to one value sent to a vendor or partner (a prefix, a code, a constant, one supplied list entry),
  where the item states the new value.
- Connecting two hosted tools through a built-in integration (a build notification to a chat channel).
- Removing or disabling one element of the team's own code: a redirect, a validation, a widget, an alert.
- Logging or one alert at one point, or a yes/no health check.
- Tolerating one named error condition (ignore a named status code, skip a named case).
- Re-triggering an existing admin action (resend invites, rerun a job) for a named scope.

Otherwise the item is at least 1. In particular, these are 1, not 0.5:

- the engineer must choose something: declarations or reasons, which resources, a threshold, where the fix goes;
- the item describes a symptom and not its cause (a visual misalignment, wrong output);
- the change spans two deployables, other than copy and images;
- it disables a business process (approvals, payments, sign-ups), which needs a guard and a way back;
- "ensure X is set up", where X may have to be created;
- it adds a condition the code must evaluate (a toggle check, a per-brand variant);
- it removes a library or SDK from an app (score it like a dependency bump);
- the wording is produced at run time rather than placed (an assistant's answers or routing), or a value sent to a
  vendor must be derived, parsed or mapped rather than set.

## 1

- One behaviour change in one place of one app: a toggle split, a flow step removed, a rule threshold or status
  definition changed, a guard plus an alert, a rate limit through an existing library, one new field on an existing
  form.
- Reuses an existing mechanism (rules engine, toggle system, report, dashboard tool, library, existing endpoint). At
  most 3 behaviours, no driver.
- Also 1: one dependency bump with no API change described; a vendor API or SDK version migration where the item names
  the replacement (a legacy API to its successor, a migration guide, a deprecation date) and one call site; a dashboard
  from existing data; new columns on an existing report; a narrow investigate-and-fix whose likely fix is one line or
  one column; several independent small fixes whose causes the item names (score the largest, they do not add up); one
  pure function with fully specified cases.
- **Empty description:** 1, low confidence, unless the title alone names a 5 trigger, or states one exact config value
  in one place (the setting and its new value), which is 0.5. An item whose comments describe the work (its scope,
  parts or approach) is not empty: score the comments as the description.
- **Up to 2:** any driver, or 4 or more behaviours, or a vendor version migration that changes call shape in more than
  one place. **Down to 0.5:** the 0.5 list above.

## 2

- 1 to 2 drivers, or 4 to 8 behaviours, approach known.
- Typical: a new endpoint plus its permission check; idempotency in a webhook or job; a paginated list screen; 3 to 5
  notifications on existing channels; a landing page from a design behind a toggle; routing rules added to an existing
  integration behind a toggle; a new scheduled data job with an initial-run mode; a production bulk import or cleanup
  run until it passes; documentation for several components.
- A spike, prep or planning item with one stated output (a benchmark, a working prototype, a decision record).
- One flow, no new partner, no rollout plan.
- **Up to 3:** a heavy item, or 3 or more drivers. **Down to 1:** one condition in one file, however long the item.

## 3

- 3 or more drivers, or any one heavy item:
  - **H1** New external integration (D1) with status or branching logic. Mapping a few statuses from a partner already
    integrated is behaviours, not H1.
  - **H2** More than about 8 behaviours in one item (one component, one endpoint or one notification set), "existing
    functionality" scenarios included.
  - **H3** Language-runtime or package-set upgrade of one service, with a regression plan.
  - **H4** Production migration: a script that copies or transforms a whole table or all active records between
    stores, or an infrastructure migration whose item holds the rollout and rollback plan.
  - **H5** A business flow branching on a decision outcome about a person (a score band, approve or decline), with a
    returning-user path. Not H5: an onboarding, application or link status (resume where the user left off, attached,
    expired, invalid, activated or not) with a returning-user path. Count those as behaviours.
  - **H6** A new small service plus the UI that consumes it.
  - **H7** A pipeline fix needing an architecture change.
  - **H8** A new sign-in, sign-up or session flow that crosses two domains or apps (the user leaves one and must land
    back on the other with their result). Applying an existing cross-domain mechanism to another entry point is reuse,
    not H8.
  - **H9** A date or money calculation with 4 or more interacting permutations (payment frequency by billing period,
    a holiday by cycle length).
  - **H10 Open-ended:** a metric to improve (score, speed, cost) with no changes named; or a spike, prep or planning
    item with two or more outputs (a data set, a presentation, a backlog of items).
  - **H11 Sensitive gate:** a new check that proves who the user is (a passcode, a second factor or
    re-authentication) or that can stop money going out (a payout, withdrawal, refund or transfer), or a bypass of an
    existing authentication, authorisation or money-out check, enforced at 3 or more existing call sites or entry
    points. Each place is retested allowed and refused, and one missed place lets money or access out. Not H11: one or
    two places; the permission check of a new endpoint; a new role or access rule; a bot check; field validation
    (formats, lengths, required fields) and form or copy changes on these paths. Score those as usual.
- **Up to 5:** any 5 trigger.

## 5: split required, not a size

A 5 is a policy, not a size learned from history: past 5s are hard to tell apart from big 3s by their text. The rule
leans towards flagging, because splitting an item that did not need it is cheap and letting a too-big item through is
not. A real 3 flagged 5 is an acceptable cost; a 1 or 2 flagged 5 is not. An item is a 5 when any of these holds:

- **Beyond 3:** it has two distinct heavy items (H1 to H11), or one heavy item plus a 4th driver. Heavy items are
  distinct only when they rest on different scenarios or behaviours: H2 together with H1, H5, H6, H9, H11 or drivers
  that come from the same scenarios (a calculation's permutations that are also its listed scenarios, a new service
  whose endpoints are the scenarios' screens, a gate whose call sites are the scenarios) is one heavy item, not two.
- **Not retestable in one pass:** the acceptance criteria themselves need a second release, a share of production
  traffic observed over time ("monitor it during the day"), or a partner's verdict as the pass condition ("send the
  sample to the partner to confirm"). Waiting for a partner or a person to deliver something before work starts does
  not count.
- **A split trigger:**
  - **T1 Platform-wide upgrade:** a framework major version, a language runtime and its framework together, several
    core libraries at once, one library loaded across many pages, an app store requirement forcing a framework
    upgrade.
  - **T2 New foundation plus use:** the item stands up, for production use, something that does not exist yet (a
    server, database, cluster, environment, app or console shell, auth layer, shared API-handling layer, query engine,
    base data store) and also builds or migrates something on it. Signals: "add the new server", "new console", "new
    app and auth setup", "create reusable API handling code", "we may need X set up for this". Not T2: a new small
    service with its own store plus the UI that consumes it, which is H6; one more cloud resource of a kind the product
    already runs and defines in code (a gateway, queue, bucket, function, topic), which is D2 or D5 at most; a proof of
    concept whose output is a demonstration, which is step 7 (2), or H10 (3) with two or more outputs.
  - **T3 Many consumers:** a storage or provider migration with many listed consumers.
  - **T4 Design and build in one item:** "analyse impact and recommend", "find, propose, execute", design plus
    approval plus implementation, with no approach stated. If the item states the approach, even briefly, use D6
    instead.
  - **T5 Many new parts:** new parts of three or more distinct kinds among: a new screen, a new endpoint, a new
    background or scheduled job (or a lock on one), a bulk pull from or push to an outside system, a new permission
    rule, a new stored entity or service. Count kinds, not instances: several parts of one kind count once (the screens
    or steps of one flow, variants of one form, several endpoints). Reused parts do not count. An internal module or
    helper inside the same app, and logging, metrics or alarms, are not new parts. Count pairs once: a job and the
    outside pull or push it performs are one part; a screen and the endpoints that only serve it are one part (the
    screen); a stored entity and the service that owns it are one part. So a new service with its store, its endpoints
    and its screen is H6 (3), not T5.
  - **T6 Vendor-forced replatform:** a vendor retiring a whole feature or product the team builds on, so the team
    moves to a different product or approach, or to configuration owned by another team. Not T6: a vendor retiring an
    API or SDK version where the item names the successor; that is a version migration (1 or 2).
  - **T7 Breadth:** a whole page built or rebuilt with 4 or more distinct regions (filters, results list, side rails,
    banners, widgets, sticky bars) and responsive variants the item states (two or more breakpoints, or separate
    mobile and desktop designs); regions alone are behaviours (H2 when more than 8). Or a new report or export whose
    figures come from 4 or more distinct data sources or transaction families. Repeated instances of one pattern (N
    emails on one channel, N fields copied from one source) are not breadth.

### Split lines

The pieces each trigger usually hides. Deliver them as vertical slices (`SKILL.md`, "Splitting into slices"): the
thinnest end-to-end path first, then one block or behaviour group per slice. Score each slice with the same procedure:
it must come out 3 or less, and a slice that would itself be a 5 is cut again.

| Trigger | Split into (each 3 or less) |
| --- | --- |
| T1 | a spike listing blockers and order; one item per version step or core library; deprecation fixes per area; a regression pass; each mobile platform separately; a compatibility shim first |
| T2 | a design and decision record; the new piece stood up with sample data; one item per piece of infrastructure; the first consumer or first screen; recovery notes |
| T3 | the new store and an adapter behind the old interface; consumers migrated in groups of 3 to 5; a backfill; the old path removed |
| T4 | a spike with a stated output; the build items written after it |
| T5 | one item per kind of new part: data model and service; screen or flow; endpoint; job and its lock; outside pull; permission check |
| T6 | vendor-side configuration with the owning team; the swap itself; parity gaps as separate items |
| T7 | page: the layout shell per breakpoint, then one item per region. Report: one item per source or transaction family, then the assembled report and its schedule |

## Tie-breaks

1. **Reuse against H2:** reuse removes drivers and new parts, never behaviours. Count every listed scenario, except one
   that only exercises an inactive capability the item does not turn on (see "never a driver").
2. **Vendor deprecation:** successor named and call shape known: a version migration (1, or 2 for several call sites).
   A whole feature or product retired with no named successor: T6.
3. **Single-pass retest against "never a driver":** the limb fires only when passing the acceptance criteria needs a
   second release, observed production traffic or a partner's verdict. A blocked or flagged item, or one waiting for a
   partner's sample or access, is scheduling and moves nothing.
4. **D6 against T4:** an open approach with no stated output is D6 (one bucket up); T4 needs design, approval and build
   in one item.
5. **Overlapping heavy items:** before counting two heavy items, ask whether removing the scenarios behind one also
   removes the other. If it does, they are one heavy item and the item is a 3.
6. **Release item against tie-break 1:** an item whose only change is turning on a toggle or releasing work built in
   other items is scored by that change (usually 0.5, or 1 when it adds a condition such as a per-site or per-cohort
   switch). Its regression or QA checklist re-checks behaviour other items built: that is retest effort, one behaviour
   in total, never H2.
