# Qwen4-35B-A3B inference in Rattle

[Current engine and build instructions](engine/README.md) | [Windows port](engine/windows/README.md) | [GPU kernel](engine/gpu/README.md)

The Linux CPU forward pass now covers all 40 main layers for the target 1-bit Qwen4 GGUF. A separate exact-profile build matched all 862 captured tensors against llama.cpp. This public portable-math source is a distinct build and does not claim that exact parity result.

Native Windows file mapping and one real quantized row are verified; end-to-end Windows generation, a live chat GUI, and full-model GPU inference are still in progress.

[Original component preview](docs/initial-research-preview.md). Code only; no checkpoint weights or raw captures.

[Live-only Linux console](engine/console/README.md): connect a local Rattle engine and the real GGUF shards. No replay and no public hosted model endpoint.
