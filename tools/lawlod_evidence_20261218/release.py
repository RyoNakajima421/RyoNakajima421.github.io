import sys
mode=sys.argv.pop(1)
if mode=='build':
 """Build exact checked public supplement from pinned already-public archive."""
 import base64,hashlib,io,json,lzma,shutil,sys,tarfile,zipfile
 from pathlib import Path,PurePosixPath
 from collections import Counter
 HERE=Path(__file__).resolve().parent
 BASE=Path('lawlod');OUT=Path(sys.argv[1])
 PIN='db64c5eeb1ba442eb41a4148ed44953e1ff86d0e05d7f2d28102d95d86c54719'
 ZIP_PIN='74a0b83332d7f9146c114f1c010e9227bd21c82a4a4b5b7af00d94d7571b682a'
 PAYLOAD='41eb59490354783d5c0f1c9b81cc643027e95dc83cdedb116a891fde146f83a0'
 MANIFEST='f5c38f372ac539df51133022bb6507d669425c027fb85076e1ecfe756177ea59'
 def sha(b):return hashlib.sha256(b).hexdigest()
 def encode(m):return (json.dumps(m,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 assert __debug__
 m=json.loads((BASE/'publication-manifest.json').read_bytes())
 assert sha((BASE/'publication-manifest.json').read_bytes())==PIN
 assert sha((BASE/'LawLOD_PUBLIC.zip').read_bytes())==ZIP_PIN
 assert m['edition']=='R6.11-public-projection-10-continuity-replay-judge-5'
 assert len(m['files'])==24865
 meta=json.loads('{\n  "edition": "R6.11-public-projection-10-continuity-replay-judge-5-evidence-1",\n  "evidenceSupplement": {\n    "added": [\n      "evidence/decisions.csv",\n      "evidence/evidence.css",\n      "evidence/index.html",\n      "evidence/join766.json",\n      "evidence/links.csv",\n      "evidence/live.rq",\n      "evidence/omit.csv",\n      "evidence/replay.py",\n      "evidence/reuse.md",\n      "evidence/reverse.csv",\n      "evidence/speech-hashes.json",\n      "evidence/study.json",\n      "evidence/worksheet.html",\n      "foundation/topic766.nt",\n      "foundation/topic766.rq",\n      "reuse-study/lesson-original.html"\n    ],\n    "baseEdition": "R6.11-public-projection-10-continuity-replay-judge-5",\n    "baseZipSha256": "74a0b83332d7f9146c114f1c010e9227bd21c82a4a4b5b7af00d94d7571b682a",\n    "changed": [\n      "LICENSE-DATA.md",\n      "README.md",\n      "about-ui.html",\n      "cases.html",\n      "data.html",\n      "foundation/index.html",\n      "foundation/lookup.js",\n      "foundation/query.html",\n      "foundation/query.js",\n      "id/change/211-衆法-13-_h6-328d06b3ef7d61862195/index.html",\n      "id/change/211-衆法-13-_h6-3592726d655164fd7a57/index.html",\n      "id/change/211-衆法-13-_h6-59ef1991788524bb18db/index.html",\n      "id/change/211-衆法-13-_h6-7973d374b553c0efc5e5/index.html",\n      "id/change/211-衆法-13-_h6-860b0fb2093a1ff358b8/index.html",\n      "id/change/211-衆法-13-_h6-9b104d2e428968bc5e31/index.html",\n      "id/change/213-kaku-15-review/index.html",\n      "id/change/213-kaku-24-designation/index.html",\n      "id/change/213-kaku-24-diet-protection/index.html",\n      "id/change/213-kaku-24-pm-report/index.html",\n      "id/change/213-kaku-27-oversight/index.html",\n      "id/change/216-shu-6-date/index.html",\n      "id/change/216-shu-6-disclosure/index.html",\n      "id/change/216-shu-6-payment/index.html",\n      "id/change/217-kaku-1-basic-deduction/index.html",\n      "id/change/217-kaku-1-correction/index.html",\n      "id/change/217-kaku-1-funding-review/index.html",\n      "id/change/217-kaku-1-pension-withholding/index.html",\n      "id/change/217-kaku-1-tax-review/index.html",\n      "id/change/217-kaku-1-year-end/index.html",\n      "id/change/217-kaku-21-advice/index.html",\n      "id/change/217-kaku-21-beds/index.html",\n      "id/change/217-kaku-21-care/index.html",\n      "id/change/217-kaku-21-ehr/index.html",\n      "id/change/217-kaku-21-insurers/index.html",\n      "id/change/217-kaku-21-records/index.html",\n      "id/change/217-kaku-3-repayment-period/index.html",\n      "id/change/217-kaku-3-repayment/index.html",\n      "id/change/217-kaku-30-counsel-video/index.html",\n      "id/change/217-kaku-30-personal-information/index.html",\n      "id/change/217-kaku-30-secrecy/index.html",\n      "id/change/217-kaku-32-review-time/index.html",\n      "id/change/217-kaku-33-plan/index.html",\n      "id/change/217-kaku-33-purpose/index.html",\n      "id/change/217-kaku-34-condo-review/index.html",\n      "id/change/217-kaku-39-review-scope/index.html",\n      "id/change/217-kaku-39-review-time/index.html",\n      "id/change/217-kaku-4-authority/index.html",\n      "id/change/217-kaku-4-oversight/index.html",\n      "id/change/217-kaku-4-review/index.html",\n      "id/change/217-kaku-48-start-date/index.html",\n      "id/change/217-kaku-50-deterrence/index.html",\n      "id/change/217-kaku-50-freelance/index.html",\n      "id/change/217-kaku-59-pension-adjustment/index.html",\n      "id/change/217-kaku-59-pension-mitigation/index.html",\n      "id/change/217-kaku-9-class-size/index.html",\n      "id/change/217-kaku-9-management/index.html",\n      "id/change/217-kaku-9-start/index.html",\n      "id/change/217-kaku-9-work-survey/index.html",\n      "id/change/217-kaku-9-working-hours/index.html",\n      "id/change/219-kaku-12-medical-review/index.html",\n      "id/change/_a-213-kaku-47-promulgation/index.html",\n      "id/change/_a-213-shu-13-promulgation/index.html",\n      "id/change/_a-216-shu-6-staged-repeal/index.html",\n      "id/change/_a-221-kaku-41-property-rules/index.html",\n      "id/change/_a2-213-kaku-24-promulgation/index.html",\n      "id/change/_a2-217-kaku-30-staged-start/index.html",\n      "id/change/_f-218-shu-1-importer-eligibility/index.html",\n      "id/change/_f-218-shu-1-relief-interaction/index.html",\n      "id/change/added-213-衆法-13-1/index.html",\n      "id/change/added-213-衆法-13-2/index.html",\n      "id/change/added-213-衆法-13-3/index.html",\n      "id/change/added-213-衆法-13-4/index.html",\n      "id/change/added-213-衆法-13-5/index.html",\n      "id/change/added-213-衆法-13-6/index.html",\n      "id/change/added-213-衆法-13-7/index.html",\n      "id/change/added-213-衆法-13-8/index.html",\n      "id/change/added-213-衆法-13-9/index.html",\n      "id/change/added-213-閣法-26-1/index.html",\n      "id/change/added-213-閣法-31-1/index.html",\n      "id/change/added-213-閣法-34-1/index.html",\n      "id/change/added-213-閣法-47-1/index.html",\n      "id/change/added-213-閣法-47-2/index.html",\n      "id/change/added-213-閣法-47-3/index.html",\n      "id/change/added-213-閣法-47-4/index.html",\n      "id/change/added-213-閣法-59-1/index.html",\n      "id/change/added-213-閣法-59-2/index.html",\n      "id/change/added-213-閣法-59-3/index.html",\n      "id/change/added-213-閣法-59-4/index.html",\n      "id/change/added-213-閣法-59-5/index.html",\n      "id/change/added-213-閣法-59-6/index.html",\n      "id/change/added-218-衆法-1-1/index.html",\n      "id/change/added-218-衆法-1-2/index.html",\n      "id/change/added-218-衆法-1-3/index.html",\n      "id/change/added-218-衆法-1-4/index.html",\n      "id/change/added-218-衆法-1-5/index.html",\n      "id/change/added-221-衆法-27-1/index.html",\n      "id/change/added-221-衆法-27-2/index.html",\n      "id/change/added-221-衆法-27-3/index.html",\n      "id/change/added-221-衆法-27-4/index.html",\n      "id/change/added-221-衆法-27-5/index.html",\n      "id/change/added-221-閣法-30-1/index.html",\n      "id/change/added-221-閣法-41-1/index.html",\n      "id/change/added-221-閣法-61-1/index.html",\n      "id/change/added-221-閣法-61-2/index.html",\n      "index.html",\n      "judge/index.html",\n      "quality.html",\n      "reuse-study/index.html",\n      "reuse-study/lesson.html"\n    ],\n    "independentHumanReview": false,\n    "note": "Source-level presentation and reproducible supplementary analysis; fixed datasets, original URIs and original metrics retained.",\n    "sourceDataUnchanged": true,\n    "topicCandidateTriples": 16\n  },\n  "previousManifestSha256": "db64c5eeb1ba442eb41a4148ed44953e1ff86d0e05d7f2d28102d95d86c54719"\n}\n')
 delta=meta['evidenceSupplement']
 changed=set(delta['changed']);added=set(delta['added']);original=set(m['files'])
 assert len(changed)==109 and len(added)==16 and changed<=original and not added&original
 assert all(n.endswith(('.html','.js')) or n in ('README.md','LICENSE-DATA.md') for n in changed)
 assert all(n.startswith('evidence/') or n in ('foundation/topic766.nt','foundation/topic766.rq','reuse-study/lesson-original.html') for n in added)
 b=base64.b64decode(''.join((HERE/n).read_text().strip() for n in ('payload-0.b64','payload-1.b64')),validate=True)
 assert sha(b)==PAYLOAD
 new={}
 with tarfile.open(fileobj=io.BytesIO(lzma.decompress(b)),mode='r:') as t:
  for member in t:
   n=member.name
   assert member.isfile() and n in changed|added and n not in new and not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts
   new[n]=t.extractfile(member).read()
 assert set(new)==changed|added
 with zipfile.ZipFile(BASE/'LawLOD_PUBLIC.zip') as z:
  assert z.testzip() is None and set(z.namelist())==original|{'publication-manifest.json'} and len(z.namelist())==24866
  assert z.read('publication-manifest.json')==(BASE/'publication-manifest.json').read_bytes()
  assert not OUT.exists();OUT.mkdir(parents=True)
  for n in sorted(original|added):
   if n in original:
    b=z.read(n);assert m['files'][n]==dict(bytes=len(b),sha256=sha(b)),n
    assert b==(BASE/n).read_bytes(),n
   if n in new:
    if n in original:assert b!=new[n] or n in changed,n
    b=new[n];m['files'][n]=dict(bytes=len(b),sha256=sha(b))
   p=OUT/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 m.update(meta)
 assert len(m['files'])==24881 and sha(encode(m))==MANIFEST
 (OUT/'publication-manifest.json').write_bytes(encode(m))
 with zipfile.ZipFile(OUT/'LawLOD_PUBLIC.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n in sorted(set(m['files'])|{'publication-manifest.json'}):
   z.writestr(zipfile.ZipInfo(n,(2026,12,18,0,0,0)),(OUT/n).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
 print('PINNED RELEASE BUILT',m['edition'],len(m['files']),MANIFEST,sha((OUT/'LawLOD_PUBLIC.zip').read_bytes()),flush=True)
elif mode=='check':
 import csv, json, hashlib, sys, threading, re, zipfile
 from pathlib import Path
 from urllib.parse import urlsplit,urljoin,unquote
 from collections import Counter
 from lxml import html
 from functools import partial
 from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
 from playwright.sync_api import sync_playwright
 root=Path(sys.argv[1]).resolve()
 meta=json.loads((root/'publication-manifest.json').read_bytes())
 delta=meta['evidenceSupplement']
 paths=set(meta['files'])|{'publication-manifest.json','LawLOD_PUBLIC.zip'}
 def doc(n):return html.fromstring((root/n).read_bytes().decode())
 def rows(n):
  with (root/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
 assert len(meta['files'])==24881 and len(delta['changed'])==109 and len(delta['added'])==16
 with zipfile.ZipFile(root/'LawLOD_PUBLIC.zip') as z:
  assert z.testzip() is None and set(z.namelist())==paths-{'LawLOD_PUBLIC.zip'} and len(z.namelist())==24882
  for n in z.namelist():assert z.read(n)==(root/n).read_bytes(),n
 changes=delta['changed']+delta['added']
 frags={};links=0
 for n in changes+['explorer.html']:
  if not n.endswith('.html'):continue
  d=doc(n);ids=d.xpath('//@id')
  assert len(ids)==len(set(ids)),n
  assert len(d.xpath('//meta[translate(@http-equiv,"ABCDEFGHIJKLMNOPQRSTUVWXYZ","abcdefghijklmnopqrstuvwxyz")="content-security-policy"]'))==1,n
  assert not d.xpath('//@*[starts-with(name(),"on")]'),n
  for href in d.xpath('//@href|//@src|//@action'):
   u=urlsplit(urljoin('https://local.invalid/lawlod/'+n,href))
   assert u.scheme in ('http','https','mailto'),(n,href)
   if u.netloc not in ('local.invalid','ryonakajima421.github.io') or not u.path.startswith('/lawlod/'):continue
   p=unquote(u.path.removeprefix('/lawlod/'))
   if p.endswith('/') or not p:p+='index.html'
   if p not in paths and p+"/index.html" in paths:p+="/index.html"
   assert p in paths,(n,p)
   links+=1
   if u.fragment and '=' not in u.fragment and p.endswith('html') and u.fragment!='topic766':
    if p not in frags:frags[p]=doc(p).xpath('//@id')
    assert unquote(u.fragment) in frags[p],(n,p,u.fragment)
 details={n:doc(n) for n in changes if n.startswith('id/change/')}
 assert len(details)==95
 for p,d in details.items():
  assert len(d.xpath('//*[@id="reasons"]'))==1 and len(d.xpath('//details[summary[contains(.,"旧版")]]'))==1,p
  assert len(d.xpath('//h3[.="変更の内容を確認する"]/following-sibling::ul[1]//a'))>=3,p
 labels={'individual-explanation':'個別の理由','package-explanation':'修正全体の趣旨','context-only':'背景','description-only':'内容の説明','not-reviewed':'未確認'}
 for r in rows('foundation/current-reason-assessments.csv'):
  p=unquote(urlsplit(r['changeURI']).path.removeprefix('/lawlod/'))+'/index.html'
  d=details[p];g=d.xpath('//article[not(ancestor::details)][.//a[text()=$sid]]',sid=r['sourceId'])
  assert len(g)==1 and r['sourceURL'] in g[0].xpath('.//@href'),r['sourceId']
  assert r['finding'] in g[0].text_content() and r['limit'] in g[0].text_content(),r['sourceId']
  if r['assessment'] in labels:assert labels[r['assessment']] in g[0].text_content(),r['sourceId']
 e=doc('evidence/index.html')
 assert len(e.xpath('//section[@id="compare"]//details[not(.//details)]'))==69
 assert len(e.xpath('//section[@id="method"]//tbody/tr'))==28
 assert len(e.xpath('//section[@id="boundary"]//tbody/tr'))==5
 assert doc('judge/index.html').xpath('//*[@id="project-purpose"]')
 assert doc('quality.html').xpath('//*[@id="project-purpose"]')
 print('STATIC PASS',links,'links, 95 detail pages, 213 reason records',flush=True)
 from rdflib import Graph
 g=Graph().parse(root/'foundation/foundation.ttl',format='turtle')
 extra=Graph().parse(root/'foundation/topic766.nt',format='nt')
 assert len(extra)==16 and not len(g&extra)
 g+=extra
 def query(n):
  return [tuple('' if x is None else str(x) for x in row) for row in g.query((root/n).read_text())]
 for k,v in json.loads((root/'foundation/query-results.json').read_bytes()).items():
  assert Counter(query('foundation/'+k+'.rq'))==Counter(tuple('' if x is None else str(x) for x in r) for r in v['rows']),k
 assert query('foundation/topic766.rq')==[tuple(r) for r in json.loads((root/'evidence/join766.json').read_bytes())['results']]
 assert query('evidence/live.rq')==[]
 print('RDF PASS: 8 unchanged query outputs, topic match and negative control',flush=True)
 
 class Quiet(SimpleHTTPRequestHandler):
  def log_message(self,*a):pass
 srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=root.parent))
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 base=f'http://127.0.0.1:{srv.server_port}/{root.name}/'
 with sync_playwright() as pw:
  import os
  exe=os.environ.get('CHROMIUM')
  b=pw.chromium.launch(**({'executable_path':exe} if exe else {}),args=['--no-sandbox'])
  p=b.new_page(viewport={'width':1280,'height':900})
  errors=[]; external=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('request',lambda r:external.append(r.url) if urlsplit(r.url).netloc != urlsplit(base).netloc else None)
  p.goto(base+'index.html');assert p.get_by_role('link',name='トップ',exact=True).count()==1
  p.get_by_role('link',name='比較例',exact=True).click();assert p.url.endswith('evidence/index.html')
  p.goto(base+'index.html');p.locator('#home-q').fill('教員');p.locator('#home-q').press('Enter')
  p.wait_for_url('**/explorer.html#q=*');assert p.locator('#search').input_value()=='教員'
  assert 0<p.locator('.record:visible').count()<95
  for width in [1280,390,320]:
   p.set_viewport_size({'width':width,'height':900})
   for n in ['index.html','judge/index.html','evidence/index.html','reuse-study/lesson.html','evidence/worksheet.html','id/change/217-kaku-9-working-hours/index.html','foundation/query.html']:
    resp=p.goto(base+n);assert resp.status==200,n
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(n,width)
  p.set_viewport_size({'width':1280,'height':900})
  p.goto(base+'foundation/query.html#topic766')
  p.wait_for_function("document.querySelector('#run').disabled===false",timeout=30000)
  assert p.locator('#preset').input_value()=='topic766'
  p.locator('#run').click()
  j=json.loads((root/'evidence/join766.json').read_bytes())
  assert p.locator('#results tbody tr').all_text_contents() # exact cell check below
  def current():
   return [r.locator('td').all_text_contents() for r in p.locator('#results tbody tr').all()]
  assert current()==j['results'],(current(),j['results'])
  for k,v in json.loads((root/'foundation/query-results.json').read_bytes()).items():
   p.locator('#preset').select_option(k);p.locator('#load').click()
   p.wait_for_function("document.querySelector('#query').value=== "+json.dumps((root/'foundation'/f'{k}.rq').read_text()))
   p.locator('#run').click()
   assert p.locator('#status').inner_text().startswith('実行完了：'+str(len(v['rows']))+'件'),(k,p.locator('#status').inner_text())
   if len(v['rows'])<=200:assert Counter(map(tuple,current()))==Counter(tuple('' if x is None else str(x) for x in r) for r in v['rows']),k
  assert not errors,errors
  assert not external,external
  b.close()
 srv.shutdown()
 print('BROWSER PASS: navigation, responsive layouts, all 9 SPARQL presets, no external request or errors',flush=True)
elif mode=='live':
 """Verify anonymous public pages, manifest and ZIP against the staged release."""
 import hashlib,json,time,urllib.request,sys
 from pathlib import Path
 root=Path(sys.argv[1])
 def sha(b):return hashlib.sha256(b).hexdigest()
 m=json.loads((root/'publication-manifest.json').read_bytes())
 names=['publication-manifest.json','LawLOD_PUBLIC.zip','index.html','judge/index.html','evidence/index.html','evidence/links.csv','evidence/reverse.csv','evidence/study.json','evidence/worksheet.html','reuse-study/lesson.html','data.html','foundation/query.html','foundation/query.js','foundation/topic766.nt','id/change/217-kaku-9-working-hours/index.html','law-amendment-linked.ttl','foundation/foundation.ttl']
 for attempt in range(8):
  try:
   for n in names:
    req=urllib.request.Request(m['baseUrl']+n+'?release=20261218-evidence-1',headers={'Cache-Control':'no-cache','User-Agent':'LawLOD release verification/1.0'})
    with urllib.request.urlopen(req,timeout=60) as r:
     assert r.status==200 and sha(r.read())==sha((root/n).read_bytes()),n
   print('ANONYMOUS PUBLIC RELEASE VERIFIED',m['edition'],sha((root/'publication-manifest.json').read_bytes()),sha((root/'LawLOD_PUBLIC.zip').read_bytes()),flush=True)
   break
  except Exception as e:
   print('Retry',attempt+1,str(e),flush=True)
   if attempt==7:raise
   time.sleep(15)
else: raise SystemExit('Choose build, check or live')
