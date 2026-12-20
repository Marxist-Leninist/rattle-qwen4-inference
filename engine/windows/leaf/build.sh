#!/bin/bash
set -euo pipefail
RATTLE_BIN=$(realpath "${RATTLE_BIN:?set RATTLE_BIN to the pinned Rattle compiler}")
RATTLE_SRC=$(realpath "${RATTLE_SRC:?set RATTLE_SRC to the matching Rattle source root}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if [[ -n ${RATTLE_LIB_CACHE:-} ]]; then
  cp "$RATTLE_LIB_CACHE"/{core,os,access,heap,global,alloc,std}.rt{b,c,i,o} "$work"/
fi
bash ../../../compile_ir.sh "$RATTLE_BIN" "$RATTLE_SRC" "$PWD/kernel.rt" "$work"
args=()
for n in core os access heap global alloc std train; do args+=("$work/$n.rto"); done
"$RATTLE_BIN" link --unproved --crate-name train --output iq4-linux "${args[@]}"
