#!/usr/bin/env python3
"""Browser checks on isolated public artifact; no remote service or source traffic."""
import csv,json,sys,threading,hashlib
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
def main(root):
    root=root.resolve()
    manifest=json.loads((root/'publication-manifest.json').read_bytes())
    for n,v in manifest['files'].items():
        p=root/n
        assert p.is_file() and p.stat().st_size==v['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==v['sha256'],n
    assert set(manifest['files'])|{'publication-manifest.json','LawLOD_PUBLIC.zip'}=={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*a):pass
    srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(root.parent)))
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{srv.server_port}/{root.name}/'
    checks=[];errors=[];outside=[]
    def check(n,v):
        assert v,n
        checks.append({'check':n,'passed':True});print(n,'PASS',flush=True)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            ctx=browser.new_context(viewport={'width':1280,'height':900},service_workers='block',accept_downloads=True)
            def route(q):
                if q.request.url.startswith(base) or q.request.url.startswith(('blob:','data:')):q.continue_()
                else:outside.append(q.request.url);q.abort()
            ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            for nm in ('index.html','data.html','quality.html','cases.html','LICENSE-DATA.md','publication-manifest.json','LawLOD_PUBLIC.zip'):
                r=ctx.request.get(base+nm);check('HTTP '+nm,r.ok)
            page.goto(base+'index.html');page.get_by_role('link',name='変更を検索・比較する').click()
            expect(page.locator('#count')).to_have_text('95件（全95件）')
            check('95 change records',page.locator('.record').count()==95)
            page.locator('#scope').select_option('unconfirmed');expect(page.locator('#count')).to_have_text('2件（全95件）')
            check('reason scope filter',page.locator('.record:visible').count()==2)
            page.locator('#search').fill('NO-MATCH-PRIVATE-TEST');expect(page.locator('#count')).to_have_text('0件（全95件）')
            check('zero-match search',page.locator('.record:visible').count()==0)
            page.locator('#reset').click()
            page.locator('.pick').nth(0).check();page.locator('.pick').nth(1).check();page.locator('#compare').click()
            check('comparison displays exactly 2',page.locator('#comparison article').count()==2)
            page.locator('#reset').click();page.set_viewport_size({'width':390,'height':844})
            check('mobile page width',page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'))
            page.set_viewport_size({'width':1280,'height':900})
            page.goto(base+'cases.html');page.get_by_role('link',name='変更データと出典',exact=True).first.click()
            check('individual resource reached',page.url.startswith(base+'id/change/'))
            u=page.url.rstrip('/')+'/'
            for nm in ('data.ttl','data.jsonld'):
                r=ctx.request.get(u+nm);check('resource '+nm,r.ok and len(r.body())>0)
            page.goto(base+'sparql.html')
            expect(page.locator('#status')).to_contain_text('読込完了',timeout=100000)
            check('SPARQL reads graph',str(manifest['counts']['mainTriples']) in page.locator('#status').inner_text().replace(',',''))
            page.locator('#run').click();expect(page.locator('#status')).to_contain_text('実行完了',timeout=40000)
            check('SPARQL count equals manifest',str(manifest['counts']['mainTriples']) in page.locator('#table').inner_text().replace(',',''))
            with page.expect_download() as dl:page.locator('#save').click()
            j=json.loads(dl.value.path().read_bytes());check('result download equals graph size',int(j['results']['bindings'][0]['triples']['value'])==manifest['counts']['mainTriples'])
            page.goto(base+'index.html')
            page.get_by_role('link',name='具体例を30分の探究教材で調べる').click()
            check('five-row education worksheet',page.locator('tbody tr').count()==5)
            page.locator('summary').click()
            check('lesson answers expand',page.locator('details').get_attribute('open') is not None)
            page.get_by_role('link',name='分析に戻る').click()
            check('17 mixed-scope groups',page.locator('tbody tr').count()==17)
            for name,count in [('groups.csv',148),('group-members.csv',202),('followup-queue.csv',31)]:
                res=ctx.request.get(base+'reuse-study/'+name)
                check('download '+name,res.ok and len(list(csv.DictReader(res.text().splitlines())))==count)
            page.set_viewport_size({'width':390,'height':844})
            check('research mobile width',page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'))
            page.goto(base+'quality.html')
            response=ctx.request.get(base+'update-test.json')
            observed=response.json()
            check('replay and update code available',response.ok and observed['restoredMainGraphDifferences']==0 and len(observed['negativeTestsPassed'])==11 and ctx.request.get(base+'tools/rebuild_public.py').ok)
            page.goto(base+'index.html')
            page.get_by_role('link',name='研究成果・外部連携・再利用手順を見る').click()
            check('research extension discoverable',page.url==base+'research-v3/index.html')
            for name,rows_expected in [('scope-study.html',9),('session-study.html',27),('exam-study.html',2)]:
                page.goto(base+'research-v3/'+name)
                check('research page '+name,page.locator('tbody tr').count()==rows_expected)
                check('research mobile '+name,page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'))
            for name,rows_expected in [('scope-links.csv',213),('session222.csv',23),('revision-bridge.csv',4),('exam-join.csv',2),('followup.csv',31)]:
                r=ctx.request.get(base+'research-v3/'+name)
                check('new data '+name,r.ok and len(list(csv.DictReader(r.text().splitlines())))==rows_expected)
            page.goto(base+'index.html')
            page.get_by_role('link',name='根拠・修正操作・法令版を調べる').click()
            check('V4 discoverable',page.url==base+'research-v4/index.html')
            for nm in ('source-study.html','operation-study.html','version-study.html','replay-study.html'):
                page.goto(base+'research-v4/'+nm)
                check('V4 research '+nm,page.locator('h1').count()==1)
                check('V4 mobile '+nm,page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'))
            for nm,expected in [('reason-link-triage.csv',213),('selection.csv',95),('operation-map.csv',280),('operation-by-bill.csv',28),('article-versions.csv',3),('followup-enriched.csv',31)]:
                r=ctx.request.get(base+'research-v4/'+nm)
                check('V4 download '+nm,r.ok and len(list(csv.DictReader(r.text().splitlines())))==expected)
            check('no external network requests',not outside);check('no JavaScript errors',not errors)
            ctx.close();browser.close()
    finally:srv.shutdown();srv.server_close()
    print(json.dumps({'scope':'exact public projection loopback browser','manifestSha256':hashlib.sha256((root/'publication-manifest.json').read_bytes()).hexdigest(),'checks':checks,'passed':len(checks)},ensure_ascii=False))
if __name__=='__main__':main(Path(sys.argv[1]))
