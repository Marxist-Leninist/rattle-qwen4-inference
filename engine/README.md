# Pure Rattle Qwen4-35B-A3B engine update

| Component | Status |
| --- | --- |
| Linux CPU forward graph | Implements 40 main layers with packed weights, recurrent and attention state, routed and shared experts and PLE. Runs token IDs and greedy generation. |
| Exact arithmetic reference run | On the real UD-IQ1_S checkpoint, the separate exact-profile build matched llama.cpp on 862/862 traced tensors and four greedy choices. [Numeric receipt](linux/validated-reference.json). This finite test is not a whole-engine proof. |
| This portable Linux source | Uses only Rattle math instead of redistributing tables recovered from a separately distributed runtime. It is a distinct arithmetic build and does **not** inherit that bit-exact result. |
| [Native Windows](windows/) | Full 40-layer CPU forward and four greedy tokens verified on the split checkpoint with Rattle-compiled x64 code. The public bridge is pinned to the validated Rattle images. |
| [GPU](gpu/) | Isolated Qwen-format GPU kernel; no full GPU engine or tokens/sec claim. |

## Run local Linux inference

Set absolute paths to a compatible Rattle compiler and matching source providing `library/`. Use the exact two regular-file GGUF shards. No weights are included.

```sh
export RATTLE_BIN=/absolute/path/to/rattle
export RATTLE_SRC=/absolute/path/to/rattle-source
bash engine/linux/build.sh release
export Q4_THREADS=4
./engine/linux/forward /path/to/shard1.gguf /path/to/shard2.gguf - 4 17 10 17 28
```

The binary receives token IDs, not chat text. The dash disables tensor dumps. One text sequence up to 2,051 consumed tokens is supported; the indexed attention case here does not implement general long-context selection. No MTP draft path, tokenizer UI, or full GPU generation backend is included. This build remains unproved end to end. The Linux engine core is Rattle; the Windows port uses thin OS and ABI adapters.

The Windows timing fixture is documented separately; broad throughput targets remain unverified. The source-only package contains no checkpoint weights, checkpoint tail bytes, binaries built from an external runtime, raw activation traces, or private host paths.
