import json,re,shutil,sys
from pathlib import Path
from urllib.parse import urlsplit,unquote
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha
BASE=Path("lawlod");OUT=Path(sys.argv[1])
PIN="e40ec8638f19b1e1995cb2f5e2534093a37112101d3a29713011e2fbcf166584";PREV="R6.11-public-projection-10-continuity-replay-judge-3";ED="R6.11-public-projection-10-continuity-replay-judge-4"
assert sha((BASE/"publication-manifest.json").read_bytes())==PIN
m=verify(BASE);assert m["edition"]==PREV
shutil.copytree(BASE,OUT)
# Change only the visible text of shared header links that actually resolve to the home page.
pat=re.compile(r'(<a\b[^>]*\bclass="brand"[^>]*>)LawLOD(</a>)')
changed=set();nav_changed=set()
for n in m["files"]:
    if not n.endswith(".html"):continue
    p=OUT/n;s=p.read_text(encoding="utf-8")
    match=pat.search(s)
    if not match:continue
    assert len(pat.findall(s))==1,n
    a=BeautifulSoup(match.group(0),"html.parser").a
    assert a and (p.parent/unquote(urlsplit(a["href"]).path)).resolve()==(OUT/"index.html").resolve(),n
    header=s.find("<header");end=s.find("</header>",header)
    assert header>=0 and header<=match.start()<end,n
    p.write_text(pat.sub(r'\g<1>トップ\g<2>',s,count=1),encoding="utf-8")
    changed.add(n);nav_changed.add(n)
required={"index.html","explorer.html","data.html","quality.html","judge/index.html","foundation/index.html","foundation/query.html","about-ui.html","id/change/217-kaku-9-management/index.html"}
assert required<=nav_changed,sorted(required-nav_changed)
# The older cases page already has the desired label in its plain nav.
case_nav=BeautifulSoup((OUT/"cases.html").read_bytes(),"html.parser").select_one("nav a")
assert case_nav.get_text(strip=True)=="トップ" and case_nav["href"]=="index.html"
p=OUT/"judge/index.html";s=p.read_text(encoding="utf-8")
anchor='<section><h2>1. 一つの発言を、一つの理由にしない</h2>'
assert s.count(anchor)==1 and 'id="first-time"' not in s
s=s.replace(anchor,"<section id=\"first-time\"><h2>初めて利用する方へ</h2><p>実際の変更事例や検索機能を通じて、法律が形作られていく過程を調べることができます。</p><ul><li><a href=\"../cases.html\">具体的な変更事例を見る</a></li><li><a href=\"../explorer.html\">法律の変更を検索する</a></li><li><a href=\"../reuse-study/lesson.html\">具体例を30分の探究教材で調べる</a></li><li><a href=\"../about-ui.html\">LawLODでできること・使い方</a></li></ul></section>"+"\n"+anchor,1)
# Retain the project brand in visible prose/footer rather than using it as a home-navigation label.
p.write_text(s,encoding="utf-8");changed.add("judge/index.html")
dom=BeautifulSoup(p.read_bytes(),"html.parser")
links=dom.select("#first-time a[href]")
assert len(links)==4 and len(dom.select("#first-time"))==1
for a in links:assert (p.parent/unquote(a["href"])).resolve().is_file(),a["href"]
for n,v in m["files"].items():
    b=(OUT/n).read_bytes()
    if n not in changed:assert sha(b)==v["sha256"],n
    elif n in nav_changed:assert not pat.search(b.decode("utf-8")),n
assert all(n.endswith(".html") for n in changed)
m.update(edition=ED,previousManifestSha256=PIN,navigationRevision={"sharedHomeLinkLabel":"トップ","headerPages":len(nav_changed),"firstTimeGuide":"judge/index.html#first-time","changedPublicFiles":sorted(changed),"sourceDataUnchanged":True})
m=pack(OUT,m);assert len(m["files"])==24865
print("FINAL_NAV_OK",m["edition"],len(nav_changed),len(changed),sha((OUT/"publication-manifest.json").read_bytes()),sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),flush=True)
