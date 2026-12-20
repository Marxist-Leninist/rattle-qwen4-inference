# Qwen4-35B-A3B in Rattle · engineering preview

This is an **incomplete, code-only research implementation** for Qwen4-35B-A3B (`qwen4exp`, GGUF). It is not a chatbot and cannot yet run the full forward graph. No pretrained weights or benchmark hardware captures are included.

The model kernels here are written in Rattle. Python is used only for test fixtures and differential checks. The current runtime builds on Linux x86-64, using the Rattle compiler and its standard library. It does not link llama.cpp. The upstream [Qwen4 graph](https://github.com/ggml-org/llama.cpp/blob/master/src/models/qwen4exp.cpp) is a compatibility reference. GGML IQ tables retain their original MIT notice in `GGML-LICENSE`.

Implemented and exercised separately: bounded GGUF indexing, all weight block types used by the target, PLE addressing and duplicate-row planning, initial embedding view, recurrent convolution, and top-eight expert routing. The normalized routing kernel matched 1,536 numerical fixtures, including ties, extreme finite logits and nonzero epsilon. With zero epsilon and a selected maximum, the selected-only normalization reduces exponent evaluations from 256 to 8. That is an operation count, **not** a measured model speedup. Synthetic full-trace harness rejects wrong tokens, logits and truncated runs. The AnTT files cover stated bounds and acceptance predicates; the engine is not proved end-to-end.

## Build the inspector and routing test

Set absolute paths to a compatible Rattle compiler and source checkout (source path contains `library/`):

```sh
export RATTLE_BIN=/path/to/rattle/compiler
export RATTLE_SRC=/path/to/rattle
bash build.sh
python3 test_inspect.py
bash route/build.sh
./route/route
```

Open: recurrent state update, complete expert projections, layer composition, full/indexed attention, tokenizer, matched full-model prefill/decode, and speed/RAM/physical-I/O benchmarks. The greater-than-20-tokens/s decode target is unverified. GUI follows verified native inference.
