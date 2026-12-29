import pyarrow.parquet as pq,sqlite3,json
c=sqlite3.connect('st.db');c.execute('create table s(k text primary key,j text)')
f=pq.ParquetFile('../data/mp.parquet')
for b in f.iter_batches(3000,columns=['material_id','structure']):
    c.executemany('insert or replace into s values(?,?)',[('mp:'+r['material_id'],json.dumps([r['structure']['lattice']['matrix'],[max(s['species'],key=lambda q:q['occu'])['element'] for s in r['structure']['sites']],[s['abc'] for s in r['structure']['sites']]])) for r in b.to_pylist() if r['structure']])
c.commit();print(c.execute('select count(*) from s').fetchone())
