#!/usr/bin/env python3
"""Verify the exact public release over HTTPS, without login or credentials."""
import hashlib,json,sys,urllib.request,urllib.parse,zipfile,io
BASE='https://ryonakajima421.github.io/lawlod/'
MANIFEST='212ba4169496fe332c56dd8f5229605e60475bf3f46bf111a11d1c5bfa0c6535'
ZIP='a9d017e4464426e238e1c0e97e60e7d48be83d35c32122c655350779970c271d'
def sha(b):return hashlib.sha256(b).hexdigest()
def get(p,max_bytes=40000000):
    url=BASE+urllib.parse.quote(p,safe='/')
    req=urllib.request.Request(url,headers={'User-Agent':'LawLOD-release-verifier/1.0','Cache-Control':'no-cache'})
    with urllib.request.urlopen(req,timeout=40) as r:
        if r.status!=200 or r.geturl()!=url:raise ValueError('Unexpected response: '+str(r.status)+' '+r.geturl())
        raw=r.read(max_bytes+1)
        if len(raw)>max_bytes:raise ValueError('Size limit exceeded')
        return raw
try:
    manifest=get('publication-manifest.json');assert sha(manifest)==MANIFEST,'Incorrect release manifest'
    m=json.loads(manifest)
    assert m['edition']=='R6.11-public-projection-2'
    assert m['counts']['changes']==95 and m['counts']['reasonLinks']==213 and len(m['files'])==24703
    paths=['index.html','explorer.html','explorer.js','cases.html','data.html','quality.html','sparql.html','sparql-ui.js','sparql-worker.js','vendor/oxigraph/web_bg.wasm','LICENSE-DATA.md','law-amendment-linked.ttl','law-amendment-linked.jsonld','reference-graph.nt','api/v1/catalog.json','bills.csv','changes.csv','sources.csv','links.csv','reason_paths.rq','exam-links.csv','id/change/217-kaku-9-management/index.html','id/change/217-kaku-9-management/data.ttl','id/change/217-kaku-9-management/data.jsonld','reuse-study/index.html','reuse-study/lesson.html','reuse-study/analysis.json','reuse-study/group-members.csv','update-test.json','tools/rebuild_public.py','tools/research_reuse.py']
    paths.append(next(p for p in m['files'] if p.startswith('id/change/') and not p.isascii() and p.endswith('/data.ttl')))
    for p in paths:
        b=get(p);v=m['files'][p];assert len(b)==v['bytes'] and sha(b)==v['sha256'],p
        print('PASS',p)
    raw=get('LawLOD_PUBLIC.zip');assert sha(raw)==ZIP,'Download ZIP digest mismatch'
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None and set(z.namelist())==set(m['files'])|{'publication-manifest.json'}
        assert sha(z.read('publication-manifest.json'))==MANIFEST
        assert all(sha(z.read(n))==v['sha256'] for n,v in m['files'].items())
    print(json.dumps({'publicURL':BASE,'status':'PASS','sampledHttpsFiles':len(paths),'downloadedZipAllFilesVerified':len(m['files']),'manifestSha256':MANIFEST},ensure_ascii=False))
except Exception as e:
    print('NOT VERIFIED:',type(e).__name__,str(e),file=sys.stderr);sys.exit(1)
