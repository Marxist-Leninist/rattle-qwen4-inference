# Native split GGUF gate

The Rattle checker validates total shard count and order, architecture/alignment consistency, tensor extents, known quantized storage layouts, and cross-shard uniqueness. One complete synthetic fixture passed; ten malformed cases were rejected. A separate descriptor-only replay used the actual two-shard Qwen4 35B UD-IQ1_S directories (911 + 1 = 912 tensors), original data offsets and file lengths. The replay omits model weights. Each artifact is a component check only; no full logits, real activation parity, throughput, or complete native executable proof is claimed.
