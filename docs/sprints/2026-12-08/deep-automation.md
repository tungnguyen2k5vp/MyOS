# Scheduled workflows and calendar timing — 2026-12-08

Schedules can now invoke an existing reviewed workflow using `action:"workflow"`, with interval, one-time, daily or weekly timing. Legacy interval schedule requests remain compatible. Main runtime was not opened, no schedule was enabled there, and no UI/templates/event-trigger code was changed by this slice.

## API/model contract

Existing `schedule_add(body)` accepts:

```text
action: health | git_refresh | github_refresh | disk_snapshot | backup | dependency_check | workflow
target_id: existing project/radar/workflow ID, or core for backup
name: optional1..120 chars
max_duration: optional integer1..120 seconds, default60
retry_limit: optional0..2, default0
enabled: optional boolean, defaulttrue (legacy behavior)
type: interval (default) | once | daily | weekly
timezone: UTC | Asia/Bangkok | Asia/Ho_Chi_Minh (defaults settings timezone)
```

Timing-specific fields:

- interval: `interval_seconds` integer60..31536000.
- once: `run_at` ISO datetime with explicit offset/Z. A past one-time deadline is one due slot, not a repeating job.
- daily: `at:"HH:MM"` local time.
- weekly: `at:"HH:MM"`, `weekday:0..6`, Monday0.

`Operations.schedule_preview(body, at=None)` is read-only and returns normalized timing fields plus UTC `next_run_at` and `misfire_policy:"one_due_slot_then_next_future_time"`. The coordinator may expose this through a preview endpoint. `at` is an optional aware datetime/ISO test reference, not a separate schedule field. Creation performs target validation independently. Cron expressions and other calendar/timezone types are explicitly unsupported; no arbitrary cron evaluator or command execution was added.

UTC and the Thai/Vietnamese zones are handled natively with fixedUTC/+07 offsets. Those supported zones have no current DST transition. This implementation does not claim historical timezone or arbitrary DST calendar support and needs no tzdata download. Due times are stored as normalized UTC ISO timestamps.

Pause/resume uses existing `schedule_toggle(id,enabled)`. Pause prevents future claims; it does not force-kill an in-flight action. Resume computes the next future recurrence from current time. A claimed one-time schedule cannot be re-enabled for another execution; create a new one-time schedule instead. Creation can explicitly use `enabled:false`; global scheduler_settings.enabled remains a separate safety gate.

## Claims, deadlines and trace

Each due slot is claimed in an immediate SQLite transaction. Its deterministic operation ID derives from schedule ID+slot. The next future recurrence is persisted before execution; a long downtime produces at most one due run, not an accumulated backlog. One-time schedules disable on claim, record `one_time_claimed_at`, and receive `completed_at` after the attempt finishes. They are never automatically retried after a crash.

Operation resource claims persist in existing operation_leases, and schedule_runs records its operation identity before executing. Reusing the same identity returns its persisted trace instead of rerunning work. Separate workflow invocations share a `workflow:<id>` lease; different workflows retain per-step project/GitHub/backup resource claims, so collisions are skipped rather than run concurrently. A workflow cannot contain another workflow, including through later stored-definition validation; no nested loop path exists.

Workflow execution has one actual monotonic budget, default120 seconds for manual `workflow_run`, or the scheduled max_duration for scheduled runs. Each step gets at most60 seconds and no more than the remaining total budget. No next step starts after the total deadline or stop request. An in-flight bounded I/O call is not force-killed; an overrun result remains in trace, status becomes failed, and remaining steps do not start. Full-workflow retry is disabled to avoid repeating completed steps; existing bounded retry remains for individual eligible non-backup actions.

An owned lease keeper renews workflow/resource and the exact scheduled running owner every second. Lease expiry is the actual budget plus30 seconds, renewed while executing, rather than an unconditional180-second expiry for a potentially longer chain. The keeper stops/joins before the final lease release. Short SQLite lock contention (including coordinated backup) retains the existing margin. Run history checks the resource owner's lease before marking a running operation interrupted. Restart does not adopt an old thread, replay a claimed slot or pretend an expired owner succeeded.

Manual workflow calls keep their existing trace ID/background response contract. Scheduled traces contain the full workflow result and each deterministic step run; failures retain completed results, last_error and notification records. Timed-out workflows are not reported as succeeded merely because an individual I/O call returned a result.

## Verification

`python -X utf8 -B tests/check_scheduled_workflows.py` passed. [Final result](../../../tests/artifacts/scheduled-workflows-15edec26155e4f4e94c676a4f429e710/result.json) is a new retained offline fixture. No provider/network call, migration/seed, app startup, cleanup or real-time minute/day wait occurred.

Checks included interval/daily/weekly preview rollover in UTC/+07, invalid date/time/zone and unsupported cron, one-time run with two separate Operations owners racing, exact one-run trace with two successful steps, restart without replay, one-time re-enable refusal, nested-workflow rejection, overdue interval/daily/weekly misfire once, pause/resume, creation-disabled and globally paused schedules, repeated operation-ID dedup, live workflow/schedule lease renewal, colliding resource skip, bounded1-second overrun stopping the next step, error trace preservation and expired crash-owner history. The only intentional waits were1.1 seconds to observe a renewal and1.05 seconds to exercise a real deadline overrun.

Regression checks passed:

- `python -X utf8 -B tests/check_operations.py`, retained `operations-96d6f390-19c3-4d03-b7c2-2b7389638482`.
- `python -X utf8 -B tests/check_github.py`, retained `github-5625d895-b306-4ad0-bfd3-649e13f12e04`, including existing background workflow success/failure behavior.

This is scheduled workflow execution, not a standalone always-on automation daemon. Core must remain running. UI timing preview, templates, event triggers, arbitrary timezone/DST calendars and long-duration production soak remain separate work; no blanket R9 completion claim is made.
