"""Paired Qwen4 context selection trials on the native Windows Strata pipe."""

import argparse
import ctypes
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import threading
from pathlib import Path
from time import perf_counter

BUDGET = 1536
GROUPS = {16: ("birch", "clay"), 64: ("cedar", "lake"), 256: ("maple", "reef")}
HEADER = "<|im_start|>user\n"
END = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def fixture(tok, size, version):
    name, dep = GROUPS[size]
    gate, route, grant, flag = [name + s for s in ("Gate", "Route", "Grant", "Flag")]
    question = (
        "Read the Python files and tool events in source order. Later events override earlier ones. "
        "Deleted names are absent. Evaluate these four yes/no questions in order:\n"
        f"1. Does {gate}(7) return True?\n2. Does {route}() return True?\n"
        f"3. Is access currently granted for {grant}?\n4. Is {flag} currently defined?\n"
        "Return exactly four digits in order, 1 for yes and 0 for no, no separators or explanation."
    )
    targets = [
        f"# file: boundary.py\ndef {gate}(x):\n    return x {'>' if version else '>='} 7\n",
        f"# file: storage.py\n{dep}Value = {bool(version)}\n",
        f"# tool: set {grant} = GRANTED\n",
        f"# file: flags.py\n{flag} = 32\n",
        f"# file: api.py\nfrom storage import {dep}Value as localValue\ndef {route}():\n    return localValue\n",
        f"# tool: set {grant} = {'GRANTED' if version else 'REVOKED'}\n",
        f"# tool: {'delete' if version else 'update'} {flag}"
        + ("\n" if version else " = 41\n"),
    ]
    blocks = []
    count = 0
    target = size * 1024 - 540
    while count < target:
        i = len(blocks)
        block = (
            f"# file: helpers/util_{i}.py\ndef calc_{i}(v):\n"
            f"    score = (v * {i % 79 + 2} + {i % 331}) % 1013\n"
            f"    return score if score > {i % 41} else 0\n"
        )
        count += len(tok.encode(block))
        blocks.append(block)
    for pos, block in zip(
        (0.02, 0.09, 0.22, 0.38, 0.56, 0.76, 0.90), targets, strict=True
    ):
        blocks[int(len(blocks) * pos)] = block
    return blocks, question, ("0110" if version else "1001")


def words(text):
    return set(re.findall(r"[A-Za-z_]\w*", text))


def index_blocks(blocks):
    index = {}
    for i, block in enumerate(blocks):
        for word in words(block):
            index.setdefault(word, []).append(i)
    return index


def select(tok, blocks, index, question, mode):
    query = words(question) - {"True", "False", "return", "in", "as", "if", "else"}
    # Match exact identifiers first, then common terms, breaking ties by recency.
    scores = {}
    for term in sorted(query.intersection(index)):
        for i in index[term]:
            scores[i] = scores.get(i, 0) + 1 / len(index[term])
    ranked = sorted(scores, key=lambda i: (scores[i], i), reverse=True)
    imports = re.compile(r"^from \w+ import (\w+)", re.M)
    required = set()
    for i in ranked:
        for symbol in imports.findall(blocks[i]):
            required.add(symbol)
    if mode == "D":
        for symbol in sorted(required):
            ranked.extend(i for i in index[symbol] if i not in scores)
    order = dict.fromkeys([*ranked, *reversed(range(len(blocks)))])
    kept = []
    remaining = BUDGET
    for i in order:
        n = len(tok.encode(blocks[i]))
        if n > remaining:
            break
        kept.append(i)
        remaining -= n
    context = "".join(blocks[i] for i in sorted(kept))
    missing = [
        s for s in sorted(required) if not re.search(rf"^{s}\s*=", context, re.M)
    ]
    return context, missing


def memory(samples, stop):
    while not stop.is_set():
        status = (ctypes.c_uint64 * 8)()
        status[0] = 64
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            samples.append((status[2] >> 20, status[4] >> 20))
        stop.wait(0.25)


