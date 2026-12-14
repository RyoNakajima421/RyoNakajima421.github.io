#!/usr/bin/env python3
"""Publish an additive source-review supplement without rewriting historical data."""
import csv,html,json,shutil,subprocess,sys
from pathlib import Path
from urllib.parse import urlsplit,unquote
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert,page
base=Path("lawlod");out=Path(sys.argv[1]);audit=Path(sys.argv[2])
old=verify(base)
PIN="5869fe4196f3c30d30f6d9e84deba7beb122d682ac0f54b3ee097e9e3c9595c0"
assert sha((base/"publication-manifest.json").read_bytes())==PIN
assert not out.exists()
shutil.copytree(base,out)
d=json.loads((audit/"source-review.json").read_bytes());s=d["summary"];assert s["baseManifestSha256"]==PIN and s["all213HaveAssessment"] and s["supplementalAssessedLinks"]==35
p=out/"review/source-audit-2026-12-15";p.mkdir()
for n in ("source-review.json","source-review.csv"):shutil.copyfile(audit/n,p/n)
shutil.copyfile(Path("lawlod-review/fuel-agreement-primary-source-2026-12-15.md"),p/"fuel-agreement.md")
shutil.copyfile(Path("tools/lawlod_strict/source_audit.py"),p/"source_audit.py")
(p/"requirements.txt").write_text("beautifulsoup4==4.14.3\nPyMuPDF==1.26.6\n",encoding="utf-8")
# Each of the 35 supplement records gets a separate resource ID.
# The original link URI is a reference; not a replacement or sameAs claim.
from rdflib import Graph,Namespace,URIRef,Literal
from rdflib.namespace import RDF,DCTERMS
N=Namespace("https://ryonakajima421.github.io/lawlod/review/source-audit-2026-12-15/index.html#")
g=Graph()
for row in d["rows"]:
    u=N["review-"+sha(row["linkURI"].encode())[:32]]
    for pred,obj in [(RDF.type,N.SourceReview),(N.originalReasonLink,URIRef(row["linkURI"])),(DCTERMS.source,URIRef(row["registeredSourceURL"])),(N.assessment,N[row["currentAssessment"]]),(N.finding,Literal(row["finding"],lang="ja")),(N.limit,Literal(row["limit"],lang="ja")),(N.reviewScope,Literal(row["reviewScope"])),(N.independentHumanReview,Literal(False)),(N.causalCertification,Literal("not-certified"))]:
        g.add((u,pred,obj))
    for a in row["exactSpeechAlternatives"]:
        if a["exactSpeechRetrieved"]:g.add((u,N.confirmedRelevantSpeech,URIRef(a["speechURL"])))
    if "additionalPrimarySource" in row:g.add((u,N.supplementarySource,URIRef(row["additionalPrimarySource"]["url"])))
