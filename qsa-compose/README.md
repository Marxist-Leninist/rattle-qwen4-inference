# Native Rattle Qwen4exp QSA selector

Implements the next composition stage immediately before sparse GQA attention.
The supplied Q vectors and pooled K vectors are already projected,
normalized and rotated; pool visibility, physical KV cell membership, and
tail cell indices are inputs. This fixture does not project checkpoint
weights, perform normalization or RoPE, build a rolling memory pool, or
compute final attention logits. No actual Qwen teacher trace or model output
is included.

Per query and eligible pool, use the sum over heads of
`max(0,dot(q_head,k_pool))/sqrt(indexer_head_size)` with FP32 computation.
Keep the top `min(n_pool, indexer_top_k/kpool)` eligible pools plus the
live incomplete tail (invisible pools score negative infinity; the
`n_kv` tail sentinel is skipped). Output row IDs are a sorted set matching
dense mask membership, not the upstream backend's physical top-k slot
ordering. A caller needing exact physical row-reduction order must apply
the mask to that reference order. Numeric differences from optimized dot
implementations and equal scores at the cutoff must be resolved from an
actual backend trace. The component refuses a cutoff tie rather than guess.
Malformed selected visible pools, out-of-range cells, nonfinite score and
duplicate live cells are rejected.

Compared against an independently coded dense-mask oracle: 103 synthetic
query fixtures matched all FP32 scores bit-for-bit and selected cell sets.
Four malformed or ambiguous layouts rejected. Cases include short visible
prefixes, absent pools, zero selection quota, dead pooled slots, and tail
sentinels. Synthetic shape D=16, four heads, pool width four, 11 blocks;
this is not a throughput benchmark or full checkpoint parity.

Run on Linux with the pinned Rattle compiler and local source:
```sh
bash build.sh
python3 test_qsa.py
```
CLI stdin header: dimension, heads, kpool, n_kv, indexer_top_k, number of
pools, number of queries, tail slots per query, then pooled keys and block
membership arrays. For each query follow with its Q values, one 0/1
visibility flag per pool, and physical tail cell IDs. Emits pool score bits
then sorted visible rows on consecutive lines. No Python or llama.cpp in
the Rattle runtime; Python is test tooling. Build remains `--unproved`.

Primary sources: [Qwen4exp graph selector](https://github.com/ggml-org/llama.cpp/blob/master/src/models/qwen4exp.cpp)
and [GGML CPU score implementation](https://github.com/ggml-org/llama.cpp/blob/master/ggml/src/ggml-cpu/ops.cpp).
Fetched-source checksums in upstream-read.sha256 are provenance, not bundled
copies or an assertion of numerical equality to CPU SIMD.
