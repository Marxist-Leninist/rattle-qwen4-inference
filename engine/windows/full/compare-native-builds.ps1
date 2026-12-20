param(
  [Parameter(Mandatory=$true)][string]$BaselineExe,
  [Parameter(Mandatory=$true)][string]$CandidateExe,
  [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$BaselineSha256,
  [Parameter(Mandatory=$true)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$CandidateSha256,
  [Parameter(Mandatory=$true)][string]$Shard1,
  [Parameter(Mandatory=$true)][string]$Shard2,
  [ValidateRange(1,8)][int]$Threads=4
)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Requires native Windows' }
if ($BaselineSha256 -eq $CandidateSha256) { throw 'Baseline and candidate must be distinct native Rattle builds' }
function Confirm-Pe([string]$path,[string]$sha) {
  $path=(Resolve-Path -LiteralPath $path).ProviderPath
  if ([IO.Path]::GetExtension($path) -ne '.exe') { throw 'Expected x64 PE executable' }
  $rd=[IO.BinaryReader]::new([IO.File]::OpenRead($path))
  try {
    if ($rd.BaseStream.Length -lt 88 -or $rd.ReadUInt16() -ne 0x5a4d) { throw 'Missing MZ header' }
    $rd.BaseStream.Position=0x3c
    $pe=$rd.ReadUInt32()
    if ($pe -lt 64 -or $pe -gt $rd.BaseStream.Length-26) { throw 'Invalid PE header offset' }
    $rd.BaseStream.Position=$pe
    if ($rd.ReadUInt32() -ne 0x4550 -or $rd.ReadUInt16() -ne 0x8664) { throw 'Not Windows x64 PE' }
    $rd.BaseStream.Position=$pe+22
    if (($rd.ReadUInt16() -band 0x2000) -ne 0 -or $rd.ReadUInt16() -ne 0x20b) { throw 'Not PE32+ executable' }
  } finally { $rd.Dispose() }
  if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $sha) { throw 'Build hash mismatch' }
  return $path
}
function Confirm-Shard([string]$path,[long]$size,[string]$sha) {
  $f=Get-Item -LiteralPath $path
  if ($f.Length -ne $size -or (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash -ne $sha) {
    throw 'Checkpoint shard size or hash failed'
  }
  return $f.FullName
}
$baseline=Confirm-Pe $BaselineExe $BaselineSha256
$candidate=Confirm-Pe $CandidateExe $CandidateSha256
$a=Confirm-Shard $Shard1 9752076384 '83f6df72874c45d9340bb44a4de493a20484422035cb1c9b25cbf36d807a9a96'
$b=Confirm-Shard $Shard2 11520258240 '419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4'
$names=@('Q4_BENCH','Q4_THREADS','Q4_ARITHMETIC_PROFILE','Q4_SCALAR')
$old=@{}
foreach ($name in $names) { $old[$name]=[Environment]::GetEnvironmentVariable($name,'Process') }
$profile='ggml-cpu-59b7165-avx2-fma-diagnostic'
function Measure-Forward([string]$exe,[string]$label) {
  $start=[Diagnostics.Stopwatch]::StartNew()
  $out=@(& $exe $a $b '-' '4' '17' '10' '17' '28')
  $exit=$LASTEXITCODE
  $start.Stop()
  if ($exit -ne 0) { throw ('Forward failed: '+$label+' exit '+$exit) }
  $next=@($out | ForEach-Object { if ($_ -match '^next ([0-9]+) ([0-9]+) ') { $Matches[1]+':'+$Matches[2] } })
  if (($next -join ',') -ne '3:20,4:13,5:271,6:40') {
    # The source may number generated positions differently; verify tokens and
    # insist that the four positions are consecutive.
    $n=@($next|ForEach-Object { ($_ -split ':')[1] })
    $p=@($next|ForEach-Object { [int](($_ -split ':')[0]) })
    if (($n -join ',') -ne '20,13,271,40' -or $p[1]-ne $p[0]+1 -or $p[2]-ne $p[1]+1 -or $p[3]-ne $p[2]+1) { throw 'Unexpected or incomplete token decisions' }
  }
  if (@($out | Where-Object { $_ -eq "engine.arithmetic_profile $profile" }).Count -ne 1) { throw 'Wrong arithmetic profile' }
  if (@($out | Where-Object { $_ -eq "workers $Threads fused_k true" }).Count -ne 1) { throw 'Wrong worker or fused-k configuration' }
  $metrics=@($out|Where-Object { $_ -match '^done prompt=4 first_us=[0-9]+ decode_steps=3 decode_us=[0-9]+ packed_bytes=[0-9]+$' })
  if ($metrics.Count -ne 1 -or $metrics[0] -notmatch 'first_us=([0-9]+) decode_steps=3 decode_us=([0-9]+) packed_bytes=([0-9]+)$') { throw 'Missing final full-run metrics' }
  $first=[long]$Matches[1]; $decode=[long]$Matches[2]; $bytes=[long]$Matches[3]
  $stages=@($out|Where-Object { $_ -match '^benchmark setup_us=[0-9]+ prefill_and_first_token_us=[0-9]+$' })
  if ($stages.Count -ne 1 -or $stages[0] -notmatch '^benchmark setup_us=([0-9]+) prefill_and_first_token_us=([0-9]+)$') { throw 'Missing benchmark stage metrics' }
  $setup=[long]$Matches[1]; $prefill=[long]$Matches[2]
  if ($first -le 0 -or $prefill -le 0 -or $decode -le 0 -or $bytes -lt 1000000000) { throw 'Implausible work or invalid timer' }
  [pscustomobject]@{label=$label;setup_us=$setup;prefill_us=$prefill;first_us=$first;decode_us=$decode;decode_tps=3000000.0/$decode;end_to_end_ms=$start.Elapsed.TotalMilliseconds;packed_bytes=$bytes;token_positions=$next}
}
try {
  [Environment]::SetEnvironmentVariable('Q4_BENCH','1','Process')
  [Environment]::SetEnvironmentVariable('Q4_THREADS',[string]$Threads,'Process')
  [Environment]::SetEnvironmentVariable('Q4_ARITHMETIC_PROFILE',$profile,'Process')
  [Environment]::SetEnvironmentVariable('Q4_SCALAR',$null,'Process')
  $runs=@((Measure-Forward $baseline A),(Measure-Forward $candidate B),(Measure-Forward $candidate B),(Measure-Forward $baseline A))
  if (@($runs.packed_bytes|Select-Object -Unique).Count -ne 1 -or @($runs | ForEach-Object { $_.token_positions -join ',' } | Select-Object -Unique).Count -ne 1) { throw 'Compared workloads differed' }
  $am=($runs|Where-Object label -eq A|Measure-Object decode_us -Average).Average
  $bm=($runs|Where-Object label -eq B|Measure-Object decode_us -Average).Average
  [pscustomobject]@{mode='native x64 CPU, distinct builds, trace off';order='ABBA';baseline_sha256=$BaselineSha256;candidate_sha256=$CandidateSha256;profile=$profile;threads=$Threads;runs=$runs;decode_speedup=$am/$bm}|ConvertTo-Json -Depth 8
} finally { foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$old[$name],'Process') } }
