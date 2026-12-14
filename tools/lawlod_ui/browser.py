#!/usr/bin/env python3
"""Task-level browser checks; these are not human comprehension results."""
import csv,json,sys,threading
from collections import Counter
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
from urllib.parse import unquote
from bs4 import BeautifulSoup
def main(root,shots):
    root=root.resolve();shots.mkdir(parents=True,exist_ok=True)
    with (root/"changes.csv").open(encoding="utf-8",newline="") as f:changes=list(csv.DictReader(f))
    with (root/"links.csv").open(encoding="utf-8",newline="") as f:links=list(csv.DictReader(f))
    counts=Counter(x["changeId"] for x in links if x["role"]=="reason")
    for r in changes:
        path=unquote(r["changeURI"].split("/lawlod/",1)[1])+"/index.html"
        p=BeautifulSoup((root/path).read_text(encoding="utf-8"),"html.parser")
        assert len(p.select("h1"))==1 and len(p.select("article.source"))==counts[r["changeId"]]
        assert p.select_one("main details:last-child") is not None
        assert p.select_one('a[href="data.ttl"]') and p.select_one('a[href="data.jsonld"]')
        assert "何が変わったか" in p.get_text() and "根拠となる資料" in p.get_text()
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    srv=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(root.parent)))
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{srv.server_port}/{root.name}/"
    checks=[];errors=[];outside=[]
    def check(name,x):
        assert x,name
        checks.append(name);print(name,"PASS",flush=True)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            ctx=browser.new_context(viewport={"width":1280,"height":900},service_workers="block")
            def route(q):
                if q.request.url.startswith(base) or q.request.url.startswith(("data:","blob:")):q.continue_()
                else:outside.append(q.request.url);q.abort()
            ctx.route("**/*",route);page=ctx.new_page();page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(base+"index.html")
            page.screenshot(path=str(shots/"home-desktop.png"))
            check("Search available on first page",page.get_by_label("法律名・キーワード").is_visible())
            page.get_by_label("法律名・キーワード").fill("教員")
            page.get_by_role("button",name="検索",exact=True).click()
            expect(page.locator("#search")).to_have_value("教員")
            check("Homepage search carries keyword to results",0<page.locator(".record:visible").count()<95)
            page.screenshot(path=str(shots/"search-desktop.png"))
            page.locator("#reset").click();expect(page.locator("#count")).to_have_text("95件（全95件）")
            page.locator("#scope").select_option("unconfirmed");expect(page.locator("#count")).to_have_text("2件（全95件）")
            check("Existing reason filter",page.locator(".record:visible").count()==2)
            page.locator("#reset").click();page.locator("#session").select_option("217")
            check("Session filter uses actual record metadata",0<page.locator(".record:visible").count()<95 and page.locator('.record:visible:not([data-session="217"])').count()==0)
            page.locator("#search").fill("NO-MATCH-PRIVATE-TEST")
            expect(page.locator("#empty")).to_be_visible();expect(page.locator("#count")).to_have_text("0件（全95件）")
            check("Zero results guide",page.locator("#empty").is_visible())
            page.locator("#reset").click();page.locator(".pick").nth(0).check();page.locator(".pick").nth(1).check();page.locator(".pick").nth(2).check()
            check("Comparison maximum two enforced",page.locator(".pick:checked").count()==2)
            page.locator("#compare").click()
            check("Comparison displays two records",page.locator("#comparison article").count()==2)
            page.locator("#close-compare").click();expect(page.locator("#compare-section")).to_be_hidden()
            page.locator("#reset").click();page.locator("#search").fill("学校管理職")
            page.get_by_role("link",name="学校管理職と教育委員会の業務管理を検討",exact=True).click()
            check("Search result directly opens stable detail URI","/id/change/217-kaku-9-management/" in page.url)
            check("Plain-language detail structure",all(page.get_by_role("heading",name=h,exact=True).is_visible() for h in ["何が変わったか","どのような理由が説明されたか","理由の確認状況（変更全体）","根拠となる資料"]))
            check("Original/amended/promulgated sources directly linked",all(page.get_by_role("link",name=h,exact=True).is_visible() for h in ["提出された法案（原案）","採択された修正案","公布された法律"]))
            check("Reason-source label and status visible",page.locator("article.source").count()==counts["217-kaku-9-management"] and page.locator("article.source").first.get_by_role("link").first.inner_text().startswith("国会会議録"))
            check("Technical information initially collapsed",not page.get_by_role("link",name="Turtle（RDF）",exact=True).is_visible())
            page.get_by_text("データ・識別子・技術情報",exact=True).click()
            expect(page.get_by_role("link",name="Turtle（RDF）",exact=True)).to_be_visible()
            page.get_by_text("データ・識別子・技術情報",exact=True).click()
            page.screenshot(path=str(shots/"detail-desktop.png"),full_page=True)
            detail_url=page.url
            page.set_viewport_size({"width":390,"height":844})
            for name,url in [("home",base+"index.html"),("search",base+"explorer.html?q=%E6%89%80%E5%BE%97%E7%A8%8E"),("detail",detail_url),("data",base+"data.html"),("quality",base+"quality.html"),("review",base+"review/index.html")]:
                page.goto(url);check("Mobile width "+name,page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"))
                if name in ("home","search","detail"):page.screenshot(path=str(shots/(name+"-mobile.png")))
            page.goto(base+"data.html")
            check("Purpose-based CSV access",page.get_by_role("link",name="変更内容・理由の要約（CSV、95件）").is_visible())
            check("Purpose-based RDF access",page.get_by_role("link",name="主要データ（RDF / Turtle）").is_visible())
            page.goto(base+"quality.html")
            check("Latest review discoverable",page.get_by_role("link",name="追加確認の結果と確認範囲").is_visible())
            check("Human evaluation not misrepresented","独立した第三者の利用・査読および実授業の教育効果は未確認" in page.locator("main").inner_text())
            check("No external network requests",not outside);check("No JavaScript errors",not errors)
            ctx.close();browser.close()
    finally:srv.shutdown();srv.server_close()
    result={"scope":"Automated browser task and structure checks, not human user testing","checks":checks,"passed":len(checks),"detailPagesChecked":len(changes),"reasonSourceRowsChecked":sum(counts.values()),"humanTesting":"not-measured"}
    (shots/"ui-browser-results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("UI_BROWSER_RESULT "+json.dumps(result,ensure_ascii=False),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
