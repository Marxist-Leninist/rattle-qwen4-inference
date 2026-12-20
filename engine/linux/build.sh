#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
RT=${RATTLE_BIN:?set RATTLE_BIN to a compatible Rattle compiler}
LIB=${RATTLE_SRC:?set RATTLE_SRC to the matching runtime source root}
mode=()
case "${1:-dev}" in
  dev) ;;
  baseline) mode+=(--baseline) ;;
  release) mode+=(-O3) ;;
  *) exit 2 ;;
esac
"$RT" build --unproved "${mode[@]}" --threads 1 --crate-name forward --output forward \
  --library-crates core,os,access,heap,global,alloc,std \
  "core=$LIB/library/core/src/lib.rt" "os=$LIB/library/os/src/lib.rt,core" \
  "access=$LIB/library/access/src/lib.rt,core,os" "heap=$LIB/library/heap/src/lib.rt,core,access,os" \
  "global=$LIB/library/global/src/lib.rt,core,access,os" "alloc=$LIB/library/alloc/src/lib.rt,core,global" \
  "std=$LIB/library/std/src/lib.rt,core,access,alloc,global,heap,os" forward=forward.rt,core,std
