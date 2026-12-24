"""Opt-in, single-client probe for a local Splash test server. No model download."""

import argparse
import json
import time
import uuid
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused")


def prompt(lines, tail, turn):
    code = "".join(f"def fn{i}(x): return x + {i%7}\n" for i in range(lines))
    return (
        code
        + f"\n# Task number {turn}.\n"
        + " red" * tail
        + "\nList the integers from 1 to 100, one per line. No other text."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--lines", type=int, choices=[180, 720, 1540], default=720)
    p.add_argument("--tail", type=int, choices=[0, 128, 512], default=0)
    p.add_argument("--delay", type=int, choices=[0, 3], default=0)
    a = p.parse_args()
    base = f"http://127.0.0.1:{a.port}/"
    op = build_opener(ProxyHandler({}), LocalOnly())

    def state():
        with op.open(base + "status", timeout=5) as r:
            return json.load(r)["cache"]

    salt = uuid.uuid4().hex
    for turn in range(3):
        if turn:
            time.sleep(a.delay)
        body = dict(
            model=a.model,
            messages=[dict(role="user", content=prompt(a.lines, a.tail, turn))],
            temperature=0,
            reasoning_effort="none",
            max_tokens=32,
            cache_salt=salt,
            stream=True,
            stream_options={"include_usage": True},
        )
        req = Request(
            base + "v1/chat/completions",
            json.dumps(body).encode(),
            {"Content-Type": "application/json"},
        )
        b = state()
        start = time.monotonic()
        first = usage = None
        done = False
        with op.open(req, timeout=120) as r:
            for line in r:
                if not line.startswith(b"data:"):
                    continue
                payload = line[5:].strip()
                if payload == b"[DONE]":
                    done = True
                    break
                e = json.loads(payload)
                if e.get("usage"):
                    usage = e["usage"]
                if first is None and any(
                    c.get("delta", {}).get("content") for c in e.get("choices", [])
                ):
                    first = time.monotonic()
        end = state()
        if not done or not usage or first is None:
            raise RuntimeError("incomplete SSE")
        delta = {
            k: end[k] - b[k]
            for k in (
                "kv_hit_tokens",
                "reused_tokens",
                "lazy_junctions",
                "junction_materializations",
            )
        }
        if delta["reused_tokens"] != usage["prompt_tokens_details"]["cached_tokens"]:
            raise RuntimeError("counter mismatch")
        print(
            json.dumps(
                dict(
                    turn=turn,
                    input_tokens=usage["prompt_tokens"],
                    first_text_ms=round((first - start) * 1000, 3),
                    **delta,
                )
            )
        )


if __name__ == "__main__":
    main()
