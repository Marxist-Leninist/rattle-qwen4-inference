# Rattle-to-NVIDIA GPU kernel preview

The Rattle executable emits PTX for an isolated 2,048-wide IQ4_NL projection. NVIDIA `ptxas -arch=sm_75` assembles it to a cubin. The scalar-order cubin matched all 129 synthetic outputs bit-for-bit on an RTX 2060 SUPER. The experimental warp reduction reorders additions and **failed** its preset numeric tolerance; it is not selected. This is not a GPU build of the full Qwen model.

Build with the pinned Rattle compiler and matching source: `cd engine/gpu && bash build.sh`. Use `./iq4-rattle emit > matvec.ptx`, then `ptxas -arch=sm_75 matvec.ptx -o matvec.cubin` and `python3 verify.py --cpu ./iq4-rattle --code matvec.cubin`. The checked rank predicate establishes an integer interval implication when its error bound is supplied. It does not establish that bound for GPU floating-point arithmetic or prove decoded token behavior.
