# Full 40-layer native Windows CPU forward

The Qwen4-35B-A3B UD-IQ1_S forward pass has run natively on Windows x64 against both complete GGUF shards, with no WSL, ELF loader, token replay, or Rust-translated model executable. The model machine code comes from the Rattle compiler. The C files here are only the Windows OS/ABI bridge. This is not a full GPU backend, chat frontend or end-to-end proof.

## Reproduce the PE relink

The linker scripts are intentionally specific to an exact compiler output. They reject an unexpected ELF before using fixed offsets. On Linux, install Python 3 and an x86-64 MinGW-w64 GCC/binutils toolchain. Supply the matching previously built Rattle ELF to the appropriate directory as `forward`, then run the corresponding `make.sh` there. The original build used compiler SHA-256 `31a995f7e315c61d8dee2a4fbb08c4a20ef73233ee831d7730bd2f46b606587a` and the [matching fork revision](https://github.com/Marxist-Leninist/rattle/tree/a1fcbbde3998bcfded484ad5845cb13f01453dd1), with `--unproved` and, for the release build, `-O3`.

| Build | Directory | Input ELF SHA-256 | Tested Windows PE SHA-256 |
| --- | --- | --- | --- |
| Dev | This directory | `50e7712068cea728921df52802c86fbe44d8341180d6225a0e7151458b7f6204` | `63b3a44bdadcdb8e46ca49a70d41f51029940c3a96234bbe41cb372f1eb23787` |
| Optimized | `rebuild/` | `9966a8f4c684c4776fe0c1d7070a30442316467c706853d3293b6dcae457481f` | `202bfeb97e8db72598e1fceb47c5a7bba8405d18b418cbe943dcc81dead1e50f` |

This public patch does not redistribute the two ELF inputs, binaries, checkpoints, or the runtime-derived math tables used for this bit-exact test. The repository's separately published portable Linux forward uses different arithmetic; its ELF is not accepted by this pinned bridge.

## Smoke and performance fixture

On Windows, use the exact two regular-file GGUF shards and a CPU that supports the arithmetic profile's AVX2/FMA path.

```powershell
$env:Q4_THREADS='4'
$env:Q4_BENCH='1'
$env:Q4_ARITHMETIC_PROFILE='ggml-cpu-59b7165-avx2-fma-diagnostic'
.\q4native-O3.exe <shard-1.gguf> <shard-2.gguf> - 4 17 10 17 28
```

Replace the angle-bracket placeholders with quoted paths. Expected greedy token IDs: `20, 13, 271, 40`. The optimized Windows capture matched all 862 traced tensors for this fixture against the reference. In a short four-worker run series, wall time was 57.636 s for optimized quiet (two samples) versus 146.104 s for dev quiet (one sample), about 2.53× on this fixture only. Wall time is launch to exit, not decoder throughput. Use `compare-native-builds.ps1` for a fresh hash-pinned ABBA comparison.

To test whether more CPU workers help, run `python tune-workers.py <O3.exe> <shard-1.gguf> <shard-2.gguf> <new-output-directory>` on an idle, cool Windows PC. The script alternates 4, 6 and 8 workers in balanced order, rejects altered outputs, and reports separate wall, first-token and decode medians. Those worker settings are not yet ranked on the MSI.
