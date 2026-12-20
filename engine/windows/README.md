# Windows-native port, in progress

Two pieces ran directly on Windows x64 (no VM or WSL):

- The Windows IQ4_NL DLL decoded one real row from the Qwen4-35B-A3B UD-IQ1_S checkpoint. All 2,048 float results matched the Linux Rattle result bit-for-bit. The DLL carries unchanged Rattle kernel bytes and a thin Win64 calling-convention and unwind shim.
- The read-only Win32 mapper checked both real GGUF directories (911 + 1 tensors) and matched independent reads near both file ends, including an offset beyond 11 GB.

These pieces are **not yet connected to an end-to-end Windows forward pass**. Windows cannot generate tokens with this port yet. The otherwise separate Linux engine does.

From the repository root, run `cd engine/windows/leaf && bash build.sh && bash make-pe.sh` with `RATTLE_BIN` and `RATTLE_SRC` set to matching builds. The narrow DLL requires AVX/BMI2; validate CPU support before loading it. Build the separate map DLL with `bash engine/windows/map/build-cross.sh`. No checkpoint bytes or prebuilt DLLs are included.
