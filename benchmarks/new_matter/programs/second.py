"""Second potential (r2SCAN, different functional) for every hit of screen.jsonl. usage: second.py cutoff"""
import sys,json,os
from multiprocessing import Pool
from core import *
db=DB();CUT=float(sys.argv[1]);M='r2'
def go(l):
    try:
        c=Cache(M);f=l['f'];a,e=relax(Structure(l['cell'],l['sym'],l['pos']),M,fmax=.05,steps=40)
        # rivals: r2SCAN hull uses the r2SCAN single points of every phase within 20 meV of the MP hull, GNoME included
        r=[y for y in db.rivals([x.symbol for x in Composition(f)],.02) if Composition(y[1]).reduced_formula!=f and y[2]<=90]
        miss=[y[0] for y in r if c.get(y[0]) is None]
        for i,s in structs(miss,db).items(): c.put(i,relax(s,M,steps=0)[1])
        h,d=ehull(f,e,[(y[1],c.get(y[0]),y[0]) for y in r if c.get(y[0]) is not None])
        o=dict(f=f,sg=l['sg'],h1=l['h'],h2=h,dec2=d,tf=l['tf'],n=l['n'])
    except Exception as x:o=dict(f=l['f'],sg=l['sg'],err=repr(x)[:100])
    open('second.jsonl','a').write(json.dumps(o)+'\n')
if __name__=='__main__':
    open('second.jsonl','a').close();done={(o['f'],o['sg']) for o in map(json.loads,open('second.jsonl'))}
    L=[l for l in map(json.loads,open('screen.jsonl')) if 'err' not in l and l['h']<=CUT and (l['f'],l['sg']) not in done]
    print(len(L),flush=True)
    with Pool(4,maxtasksperchild=20) as p:list(p.imap_unordered(go,L))
