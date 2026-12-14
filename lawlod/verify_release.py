#!/usr/bin/env python3
import csv,hashlib,json,sys
from pathlib import Path
r=Path(__file__).resolve().parent
m=json.loads((r/'publication-manifest.json').read_bytes())
for n,v in m['files'].items():
 p=r/n;assert p.is_file() and p.stat().st_size==v['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==v['sha256'],n
def rows(n):
 with (r/n).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
b,c,s,l=map(rows,['bills.csv','changes.csv','sources.csv','links.csv'])
assert list(map(len,(b,c,s,l)))==[m['counts']['bills'],95,401,498]
B={x['billId'] for x in b};C={x['changeId'] for x in c};S={x['sourceId'] for x in s}
assert all(x['billId'] in B for x in c) and all(x['changeId'] in C and x['sourceId'] in S for x in l)
assert sum(x['role']=='reason' for x in l)==213
try:
 from rdflib import Graph
except ImportError:
 print('PASS integrity and CSV; RDFLib optional checks skipped');sys.exit(0)
g=Graph().parse(r/'law-amendment-linked.ttl',format='turtle');j=Graph().parse(r/'law-amendment-linked.jsonld',format='json-ld')
assert set(g)==set(j) and len(g)==m['counts']['mainTriples']
assert len(list(g.query((r/'reason_paths.rq').read_text(encoding='utf-8'))))==213
ref=Graph().parse(r/'reference-graph.nt',format='nt')
assert len(ref)==m['counts']['referenceTriples'] and len(list(ref.query((r/'exam-links.rq').read_text(encoding='utf-8'))))==2
print('PASS file integrity, CSV, graph equivalence and queries')
