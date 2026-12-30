from core import *
import sys
from multiprocessing import Pool
M=sys.argv[1];T=json.load(open('slack.json'))[M]
def go(i):
    c=Cache(M)
    if c.get(i+'#r') is None: c.put(i+'#r',relax(structs([i],None)[i],M,fmax=.04,steps=60)[1])
if __name__=='__main__':
    with Pool(4) as p:p.map(go,sorted(T,key=lambda i:-T[i][2]),chunksize=1)
    print(M,'done',len(T))
