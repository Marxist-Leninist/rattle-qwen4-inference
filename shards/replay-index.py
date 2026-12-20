"""Recreate just the actual tensor directories; tensor payloads remain sparse holes."""
import hashlib,json,pathlib,struct,subprocess,tempfile
D=pathlib.Path(__file__).resolve().parent
src=D/'real-index.private.json'
r=json.loads(src.read_text()); assert len(r)==2
u32=lambda v:struct.pack('<I',v); u64=lambda v:struct.pack('<Q',v)
def st(v):
 b=v.encode();return u64(len(b))+b
def pair(key,t,value):return st(key)+u32(t)+value
def write(q,p):
 m=q['meta'];align=q['align']
 md=[]
 if 'general.architecture' in m:md.append(pair('general.architecture',8,st(m['general.architecture'])))
 if 'general.alignment' in m:md.append(pair('general.alignment',4,u32(align)))
 for k in ('split.no','split.count'):md.append(pair(k,2,struct.pack('<H',m[k])))
 md.append(pair('split.tensors.count',5,u32(m['split.tensors.count'])))
 prefix=b'GGUF'+u32(q['v'])+u64(len(q['ts']))
 pre=prefix+u64(len(md)+1)+b''.join(md)
 ten=b''.join(st(n)+u32(len(axes))+b''.join(map(u64,axes))+u32(kind)+u64(off) for n,axes,kind,off in q['ts'])
 key=st('rattle.synthetic.metadata.padding')+u32(9)+u32(0)
 # Keep original absolute payload offsets. File holes are not checkpoint weights.
 pad=q['data']-(len(pre)+len(key)+8+len(ten))
 assert q['data']%align==0
 with p.open('xb') as f:
  if pad<0:
   f.write(prefix+u64(len(md))+b''.join(md)+ten)
  else:
   f.write(pre+key+u64(pad));f.seek(pad,1);f.write(ten)
  assert (f.tell()+align-1)//align*align==q['data']
  f.truncate(q['bytes'])
with tempfile.TemporaryDirectory() as temp:
 p=[pathlib.Path(temp)/f'shard{i}.gguf' for i in range(2)]
 for m,d in zip(r,p):write(m,d)
 result=subprocess.run([D/'shard-check',*p],text=True,check=True,capture_output=True)
 print(result.stdout,end='')
 print('real-directory-sha256='+hashlib.sha256(src.read_bytes()).hexdigest())
 print('Verified actual tensor directories with original offsets and lengths; payload was not verified.')
