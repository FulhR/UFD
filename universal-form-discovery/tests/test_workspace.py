import json,tempfile,unittest
from pathlib import Path
from tools.ufd_workspace import append,verify
class Tests(unittest.TestCase):
 def test_chain(self):
  with tempfile.TemporaryDirectory() as d:append(d,{'kind':'test','status':'written','summary':'a'});append(d,{'kind':'test','status':'executed','summary':'b'});self.assertEqual(verify(d),(True,None))
 def test_tamper(self):
  with tempfile.TemporaryDirectory() as d:
   append(d,{'kind':'test','status':'written','summary':'a'});p=Path(d)/'events.jsonl';x=json.loads(p.read_text());x['summary']='changed';p.write_text(json.dumps(x)+'\n');self.assertFalse(verify(d)[0])
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(verify(d),(True,None))
if __name__=='__main__':unittest.main()