assert len(set(g.subjects(RDF.type,N.SourceReview)))==35
(p/"source-review.nt").write_text("".join(sorted(" ".join(t.n3() for t in triple)+" .\n" for triple in g)),encoding="utf-8")
assert set(Graph().parse(p/"source-review.nt",format="nt"))==set(g)
dump(p/"graph-catalog.jsonld",{"@context":{"dct":"http://purl.org/dc/terms/","n":str(N)},"@id":str(N).split("#")[0],"@type":"dct:Dataset","dct:title":"残存35理由リンクの追加確認","dct:source":{"@id":str(N).split("#")[0].replace("index.html","source-review.json")},"dct:license":{"@id":"https://creativecommons.org/licenses/by/4.0/"},"n:graph":{"@id":str(N).split("#")[0].replace("index.html","source-review.nt")},"n:causalCertification":"not-certified","n:scope":"selected relevant parts and official source observations; not all original documents read in full"})
def esc(x):return html.escape(str(x))
summary=f'<p>既存の全文発言レビュー178リンクは固定したまま、残り35リンクに出典別の判定・範囲・取得結果を追記しました。213リンクすべてに判定記録がありますが、全213原資料の全文査読や独立した人間の査読を意味しません。</p><p>残存35リンクのうち、関連発言を特定した{esc(s["supplementalLinksWithExactSpeechAlternatives"])}リンクに対し、全該当発言を取得できたものは{esc(s["supplementalLinksAllAlternateSpeechesRetrieved"])}リンクです。元URLの直接取得は{esc(s["registeredURLsRetrieved"])}/{esc(s["distinctRegisteredURLs"])}件です。失敗した原URLと代替資料は別々に記録しています。</p>'
body='<h1>残存理由資料の追加確認</h1>'+summary+'<section><h2>署名入り六党合意書</h2><p>2025年11月5日付の全3頁を画像で確認し、燃料税廃止の移行措置、地方財政年度、安定財源の附則への反映を確認しました。日付固有の選択理由や元案の補填条項削除理由を断定しません。</p><p><a href="fuel-agreement.md">合意書の出典と判定範囲</a></p></section><section><h2>再利用</h2><ul><li><a href="source-review.csv">35リンクの確認表（CSV）</a></li><li><a href="source-review.json">取得結果・ハッシュ・旧レビューとの対応（JSON）</a></li><li><a href="source-review.nt">追加の資料判定RDF</a> ／ <a href="graph-catalog.jsonld">グラフの説明</a></li><li><a href="source_audit.py">取得・照合コード</a> ／ <a href="requirements.txt">依存関係</a>（固定旧版を入力に用いる）</li></ul></section><section><h2>判定の明細</h2>'
for row in d["rows"]:
    href=html.escape(row["registeredSourceURL"],quote=True)
    body+='<article><h3>'+esc(row["changeId"])+' / '+esc(row["sourceId"])+'</h3><p><a href="'+href+'" rel="noreferrer">元資料</a> — '+esc(row["currentAssessment"])+'</p><p>'+esc(row["finding"])+'</p><p class="muted">'+esc(row["limit"])+'</p></article>'
body+='</section><p>資料の全文や署名画像は再配布していません。著作権・利用条件は提供元に従ってください。</p>'
(p/"index.html").write_text(page("残存理由資料の追加確認",body,prefix="../../"),encoding="utf-8")
for n in ("quality.html","review/closure/index.html","review/index.html"):
    prefix={"quality.html":"review/","review/closure/index.html":"../","review/index.html":""}[n]
    insert(out/n,'<section><h2>理由資料の追加確認</h2><p><a href="'+prefix+'source-audit-2026-12-15/index.html">残存35リンクの出典別検証、六党署名入り合意書、追加RDF</a></p></section>')
m=json.loads((out/"publication-manifest.json").read_bytes())
m["previousManifestSha256"]=PIN;m["edition"]="R6.11-public-projection-4-research-ui-3"
m["strictSourceSupplement"]=s
cat=json.loads((out/"api/v1/catalog.json").read_bytes());cat["edition"]=m["edition"];cat["strictSourceSupplement"]={"path":"review/source-audit-2026-12-15/index.html","data":"review/source-audit-2026-12-15/source-review.json","graph":"review/source-audit-2026-12-15/source-review.nt","links":35,"scope":"supplementary relevant-source review, not all original document full review","causalCertification":"not-certified"}
dump(out/"api/v1/catalog.json",cat)
allowed={"quality.html","review/closure/index.html","review/index.html","api/v1/catalog.json"}
for n,v in old["files"].items():
    assert (out/n).is_file(),n
    if n not in allowed:assert sha((out/n).read_bytes())==v["sha256"],n
assert m["counts"]==old["counts"]
# Only the new directory and the four declared navigation/catalog files may differ.
for f in [p/"index.html"]+[out/n for n in allowed if n.endswith(".html")]:
    for e in BeautifulSoup(f.read_bytes(),"html.parser").select("a[href],link[href],script[src],form[action]"):
        u=urlsplit(e.get("href",e.get("src",e.get("action",""))))
        if u.scheme or u.netloc or not u.path:continue
        target=(f.parent/unquote(u.path)).resolve();assert target.is_relative_to(out.resolve())
        if target.is_dir():target=target/"index.html"
        assert target.is_file(),(f,u.path)
m=pack(out,m)
subprocess.run([sys.executable,"-B",str(out/"verify_release.py")],check=True)
print("STRICT_RELEASE_PACKAGE "+json.dumps({"edition":m["edition"],"files":len(m["files"]),"manifestSha256":sha((out/"publication-manifest.json").read_bytes()),"zipSha256":sha((out/"LawLOD_PUBLIC.zip").read_bytes()),"summary":s},ensure_ascii=False),flush=True)
