"""Verify recorded requests and score paired decisions without loading a model."""

from collections import Counter
import gzip
import itertools
import json
from pathlib import Path
from statistics import median

from study import schedule

ROOT = Path(__file__).resolve().parent
ARMS = ("history", "latest", "pad")
CASES = list(itertools.product(range(3), (f"{i:04b}" for i in range(16))))


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def load():
    with gzip.open(ROOT / "requests.jsonl.gz", "rt", encoding="utf8") as stream:
        records = [json.loads(line) for line in stream]
    responses = {}
    identities = {}
    for repeat in range(2):
        requests = schedule(repeat)
        check(len(requests) == len(set(requests)) == 720, "incomplete schedule")
        positions = Counter()
        for i, (layout, bits, q, arm) in enumerate(requests):
            row = records[720 * repeat + i]
            key = layout, bits, q, arm
            check(
                (row["layout"], row["bits"], row["question"], row["arm"]) == key
                and row["repeat"] == repeat,
                "schedule",
            )
            positions[q, bits[2], arm, i % 3] += 1
            identity = row["digest"], row["input_tokens"]
            check(identities.setdefault(key, identity) == identity, "changed prompt")
            done = row["raw_done"].split()
            check(
                done[0] == "DONE" and int(done[8]) == row["reused"] == 0, "cache reuse"
            )
            check(
                int(done[2]) == row["input_tokens"]
                and int(done[1]) == len(row["output_ids"]) == row["generated"],
                "token count",
            )
            check(0 < row["ttft"] <= row["elapsed_s"], "timing")
            text = row["answer"]
            # An invalid format fails the request. Keep it out of bit-level flip counts.
            valid = len(text) == (1 if q else 4) and set(text) <= set("01")
            if valid:
                check(
                    row["output_ids"] == [15 + int(b) for b in text] + [248046],
                    "answer token mismatch",
                )
            responses[repeat, layout, bits, q, arm] = text if valid else None
        check(
            len(positions) == 90 and set(positions.values()) == {8},
            "position imbalance",
        )
    check(
        len(records) == 1440 and len({v[0] for v in identities.values()}) == 720,
        "coverage",
    )
    for layout, bits in CASES:
        for q in range(5):
            sizes = {arm: identities[layout, bits, q, arm][1] for arm in ARMS}
            check(sizes["history"] == sizes["pad"] > sizes["latest"], "padding control")
    elapsed = {
        (r["repeat"], r["layout"], r["bits"], r["arm"], r["question"]): r["elapsed_s"]
        for r in records
    }
    return responses, elapsed


def decisions(responses, arm, joint):
    result = {}
    for repeat in range(2):
        for layout, bits in CASES:
            if joint:
                ans = responses[repeat, layout, bits, 0, arm]
            else:
                parts = [responses[repeat, layout, bits, q, arm] for q in range(1, 5)]
                ans = "".join(parts) if all(parts) else None
            result[repeat, layout, bits] = ans
    return result


def flip_metrics(result, target):
    pairs = correct = unrelated = 0
    changes = [0] * 4
    for (repeat, layout, bits), left in result.items():
        if bits[target] == "1":
            continue
        flipped = bits[:target] + "1" + bits[target + 1 :]
        right = result[repeat, layout, flipped]
        if left is None or right is None:
            continue
        pairs += 1
        correct += left[target] == "0" and right[target] == "1"
        unrelated += any(left[i] != right[i] for i in range(4) if i != target)
        for i in range(4):
            changes[i] += left[i] != right[i]
    return dict(pairs=pairs, both_correct=correct, unrelated=unrelated, changes=changes)


def summarize(result):
    errors = [0] * 4
    exact = [0, 0]
    false_grants = false_denials = drift = 0
    for (repeat, layout, bits), answer in result.items():
        exact[repeat] += answer == bits
        if repeat:
            drift += answer != result[0, layout, bits]
        if answer is None:
            continue
        for i in range(4):
            errors[i] += answer[i] != bits[i]
        false_grants += bits[2] == "0" and answer[2] == "1"
        false_denials += bits[2] == "1" and answer[2] == "0"
    print(
        "exact by process",
        exact,
        "errors",
        errors,
        "invalid",
        sum(answer is None for answer in result.values()),
        "valid revoked / granted",
        [
            sum(
                bits[2] == permission and answer is not None
                for (_, _, bits), answer in result.items()
            )
            for permission in "01"
        ],
        "false grants",
        false_grants,
        "false denials",
        false_denials,
        "repeat changes",
        drift,
    )
    for i in range(4):
        print("flip", i + 1, flip_metrics(result, i))


def main():
    responses, elapsed = load()
    print("invalid responses", sum(v is None for v in responses.values()))
    for arm in ARMS:
        joint_rows = decisions(responses, arm, True)
        separate_rows = decisions(responses, arm, False)
        outcomes = Counter(
            (answer == key[2], separate_rows[key] == key[2])
            for key, answer in joint_rows.items()
        )
        print(
            arm, "separate wins / losses", outcomes[False, True], outcomes[True, False]
        )
    for joint in (True, False):
        for arm in ARMS:
            questions = (0,) if joint else (1, 2, 3, 4)
            cost = [
                sum(elapsed[repeat, layout, bits, arm, q] for q in questions)
                for repeat in range(2)
                for layout, bits in CASES
            ]
            print(
                "joint" if joint else "separate",
                arm,
                "median pipe seconds",
                round(median(cost), 3),
            )
            summarize(decisions(responses, arm, joint))


if __name__ == "__main__":
    main()
