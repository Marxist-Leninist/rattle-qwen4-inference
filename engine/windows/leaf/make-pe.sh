#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 package.py
as --64 shim.S -o shim.elf.o
objcopy --remove-section=.note.GNU-stack -O pe-x86-64 shim.elf.o shim.coff.o
ld -m i386pep --dll --entry=0 --no-insert-timestamp --enable-auto-image-base --nxcompat --dynamicbase --high-entropy-va -o iq4-rattle-win.dll shim.coff.o iq4.def
python3 finish_pe.py
objdump -p iq4-rattle-win.dll > pe-headers.log
objdump -d -M intel iq4-rattle-win.dll > pe-disassembly.log
file iq4-rattle-win.dll
