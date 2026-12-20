"""Differential fixture writer; no Python dependency for the inspector."""
from pathlib import Path
import struct as s, subprocess as sp, sys, tempfile as tf

exe=str(Path(sys.argv[1] if len(sys.argv)>1 else "gguf-inspect").resolve())
def bstr(x):
    x=x.encode()
    return s.pack("<Q",len(x))+x
def meta(k,t,v):
    return bstr(k)+s.pack("<I",t)+v
def row(name,shape,kind,off):
    return bstr(name)+s.pack("<I"+"Q"*len(shape)+"IQ",len(shape),*shape,kind,off)
def build(rows,v=3,arch="qwen3next",a=32,extra=(),bytes_=256):
    m=[meta("general.architecture",8,bstr(arch)),meta("general.alignment",4,s.pack("<I",a)),
       meta("split.no",2,s.pack("<H",1)),meta("split.count",2,s.pack("<H",2)),
       meta("split.tensors.count",5,s.pack("<I",320)),
       meta("tokenizer.ggml.tokens",9,s.pack("<IQ",8,3)+bstr("a")+bstr("β")+bstr("🎁")),
       meta("tokenizer.ggml.scores",9,s.pack("<IQfff",6,3,1,2,3)),*extra]
    raw=s.pack("<4sIQQ",b"GGUF",v,len(rows),len(m))+b"".join(m+rows)
    raw+=b"\0"*((-(len(raw)))%(a or 32))
    return raw+b"\0"*bytes_
rows=[row("blk.0.ffn_gate_exps.weight",[256,2],19,0),
      row("blk.0.attn_norm.weight",[8],0,128),
      row("two_quant_blocks_per_row",[64,2],2,160)]
with tf.TemporaryDirectory() as temp:
    f=Path(temp)/"fixture.gguf"
    def check(blob,good,terms=()):
        f.write_bytes(blob)
        p=sp.run([exe,str(f)],capture_output=True,text=True)
        assert (p.returncode==0)==good,p
        for term in terms:
            assert term in p.stdout+p.stderr,(term,p)
    check(build(rows),True,['architecture="qwen3next"','split_no=Some(1)','split_count=Some(2)','bytes=Some(100)','bytes=Some(72)','bytes=Some(32)'])
    check(build(rows,v=2,arch="qwen3moe"),True,['architecture="qwen3moe"'])
    check(build([row("unknown",[256],77,0)]),True,["bytes=None"])
    check(build(rows,v=9),False,["unsupported GGUF version"])
    check(build(rows,bytes_=170),False,["tensor extends beyond"])
    check(build(rows,a=7),False,["invalid GGUF alignment"])
    check(build([row("bad",[255,2],19,0)]),False,["multiple of quant block"])
    check(build([row("f",[64],0,0),row("g",[16],1,64)]),False,["overlapping tensors"])
    check(build([row("f",[16],0,0),row("f",[16],1,64)]),False,["duplicate tensor"])
    check(build(rows,extra=[meta("general.architecture",8,bstr("different"))]),False,["duplicate metadata"])
    check(build([row("overflow",[2**63,4],0,0)]),False)
    check(build([row("f",[8],0,1)]),False,["unaligned"])
    check(build(rows)[:96],False)
    check(b"FUGG"+build(rows)[4:],False,["not a little-endian"])
print("14 GGUF fixture checks passed")

import random,re
rng=random.Random(300)
table=[int(z,16) for z in re.findall(r"0x[0-9a-f]{16}",Path(__file__).with_name("iq_grid.rt").read_text().split("pub const XXS")[0])]
def as_bits(xs):
    return [s.pack(">f",x).hex() for x in xs]
def f32(x):
    return s.unpack("<f",s.pack("<f",x))[0]
