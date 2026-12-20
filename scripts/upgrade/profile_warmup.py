"""Add startup-only process memory samples to an isolated Qwen4 build."""

from pathlib import Path

p = Path("src/models/qwen4/qwen4_engine.cu")
text = p.read_text()
start = text.index("bool qwen4_engine_warmup_serving_graphs(")
end = text.index("\n}", start)
fn = text[start:end]
key = "    const double t0 = now_sec();"
fn = fn.replace(
    key,
    r"""    auto sample = [&](const char* phase) {
        FILE* f = popen("nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits", "r");
        if (!f) return;
        char line[128];
        int pid, mib;
        while (fgets(line, sizeof(line), f)) {
            if (sscanf(line, "%d, %d", &pid, &mib) == 2 && pid == getpid())
                fprintf(stderr, "PROFILE %u %s %d\n", eng->max_batch, phase, mib);
        }
        pclose(f);
    };
    sample("entry");
"""
    + key,
)
for marker, phase in [
    ("/* 1. Serving plain", "start"),
    ("/* 2. Serving DFlash2", "decode"),
    ("if (!ensure_df_switch_graph_captured(eng, nullptr))", "draft"),
    ("if (!ensure_df_logits_switch_graph_captured(eng, true))", "greedy"),
    ("if (eng->batch_df_ready && eng->df_batch_cap >= 1u)", "sampled"),
    ("if (!ensure_df_logits_switch_graph_captured(eng, false))", "batched"),
    ("/* 3. Serving c1", "suffix"),
    ("if (out_warmup_ms) *out_warmup_ms = (now_sec()", "mtp"),
]:
    if marker not in fn:
        raise ValueError(marker)
    fn = fn.replace(marker, f'sample("{phase}");\n    ' + marker, 1)
p.write_text("#include <unistd.h>\n" + text[:start] + fn + text[end:])
