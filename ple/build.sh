#!/bin/bash
set -euo pipefail
RATTLE_BIN=$(realpath "${RATTLE_BIN:-../../rattle-i5-rebuilt/ci/compiler}")
RATTLE_SRC=$(realpath "${RATTLE_SRC:-../../rattle-i5-rebuild/src/rattle}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if [[ -n ${RATTLE_LIB_CACHE:-} ]]; then
  cp "$RATTLE_LIB_CACHE"/{core,os,access,heap,global,alloc,std}.rt{b,c,i,o} "$work"/
fi
bash ../compile_ir.sh "$RATTLE_BIN" "$RATTLE_SRC" "$PWD/index.rt" "$work"
args=()
for n in core os access heap global alloc std train; do args+=("$work/$n.rto"); done
"$RATTLE_BIN" link --unproved --crate-name train --output ple-index "${args[@]}"
