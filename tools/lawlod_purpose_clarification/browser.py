import sys,threading
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
p=Path(sys.argv[1]).resolve()
srv=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=p.parent))
threading.Thread(target=srv.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{srv.server_port}/{p.name}/"
with sync_playwright() as pw:
    b=pw.chromium.launch()
    page=b.new_page(viewport={"width":1280,"height":900})
    page.goto(base);page.get_by_role("link",name="作品概要・研究成果（3分で読む）").click()
    assert page.url.endswith("/judge/index.html")
    expect(page.get_by_role("heading",name="法律のこの一文は、なぜ変わった？")).to_be_visible()
    expect(page.get_by_text("5 / 24",exact=True)).to_be_visible()
    assert page.locator("main table").count()==2
    for width in (1280,390,320):
        page.set_viewport_size({"width":width,"height":900})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),width
    for n in ("comparison.json","pairs.csv","source-pairs.rq","compare.py"):
        assert page.request.get(base+"judge/"+n).ok
    assert page.locator("#first-time").count()==1
    assert page.locator("#first-time a").count()==4
    for width in (1280,390,320):
        page.set_viewport_size({"width":width,"height":900})
        page.goto(base+"judge/index.html")
        expect(page.locator("header .brand")).to_have_text("トップ")
        expect(page.get_by_role("heading",name="初めて利用する方へ")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),width
    for name,target in (("具体的な変更事例を見る","cases.html"),("法律の変更を検索する","explorer.html"),("具体例を30分の探究教材で調べる","reuse-study/lesson.html"),("LawLODでできること・使い方","about-ui.html")):
        page.goto(base+"judge/index.html")
        page.locator("#first-time").get_by_role("link",name=name,exact=True).click()
        assert page.url==base+target,(name,page.url)
    for target in ("index.html","explorer.html","cases.html","data.html","quality.html","about-ui.html","foundation/index.html","foundation/query.html","judge/index.html","id/change/217-kaku-9-management/index.html"):
        page.goto(base+target)
        home=page.locator("header .brand") if target!="cases.html" else page.locator("nav a").first
        expect(home).to_have_text("トップ")
        home.click()
        assert page.url==base+"index.html",(target,page.url)
    for width in (1280,390,320):
        page.set_viewport_size({"width":width,"height":900})
        for target in ("judge/index.html","quality.html"):
            page.goto(base+target)
            expect(page.locator("#project-purpose")).to_be_visible()
            expect(page.locator("#project-purpose")).to_contain_text("本作品は、立法過程に関する一次資料へのアクセスと、その理解を支援することを目的としています。特定の政党・政治家・政策への支持や反対を表明するものではなく、政策の是非を評価するものでもありません。")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),(target,width)
    b.close()
srv.shutdown();print("JUDGE_BROWSER_OK")
