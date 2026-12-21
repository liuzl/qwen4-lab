# Local inference upgrade checklist

Copy this file into a run directory. Fill the criteria before measuring. Mark untested items explicitly. Keep private inputs and credentials outside published evidence.

| Run field | Record |
|---|---|
| Operator, date, hardware, driver, power mode | |
| Reference and candidate source / binary / kernel revisions | |
| Weight, tokenizer, template and draft identifiers | |
| Precision, context limit, concurrency, scheduler, cache policy | |
| Workload IDs, order, repetitions and output budget | |
| Required compatibility, quality and latency limits | |
| Conditions for stopping and returning to the previous build | |

## Compare decisions

- [ ] Verify prompt bytes, ordered option slots and rendered tokens per subrequest.
- [ ] Capture each case twice per build. Record within-build replay mismatches.
- [ ] List changed actions, scores and threshold crossings separately.
- [ ] Grade against expected labels. List newly failing and resolved IDs separately.
- [ ] Run the full set again after each fix, including cases that previously agreed.
- [ ] Repeat at lengths on both sides of kernel and attention boundaries.

## Verify execution

- [ ] Record cold and repeated cache counts. Check isolation across routes using identical inputs and salt.
- [ ] Verify actual server overlap with start/end events. Retain non-overlapping attempts.
- [ ] Confirm accepted context, marker order, zero prefix reuse and the final stream event.
- [ ] Run a short control request before and after the long one.
- [ ] Time launch to READY, request to first token, full request and engine decode separately.
- [ ] Compare fresh processes A/B/B/A and reverse. Match generated counts. Keep early stops and outliers.
- [ ] Sample GPU use, available RAM and commit allowance. Record the process and units.
- [ ] Check release and wake. Distinguish a timer from a manual trigger.

## Decide

- [ ] Run a known-bad control and verify that the check fails for the expected reason.
- [ ] Simulate a rejected startup in isolation. Verify the previous version with a real request.
- [ ] Check that an intentional stop stays stopped.
- [ ] Record pass, hold or rollback, outstanding risks, evidence links and owner.
