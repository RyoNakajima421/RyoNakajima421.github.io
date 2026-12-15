import json,shutil,sys
from pathlib import Path
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha
BASE=Path("lawlod");OUT=Path(sys.argv[1])
PIN="cca0d40fa84dc9fd18adfdc4d982c528824c86383f4cf328956113cba090c2b7";PREV="R6.11-public-projection-10-continuity-replay-judge-4";ED="R6.11-public-projection-10-continuity-replay-judge-5"
POLICY="本作品は、立法過程に関する一次資料へのアクセスと、その理解を支援することを目的としています。特定の政党・政治家・政策への支持や反対を表明するものではなく、政策の是非を評価するものでもありません。"
assert sha((BASE/"publication-manifest.json").read_bytes())==PIN
m=verify(BASE);assert m["edition"]==PREV
shutil.copytree(BASE,OUT)
patches={
    "judge/index.html":("<div class=\"metrics\" aria-label=\"収録範囲\">",'<p id="project-purpose" class="muted">'+POLICY+'</p>\n'),
    "quality.html":("<section><h2>理由の確認状況</h2>",'<section id="project-purpose"><h2>作品の目的と立場</h2><p>'+POLICY+'</p><p>'+"資料に記載された説明と本作品による分類・要約を区別し、収録範囲・出典・確認の限界を示します。"+'</p></section>')
}
for n,(anchor,insert) in patches.items():
    p=OUT/n;s=p.read_text(encoding="utf-8")
    assert s.count(anchor)==1 and POLICY not in s,n
    p.write_text(s.replace(anchor,insert+anchor,1),encoding="utf-8")
    dom=BeautifulSoup(p.read_bytes(),"html.parser")
    assert len(dom.select("#project-purpose"))==1 and POLICY in dom.select_one("#project-purpose").get_text(),n
for n,v in m["files"].items():
    if n not in patches:assert sha((OUT/n).read_bytes())==v["sha256"],n
m.update(edition=ED,previousManifestSha256=PIN,purposeRevision={"changedPublicFiles":sorted(patches),"purposeText":POLICY,"sourceDataUnchanged":True,"doesNotClaimAbsenceOfBias":True})
m=pack(OUT,m);assert len(m["files"])==24865
print("PURPOSE_RELEASE_OK",m["edition"],sha((OUT/"publication-manifest.json").read_bytes()),sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),flush=True)
