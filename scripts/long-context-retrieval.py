"""Build a synthetic three-marker prompt. Sends nothing unless --port is supplied."""

import argparse
import http.client
import json
import secrets
import sys
import sysconfig
import time
from pathlib import Path

FILES = """zipfile/__init__.py tarfile.py shutil.py ast.py subprocess.py argparse.py doctest.py
configparser.py dataclasses.py enum.py inspect.py pdb.py pickle.py tempfile.py typing.py
pathlib.py asyncio/base_events.py logging/__init__.py unittest/case.py difflib.py""".split()


def fixture(tok, lib, rows):
    ids = []
    for name in FILES:
        p = lib / name
        if p.is_file():
            ids.extend(tok.encode(p.read_text(encoding="utf8")))
        if len(ids) >= rows:
            break
    if len(ids) < rows:
        raise ValueError(
            "Insufficient standard library source. Try Python 3.12 or fewer rows."
        )
    positions = (
        [2500, 129000, 255000]
        if rows == 261550
        else [rows // 100, rows // 2, rows * 97 // 100]
    )
    keys = [secrets.token_hex(5) for _ in positions]
    msg = "Extract the three calibration IDs from the marked Python comments.\n"
    prev = 0
    for i, pos in enumerate(positions):
        msg += tok.decode(ids[prev:pos]) + f"\n# calibration record {i+1}: {keys[i]}\n"
        prev = pos
    msg += (
        tok.decode(ids[prev:rows])
        + "\nReturn the three calibration IDs in order, verbatim, with spaces. No explanation."
    )
    return msg, keys, positions


def parse(stream, keys, minimum):
    text = ""
    usage = None
    done = False
    for line in stream:
        if line.strip() == b"data: [DONE]":
            done = True
            break
        if not line.startswith(b"data:"):
            continue
        e = json.loads(line[5:])
        if "error" in e:
            raise RuntimeError("Server returned a stream error")
        usage = e.get("usage") or usage
        for choice in e["choices"]:
            text += choice["delta"].get("content") or ""
    if not done or not usage:
        raise ValueError("Missing stream terminator or usage")
    n = usage["prompt_tokens"]
    cache = usage.get("prompt_tokens_details", {}).get("cached_tokens")
    exact = text.split() == keys
    return dict(
        tokens=n,
        cached=cache,
        exact=exact,
        output=usage["completion_tokens"],
        passed=exact and n >= minimum and cache == 0 and usage["completion_tokens"] > 0,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--tools",
        type=Path,
        required=True,
        help="Trusted Strata terminal/tools checkout",
    )
    p.add_argument("--trunk", type=Path, required=True)
    p.add_argument("--rows", type=int, default=261550)
    p.add_argument("--port", type=int)
    p.add_argument("--model", default="qwen4-35b-a3b")
    a = p.parse_args()
    if not 1024 <= a.rows <= 261550:
        p.error("Choose 1024–261550 source tokens")
    sys.path.insert(0, str(a.tools.resolve(strict=True)))
    from strata_tokenizer import Tokenizer

    tok = Tokenizer.from_gguf(a.trunk)
    msg, keys, pos = fixture(tok, Path(sysconfig.get_path("stdlib")), a.rows)
    minimum = 261000 if a.rows == 261550 else int(a.rows * 0.99)
    print(
        json.dumps(
            dict(before_template=len(tok.encode(msg)), positions=pos, minimum=minimum)
        ),
        flush=True,
    )
    if a.port is None:
        return 0
    conn = http.client.HTTPConnection("127.0.0.1", a.port, timeout=900)
    try:
        conn.request("GET", "/health")
        h = json.load(conn.getresponse())
        if not h.get("loaded") or h["max_context"] < len(tok.encode(msg)) + 300:
            raise ValueError("Check loaded model and context budget")
        body = dict(
            model=a.model,
            messages=[dict(role="user", content=msg)],
            temperature=0,
            max_tokens=256,
            stream=True,
            stream_options={"include_usage": True},
            chat_template_kwargs={"enable_thinking": False},
        )
        start = time.monotonic()
        conn.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(body),
            {"Content-Type": "application/json"},
        )
        resp = conn.getresponse()
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status}")
        result = parse(resp, keys, minimum)
        result["seconds"] = round(time.monotonic() - start, 3)
        print(json.dumps(result))
        return int(not result["passed"])
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
