"""Independent fixed-width row oracle; Python is test tooling only."""
import random,subprocess as sp,tempfile as tf
from pathlib import Path
import sys

exe=Path(__file__).with_name('ple-index').resolve()
mask=2**64-1
r=random.Random(42)
synthetic=(3,8,248045,248059,160003584,
 (0xfba51df925c3a44d,0xfedcba9876543217,0x789234afffffffff),
 [(i*10000220,10000111+i*2) for i in range(16)])
def script(p):
    n,per,eos,img,rows,mm,heads=p
    return f'{n} {per} {eos} {img} {rows}\n'+' '.join(map(str,mm))+'\n'+''.join(f'{a} {b}\n' for a,b in heads)

def ref(p,t,prev):
    n,per,eos,img,rows,mults,heads=p
    x=[(img or eos) if t==-1 else t]+list(reversed(prev[-(n-1):]))
    x.extend([eos]*(n-len(x)))
    for j,q in enumerate(x[1:],1):
        if q==eos or q<0:
            x[j:]=[eos]*(n-j)
            break
    out=[]
    for order in range(2,n+1):
        v=0
        for m,xv in zip(mults[:order],x[:order]):
            v^=(xv*m)&mask
        for o,z in heads[(order-2)*per:(order-1)*per]:
            y=o+v%z
            assert o<=y<o+z<=rows
            out.append(y)
    return out

def oracle(p,lines,explicit=False):
    cache={}
    out=[]
    for seq,t,*ps in lines:
        prev=ps if explicit else cache.get(seq,[])
        out.append(ref(p,t,prev))
        if not explicit:
            cache[seq]=prev+[t if t!=-1 else p[3] or p[2]]
    return out

def run(path,lines,explicit=False,check=True):
    cmd=[str(exe),str(path)]+(['prev'] if explicit else [])
    inp=''.join(' '.join(map(str,x))+'\n' for x in lines)
    got=sp.run(cmd,input=inp,text=True,capture_output=True,check=check)
    if not check:return got
    return [list(map(int,q.split()[1:])) for q in got.stdout.splitlines()]

def suite(path,p):
    n,per,eos,img,rows,mm,heads=p
    assert n==3 and per==8
    ordinary=[(1,11),(2,22),(1,33),(1,eos),(2,55),
             (1,77),(2,-1),(1,300),(2,111),(4,eos),(4,-1)]
    for _ in range(1000):
        ordinary.append((r.randrange(13),r.choice([-1,eos,r.randrange(248320)])))
    assert run(path,ordinary)==oracle(p,ordinary)
    corners=[(0,8,-1,-1),(0,8,123,-1),(0,eos,123,456),
             (0,8,999,eos),(0,9,999,292),(1,-1,123,456)]
    for _ in range(1000):
        corners.append((r.randrange(13),r.randrange(248320),r.choice([-1,eos,r.randrange(248320)]),r.choice([-1,eos,r.randrange(248320)])))
    assert run(path,corners,True)==oracle(p,corners,True)
    long=[(0,21),(0,22),(0,23),(0,eos),(0,30),(0,31),(0,32)]
    chunk=[(0,t,*([(-1),(-1)]+[x[1] for x in long[:i]])[-2:]) for i,(_,t) in enumerate(long)]
    assert run(path,long)==run(path,chunk,True)
    return len(ordinary)+len(corners)+len(long)

with tf.TemporaryDirectory() as temp:
    path=Path(temp)/'profile'
    path.write_text(script(synthetic))
    count=suite(path,synthetic)
    print(f'{count} PLE positions × 16 heads matched independent reference, including explicit-cache/prefill agreement')
    n,per,eos,img,rows,mm,heads=synthetic
    for head in ((1,0),(rows,1),(2**64-1,2),(0,10000221)):
        broken=(n,per,eos,img,rows,mm,[head]+heads[1:])
        path.write_text(script(broken))
        assert run(path,[(0,12)],check=False).returncode!=0
    # Profile falls back to EOS as stand-in for image embedding if absent.
    fallback=(n,per,eos,0,rows,mm,heads);path.write_text(script(fallback))
    lines=[(0,123),(0,-1),(0,456)]
    assert run(path,lines)==oracle(fallback,lines)
    print('4 malformed head ranges rejected; image-to-EOS fallback matched')
    if len(sys.argv)>1:
        actual=Path(sys.argv[1])
        parts=list(map(int,actual.read_text().split()))
        n,per,eos,img,rows=parts[:5]
        p=(n,per,eos,img,rows,parts[5:5+n],list(zip(parts[5+n::2],parts[6+n::2])))
        print(f'{suite(actual,p)} positions × 16 heads also matched using actual checkpoint profile')
