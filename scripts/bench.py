#!/usr/bin/env python3
"""Minimal streaming bench against an OpenAI-compatible endpoint. stdlib only.
usage: bench.py BASE_URL MODEL [--conc 1,4,8] [--n 8] [--out 512] [--ctx 0]
Measures per request TTFT, decode tok/s (after first token), and aggregate output tok/s per concurrency level.
--ctx N pads the prompt to roughly N tokens to measure prefill on long context.
"""
import argparse, json, statistics, threading, time, urllib.request, random

TOPICS = ["解释一下 TCP 三次握手为什么不是两次", "写一个 Python 函数，合并两个有序链表，并说明复杂度",
          "用中文写一段 300 字的产品介绍：一款给独居老人用的语音陪伴设备", "比较 Rust 和 Go 在写网络服务时的取舍",
          "把下面这句话翻译成英文并润色：我们的目标是让每一个 token 都物尽其用", "给出一个周末两天的杭州旅行计划",
          "解释 MoE 模型里 top-k 路由和负载均衡损失的作用", "写一首关于深夜调试代码的短诗"]

def one(base, model, prompt, out, results, extra):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": out,
            "temperature": 0.7, "stream": True, "stream_options": {"include_usage": True},
            "ignore_eos": True, "min_tokens": out, **extra}
    req = urllib.request.Request(base + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.perf_counter(); ttft = None; usage = None; err = None
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            for line in r:
                line = line.strip()
                if not line.startswith(b"data:") or line == b"data: [DONE]": continue
                d = json.loads(line[5:])
                if d.get("usage"): usage = d["usage"]
                for c in d.get("choices", []):
                    delta = c.get("delta", {})
                    if ttft is None and (delta.get("content") or delta.get("reasoning_content") or delta.get("reasoning")):
                        ttft = time.perf_counter() - t0
    except Exception as e:
        err = repr(e)[:200]
    t1 = time.perf_counter()
    ct = (usage or {}).get("completion_tokens"); pt = (usage or {}).get("prompt_tokens")
    results.append({"ttft": ttft, "total": t1 - t0, "ct": ct, "pt": pt, "err": err,
                    "decode": (ct - 1) / (t1 - t0 - ttft) if ct and ttft and ct > 1 else None})

def level(base, model, conc, n, out, ctx, extra):
    pad = ""
    if ctx:
        random.seed(ctx)
        words = "模型 推理 节点 吞吐 延迟 缓存 路由 专家 上下文 量化".split()
        pad = "以下是一段背景材料，请在最后用一句话概括：\n" + " ".join(random.choice(words) for _ in range(int(ctx * 0.95))) + "\n\n"
    results = []; lock = threading.Semaphore(conc); threads = []
    t0 = time.perf_counter()
    for i in range(n):
        lock.acquire()
        p = pad + TOPICS[i % len(TOPICS)] + f"（编号 {i}-{random.random():.6f}）"
        def run(p=p):
            try: one(base, model, p, out, results, extra)
            finally: lock.release()
        t = threading.Thread(target=run); t.start(); threads.append(t)
    for t in threads: t.join()
    wall = time.perf_counter() - t0
    ok = [r for r in results if not r["err"] and r["ct"]]
    med = lambda k: round(statistics.median([r[k] for r in ok if r[k] is not None]), 3) if ok else None
    return {"conc": conc, "n": n, "ok": len(ok), "errors": [r["err"] for r in results if r["err"]][:3],
            "prompt_tokens_med": med("pt"), "ttft_med_s": med("ttft"),
            "ttft_max_s": round(max(r["ttft"] for r in ok), 3) if ok else None,
            "decode_tok_s_per_req_med": med("decode"),
            "agg_out_tok_s": round(sum(r["ct"] for r in ok) / wall, 1), "wall_s": round(wall, 1)}

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("base"); a.add_argument("model")
    a.add_argument("--conc", default="1,4,8"); a.add_argument("--n", type=int, default=8)
    a.add_argument("--out", type=int, default=512); a.add_argument("--ctx", type=int, default=0)
    a.add_argument("--extra", default='{"chat_template_kwargs":{"enable_thinking":false}}')
    x = a.parse_args()
    # warmup
    level(x.base, x.model, 1, 1, 32, 0, json.loads(x.extra))
    for c in map(int, x.conc.split(",")):
        print(json.dumps({"model": x.model, "ctx": x.ctx, "out": x.out,
                          **level(x.base, x.model, c, max(x.n, c), x.out, x.ctx, json.loads(x.extra))},
                         ensure_ascii=False), flush=True)
