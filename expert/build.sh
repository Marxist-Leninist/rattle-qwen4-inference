set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
L="${RATTLE_SRC:-$root/rattle-i5-rebuild/src/rattle}/library"
Rt="${RATTLE_BIN:-$root/rattle-i5-rebuilt/ci/compiler}"
cd "$here"
# Extract the existing single decoder, not a divergent duplicate.
python3 - <<'PYEXTRACT'
from pathlib import Path
s=Path('../inspect.rt').read_text()
layout=s[s.index('fn layout('):s.index('struct Tensor')].replace('fn layout(', 'pub fn layout(')
dec=s[s.index('fn half('):s.index('fn main(')].replace('fn decode_block(', 'pub fn decode_block(')
Path('dequant.rt').write_text('use std::io;\nuse crate::iq_grid;\nfn bad(x:&str)->io::Error{io::Error::other(String::from(x))}\n'+layout+dec)
Path('iq_grid.rt').write_bytes(Path('../iq_grid.rt').read_bytes())
PYEXTRACT
"$Rt" build --unproved --baseline --threads 1 --crate-name qwenmoe --output expert --library-crates core,os,access,heap,global,alloc,std "core=$L/core/src/lib.rt" "os=$L/os/src/lib.rt,core" "access=$L/access/src/lib.rt,core,os" "heap=$L/heap/src/lib.rt,core,access,os" "global=$L/global/src/lib.rt,core,access,os" "alloc=$L/alloc/src/lib.rt,core,global" "std=$L/std/src/lib.rt,core,access,alloc,global,heap,os" qwenmoe=expert.rt,core,std
