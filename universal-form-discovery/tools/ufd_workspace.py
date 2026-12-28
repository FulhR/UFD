#!/usr/bin/env python3
"""Local SHA-256 chained research ledger (tamper-evident, not immutable)."""
import argparse,hashlib,json,sys
from pathlib import Path
from datetime import datetime,timezone
try:from .ufd_lock import exclusive
except ImportError:from ufd_lock import exclusive
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def sha(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def events(p):
 f=Path(p)/'events.jsonl';return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()] if f.exists() else []
def append(p,e):
 # Two writers must not take the same previous event, or the chain breaks.
 with exclusive(Path(p)/'events.jsonl'):return _append(p,e)
def _append(p,e):
 old=events(p);x={'seq':len(old)+1,'timestamp':datetime.now(timezone.utc).isoformat(),'previous_hash':old[-1]['hash'] if old else '0'*64,**e};x['hash']=sha(x)
 with (Path(p)/'events.jsonl').open('a',encoding='utf-8') as f:f.write(canon(x)+'\n')
 return x
def verify(p):
 prev='0'*64
 for i,e in enumerate(events(p),1):
  h=e.get('hash');body={k:v for k,v in e.items() if k!='hash'}
  if e.get('seq')!=i or e.get('previous_hash')!=prev or sha(body)!=h:return False,i
  prev=h
 return True,None
def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True);i=s.add_parser('init');i.add_argument('path');i.add_argument('--name',default='Research');l=s.add_parser('log');l.add_argument('path');l.add_argument('--kind',required=True);l.add_argument('--status',choices=['proposed','written','executed','observed','verified','failed'],required=True);l.add_argument('--summary',required=True);l.add_argument('--claims',nargs='*',default=[]);v=s.add_parser('verify');v.add_argument('path');r=s.add_parser('report');r.add_argument('path');a=p.parse_args()
 if a.cmd=='init':append(a.path,{'kind':'project_init','status':'written','summary':a.name,'claims':[]});print(a.path);return 0
 if a.cmd=='log':print(append(a.path,{'kind':a.kind,'status':a.status,'summary':a.summary,'claims':a.claims})['hash']);return 0
 if a.cmd=='verify':ok,n=verify(a.path);print('VALID' if ok else 'INVALID at event '+str(n));return 0 if ok else 1
 es=events(a.path);ok,n=verify(a.path);print('# Research ledger\n\nEvents: '+str(len(es))+'\nIntegrity: '+('valid' if ok else 'invalid at '+str(n)))
 for e in es:print('- '+str(e['seq'])+' ['+e['status']+'] '+e['kind']+': '+e['summary']+' ('+e['hash'][:12]+')')
 return 0 if ok else 1
if __name__=='__main__':sys.exit(main())
