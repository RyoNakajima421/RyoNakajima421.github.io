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
    b.close()
srv.shutdown();print("JUDGE_BROWSER_OK")
