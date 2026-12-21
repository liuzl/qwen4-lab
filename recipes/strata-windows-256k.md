# Test the 256K window on Windows

We used Python 3.12, driver 596.49, [Strata Terminal v0.2.36](https://github.com/Niko1221/Strata/tree/498e83443241ed51e7054ce5c89dcd90406aa10f) including terminal/tools, and the CUDA 13 **strata-q4-lite 0.1.84** Windows x86-64 archive from [v0.2.34](https://github.com/Niko1221/Strata/releases/tag/v0.2.34). Its SHA-256 is `6c7802119c9f179e1c1a39e6c15e55c02df3763a0066ac831d59217e5281b795`. The executable inside is strata.exe. Verify the component shape as well as the filename.

Start with the IQ4_NL MTP conversion described in the [matched-weight experiment](../docs/2026-12-08-windows-laptop.md). Keep the original second shard available for PLE. Use a dedicated test directory. In a copy of your working Strata server config, set the absolute executable and working directory, the matching tokenizer, model_name qwen4-35b-a3b, parallel 1 and these native arguments with your actual paths.

```text
--pack PACK --native TRUNK --native-dense-gguf TRUNK --ple-gguf SHARD2
--expert-profile PROFILE --expert-cache auto --ple-io mmap --gpu 0
--kv int8 --max-context 262144 --kv-grow --mtp MTP_DIR --spec 2
--vram-reserve-mib 768 --prefill auto
```

Use a dedicated loopback port. The environment setting below skips waiting for a full RAM arena and permits immediate fallback to the file tier. Start from a fresh shell in the Strata checkout.

```powershell
$env:STRATA_ARENA_RAM_WAIT_S = '0'
python -Bu terminal/serve/server.py --engine strata --config .\test.json --host 127.0.0.1 --port 18124
```

From qwen4-lab in a second shell with the same Python dependencies, set STRATA_SRC and TRUNK. First omit --port to count the input without sending it. Start with --rows 8192 on unfamiliar hardware. Monitor commit allowance and physical memory before attempting the full request.

```powershell
python scripts/long-context-retrieval.py --tools "$env:STRATA_SRC/terminal/tools" --trunk "$env:TRUNK"
python scripts/long-context-retrieval.py --tools "$env:STRATA_SRC/terminal/tools" --trunk "$env:TRUNK" --port 18124
```

The script imports the tokenizer from the supplied trusted checkout. It inserts fresh random IDs at source token offsets 2,500, 129,000 and 255,000, requests 256 output tokens at temperature zero with thinking disabled, and verifies the response. Python library contents and template versions affect length. Start a fresh server for a cold trial. Missing cache metrics, positive reuse, fewer than 261,000 reported input tokens in the full trial, an incomplete stream or a wrong answer all fail the check. The script only reports the outcome and counts. It does not collect system telemetry.

For native timing use [windows-replay.py](../scripts/windows-replay.py) with --order short,code,code,short and the same load arguments after --, adding --prompt-cache 0. Stop the HTTP instance first. For the fixed-length control use --order short,short,short,short --limit 96. Verify the generated counts because EOS can end a request early.

## Rebuild the native timing table

In PowerShell 7, use a separate directory for JSONL output. Set STRATA_OLD and STRATA_NEW to absolute executable paths and set the weight paths below. Run from the lab root with the HTTP instance stopped. Keep stderr out of the JSONL files.

```powershell
$ErrorActionPreference = 'Stop'
$env:STRATA_ARENA_RAM_WAIT_S = '0'
$load = @('--pack',$env:PACK,'--native',$env:TRUNK,'--native-dense-gguf',$env:TRUNK,
          '--ple-gguf',$env:SHARD2,'--expert-profile',$env:PROFILE,'--expert-cache','auto',
          '--ple-io','mmap','--gpu','0','--kv','int8','--max-context','262144',
          '--kv-grow','--mtp',$env:MTP_DIR,'--spec','2','--vram-reserve-mib','768',
          '--prefill','auto','--prompt-cache','0')
$dir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
foreach ($id in 'oldA','newA','newB','oldB','newC','oldC','oldD','newD') {
    $exe = if ($id.StartsWith('old')) { $env:STRATA_OLD } else { $env:STRATA_NEW }
    $order = if ($id -match '[CD]$') { 'short,short,short,short' } else { 'short,code,code,short' }
    $limit = if ($id -match '[CD]$') { 96 } else { 192 }
    python scripts/windows-replay.py --strata $exe --order $order --limit $limit -- @load > "$dir/$id.jsonl"
    if ($LASTEXITCODE) { throw "Failed trial $id" }
    Start-Sleep -Seconds 3
}
foreach ($side in 'old','new') {
    $files = 'A','B','C','D' | ForEach-Object { "$dir/$side$_.jsonl" }
    Write-Output $side
    python scripts/windows-replay.py --summary @files
    if ($LASTEXITCODE) { throw "Invalid timing records for $side" }
}
```

Supply captures from one engine version at a time. The table reports the median of ready_s + elapsed_s for the first request of each process. ready_s starts immediately before spawning Strata and ends at READY. elapsed_s runs from GEN to DONE. ttft stops at the first token. Decode rates use the engine's generated token count and decode milliseconds. The fixed-length group rejects early stops. For archived observations run `python -SOB scripts/audit-upgrades.py`.
