import json,sys,threading
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
p=Path(sys.argv[1]).resolve()
srv=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=p.parent))
threading.Thread(target=srv.serve_forever,daemon=True).start()
url="http://127.0.0.1:"+str(srv.server_port)+"/"+p.name+"/foundation/"
expected=json.loads((p/"foundation/query-results.json").read_text())
with sync_playwright() as pw:
    browser=pw.chromium.launch(args=["--no-sandbox"])
    page=browser.new_page()
    page.goto(url)
    page.wait_for_selector("#lookup article",timeout=20000)
    assert page.locator("#lookup article").count()>0
    page.locator("#key").fill("nonexistent")
    page.locator("#find").click()
    page.wait_for_function("document.getElementById('lookup').textContent.includes('対応行なし')")
    page.goto(url+"query.html")
    page.wait_for_function("!document.getElementById('run').disabled",timeout=30000)
    for k,v in expected.items():
        page.locator("#preset").select_option(k);page.locator("#load").click()
        page.wait_for_function("(x)=>document.getElementById('query').value.trim()===x.trim()",arg=(p/"foundation"/(k+".rq")).read_text())
        page.locator("#run").click()
        page.wait_for_function("(n)=>document.getElementById('status').textContent.includes('実行完了：'+n+'件')",arg=len(v["rows"]),timeout=10000)
        assert page.locator("#results tbody tr").count()==min(len(v["rows"]),200)
    browser.close()
srv.shutdown()
print("FOUNDATION_BROWSER_OK")
