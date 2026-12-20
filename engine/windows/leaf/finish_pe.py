"""Fill and verify the single x64 RUNTIME_FUNCTION descriptor."""
from pathlib import Path
import hashlib,struct as s,subprocess as sp
p=Path("iq4-rattle-win.dll")
b=bytearray(p.read_bytes())
pe=s.unpack_from("<I",b,0x3c)[0]
assert b[:2]==b"MZ" and b[pe:pe+4]==b"PE\0\0"
machine,n,ts,sy,nsym,opts,flags=s.unpack_from("<HHIIIHH",b,pe+4)
a=pe+24
assert machine==0x8664 and flags&0x2000 and s.unpack_from("<H",b,a)[0]==0x20b
assert s.unpack_from("<I",b,a+16)[0]==0,"unexpected DLL entrypoint"
base=s.unpack_from("<Q",b,a+24)[0]
tables={}
for i in range(n):
    off=a+opts+i*40
    name=b[off:off+8].rstrip(b"\0").decode()
    sz,va,rs,ptr=s.unpack_from("<IIII",b,off+8)
    tables[name]=(va,ptr,sz)
symbols={}
for l in sp.check_output(["nm","-an",str(p)],text=True).splitlines():
    parts=l.split()
    if len(parts)==3 and parts[-1] in ("iq4_value_win64","iq4_value_win64_end","iq4_unwind","iq4_payload"):
        symbols[parts[-1]]=int(parts[0],16)-base
pdata,p_ptr,ps=tables[".pdata"]
assert ps==12
assert s.unpack_from("<II",b,a+112+3*8)==(pdata,12)
ir,il=s.unpack_from("<II",b,a+112+1*8)
if ir or il:
    iva,iptr,isz=tables[".idata"]
    assert ir==iva and il==isz and not any(b[iptr:iptr+isz]),"non-empty import descriptor"
record=tuple(symbols[k] for k in ("iq4_value_win64","iq4_value_win64_end","iq4_unwind"))
s.pack_into("<III",b,p_ptr,*record)
text,tptr,_=tables[".text"]
kernel=Path("iq4.bin").read_bytes()
payload_start=tptr+symbols["iq4_payload"]-text
assert b[payload_start:payload_start+len(kernel)]==kernel
wrapper=b[tptr+record[0]-text:tptr+record[1]-text]
assert len(wrapper)==22 and wrapper[:11]==bytes.fromhex("574883ec204889cf0f28c1") and wrapper[11]==0xe8 and wrapper[16:]==bytes.fromhex("4883c4205fc3")
assert record[0]+16+s.unpack_from("<i",wrapper,12)[0]==symbols["iq4_payload"]
udata,uptr,_=tables[".xdata"]
assert b[uptr+record[2]-udata:uptr+record[2]-udata+8]==bytes.fromhex("0105020005320170")
# Update checksum after inserting unwind descriptor.
s.pack_into("<I",b,a+64,0)
checksum=0
for i in range(0,len(b),2):
    checksum+=int.from_bytes(b[i:i+2],"little")
    checksum=(checksum&0xffff)+(checksum>>16)
checksum=(checksum&0xffff)+(checksum>>16)
s.pack_into("<I",b,a+64,checksum+len(b))
p.write_bytes(b)
print(f"PE32+ AMD64 DLL, no imports or entrypoint; preserved Rattle bytes {len(kernel)}; unwind descriptor {record}")
print(f"pe_sha256={hashlib.sha256(b).hexdigest()}")
