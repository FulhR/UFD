#!/usr/bin/env python3
"""Low-volume public scholarly metadata search; Python 3.10+, stdlib only."""
import argparse,json,sys,urllib.parse,urllib.request,urllib.error,xml.etree.ElementTree as ET
from datetime import datetime,timezone
PROVIDERS=('europepmc','pubmed','openalex','crossref','arxiv','uniprot')
def get(url):
 req=urllib.request.Request(url,headers={'User-Agent':'UFD-Research-Assistant/0.1','Accept':'application/json, application/atom+xml'})
 with urllib.request.urlopen(req,timeout=20) as r:return r.read()
def search(p,q,n):
 q=urllib.parse.quote(q)
 if p=='europepmc':
  d=json.loads(get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&pageSize={n}'));return [{'title':x.get('title'),'authors':x.get('authorString'),'year':x.get('pubYear'),'doi':x.get('doi'),'pmid':x.get('pmid'),'url':'https://europepmc.org/article/MED/'+x['pmid'] if x.get('pmid') else None,'provider':p} for x in d.get('resultList',{}).get('result',[])]
 if p=='pubmed':
  d=json.loads(get(f'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&retmax={n}&term={q}'));ids=d.get('esearchresult',{}).get('idlist',[])
  if not ids:return []
  d=json.loads(get('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&retmode=json&id='+','.join(ids)));return [{'title':v.get('title'),'year':(v.get('pubdate') or '')[:4],'pmid':v.get('uid'),'url':'https://pubmed.ncbi.nlm.nih.gov/'+str(v.get('uid'))+'/' ,'provider':p} for k,v in d.get('result',{}).items() if k!='uids' and isinstance(v,dict)]
 if p=='openalex':
  d=json.loads(get(f'https://api.openalex.org/works?search={q}&per-page={n}'));return [{'title':x.get('title'),'year':x.get('publication_year'),'doi':x.get('doi'),'url':x.get('id'),'provider':p} for x in d.get('results',[])]
 if p=='crossref':
  d=json.loads(get(f'https://api.crossref.org/works?query={q}&rows={n}'));return [{'title':(x.get('title') or [None])[0],'doi':x.get('DOI'),'url':x.get('URL'),'provider':p} for x in d.get('message',{}).get('items',[])]
 if p=='arxiv':
  d=ET.fromstring(get(f'https://export.arxiv.org/api/query?search_query=all:{q}&max_results={n}'));ns={'a':'http://www.w3.org/2005/Atom'};return [{'title':(e.findtext('a:title',default='',namespaces=ns)).strip(),'url':e.findtext('a:id',namespaces=ns),'year':e.findtext('a:published',default='',namespaces=ns)[:4],'provider':p} for e in d.findall('a:entry',ns)]
 if p=='uniprot':
  d=json.loads(get(f'https://rest.uniprot.org/uniprotkb/search?query={q}&format=json&size={n}'));return [{'accession':x.get('primaryAccession'),'organism':x.get('organism',{}).get('scientificName'),'url':'https://www.uniprot.org/uniprotkb/'+x.get('primaryAccession',''),'provider':p} for x in d.get('results',[])]
 raise ValueError('Unknown provider '+p)
def main():
 a=argparse.ArgumentParser(description=__doc__);s=a.add_subparsers(dest='cmd',required=True);s.add_parser('providers');x=s.add_parser('search');x.add_argument('query');x.add_argument('--providers',nargs='+',choices=PROVIDERS,default=['europepmc']);x.add_argument('--limit',type=int,default=5);x.add_argument('--out');z=a.parse_args()
 if z.cmd=='providers':print('\n'.join(PROVIDERS));return 0
 if not z.query.strip() or not 1<=z.limit<=25:a.error('query required; limit must be 1..25')
 out={'query':z.query,'retrieved_at':datetime.now(timezone.utc).isoformat(),'results':[],'errors':[]}
 for p in z.providers:
  try:out['results']+=search(p,z.query,z.limit)
  except (urllib.error.URLError,TimeoutError,ValueError,json.JSONDecodeError,ET.ParseError) as e:out['errors'].append({'provider':p,'error':str(e)})
 payload=json.dumps(out,ensure_ascii=False,indent=2)
 if z.out:open(z.out,'w',encoding='utf-8').write(payload+'\n')
 print(payload);return 0 if out['results'] else 2
if __name__=='__main__':sys.exit(main())
