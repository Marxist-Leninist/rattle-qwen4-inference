#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
"${MINGW_CC:-x86_64-w64-mingw32-gcc}" -std=c11 -Os -Wall -Wextra -Werror -fno-stack-protector -nostdlib -shared -s -Wl,--entry,0,--dynamicbase,--nxcompat -o winmap.dll winmap.c -lkernel32 -lmsvcrt
