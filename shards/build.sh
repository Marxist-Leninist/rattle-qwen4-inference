set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
L="$root/rattle-i5-rebuild/src/rattle/library"
Rt="$root/rattle-i5-rebuilt/ci/compiler"
cd "$here"
"$Rt" build --unproved --baseline --threads 1 --crate-name agrank --output shard-check --library-crates core,os,access,heap,global,alloc,std "core=$L/core/src/lib.rt" "os=$L/os/src/lib.rt,core" "access=$L/access/src/lib.rt,core,os" "heap=$L/heap/src/lib.rt,core,access,os" "global=$L/global/src/lib.rt,core,access,os" "alloc=$L/alloc/src/lib.rt,core,global" "std=$L/std/src/lib.rt,core,access,alloc,global,heap,os" agrank=index.rt,core,std
