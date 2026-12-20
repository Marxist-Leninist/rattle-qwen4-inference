#!/bin/bash
set -euo pipefail
bin=$1 src=$2 target=$3 work=$4
mkdir -p "$work"
libs=(core os access heap global alloc std)
bases=( '' core 'core os' 'core access os' 'core access os' 'core global' 'core access alloc global heap os' 'core std')
libcsv=core,os,access,heap,global,alloc,std
all=("${libs[@]}" train)
objs=(); bds=()
for i in "${!all[@]}";do
 n=${all[i]}
 deps=()
 for d in ${bases[i]}; do deps+=(--interface "$work/$d.rti" --codegen-interface "$work/$d.rtc"); done
 input="$src/library/$n/src/lib.rt"; if [[ $n == train ]];then input=$target;fi
 opt=(--crate-name "$n" --library-crates "$libcsv" --threads 1)
 if [[ ! -f "$work/$n.rto" ]]; then
   "$bin" interface "${opt[@]}" --output "$work/$n.rti" --codegen-output "$work/$n.rtc" "${deps[@]}" "$input"
   "$bin" bodies "${opt[@]}" --output "$work/$n.rtb" --export-output "$work/$n.rtg" "${deps[@]}" "$input"
   "$bin" object -O3 "${opt[@]}" --output "$work/$n.rto" "$work/$n.rtb" "${bds[@]}"
 fi
 bds+=("$work/$n.rtb")
 objs+=("$work/$n.rto")
done
:
