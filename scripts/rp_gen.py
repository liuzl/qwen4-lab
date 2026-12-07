#!/usr/bin/env python3
"""Replay the 16 goobot roleplay cases against one endpoint with goobot sampling. stdlib only.
usage: rp_gen.py DATASET BASE MODEL OUT.json"""
import json, sys, time, urllib.request
ds, base, model, out = sys.argv[1:5]
cases = json.load(open(ds)); res = []
for c in cases:
    body = {"model": model, "messages": c["messages"], "temperature": 0.8, "max_tokens": 512,
            "chat_template_kwargs": {"enable_thinking": False}}
    t0 = time.perf_counter()
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(base + "/v1/chat/completions",
            json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300))
        m = r["choices"][0]
        res.append({"case_id": c["case_id"], "bucket": c["bucket"], "text": m["message"].get("content"),
                    "finish": m.get("finish_reason"), "usage": r.get("usage"), "s": round(time.perf_counter() - t0, 2)})
    except Exception as e:
        res.append({"case_id": c["case_id"], "error": repr(e)[:300]})
    print(res[-1]["case_id"], res[-1].get("finish"), res[-1].get("error", ""), flush=True)
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
