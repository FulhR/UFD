import sys,collections
from screen import *
L=ranked();json.dump(L,open('ranked.json','w'))
print(len(L))
for t in(.3,.2,.1,.05,.03,.01):
    x=[l for l in L if l[1]>=t];print(t,len(x),len({l[0] for l in x}),len({l[3] for l in x}))
print(sum(json.loads(q)['f']in{l[0] for l in L} for q in open('screen.jsonl')))
S=[json.loads(q) for q in open('screen.jsonl')]
for q in sorted([json.loads(q) for q in open('second.jsonl') if 'err' not in json.loads(q)],key=lambda q:max(q['h1'],q['h2'])):print(q['f'],round(q['h1']*1e3),round(q['h2']*1e3),q['tf'],q['n'])
