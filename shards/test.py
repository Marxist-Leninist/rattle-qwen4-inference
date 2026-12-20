from pathlib import Path
from struct import pack
import subprocess,tempfile
binary=Path(__file__).with_name('shard-check').resolve()
u32=lambda i:pack('<I',i)
u64=lambda i:pack('<Q',i)
def string(x):
 x=x.encode()
 return u64(len(x))+x
def meta(k,t,b):return string(k)+u32(t)+b
def write(path,no,count,num,tensors,arch='qwen4exp',align=32,truncate=0):
 md=[meta('general.architecture',8,string(arch)),meta('general.alignment',4,u32(align)),meta('split.no',2,pack('<H',no)),meta('split.count',2,pack('<H',count)),meta('split.tensors.count',5,u32(num))]
 b=b'GGUF'+u32(3)+u64(len(tensors))+u64(len(md))+b''.join(md)
 for n,dim,t,off in tensors:
  b+=string(n)+u32(len(dim))+b''.join(map(u64,dim))+u32(t)+u64(off)
 with path.open('wb') as f:
  f.write(b)
  f.truncate((len(b)+align-1)//align*align+max(t[3]+16384 for t in tensors)-truncate)
with tempfile.TemporaryDirectory() as d:
 a=Path(d)/'a'; b=Path(d)/'b'
 src=[('left',[32],0,0),('right',[32],0,128)]
 dst=[('token',[128,128],20,0)]
 def test(label,expect,cmd=None):
  p=subprocess.run(cmd or [binary,a,b],capture_output=True,text=True,check=False)
  assert (p.returncode==0)==expect,(label,p.stdout,p.stderr)
  if expect:assert 'tensors=3 architecture=qwen4exp' in p.stdout,p.stdout
  print('PASS',label)
 write(a,0,2,3,src);write(b,1,2,3,dst)
 test('complete in-order shards',True)
 test('reversed order',False,[binary,b,a])
 test('missing shard',False,[binary,a])
 test('same file duplicated',False,[binary,a,a])
 for label,args,kwargs in [
   ('wrong logical count',(1,2,4,dst),{}),('wrong physical count',(1,3,3,dst),{}),
   ('cross-shard repeated tensor',(1,2,3,[('left',[128,128],20,0)]),{}),
   ('mismatched architecture',(1,2,3,dst),{'arch':'qwen3'}),
   ('mismatched alignment',(1,2,3,dst),{'align':64}),
   ('unknown quant format',(1,2,3,[('token',[128,128],196,0)]),{}),
   ('short tensor payload',(1,2,3,dst),{'truncate':16378})
 ]:
  write(b,*args,**kwargs);test(label,False)