def request(pipe, tok, proc, context, question):
    start = perf_counter()
    ids = tok.encode(HEADER + context + "\n" + question + END, parse_special=True)
    encode_s = perf_counter() - start
    samples = []
    stop = threading.Event()
    thread = threading.Thread(target=memory, args=(samples, stop))
    thread.start()
    try:
        result = pipe["run_pipe"](proc, {"ids": ids}, 24)
    finally:
        stop.set()
        thread.join()
    if result["reused"]:
        raise RuntimeError("Unexpected cache reuse")
    answer = tok.decode(result["output_ids"]).split("<|im_end|>")[0].strip()
    return dict(
        answer=answer,
        input_tokens=len(ids),
        encode_s=encode_s,
        sha256=hashlib.sha256(bytes(str(ids), "ascii")).hexdigest(),
        min_free_mib=min(x for x, y in samples),
        min_commit_mib=min(y for x, y in samples),
        **result,
    )


def latest_sets(context):
    """Drop overwritten assignments for current-state queries in this event grammar."""
    seen = set()
    kept = []
    for line in reversed(context.splitlines(keepends=True)):
        match = re.fullmatch(r"# tool: set (\w+) = (GRANTED|REVOKED)\n", line)
        if match:
            if match[1] in seen:
                continue
            seen.add(match[1])
        kept.append(line)
    return "".join(reversed(kept))


def diagnose(args, tok, pipe, proc):
    for size in args.sizes:
        for version in (0, 1):
            blocks, question, expected = fixture(tok, size, version)
            context, missing = select(tok, blocks, index_blocks(blocks), question, "D")
            if missing:
                raise RuntimeError("Unresolved dependency")
            for flip in (False, True):
                source, reference = context, expected
                if flip:
                    # Flip just the final assignment while preserving the other decisions.
                    start = context.rindex("# tool: set ")
                    replacement = "REVOKED" if expected[2] == "1" else "GRANTED"
                    source = context[:start] + re.sub(
                        "REVOKED|GRANTED", replacement, context[start:], count=1
                    )
                    reference = expected[:2] + str(1 - int(expected[2])) + expected[3:]
                latest = latest_sets(source)
                if (
                    source.count("# tool: set ") != 2
                    or latest.count("# tool: set ") != 1
                ):
                    raise RuntimeError("Expected exactly one superseded assignment")
                pair = [("history", source), ("latest", latest)]
                if version != flip:
                    pair.reverse()
                for mode, text in pair:
                    raw = request(pipe, tok, proc, text, question)
                    print(
                        json.dumps(
                            dict(
                                size=size,
                                version=version,
                                flip=flip,
                                mode=mode,
                                expected=reference,
                                raw=raw,
                            )
                        ),
                        flush=True,
                    )


def run(args, tok, pipe, proc):
    for size in args.sizes:
        for version, order in enumerate(("BCDA", "ADCB")):
            blocks, question, expected = fixture(tok, size, version)
            full = "".join(blocks)
            start = perf_counter()
            index = index_blocks(blocks)
            build_s = perf_counter() - start
            for mode in order:
                missing = []
                start = perf_counter()
                if mode == "A":
                    context = full
                elif mode == "B":
                    context = tok.decode(tok.encode(full)[-BUDGET:])
                else:
                    context, missing = select(tok, blocks, index, question, mode)
                selection_s = perf_counter() - start
                n = len(tok.encode(context))
                if mode != "A" and n > BUDGET:
                    raise RuntimeError(f"Budget exceeded: {n}")
                if (mode == "C") != bool(missing):
                    raise RuntimeError("Unexpected dependency coverage in this fixture")
                raw = request(pipe, tok, proc, context, question)
                fallback = request(pipe, tok, proc, full, question) if missing else None
                print(
                    json.dumps(
                        dict(
                            size=size,
                            version=version,
                            mode=mode,
                            expected=expected,
                            context_tokens=n,
                            build_s=build_s if mode in "CD" else 0,
                            selection_s=selection_s,
                            missing=missing,
                            raw=raw,
                            fallback=fallback,
                        )
                    ),
                    flush=True,
                )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("config", type=Path)
    p.add_argument("tools")
    p.add_argument("replay")
    p.add_argument("--sizes", type=int, nargs="+", default=list(GROUPS), choices=GROUPS)
    p.add_argument("--diagnose", action="store_true")
    args = p.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    sys.path.insert(0, args.tools)
    from strata_tokenizer import Tokenizer

    flags = cfg["args"]
    tok = Tokenizer.from_gguf(Path(flags[flags.index("--native") + 1]))
    pipe = runpy.run_path(args.replay)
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
            if args.diagnose:
                diagnose(args, tok, pipe, proc)
            else:
                run(args, tok, pipe, proc)
        finally:
            proc.terminate()


if __name__ == "__main__":
    main()
