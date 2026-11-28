# Calibration examples: Task and Bug descriptions

Invented items, one or more per shape, written in the default house style. They show length and register: most
are a few sentences. Replace them with the team's own when the team's house style names better ones.

## Lean tasks (context, then the ask, optional bullets)

**Title:** Raise the export job timeout

```
The nightly export has timed out three times this week since the orders table grew.

Raise the job timeout to 15 minutes.
```

**Title:** Rotate the mail provider key

```
The key in the password manager expires on the 30th.

- Create the new key and update the secret in every environment
- Confirm a test email sends from each environment
- **Speak with <name> before starting**: the old key is also used by the reports job
```

**Title:** Spike: search response times under load

```
Search slows down on sale days and we do not know where the time goes.

Measure a sale-day load against the test environment and write up the three slowest steps with numbers. Output: a
one-page note, no code changes.
```

## Bugs (reproduction or source link, plus the affected surface)

**Title:** Guest checkout loops back to the first step

```
With the guest checkout toggle on, a new customer who completes the address step is sent back to the first step,
with the email field locked.

Mobile web on two browsers, production and the test environment.
```

**Title:** New mobile crash since Thursday the 17th

```
Crash on opening an order from a push notification, about 40 a day since the 17th. Started with the release that
moved notifications to the new handler.

<link to the crash report>
```

## Structured tasks (frame, Notes, scenarios or fields)

**Title:** Monthly order metrics for finance

```
**As** the finance team
**I want** a monthly extract of completed orders
**So that** we can reconcile revenue without querying the database by hand

**Notes:**
- **We need the first file by the 5th**
- Ignore test accounts (emails ending in the test domain)
- Out of scope: refunds, tracked separately

**Fields required:**
**Order**: id, completed at, total, currency
**Customer**: id, country

**Example:** orders-2026-10.csv
```

**Title:** Retry partner webhooks that fail

```
**As** a data partner
**I want** a failed webhook delivery to be retried
**So that** a short outage on our side does not lose an order update

**Scenario: A failed delivery is retried**
Given a webhook delivery that failed with a timeout
When the retry schedule runs
Then the delivery is sent again, up to 5 attempts

**Scenario: The last failure is recorded**
Given a delivery that failed on its 5th attempt
When the retry schedule runs
Then no further attempt is made
And the delivery is marked "failed" with the last error

**Technical detail**
- Delivery worker: `src/webhooks/deliver.ts:88`
- The timeout rate during last month's outage was 3% of deliveries
```

## What to take from these

- Default to short. Only data, reporting and integration items grow into the story frame.
- Why first: almost every item opens with the problem or the reason, then the ask.
- Bugs are either a crisp reproduction (trigger, step, surface) or a link to where the detail lives, with when it
  started, often in the title.
- Deadlines, priorities and people to loop in are stated explicitly, often in bold.
