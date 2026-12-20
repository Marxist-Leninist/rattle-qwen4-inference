# Native Windows CPU inference

The complete 40-layer Qwen4-35B-A3B UD-IQ1_S CPU forward ran on Windows x64 with both real checkpoint shards. It produced the four expected greedy tokens from Rattle-compiled machine code. See the [Win64 bridge, benchmark and limits](full/README.md).

The older [IQ4_NL leaf](leaf/) and [read-only GGUF mapper](map/) remain available as independent verification fixtures. Full Windows GPU inference has not been verified.
