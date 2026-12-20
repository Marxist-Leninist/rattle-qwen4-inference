from pathlib import Path
import ctypes as c, hashlib, json, random, struct, subprocess, sys
H=2048
RB=1152
V=(-127,-104,-83,-65,-49,-35,-22,-10,1,13,25,38,53,69,89,113)
P,U,I,UP,Size=c.c_void_p,c.c_uint,c.c_int,c.c_uint64,c.c_size_t
def f32(v):return struct.unpack('<f',struct.pack('<f',v))[0]
def sample(rows=129,actual=None):
 r=random.Random(351725)
 x=[f32(r.uniform(-2,2)) for _ in range(H)]
 w=bytearray(r.randbytes(RB*rows))
 for o in range(0,len(w),18):
  struct.pack_into('<H',w,o,(1,0,0x8000,0x8001,0x3c01,0x9215,0x2879,0x3429)[o//18%8])
 if actual:
  a=Path(actual).read_bytes()
  assert len(a)==RB
  w[:RB]=a
 raw=struct.pack('<2048f',*x)+w
 ans=[]
 for row in range(rows):
  z=0.
  for b in range(H//32):
   offset=row*RB+b*18
   scale=struct.unpack_from('<e',w,offset)[0]
   for j in range(32):
    pb=w[offset+2+(j&15)]
    idx=(pb>>4) if j>=16 else (pb&15)
    z=f32(z+f32(x[b*32+j]*f32(V[idx]*scale)))
  ans.append(z)
 return raw,struct.pack('<'+'f'*rows,*ans)

def gpu(code,raw,n,warp=False):
 try: lib=c.CDLL('libcuda.so.1')
 except OSError: lib=c.WinDLL('nvcuda.dll')
 def call(name,types,*args):
  fn=getattr(lib,name); fn.argtypes=types; fn.restype=I
  status=fn(*args)
  if status: raise RuntimeError(f'{name} CUDA error {status}')
 call('cuInit',[U],0);d=I()
 call('cuDeviceGet',[c.POINTER(I),I],c.byref(d),0)
 name=c.create_string_buffer(128)
 call('cuDeviceGetName',[P,I,I],name,len(name),d)
 ctx=P();call('cuCtxCreate_v2',[c.POINTER(P),U,I],c.byref(ctx),0,d)
 try:
  m=P(); f=P()
  call('cuModuleLoadData',[c.POINTER(P),P],c.byref(m),c.create_string_buffer(code))
  call('cuModuleGetFunction',[c.POINTER(P),P,c.c_char_p],c.byref(f),m,b'iq4_matvec_2048')
  def upload(b):
   x=UP();call('cuMemAlloc_v2',[c.POINTER(UP),Size],c.byref(x),len(b))
   call('cuMemcpyHtoD_v2',[UP,P,Size],x,c.create_string_buffer(b),len(b));return x
  w=upload(raw[H*4:]);x=upload(raw[:H*4]);o=upload(b'\xb6'*((n+32)*4));rows=U(n)
  params=(P*4)(*[c.cast(c.pointer(y),P) for y in (w,x,o,rows)])
  def launch():
   call('cuLaunchKernel',[P,U,U,U,U,U,U,U,P,c.POINTER(P),P],f,(n+3)//4 if warp else (n+63)//64,1,1,128 if warp else 64,1,1,0,None,params,None)
  launch();call('cuCtxSynchronize',[])
  answer=c.create_string_buffer((n+32)*4)
  call('cuMemcpyDtoH_v2',[P,UP,Size],answer,o,len(answer))
  assert answer.raw[n*4:]==b'\xb6'*(32*4), 'GPU wrote beyond logical output'
  e0=P();e1=P()
  for e in (e0,e1):call('cuEventCreate',[c.POINTER(P),U],c.byref(e),0)
  call('cuEventRecord',[P,P],e0,None)
  for _ in range(12): launch()
  call('cuEventRecord',[P,P],e1,None)
  call('cuEventSynchronize',[P],e1); ms=c.c_float()
  call('cuEventElapsedTime',[c.POINTER(c.c_float),P,P],c.byref(ms),e0,e1)
  return answer.raw[:n*4],name.value.decode(),ms.value/12
 finally: call('cuCtxDestroy_v2',[P],ctx)

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('--rows',type=int,default=129)
 p.add_argument('--cpu',type=Path)
 p.add_argument('--code',type=Path)
 p.add_argument('--warp-code',type=Path)
 p.add_argument('--actual-row',type=Path)
 a=p.parse_args()
 assert 1<=a.rows<=4096
 raw,exp=sample(a.rows,a.actual_row)
 d={'rows':a.rows,'hidden':H,'actual_checkpoint_rows':int(a.actual_row is not None),'output_sha256':hashlib.sha256(exp).hexdigest()}
 if a.cpu:
  cmd=[str(a.cpu.resolve()),'cpu']
  assert exp==subprocess.run(cmd,input=raw,capture_output=True,check=True).stdout,'native Rattle differs from Python'
  malformed=[raw[:-1],struct.pack('<I',0x7fc00000)+raw[4:]]
  for v in malformed: assert subprocess.run(cmd,input=v,capture_output=True).returncode!=0
  d.update(cpu_equal=True,rejected_controls=len(malformed))
 if a.code:
  out,name,ms=gpu(a.code.read_bytes(),raw,a.rows)
  assert out==exp, 'GPU differs from scalar reference'
  d.update(gpu_equal=True,gpu=name,warm_kernel_ms=ms)
 if a.warp_code:
  assert a.code
  import statistics
  q=[]
  exact_times,warp_times=[],[]
  for warp in (False,True,True,False,True,False,False,True):
   out,name,ms=gpu((a.warp_code if warp else a.code).read_bytes(),raw,a.rows,warp)
   if warp:
    q.append(out); warp_times.append(ms)
   else:
    assert out==exp; exact_times.append(ms)
  assert all(x==q[0] for x in q)
  acc=struct.unpack('<'+'f'*a.rows,exp); fast=struct.unpack('<'+'f'*a.rows,q[0])
  e=[abs(x-y) for x,y in zip(acc,fast)]
  order=sorted(range(a.rows),key=lambda i:acc[i],reverse=True)
  gap=acc[order[0]]-acc[order[1]]
  assert all(z<=.001+.00002*abs(x) for z,x in zip(e,acc)), 'warp error above fixture tolerance'
  assert max(range(a.rows),key=lambda i:fast[i])==order[0], 'projection top row changed'
  d.update(gpu=name,scalar_median_ms=statistics.median(exact_times),warp_median_ms=statistics.median(warp_times), max_abs=max(e), bit_equal_rows=sum(x==y for x,y in zip(acc,fast)), winning_margin=gap, rank_certified_on_fixture=gap>2*max(e))
 print(json.dumps(d))
