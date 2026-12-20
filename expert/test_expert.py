"""Independent F32/Q8_0 expert fixture; no model weights required."""
import math,random,struct,subprocess,tempfile
from pathlib import Path
SX=struct.Struct('<f')
def f(x): return SX.unpack(SX.pack(x))[0]
tool=Path(__file__).with_name('expert').resolve()
with tempfile.TemporaryDirectory() as d:
 root=Path(d); rng=random.Random(711)
 def data(kind,m,n):
  a=[]; b=bytearray()
  for i in range(m):
   row=[]
   if kind==8:
    for j in range(n//32):
     scale=rng.choice([0.125,0.25,-0.5,0.0625])
     q=[rng.randrange(-8,9) for _ in range(32)]
     b+=struct.pack('<e32b',scale,*q); row += [f(z*scale) for z in q]
   else:
    row=[rng.randrange(-16,17)/16 for _ in range(n)]
    b+=struct.pack('<%df'%n,*row)
   a.append(row)
  return a,b
 def dot(m,x):
  out=[]
  for row in m:
   v=0.0
   for a,b in zip(row,x): v=f(v+f(a*b))
   out.append(v)
  return out
 checked=0
 for case in range(20):
  h,e=(32,64) if case%2 else (64,32)
  kg,ku,kd=tuple(8 if case&(1<<j) else 0 for j in range(3))
  g,gb=data(kg,e,h);u,ub=data(ku,e,h);w,wb=data(kd,h,e)
  xs=[rng.randrange(-8,9)/16 for _ in range(h)];(root/'x').write_bytes(struct.pack('<%df'%h,*xs))
  # Put all projections in one file with unrelated bytes between spans.
  p=root/'pack';p.write_bytes(b'prefix.'+gb+b'gap'+ub+b'then'+wb)
  gs=dot(g,xs);us=dot(u,xs)
  a=[f(f(z*f(1/(1+math.exp(-z))))*b) for z,b in zip(gs,us)]
  scale=0.0 if case==0 else 0.125
  y=[f(z*scale) for z in dot(w,a)]
  out=root/f'y{case}'
  cmd=list(map(str,[tool,h,e,root/'x',p,7,kg,p,10+len(gb),ku,p,14+len(gb)+len(ub),kd,scale,out]))
  subprocess.run(cmd,check=True,capture_output=True)
  assert out.read_bytes()==struct.pack('<%df'%h,*y),case
  checked+=h
  bad=[*cmd];bad[11]=str(p.stat().st_size-1);bad[-1]=str(root/'truncated')
  assert subprocess.run(bad,capture_output=True).returncode and not Path(bad[-1]).exists()
  bad=[*cmd];bad[-2]='NaN';bad[-1]=str(root/'badweight')
  assert subprocess.run(bad,capture_output=True).returncode and not Path(bad[-1]).exists()
 print(f'PASS: {checked} bit-identical projections over 20 F32/Q8_0 fixtures; 40 rejected range/NaN controls')
