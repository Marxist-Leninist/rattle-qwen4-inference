# Qwen4 Rattle Console

A **live-only**, token-ID interface to the Linux Rattle forward executable. Nothing is generated or displayed until you run a configured local engine. No canned content, browser-side model, external API, prompts in logs, or uploads.

## Run on Linux

You need a native Rattle `forward` executable, the two compatible Qwen4-35B-A3B UD-IQ1_S GGUF shards, and Python 3.11+.

```sh
python3 bridge.py --engine ./forward --shard1 /path/to/shard1.gguf --shard2 /path/to/shard2.gguf
```

Open the printed `http://127.0.0.1:…` address. Enter one to eight input token IDs, choose one to four output tokens, then press **Run live engine**. Initial IDs are the diagnostic prompt, not output. The engine's actual stdout records are streamed as they are emitted. **Stop** (or Escape) aborts the request. A complete result requires the requested token count and a successful native exit. Closing the console does not make a partial response a success.

The bridge selects the diagnostic profile only for the hash-pinned verified executable. Other binaries are asked to use the open portable-math profile. It defaults to four engine threads and disables internal tensor dumps. `--threads` and `--timeout` are bounded. It binds only the IPv4 loopback address; don't reverse-proxy it to the internet. It reports whether the executable hash matches the previously verified Linux build and checks each GGUF header; it does not verify complete model hashes and does not establish parity for arbitrary inputs. This is not an end-user chat tokenizer, GPU run, or verified Windows backend.

## Test

`python3 -B test_bridge.py` uses a short-lived process-protocol fixture in a temporary directory to test native stdout framing and error handling. It is not inference and is not a runtime fallback. For actual model validation the real executable and GGUF pair must be checked separately, then run through the bridge.
