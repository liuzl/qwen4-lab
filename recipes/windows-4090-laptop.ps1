param(
    [Parameter(Mandatory)][ValidateSet('prepare','strata','llama')][string]$Action,
    [Parameter(Mandatory)][string]$Shard1,
    [string]$Work = (Get-Location).Path,
    [string]$Strata = 'strata.exe',
    [string]$Python = 'python',
    [string]$Source,
    [string]$Llama = 'llama-server.exe',
    [string]$Order = 'short,code,tar,code,short',
    [switch]$NoMtp
)
$ErrorActionPreference = 'Stop'
$Shard1 = (Resolve-Path $Shard1).Path
$replay = Join-Path $PSScriptRoot '..\scripts\windows-replay.py'
if ($Action -eq 'llama') {
    & $Llama -m $Shard1 --load-mode mmap --lazy-mode on -ngl 99 -ncmoe 24 --moe-cache-mib 4096 -t 8 -fa on -ctk q8_0 -ctv q8_0 -c 32768 --host 127.0.0.1 --port 18102
    exit $LASTEXITCODE
}
$Shard2 = $Shard1 -replace '00001-of-00002\.gguf$', '00002-of-00002.gguf'
if ($Shard2 -eq $Shard1 -or !(Test-Path $Shard2)) {throw 'Expected both original GGUF shards'}
if ($Action -eq 'prepare') {
    $tools = Join-Path (Resolve-Path $Source).Path 'terminal\tools'
    function Convert-Part([string]$tool, [string[]]$arguments) {
        & $Python (Join-Path $tools $tool) @arguments
        if ($LASTEXITCODE) {throw "$tool failed with $LASTEXITCODE"}
    }
}
Push-Location $Work
try {
    if ($Action -eq 'prepare') {
        if (Test-Path trunk.gguf) {throw 'Choose an empty conversion directory'}
        Convert-Part 'qwen4_split_gguf.py' @('--gguf',$Shard1,'--out','trunk.gguf')
        Convert-Part 'iq_pack.py' @('--gguf','trunk.gguf','--out','pack','--compat-bf16')
        Convert-Part 'qwen4_neutral_profile.py' @('profile.bin')
        Convert-Part 'qwen4_mtp_rt.py' @('--gguf',$Shard1,'--out','mtp','--experts','iq4_nl')
        Copy-Item (Join-Path $tools '..\data\draft_vocab.bin') mtp
    } else {
        $ctx = if ($Order -split ',' -contains '100k') {131072} else {32768}
        $engine = @('--pack','pack','--native','trunk.gguf','--native-dense-gguf','trunk.gguf','--ple-gguf',$Shard2,'--expert-profile','profile.bin','--expert-cache','auto','--ple-io','mmap','--gpu','0','--kv','int8','--max-context',$ctx,'--kv-grow','--spec',2,'--prefill','auto','--vram-reserve-mib',768,'--prompt-cache',0)
        if (!$NoMtp) {$engine += @('--mtp','mtp')}
        & $Python $replay --order $Order --strata $Strata -- @engine
        if ($LASTEXITCODE) {throw 'Strata replay failed'}
    }
} finally {
    Pop-Location
}
