"""Extract an audited ELF leaf by symbol, verify its exact instruction contract."""
import hashlib,re,struct as s,subprocess as sp
from pathlib import Path
name="train::iq4_value"
elf=Path("iq4-linux")
def output(*args):
    return sp.check_output(args,text=True)
sym=[l.split() for l in output("nm","-anS",str(elf)).splitlines() if l.endswith(" "+name)]
assert len(sym)==1,sym
address=int(sym[0][0],16);size=int(sym[0][1],16)
data=elf.read_bytes()
assert data[:6]==b"\x7fELF\x02\x01"
program_header=s.unpack_from("<Q",data,32)[0]
ph_size,ph_count=s.unpack_from("<HH",data,54)
section=None
for i in range(ph_count):
    typ,flags,fo,va,pa,fs,ms,align=s.unpack_from("<IIQQQQQQ",data,program_header+i*ph_size)
    if typ==1 and flags&1 and va<=address and address+size<=va+fs:
        section=data[fo+address-va:fo+address-va+size]
assert section is not None
# Exact measured compiler sequence. Fail closed if source/compiler/codegen changes.
expected=bytes.fromhex("40f6c70848b98198adbfcfddeaf648b8010d192635455971480f44c1c1e703c4e2c3f7c00fbec0c5f057c9c5f22ac8c5fa59c1c3")
assert section==expected,("kernel changed; review all instructions before PE packaging",section.hex())
Path("iq4.bin").write_bytes(section)
print(f"elf_leaf_bytes={len(section)} sha256={hashlib.sha256(section).hexdigest()} exact_instruction_gate=pass")
