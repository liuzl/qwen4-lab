"""Apply to disposable test sources only. Disable prefix reuse for cold synthetic probes."""

from pathlib import Path

p = Path("src/models/qwen4/qwen4_engine.cu")
s = p.read_text()


def inject(key, extra):
    global s
    if s.count(key) != 1:
        raise ValueError(key)
    s = s.replace(key, key + extra)


s = s.replace(
    "static inline size_t kv_vmm_chunk_for_bytes",
    r"""
#define dev_alloc(e,p,...) ([&](){uint64_t before_bytes=(e)->gpu_allocated_bytes; bool good=dev_alloc(e,p,__VA_ARGS__); if(good && (e)->gpu_allocated_bytes>before_bytes) fprintf(stderr,"ALLOC %u %s %llu\n",(e)->opts.max_ctx,#p,(unsigned long long)((e)->gpu_allocated_bytes-before_bytes)); return good;}())
static inline size_t kv_vmm_chunk_for_bytes""",
)
for expr in ("eng->lm_head_q2.allocated_bytes", "df_gpu_bytes"):
    if "eng->gpu_allocated_bytes += " + expr + ";" in s:
        inject(
            "eng->gpu_allocated_bytes += " + expr + ";",
            ' fprintf(stderr,"ALLOC %u '
            + expr
            + ' %llu\\n",eng->opts.max_ctx,(unsigned long long)'
            + expr
            + ");",
        )
inject(
    "if (!run_pruned_lm_head_argmax(eng, eng->d_mixed, argmax_dst)) return false;",
    r"""
                if (pos0 + T == 3586u) {
                    int chosen = -1;
                    CUDA_CHECK(cudaMemcpyAsync(&chosen,argmax_dst,sizeof(int),cudaMemcpyDeviceToHost,eng->stream));
                    if (!linear_forward(eng, eng->d_logits, eng->lm_head, eng->d_mixed, 1u, eng->cfg.vocab_size, E)) return false;
                    std::vector<float> row(eng->cfg.vocab_size);
                    CUDA_CHECK(cudaMemcpyAsync(row.data(),eng->d_logits,row.size()*sizeof(float),cudaMemcpyDeviceToHost,eng->stream));
                    CUDA_CHECK(cudaStreamSynchronize(eng->stream));
                    fprintf(stderr,"SCORE %d",chosen);
                    for (int i=0;i<5;i++) {
                        auto it = std::max_element(row.begin(),row.end());
                        fprintf(stderr," %d %.9g",int(it-row.begin()),*it);
                        *it=-1e30f;
                    }
                    fprintf(stderr,"\n");
                }""",
)
p.write_text(s)
p = Path("src/sparkles_scheduler.cpp")
s = p.read_text()
inject("ReuseProbeResult best{};", " return best;")
p.write_text(s)
if "uint32_t pre_tail = (total_len >= 1024u)" in s:
    s = s.replace(
        "uint32_t pre_tail = (total_len >= 1024u)",
        'uint32_t pre_tail = (total_len >= 1024u && !getenv("TEST_OLD_TAIL"))',
    )
if "--cold" in __import__("sys").argv:
    inject("        out_res = ReuseProbeResult{};", "\n        return nullptr;")
p.write_text(s)
