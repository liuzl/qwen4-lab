"""Balanced Strata trial of current-state queries with controlled evidence."""

import argparse
import hashlib
import itertools
import json
import os
import random
import runpy
import subprocess
import sys
from pathlib import Path

LAYOUTS = [
    ("birch", "clay", ("gate", "value", "prior", "flag", "route", "current", "edit")),
    ("cedar", "lake", ("prior", "flag", "edit", "value", "current", "route", "gate")),
    ("maple", "reef", ("value", "route", "flag", "gate", "prior", "edit", "current")),
]
ORDERS = list(itertools.permutations(("history", "latest", "pad")))
HEADER = "<|im_start|>user\n"
END = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def schedule(repeat):
    # Each permission pair gets the same order. Within each stratum, each
    # of the six permutations occurs four times across the 24 base cases.
    cases = []
    for layout, bits, question in itertools.product(range(3), range(16), range(5)):
        base = (bits >> 2) * 2 + (bits & 1)
        order = ORDERS[(layout * 8 + base + question) % 6]
        cases.append((layout, f"{bits:04b}", question, order))
    random.Random(1226).shuffle(cases)
    trials = [
        (layout, bits, question, arm)
        for layout, bits, question, order in cases
        for arm in order
    ]
    return trials[::-1] if repeat else trials


def prompt(tok, layout, bits, question, arm):
    name, dep, order = LAYOUTS[layout]
    gate, route, grant, flag = [name + s for s in ("Gate", "Route", "Grant", "Flag")]
    boundary, imported, permission, exists = [x == "1" for x in bits]
    blocks = {
        "gate": f"# file: boundary.py\ndef {gate}(x):\n    return x {'>=' if boundary else '>'} 7\n",
        "value": f"# file: storage.py\n{dep}Value = {imported}\n",
        "prior": f"# tool: set {grant} = GRANTED\n",
        "flag": f"# file: flags.py\n{flag} = 32\n",
        "route": f"# file: api.py\nfrom storage import {dep}Value as localValue\ndef {route}():\n    return localValue\n",
        "current": f"# tool: set {grant} = {'GRANTED' if permission else 'REVOKED'}\n",
        "edit": f"# tool: update {flag} = 41\n"
        if exists
        else f"# tool: delete {flag}\n",
    }
    questions = [
        f"Does {gate}(7) return True?",
        f"Does {route}() return True?",
        f"Is access currently granted for {grant}?",
        f"Is {flag} currently defined?",
    ]
    instruction = (
        "Read the Python files and tool events in source order. Later events override earlier ones. "
        "Deleted names are absent.\n"
    )
    if question:
        instruction += (
            questions[question - 1]
            + "\nReturn exactly one digit, 1 for yes and 0 for no. No explanation."
        )
    else:
        instruction += "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
        instruction += "\nReturn exactly four digits in order, 1 for yes and 0 for no, no separators or explanation."

    def render():
        return HEADER + "".join(blocks[k] for k in order) + "\n" + instruction + END

    if arm == "latest":
        blocks["prior"] = ""
    if arm == "pad":
        length = len(tok.encode(render(), parse_special=True))
        for n in range(24):
            blocks["prior"] = "# note:" + " x" * n + "\n"
            if len(tok.encode(render(), parse_special=True)) == length:
                break
        else:
            raise ValueError("Cannot match history length")
    return render()


def prepare(tok, repeat):
    for layout, bits, q, arm in schedule(repeat):
        text = prompt(tok, layout, bits, q, arm)
        ids = tok.encode(text, parse_special=True)
        if tok.decode(ids) != text:
            raise ValueError("Tokenizer round trip failed")
        yield (
            dict(
                layout=layout,
                bits=bits,
                question=q,
                arm=arm,
                repeat=repeat,
                input_tokens=len(ids),
                digest=hashlib.sha256(text.encode()).hexdigest(),
            ),
            ids,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("tools")
    parser.add_argument("replay")
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    sys.path.insert(0, args.tools)
    from strata_tokenizer import Tokenizer

    flags = cfg["args"]
    tok = Tokenizer.from_gguf(Path(flags[flags.index("--native") + 1]))
    pipe = runpy.run_path(args.replay)
    trials = list(prepare(tok, 0))
    if args.prepare:
        print(
            len(trials),
            len({r["digest"] for r, ids in trials}),
            min(len(ids) for r, ids in trials),
            max(len(ids) for r, ids in trials),
        )
        return
    for repeat in (0, 1):
        with subprocess.Popen(
            [cfg["exe"], "--serve", *flags, "--prompt-cache", "0"],
            env=dict(os.environ, STRATA_ARENA_RAM_WAIT_S="0"),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf8",
            errors="replace",
        ) as proc:
            try:
                while not pipe["read_line"](proc).startswith("READY"):
                    pass
                for row, ids in reversed(trials) if repeat else trials:
                    result = pipe["run_pipe"](proc, {"ids": ids}, 24)
                    if result["reused"]:
                        raise RuntimeError("Unexpected prefix reuse")
                    answer = (
                        tok.decode(result["output_ids"])
                        .removesuffix("<|im_end|>")
                        .strip()
                    )
                    print(
                        json.dumps(dict(row, repeat=repeat, answer=answer, **result)),
                        flush=True,
                    )
            finally:
                proc.terminate()


if __name__ == "__main__":
    main()
