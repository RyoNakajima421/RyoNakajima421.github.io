#!/usr/bin/env python3
"""Presentation-only revision of the verified V10 data, plus reproducible model comparison."""
import html,json,shutil,sys,subprocess
from pathlib import Path
from urllib.parse import urlsplit,unquote
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump
BASE=Path("lawlod");OUT=Path(sys.argv[1]);PIN="b5b241c935c570ae3a6a3bc00fa014cb8d84ab4bc3dc26650cb83169e866bc9d"
ED="R6.11-public-projection-10-continuity-replay-judge-1";DATA_ED="R6.11-public-projection-10-continuity-replay"
assert sha((BASE/"publication-manifest.json").read_bytes())==PIN
m=verify(BASE);assert m["edition"]==DATA_ED
shutil.copytree(BASE,OUT);j=OUT/"judge";j.mkdir()
shutil.copy2(Path(__file__).with_name("compare.py"),j/"compare.py")
subprocess.run([sys.executable,"-B",str(j/"compare.py"),str(OUT),str(j)],check=True)
r=json.loads((j/"comparison.json").read_bytes());f=json.loads((OUT/"foundation/results.json").read_bytes());assert f["edition"]==DATA_ED
assert r["comparisonCounts"]=={"both-individual":70,"neither-individual":37,"record-only-individual":22,"source-only-individual":38}
page='''<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; base-uri 'none'; form-action 'none'"><title>作品概要 | LawLOD</title><link rel="stylesheet" href="../ui-candidate.css"><link rel="stylesheet" href="overview.css"></head><body><a class="skip" href="#main">本文へ移動</a><header><div><a class="brand" href="../index.html">LawLOD</a><nav aria-label="サイト内移動"><a href="../explorer.html">変更を検索</a><a href="../foundation/index.html">法令から逆引き</a><a href="../data.html">データ</a></nav></div></header><main id="main">
<p class="eyebrow">立法過程のLinked Open Data · 作品概要</p><h1>法律のこの一文は、なぜ変わった？</h1><p class="intro">法律案の変更と国会の説明を、変更ごと・資料ごとに結び付けるデータセットです。「何が変わったか」だけでなく「何が説明され、何がまだ説明されていないか」を調べられます。</p>
<div class="metrics" aria-label="収録範囲"><div><strong>95</strong><span>主要変更</span></div><div><strong>213</strong><span>理由リンク</span></div><div><strong>257</strong><span>成立法案台帳</span></div></div>
<p class="muted">選定した変更が対象。全法案の全変更を網羅するものではありません。</p>
<section><h2>1. 一つの発言を、一つの理由にしない</h2><p>教員の働き方改革の修正案には、複数の変更が含まれます。同じ提出者説明を読んでも、変更によって分かる理由の範囲が異なります。</p><p><a href="https://kokkai.ndl.go.jp/txt/121705124X01320250514/2">2025年5月14日の提出者説明（国会会議録）</a></p>
<div class="scroll"><table><thead><tr><th scope="col">変更</th><th scope="col">この発言から分かること</th></tr></thead><tbody>
<tr><th scope="row"><a href="../id/change/217-kaku-9-management/">学校管理職の業務管理</a></th><td>管理職が重要な役割を果たすことが個別に説明される。</td></tr>
<tr><th scope="row"><a href="../id/change/217-kaku-9-working-hours/">時間外在校等時間を平均30時間程度へ</a></th><td>修正全体の目的は説明されるが、この発言だけでは30時間という数値の選択理由までは特定できない。</td></tr>
<tr><th scope="row"><a href="../id/change/217-kaku-9-start/">追加条項を公布日施行</a></th><td>施行日を選んだ理由は、この発言からは確認できない。</td></tr></tbody></table></div><p class="muted">AI支援による資料単位の判定。別の資料に個別理由が記載されている可能性があります。</p></section>
<section><h2>2. データ化によって分かったこと</h2><p class="keyfigure"><strong>5 / 24</strong> 複数の変更に関係する発言のうち、説明範囲が混在した発言</p><p>全文を確認した178理由リンクから、重複を除いた167発言×変更組を集計しました。さらに、粗い分類を各資料へ一律に適用した場合と、資料単位の判定を比較しました。</p>
<div class="scroll"><table><thead><tr><th scope="col">データの扱い方</th><th scope="col">個別説明とする組数</th><th scope="col">資料単位判定では個別説明でない組数</th></tr></thead><tbody><tr><th scope="row">関連する発言を全て個別説明と仮定</th><td>167</td><td>59</td></tr><tr><th scope="row">変更全体の「個別説明」分類を各発言に引き継ぐ</th><td>92</td><td>22</td></tr><tr><th scope="row">LawLODの資料単位判定</th><td>108</td><td>比較の基準</td></tr></tbody></table></div>
<p>後者の粗い分類では、22組が資料単位判定と一致しない一方、資料単位で個別説明に分類された38組を拾えません。細かい説明範囲を記録する意味を、同じデータで再現可能な形で示しました。</p><p class="muted">仮定したデータモデルの比較であり、実際の検索サービスの誤り率、人間の調査時間・正答率、独立した正解データによる精度測定ではありません。35理由リンクはこの発言全文分析の対象外です。</p><p><a href="pairs.csv">167組の比較・根拠CSV</a> ／ <a href="comparison.json">集計結果</a> ／ <a href="compare.py">再現コード</a> ／ <a href="source-pairs.rq">SPARQL</a> ／ <a href="../review/study/index.html">研究の詳細</a></p></section>
<section><h2>3. 法律の外へつながる</h2><p>法令ID・条項・版を手掛かりに、過去の司法試験問題LOD、受賞判例データ、国会の修正資料を接続。実データの横断SPARQLを実行済みです。条番号の新設と移動も区別します。</p><p><a href="../foundation/index.html">民法819条・農業基本法の実例</a> ／ <a href="../foundation/external-continuity-results.json">外部LODの実結合結果</a> ／ <a href="../foundation/query.html">ブラウザでSPARQLを試す</a></p></section>
<section><h2>4. 根拠・再利用・限界</h2><p>原案・採択修正案・公布法84原本を照合し、全95変更の確認範囲を記録。条項対応235行のうち厳格な直接改正成分24行、その他は文書位置・参照・候補等を区別しています。本人の全件確認・独立査読・第三者利用・教育効果は未確認です。</p><p><a href="../foundation/row-audit-v10.csv">235行の確認範囲</a> ／ <a href="../foundation/expanded-source-audit.json">一次資料照合記録</a> ／ <a href="../quality.html">品質と限界</a></p><p>データ CC BY 4.0、コード MIT。第三者資料は各権利条件に従います。第222回国会の成立法案台帳1件の追加と識別子保持を実証済み。</p><p><a href="../LawLOD_PUBLIC.zip">公開データ一式（ZIP）</a> ／ <a href="../foundation/foundation.ttl">RDF</a> ／ <a href="../reuse-study/lesson.html">探究教材</a> ／ <a href="https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/1">独立利用・反例の報告窓口</a></p><p class="muted">作者は企画・改善方針・公開判断を担当。資料収集・整理・実装・照合・検証にはAI支援を利用しています。</p></section>
</main><footer><a href="../index.html">トップ</a> · <a href="../LICENSE-DATA.md">利用条件</a> · <a href="../publication-manifest.json">版とファイル</a></footer></body></html>'''
(j/"index.html").write_text(page,encoding="utf-8")
(j/"overview.css").write_text(".eyebrow{font-weight:600;color:#4b555e;font-size:.9rem}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;margin:24px 0 8px;border-block:1px solid #ccd2d6}.metrics>div{padding:14px 8px;text-align:center}.metrics>div+div{border-left:1px solid #ccd2d6}.metrics strong,.metrics span{display:block}.metrics strong,.keyfigure strong{font-size:clamp(1.55rem,5vw,2.3rem);color:#164d78;line-height:1.3;font-variant-numeric:tabular-nums}.metrics span{font-size:.88rem}.keyfigure{font-size:1rem}.keyfigure strong{display:block;margin-bottom:6px}@media(max-width:400px){.metrics span{font-size:.78rem}table{min-width:0;table-layout:fixed}td,th{padding:6px;word-break:break-word}}\n",encoding="utf-8")
home=OUT/"index.html";s=home.read_text(encoding="utf-8");anchor='<form class="search-form"'
assert s.count(anchor)==1
s=s.replace(anchor,'<p class="note"><strong><a href="judge/index.html">作品概要・研究成果（3分で読む）</a></strong> — 具体例と、資料単位の分類がなぜ必要かを確認できます。</p>'+anchor,1);home.write_text(s,encoding="utf-8")
# No change to source-level data, original research, graph, or any identifier.
for n in m["files"]:
    if n!="index.html":assert sha((OUT/n).read_bytes())==m["files"][n]["sha256"],n
for path in (home,j/"index.html"):
    dom=BeautifulSoup(path.read_bytes(),"html.parser")
    for a in dom.select("a[href],link[href],script[src],form[action]"):
        u=urlsplit(a.get("href",a.get("src",a.get("action",""))))
        if u.scheme or u.netloc or not u.path:continue
        dest=(path.parent/unquote(u.path)).resolve()
        assert dest.is_relative_to(OUT.resolve())
        if dest.is_dir():dest=dest/"index.html"
        assert dest.is_file(),(path,u.path)
m.update(edition=ED,previousManifestSha256=PIN,dataEdition=DATA_ED,judgePresentation={"overview":"judge/index.html","comparison":"judge/comparison.json","data":"judge/pairs.csv","sourceDataUnchanged":True,"independentHumanReview":False,"humanTimingMeasured":False})
m=pack(OUT,m);print("JUDGE_RELEASE_OK",m["edition"],sha((OUT/"publication-manifest.json").read_bytes()),sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),len(m["files"]),flush=True)
