"""Independent dense gather-mask oracle for native Rattle selection."""
from pathlib import Path
import math,random,struct,subprocess as sp
exe=Path(__file__).with_name("qsa-native")
r=random.Random(610)
def f(v):return struct.unpack("<f",struct.pack("<f",v))[0]
def bits(v):return struct.pack(">f",v).hex()
def test(dim,heads,kpool,nkv,budget,pool,keys,queries,expected_error=None):
    n=len(keys);tailn=len(queries[0][-1]);scale=f(1/f(math.sqrt(dim)))
    flat=[dim,heads,kpool,nkv,budget,n,len(queries),tailn]
    flat.extend(v for k in keys for v in k);flat.extend(v for p in pool for v in p)
    expected=[]
    for q,vis,tail in queries:
        flat.extend(v for h in q for v in h);flat.extend(vis);flat.extend(tail)
        scores=[]
        for index,k in enumerate(keys):
            if not vis[index]:scores.append(float("-inf"));continue
            dots=[]
            for h in q:
                dot=0.
                for a,b in zip(h,k):dot=f(dot+f(a*b))
                dots.append(max(0.,dot))
            score=0.
            for d in dots:score=f(score+f(d*scale))
            scores.append(score)
        number=min(n,budget//kpool)
        sorted_candidates=sorted(range(n),key=lambda i:(-scores[i],i))
        members=set()
        for i in sorted_candidates[:number]:
            if math.isfinite(scores[i]):members.update(pool[i])
        members.update(x for x in tail if x<nkv)
        expected.extend(["scores "+' '.join(bits(x) for x in scores),"rows"+(' '+' '.join(str(x) for x in sorted(members)) if members else "")])
    p=sp.run([str(exe)],input=' '.join(map(str,flat)),text=True,capture_output=True)
    if expected_error:
        assert p.returncode and expected_error in p.stderr,p
    else:
        assert p.returncode==0,p.stderr
        assert p.stdout.splitlines()==expected
    return len(queries)
n=11; width=16; h=4; kp=4
p=[list(range(i*kp,(i+1)*kp)) for i in range(n)]
keys=[[r.randint(-257,257)/256 for _ in range(width)] for _ in p]
qs=[[r.randint(-257,257)/256 for _ in range(width)] for _ in range(h)]
def vec():return [[r.randint(-271,271)/256 for _ in range(width)] for _ in range(h)]
cases=[(vec(),[int(i<=j%11) for i in range(n)],[44+j%3,48,48]) for j in range(100)]
test(width,h,kp,48,13,p,keys,cases)
test(width,h,kp,48,13,p,keys,[(qs,[0]*n,[44,48,48])])
test(width,h,kp,48,0,p,keys,[(qs,[1]*n,[44,48,48])])
padded=p[:-1]+[[48]*4]
test(width,h,kp,48,44,padded,keys,[(qs,[1]*(n-1)+[0],[44,48,48])])
test(width,h,kp,48,44,padded,keys,[(qs,[1]*n,[44,48,48])],"sentinel")
test(width,h,kp,48,44,p,keys,[(qs,[1]*n,[2,48,48])],"overlapping")
test(width,h,kp,48,4,p,[[0.]*width for _ in p],[(qs,[1]*n,[44,48,48])],"tie")
test(width,h,kp,48,44,p[:-1]+[p[0]],keys,[(qs,[1]*n,[44,48,48])],"overlapping")
print("103 QSA query fixtures: exact FP32 scores and dense keep-mask membership; 4 bad/ambiguous layouts rejected")
