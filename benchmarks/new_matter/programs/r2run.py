"""Round 2: every ranked swap with probability >= .03, most probable half first, then the rest."""
from screen import *
if __name__=='__main__':
    L=[tuple(x) for x in json.load(open('ranked.json')) if x[1]>=.03]
    done={(o['f'],o['sg']) for o in map(json.loads,open('screen.jsonl'))};L=[x for x in L if (x[0],x[2]) not in done]
    random.Random(7).shuffle(L);print('todo',len(L),flush=True)
    with Pool(4,maxtasksperchild=60) as P:
        for i,o in enumerate(P.imap_unordered(one,L)):
            if i%50==0: print(i,time.strftime('%H:%M:%S'),flush=True)
    print('END',flush=True)
