# Qwen4-35B-A3B inference in Rattle

[Current engine and build instructions](engine/README.md) | [Windows port](engine/windows/README.md) | [GPU kernel](engine/gpu/README.md)

The Linux CPU forward pass now covers all 40 main layers for the target 1-bit Qwen4 GGUF. A separate exact-profile build matched all 862 captured tensors against llama.cpp. This public portable-math source is a distinct build and does not claim that exact parity result.

Native Windows CPU generation is verified on the full split checkpoint from token IDs. See the [Win64 bridge and measured fixture](engine/windows/full/README.md). Full-model GPU inference remains unverified.

[Original component preview](docs/initial-research-preview.md). Code only; no checkpoint weights or raw captures.

[Live-only Linux console](engine/console/README.md): connect a local Rattle engine and the real GGUF shards. No replay and no public hosted model endpoint.
