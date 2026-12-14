#!/usr/bin/env python3
"""Finalize the already-tested exact V4 UI candidate, add review research,
verify all original data and link targets, and verify the anonymous archive.
No deployment is performed by this script itself.
"""
import argparse,hashlib,html,io,json,re,shutil,sys,tempfile,time,urllib.request,zipfile,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote,quote
from bs4 import BeautifulSoup
from build_candidate import main as build,page
V4="169ff0db273c50e2f1c7da9bb9a9f58bce57ed3fa5c5772f7da826f7883b7f5c"
UI="c50f8a32b25c7e815263570755364814687a58651a6cb9283e1bd1e63f65ad24"
BASE="https://ryonakajima421.github.io/lawlod/"
EDITION="R6.11-public-projection-4-research-ui-1"
def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,s):p.write_text(s,encoding="utf-8")
def dump(p,o):write(p,json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
def read(p):return json.loads(p.read_bytes())
def verify(root):
    m=read(root/"publication-manifest.json")
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert actual==set(m["files"])|{"publication-manifest.json","LawLOD_PUBLIC.zip"},actual-set(m["files"])
    for n,v in m["files"].items():
        p=root/n;assert not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and p.stat().st_size==v["bytes"] and sha(p.read_bytes())==v["sha256"],n
    with zipfile.ZipFile(root/"LawLOD_PUBLIC.zip") as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(m["files"])|{"publication-manifest.json"}
        assert z.read("publication-manifest.json")== (root/"publication-manifest.json").read_bytes()
        assert all(sha(z.read(n))==v["sha256"] for n,v in m["files"].items())
    return m
def pack(root,m):
    exclude={"publication-manifest.json","LawLOD_PUBLIC.zip"}
    m["files"]={p.relative_to(root).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(root.rglob("*")) if p.is_file() and p.relative_to(root).as_posix() not in exclude}
    dump(root/"publication-manifest.json",m)
    with zipfile.ZipFile(root/"LawLOD_PUBLIC.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in sorted(set(m["files"])|{"publication-manifest.json"}):
            info=zipfile.ZipInfo(n,(2026,12,14,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,(root/n).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return verify(root)
def insert(p,fragment):
    s=p.read_text(encoding="utf-8");assert s.count("</main>")==1
    write(p,s.replace("</main>",fragment+"</main>",1))
def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items() if k not in ("shortText","fragment","left","right","before","after","text")}
    if isinstance(v,list):return [clean(x) for x in v]
    return v
def build_release(base,out,review):
    assert sha((base/"publication-manifest.json").read_bytes())==V4
    old=verify(base)
    build(base,out,review)
    assert sha((out/"publication-manifest.json").read_bytes())==UI,"unexpected UI candidate generation"
    m=verify(out);r=out/"review"
    for n in ["research.py","RELATED_WORK.md","CLASSIFICATION.md","ui-acceptance.md","2026-evaluation-protocol.md","evaluation-record-template.csv","score_evaluation.py","fresh-source-observation-2026-12-14.json","fresh-reason-links-2026-12-14.csv","source-display-followup-2026-12-14.json","historical-law-api-review-2026-12-14.json","session222-source-comparison-2026-12-14.json"]:
        shutil.copyfile(review/n,r/n)
    replay=clean(read(review/"source-directed-replay-v2-2026-12-14.json"))
    assert replay["fuel"]["sourceAwareExact"] is True and replay["tax"]["literalExact"] is False
    dump(r/"source-directed-replay-v2-2026-12-14.json",replay)
    subprocess.run([sys.executable,"-B",str(r/"research.py"),str(out),str(r/"study")],check=True)
    study=read(r/"study/results.json")
    assert study["mixedSharedSpeeches"]==5 and study["sharedSpeeches"]==24
    # All figures are derived and checked, not typed as independent observations.
    body='<h1>同じ国会発言は、どこまで変更理由を説明するか</h1><p>国会発言の全文をAI支援で確認した178リンクから、重複を除いた167の発言×変更を分析しました。</p><section><h2>結果</h2><p>123固有発言のうち24発言が複数変更に対応し、そのうち5発言（20.8%）は変更ごとに説明範囲が異なります。</p><p>例えば教員の働き方改革では、同じ提出者発言が学級規模と勤務時間目標については修正全体の目的、業務管理については個別目的を説明し、公布日を選んだ理由までは示していません。</p><p><a href="mixed-speech-change-pairs.csv">混在する全5発言の変更別判定（CSV）</a> ／ <a href="record-vs-source.csv">変更全体の分類と資料単位判定の比較（CSV）</a></p></section><section><h2>追加調査に使う</h2><p>従来の31件の調査候補に新たな発言確認と説明範囲を追記。個別説明があっても、数値・施行日・採択案との対応などの未確認事項を消さない。</p><p><a href="followup-31.csv">更新した追加調査表（CSV）</a></p></section><section><h2>再現する</h2><p><a href="../research.py">分析コード</a>・<a href="results.json">入力ハッシュと集計値</a>・<a href="speech-assessments.nt">資料単位判定RDF</a>・<a href="mixed-speech.rq">SPARQL</a>・<a href="graph-catalog.jsonld">グラフの用途と限界</a>。ZIPのルートで rdflib 7.5.0 を用意し <code>python review/research.py . ../reproduced-study</code> を実行します。</p><p>選択された資料のみの記述統計であり、国会全体や教育効果の推定ではありません。人間による独立査読・法的因果認定ではありません。</p></section>'
    write(r/"study/index.html",page("同じ発言と複数の変更",body,prefix="../../"))
    extra='<section><h2>全文判定から分かったこと</h2><p><a href="study/index.html">同一発言が変更ごとに異なる説明範囲を持つ実例と再現研究</a></p><p><a href="CLASSIFICATION.md">判定基準と反例</a> ／ <a href="RELATED_WORK.md">既存サービス・先行研究との違い</a></p></section><section><h2>追加検証と利用の募集</h2><p><a href="source-directed-replay-v2-2026-12-14.json">全文再構成の追加診断</a>：従来の9法案に加え、ガソリン税関連法案は公式PDFと表構造に基づく補正後に一致。所得税法案は未一致。未補正のHTML一致とは異なります。</p><p><a href="session222-source-comparison-2026-12-14.json">新規会期の原案23件と公布資料取得状況</a>：採択修正理由の新規認定は0件。</p><p><a href="2026-evaluation-protocol.md">独立利用・授業評価手順</a> ／ <a href="ui-acceptance.md">初見利用の12課題</a> ／ <a href="https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/1">第三者利用・反例を報告する</a>。実績は未確認。</p></section>'
    insert(r/"index.html",extra)
    insert(out/"index.html",'<section><h2>今回の研究成果</h2><p><a href="review/study/index.html">同じ国会発言が複数の変更を説明する範囲の違い</a> ／ <a href="review/RELATED_WORK.md">関連研究との違い</a></p></section>')
    insert(out/"quality.html",'<section><h2>追加確認の現在地</h2><p><a href="review/index.html">178リンクの全文判定、再構成の追加診断、新規会期の観測、評価手順</a>。従来の研究拡張の数字は歴史的な検証時点の値です。</p></section>')
    insert(out/"data.html",'<section><h2>追加研究の再利用</h2><p><a href="review/study/index.html">資料単位の分析・RDF・SPARQL・再現コード</a> ／ <a href="review/CLASSIFICATION.md">判定基準</a></p></section>')
    catalog=read(out/"api/v1/catalog.json")
    catalog["edition"]=EDITION;catalog["baseResearchEdition"]="R6.11-public-projection-4"
    catalog["fullSpeechReview"]={"status":"AI-assisted-source-specific-not-causal-certification","links":178,"distinctChangeSpeechPairs":167,"graph":"review/study/speech-assessments.nt","catalog":"review/study/graph-catalog.jsonld","results":"review/study/results.json","coverage":"review/semantic-review-coverage-2026-12-14.csv"}
    dump(out/"api/v1/catalog.json",catalog)
    for n in ("research-v3/index.html","research-v4/index.html"):
        s=(out/n).read_text(encoding="utf-8");assert "</body>" in s
        write(out/n,s.replace("</body>",'<p><a href="../review/index.html">2026-12-14の追加確認と最新の全文判定を見る（このページは旧検証時点の記録）</a></p></body>',1))
    for n in ("README.md","LICENSE-DATA.md"):
        s=(out/n).read_text(encoding="utf-8")
        write(out/n,s+"\n追加版 "+EDITION+"：検索・個別変更ページと資料別の確認・再現研究を追加。固定V4の主データと識別子は変更なし。独自編集データはCC BY 4.0、独自コードはMIT。第三者資料の原文は追加配布しない。独立利用・査読・実授業の効果は未確認。\n")
    allowed_extra={"api/v1/catalog.json","research-v3/index.html","research-v4/index.html","README.md","LICENSE-DATA.md"}
    for n,v in old["files"].items():
        assert (out/n).exists()
        if not (n in allowed_extra or n.endswith(".html") or n=="explorer.js"):
            assert sha((out/n).read_bytes())==v["sha256"],n
    for n in ("bills.csv","changes.csv","sources.csv","links.csv","reason-sources.csv","component-review.csv","readable-changes.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt"):
        assert sha((out/n).read_bytes())==old["files"][n]["sha256"]
    # Explicitly check every changed/new HTML page's local file destinations.
    targets=0;issues=[]
    for p in sorted(out.rglob("*.html")):
        n=p.relative_to(out).as_posix()
        if n in old["files"] and sha(p.read_bytes())==old["files"][n]["sha256"]:continue
        dom=BeautifulSoup(p.read_bytes(),"html.parser")
        for e in dom.select("a[href],link[href],script[src],form[action]"):
            u=e.get("href",e.get("src",e.get("action","")));url=urlsplit(u)
            if url.scheme or url.netloc or url.path.startswith("/") or not url.path:continue
            t=(p.parent/unquote(url.path)).resolve()
            if not t.is_relative_to(out.resolve()):issues.append((n,u,"outside"));continue
            if t.is_dir():t=t/"index.html"
            if not t.is_file():issues.append((n,u,"missing"))
            targets+=1
    assert not issues,issues[:30]
    m["edition"]=EDITION;m["uiCandidate"]["status"]="release-package"
    m["verifiedUICandidateManifestSha256"]=UI;m["researchSupplement"]={"fullSpeechLinks":178,"changeSpeechPairs":167,"mixedSharedSpeeches":5,"historicalReplayExact":9,"additionalSourceAwareReplayExact":1,"remainingReplayUnresolved":1,"humanTesting":"not-measured","localLinkTargetsChecked":targets}
    m=pack(out,m)
    print("FINAL_UI_PACKAGE "+json.dumps({"edition":EDITION,"manifestSha256":sha((out/"publication-manifest.json").read_bytes()),"zipSha256":sha((out/"LawLOD_PUBLIC.zip").read_bytes()),"zipBytes":(out/"LawLOD_PUBLIC.zip").stat().st_size,"files":len(m["files"]),"linkTargetsChecked":targets},ensure_ascii=False),flush=True)
def live(root):
    m=verify(root);expected=(root/"publication-manifest.json").read_bytes()
    def get(n,limit):
        u=BASE+quote(n,safe="/")
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-public-audit/1.0","Accept-Encoding":"identity","Cache-Control":"no-cache"}),timeout=45) as f:
            b=f.read(limit+1);assert f.status==200 and len(b)<=limit and f.geturl()==u,n;return b
    for i in range(10):
        try:
            if get("publication-manifest.json",10000000)==expected:break
        except Exception:pass
        time.sleep(7)
    else:raise RuntimeError("expected manifest not visible")
    for n in ["index.html","explorer.html","quality.html","data.html","review/index.html","review/study/index.html","review/study/results.json","review/study/speech-assessments.nt","review/study/mixed-speech.rq","review/study/followup-31.csv","api/v1/catalog.json","law-amendment-linked.ttl"]:
        v=m["files"][n];assert sha(get(n,v["bytes"]))==v["sha256"],n
    b=get("LawLOD_PUBLIC.zip",(root/"LawLOD_PUBLIC.zip").stat().st_size);assert sha(b)==sha((root/"LawLOD_PUBLIC.zip").read_bytes())
    with tempfile.TemporaryDirectory() as td:
        a=Path(td)/"archive";a.mkdir()
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            assert set(z.namelist())==set(m["files"])|{"publication-manifest.json"} and z.testzip() is None
            for n in z.namelist():
                p=a/n;assert p.resolve().is_relative_to(a.resolve());p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
        shutil.copyfile(root/"LawLOD_PUBLIC.zip",a/"LawLOD_PUBLIC.zip")
        verify(a)
        subprocess.run([sys.executable,"-B",str(a/"verify_release.py")],check=True)
        o=Path(td)/"study"
        subprocess.run([sys.executable,"-B",str(a/"review/research.py"),str(a),str(o)],check=True)
        assert all((a/"review/study"/p.name).read_bytes()==p.read_bytes() for p in o.iterdir())
    print("FINAL_UI_ANONYMOUS_OK "+json.dumps({"edition":m["edition"],"manifestSha256":sha(expected),"zipSha256":sha(b),"allArchivedFilesVerified":len(m["files"]),"analysisReproduced":True},ensure_ascii=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["build","live"]);p.add_argument("base",type=Path);p.add_argument("out",type=Path,nargs="?");p.add_argument("review",type=Path,nargs="?");a=p.parse_args()
    if a.mode=="build":build_release(a.base,a.out,a.review)
    else:live(a.base)