def iq_ref(h,lo,high):
    d=s.unpack("<e",s.pack("<H",h))[0]
    o=[]
    for i in range(32):
        hi=high[i//4]
        code=lo[i]+((hi//(8**(i%4)))%8)*256
        w=table[code].to_bytes(8,"little",signed=False)
        grid=s.unpack("8b",w)
        scale=f32(d*(2*((hi//4096)%8)+1))
        delta=.125 if hi<32768 else -.125
        o.extend(f32(scale*(g+delta)) for g in grid)
    return o
with tf.TemporaryDirectory() as temp:
    f=Path(temp)/"payload.gguf"
    def decode(kind,n,payload,expect):
        b=build([row("weight",[n],kind,64)],bytes_=64+len(payload))
        f.write_bytes(b[:-len(payload)]+payload)
        p=sp.run([exe,str(f),"weight"],capture_output=True,text=True,check=True)
        o=[line for line in p.stdout.splitlines() if line.startswith("BLOCK ")][0].split()[1:]
        assert o==as_bits(expect),(kind,o[:12],as_bits(expect)[:12])
    decode(0,1,s.pack("<f",.125),[.125])
    decode(1,1,s.pack("<H",0x8001),[-2**-24])
    decode(1,1,s.pack("<H",0x8000),[-0.0])
    decode(2,32,s.pack("<e",.5)+bytes((i | ((15-i)<<4)) for i in range(16)),[.5*(i-8) for i in range(16)]+[.5*(7-i) for i in range(16)])
    decode(30,1,s.pack("<H",0xbf00),[-.5])
    n=[-127,-104,-83,-65,-49,-35,-22,-10,1,13,25,38,53,69,89,113]
    decode(20,32,s.pack("<e",.5)+bytes((i | ((15-i)<<4)) for i in range(16)),[.5*v for v in (n+n[::-1])])
    decode(8,32,s.pack("<e",.25)+bytes((i+120)%256 for i in range(32)),[.25*s.unpack("b",bytes([i+120]))[0] for i in range(32)])
    for kind in (12,13):
        for _ in range(24):
            a=[rng.randrange(64) for _ in range(8)]
            c=[rng.randrange(64) for _ in range(8)]
            scales=bytes([a[i]+(a[i+4]//16)*64 for i in range(4)]+[c[i]+(c[i+4]//16)*64 for i in range(4)]+[a[i+4]%16+(c[i+4]%16)*16 for i in range(4)])
            q=[[rng.randrange(32 if kind==13 else 16) for j in range(32)] for i in range(8)]
            lo=bytes(q[i][j]%16+16*(q[i+1][j]%16) for i in range(0,8,2) for j in range(32))
            hi=bytes(sum((q[i][j]//16)*(2**i) for i in range(8)) for j in range(32)) if kind==13 else b""
            decode(kind,256,s.pack("<ee",.375,.125)+scales+hi+lo,[.375*a[i]*x-.125*c[i] for i in range(8) for x in q[i]])
    table_text=Path(__file__).with_name("iq_grid.rt").read_text()
    xxs=[int(z,16) for z in re.findall(r"0x[0-9a-f]{16}",table_text.split("pub const XXS")[1].split("pub const XS")[0])]
    xs=[int(z,16) for z in re.findall(r"0x[0-9a-f]{16}",table_text.split("pub const XS")[1])]
    def even_signs(s7):
        return s7+128*(sum(bool(s7&(1<<k)) for k in range(7))%2)
    for typ,grid,ncases in ((16,xxs,16),(17,xs,16)):
        for case in range(ncases):
            vals=[];packed=[];scales=[]
            for grp in range(8):
                codes=[(case*32+grp*4+i)%len(grid) for i in range(4)]
                signs=[rng.randrange(128) for _ in range(4)]
                al,ar=rng.randrange(16),rng.randrange(16) if typ==17 else 0
                if typ==16:
                    packed.append(bytes(codes)+s.pack("<I",sum(v*(128**k) for k,v in enumerate(signs))+(al<<28)))
                else:
                    packed.append(s.pack("<4H",*(c+512*v for c,v in zip(codes,signs))))
                    scales.append(al+16*ar)
                for k,(ident,signs7) in enumerate(zip(codes,signs)):
                    v=grid[ident].to_bytes(8,"little")
                    scale=0.1875*(.5+(al if typ==16 or k<2 else ar))
                    mask=even_signs(signs7)
                    vals.extend(scale*q*(-1. if mask&(1<<i) else 1.) for i,q in enumerate(v))
            decode(typ,256,s.pack("<e",.75)+b"".join(packed)+bytes(scales),vals)
    for _ in range(32):
        h=rng.choice([0x3800,0xb800,0x0001,0x4100])
        base=s.unpack("<e",s.pack("<H",h))[0]
        ix=[rng.randrange(2048) for _ in range(32)]
        neg=[rng.randrange(2) for _ in range(32)]
        scales=[rng.randrange(8) for _ in range(16)]
        qs=bytes(v%256 for v in ix)
        nib=[v//256+sign*8 for v,sign in zip(ix,neg)]
        qh=bytes(nib[i]+16*nib[i+1] for i in range(0,32,2))
        sc=s.pack("<4H",*(sum(scales[4*g+j]*8**j for j in range(4))+((h>>(4*g))%16)*4096 for g in range(4)))
        vals=[]
        for i,c in enumerate(ix):
            dd=-.125 if neg[i] else .125
            grid=s.unpack("8b",table[c].to_bytes(8,"little"))
            vals.extend(base*(2*scales[i//2]+1)*(g+dd) for g in grid)
        decode(29,256,qs+qh+sc,vals)
    for i in range(64):
        lo=bytes((i*32+j)&255 for j in range(32))
        high=[(sum((((i*32+4*k+j)>>8)&7)<<(3*j) for j in range(4))) | ((k%8)<<12) | ((k%2)<<15) for k in range(8)]
        if i%2:
            high=[v^0x8000 for v in high]
        h=[0x3c00,0x0001,0xbc00,0x5a03][i%4]
        decode(19,256,s.pack("<H",h)+lo+s.pack("<8H",*high),iq_ref(h,lo,high))
    for _ in range(16):
        lo=bytes(rng.randrange(256) for _ in range(32))
        high=[rng.randrange(65536) for _ in range(8)]
        h=rng.randrange(0x7000)
        decode(19,256,s.pack("<H",h)+lo+s.pack("<8H",*high),iq_ref(h,lo,high))
print("199 serialized payload fixtures bit-exact; all 2048 IQ1_S codewords covered")


with tf.TemporaryDirectory() as temp:
    f=Path(temp)/"actual-shape-sparse.gguf"
    width,rows=128,160_003_584
    tensor_name="per_layer_token_embd.weight"
    h=build([row(tensor_name,[width,rows],20,0)],arch="qwen4exp",bytes_=0)
    payload_size=(width//32)*18*rows
    block=s.pack("<e",.5)+bytes([0xf0]*16)
    with f.open("wb") as stream:
        stream.write(h)
        stream.seek(len(h)+payload_size-18)
        stream.write(block)
    assert f.stat().st_size==len(h)+11_520_258_048
    assert f.stat().st_blocks*512<1024*1024
    last=width//32*rows-1
    p=sp.run([exe,str(f),tensor_name,str(last)],check=True,capture_output=True,text=True)
    output=[line for line in p.stdout.splitlines() if line.startswith("BLOCK ")][0]
    assert output.split()[1:]==as_bits([-.5*127]*16+[.5*113]*16)
    p=sp.run([exe,str(f),tensor_name,str(last+1)],capture_output=True,text=True)
    assert p.returncode!=0 and "sample block exceeds tensor extent" in p.stderr
print("qwen4exp actual-shape sparse shard: last IQ4_NL block decoded beyond 11 GB; out-of-bounds block rejected")
