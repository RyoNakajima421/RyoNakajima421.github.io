#!/usr/bin/env python3
"""Generate a conventional public-information UI candidate from exact V4.
Only HTML, the existing explorer script, and explicitly named UI supplementary
files are changed. RDF, source and change identifiers, and all prior CSVs remain
byte-identical. No deployment or modification of the pinned V4 takes place.
"""
import argparse,csv,hashlib,html,json,re,shutil,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit,unquote,quote
from bs4 import BeautifulSoup
BASE="https://ryonakajima421.github.io/lawlod/"
V4="169ff0db273c50e2f1c7da9bb9a9f58bce57ed3fa5c5772f7da826f7883b7f5c"
ZIP4="a869595ee1fda41273ee3140ff03df317a9cc195e1a9e81e828189826a261d1d"
def sha(b):return hashlib.sha256(b).hexdigest()
def esc(s):return html.escape(str(s),quote=True)
def a(url,text):return '<a href="'+esc(url)+'" rel="noreferrer">'+esc(text)+'</a>'
def rows(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def put(p,s):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding="utf-8")
def jwrite(p,x):put(p,json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
def local(u):
    assert u.startswith(BASE)
    p=unquote(u[len(BASE):]).strip("/")
    assert p and ".." not in p.split("/")
    return p
def href(u,prefix=""):return prefix+quote(local(u),safe="/")+"/"
def li(items):return "<ul>"+"".join("<li>"+x+"</li>" for x in items)+"</ul>"
CSS="""*{box-sizing:border-box}body{margin:0;color:#202124;background:#fff;font:16px/1.75 system-ui,sans-serif}header{border-bottom:1px solid #b9c0c6}header>div,main,footer{max-width:960px;margin:0 auto;padding:16px 24px}header>div{display:flex;align-items:center;gap:24px;flex-wrap:wrap}.brand{font-size:1.3rem;font-weight:700}nav{display:flex;gap:16px;flex-wrap:wrap}a{color:#064f91;text-decoration:underline;text-underline-offset:.15em;overflow-wrap:anywhere}a:visited{color:#613e85}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #946300;outline-offset:3px}h1{font-size:clamp(1.65rem,4.5vw,2.35rem);line-height:1.4;margin:12px 0 16px}h2{font-size:1.28rem;line-height:1.5;margin:0 0 12px}h3{font-size:1.1rem;line-height:1.5}p{margin:8px 0 14px}section{margin:24px 0;padding:18px 0;border-top:1px solid #ccd2d6}.intro{max-width:44em}.muted,.meta{color:#4b555e;font-size:.92rem}.scope{font-weight:600}.note{border-left:4px solid #637581;padding:8px 12px;background:#f5f7f8}.search-form,.controls{display:flex;gap:12px;align-items:end;flex-wrap:wrap}.search-form>div,.controls>div{flex:1 1 220px;min-width:0}label{display:block;font-weight:600}input[type=search],select{width:100%;padding:10px;border:1px solid #5c6871;background:#fff;color:inherit;border-radius:3px;font:inherit;min-height:44px}button{padding:9px 17px;min-height:44px;font:inherit;font-weight:600;background:#fff;border:1px solid #405462;border-radius:3px;color:#173a57;cursor:pointer}button.primary{background:#164d78;color:#fff;border-color:#164d78}input[type=checkbox]{width:18px;height:18px;vertical-align:middle}button:disabled{opacity:.6;cursor:default}summary{cursor:pointer;font-weight:600;padding:6px 0}details{margin:12px 0}article.record{padding:16px 0;border-bottom:1px solid #ccd2d6}article .cardtitle{margin:4px 0 8px;font-size:1.2rem}article p{margin:5px 0 10px}.pick-label{font-size:.94rem;font-weight:400}.result-header{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr));gap:20px}.scroll,.table{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:.92rem}td,th{border:1px solid #bcc6ce;padding:9px;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#f0f3f5}code{overflow-wrap:anywhere}li{margin:5px 0}footer{border-top:1px solid #ccd2d6;font-size:.9rem}.skip{position:absolute;left:8px;top:-100px;background:white;padding:10px;z-index:10}.skip:focus{top:8px}[hidden]{display:none!important}@media(max-width:540px){header>div,main,footer{padding:12px 16px}header>div{gap:8px}.controls>div,.search-form>div{flex-basis:100%}.grid{grid-template-columns:1fr}}"""
SCOPE={"individual":"個別の変更理由の説明あり","package-explicit":"修正全体の理由の説明あり","context":"背景・関連事情のみ","unconfirmed":"直接の理由は未確認"}
ASSESS={"individual-explanation":"個別の変更理由の説明","package-explanation":"修正全体の理由の説明","context-only":"背景・関連情報","description-only":"制度内容の説明","not-reviewed":"全文の意味判定は未実施"}
STATUS={"full-speech-AI-semantic-review":"発言全文をAI支援で確認","targeted-display-review":"公式表示の該当箇所を確認","targeted-review-and-historical-law-API":"過去の法令本文と該当箇所を確認","document-retrieved-not-full-semantic-review":"資料取得済み・全文意味判定は未実施"}
ROLE={"reviewOriginal":"提出された法案（原案）","reviewAmendment":"採択された修正案","reviewFinal":"公布された法律"}
def nav(prefix):
    return '<a class="skip" href="#main">本文へ移動</a><header><div>'+a(prefix+"index.html","LawLOD").replace("<a ","<a class=\"brand\" ",1)+'<nav aria-label="サイト内移動">'+a(prefix+"explorer.html","法律の変更を検索する")+a(prefix+"cases.html","調査例")+a(prefix+"data.html","データ")+a(prefix+"quality.html","このデータについて")+'</nav></div></header>'
def page(title,body,prefix="",script="",form=False):
    csp="default-src 'none'; style-src 'self'; script-src 'self'; base-uri 'none'; form-action "+("'self'" if form else "'none'")+"; connect-src 'none'; img-src 'none'; object-src 'none'"
    return '<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="'+esc(csp)+'"><title>'+esc(title)+' | LawLOD</title><link rel="stylesheet" href="'+prefix+'ui-candidate.css"></head><body>'+nav(prefix)+'<main id="main" tabindex="-1">'+body+'</main><footer>LawLOD（立法過程LOD） · '+a(prefix+"quality.html","収録範囲・確認状況")+' · '+a(prefix+"LICENSE-DATA.md","利用条件")+'</footer>'+(('<script src="'+esc(script)+'" defer></script>') if script else '')+'</body></html>\n'
def source_title(url,sp):
    u=urlsplit(url);host=u.hostname or ""
    if sp:
        return "国会会議録 "+sp["speechDate"]+" 発言"+str(int(sp["speechID"].rsplit("_",1)[1]))
    if host=="kokkai.ndl.go.jp":
        m=re.search(r"/txt/([0-9A-Z]{21})/(\d+)",u.path)
        if m:
            d=m[1][-8:];return "国会会議録 "+d[:4]+"-"+d[4:6]+"-"+d[6:]+" 発言"+str(int(m[2]))
        return "国立国会図書館・国会会議録"
    if "kaigiroku" in u.path:return "衆議院会議録"
    if "syuuseian" in u.path:return "衆議院・修正案"
    if "/housei/" in u.path:return "衆議院・公布法"
    if "shugiin.go.jp" in host:return "衆議院・関連資料"
    for k,v in {"mof.go.jp":"財務省","nta.go.jp":"国税庁","nenkin.go.jp":"日本年金機構","mhlw.go.jp":"厚生労働省","meti.go.jp":"経済産業省","e-gov.go.jp":"e-Gov法令検索","o-ishin.jp":"日本維新の会","jimin.jp":"自由民主党"}.items():
        if host==k or host.endswith("."+k):return v+"の資料"
    return "関連資料（"+host+"）"
def main(base,out,review):
    raw=(base/"publication-manifest.json").read_bytes();assert sha(raw)==V4
    m=json.loads(raw);assert sha((base/"LawLOD_PUBLIC.zip").read_bytes())==ZIP4
    assert all(sha((base/n).read_bytes())==v["sha256"] for n,v in m["files"].items())
    assert not out.exists();shutil.copytree(base,out,ignore=shutil.ignore_patterns("LawLOD_PUBLIC.zip","__pycache__"))
    ch={r["changeId"]:r for r in rows(base/"changes.csv")};rd={r["changeId"]:r for r in rows(base/"readable-changes.csv")};bi={r["billId"]:r for r in rows(base/"bills.csv")}
    links=defaultdict(list)
    for r in rows(base/"links.csv"):links[r["changeId"]].append(r)
    sem={(r["changeId"],r["sourceId"]):r for r in rows(review/"semantic-review-coverage-2026-12-14.csv")}
    summary=json.loads((review/"full-speech-semantic-review-summary-2026-12-14.json").read_bytes())
    speeches={}
    for i in range(1,4):
        for r in rows(review/f"full-speech-semantic-review-2026-12-14-part{i}.csv"):
            k=(r["changeId"],r["sourceId"]);assert k not in speeches;speeches[k]=r
    assert len(ch)==len(rd)==len(links)==95 and set(ch)==set(rd)==set(links)
    assert len(sem)==213 and len(speeches)==178 and set(sem)=={(r["changeId"],r["sourceId"]) for v in links.values() for r in v if r["role"]=="reason"}
    assert summary["baseManifestSha256"]==V4 and set(speeches)=={k for k,v in sem.items() if v["reviewStatus"]=="full-speech-AI-semantic-review"}
    for k,v in sem.items():
        assert v["causalCertification"]=="not-certified"
        if k in speeches:assert v["assessment"]==speeches[k]["assessment"] and v["finding"]==speeches[k]["finding"]
    put(out/"ui-candidate.css",CSS+"\n")
    changed={"index.html","explorer.html","explorer.js","data.html","quality.html"}
    home='<h1>法律のこの一文は、なぜ変わった？</h1><p class="intro">国会で法律案がどのように変更され、どのような理由が説明されたのかを調べられるオープンデータです。</p><form class="search-form" action="explorer.html" method="get" id="home-search"><div><label for="home-q">法律名・キーワード</label><input id="home-q" name="q" type="search" placeholder="教員、所得税、年金など" autocomplete="off"></div><button class="primary" type="submit">検索</button></form><p>検索例：'+ "　".join(a("explorer.html?q="+quote(q),q) for q in ("共同親権","教員の働き方","所得税"))+'</p><p>'+a("explorer.html","変更を検索・比較する")+'（全95件）</p><p class="muted">第213〜221回国会の成立法案と、第211回国会の一部を対象としています。全ての変更を網羅したものではありません。</p>'
    home+='<section><h2>初めて利用する方へ</h2>'+li([a("cases.html","具体的な変更事例を見る"),a("reuse-study/lesson.html","具体例を30分の探究教材で調べる"),a("about-ui.html","LawLODでできること・使い方")])+'</section><section><h2>研究成果・データ</h2>'+li([a("reuse-study/index.html","複数の法律の変更理由を比較して分かったこと"),a("research-v3/index.html","研究成果・外部連携・再利用手順を見る"),a("research-v4/index.html","根拠・修正操作・法令版を調べる"),a("review/index.html","一次資料の追加確認結果"),a("data.html","データのダウンロード")])+'</section><section><h2>このデータについて</h2>'+li([a("quality.html","収録範囲・調査方法・品質"),a("LICENSE-DATA.md","利用条件"),a("publication-manifest.json","版とファイルの確認情報")])+'<p>LawLODは公式の法令検索・国会会議録を置き換えるものではありません。変更と理由の資料を結び付け、公式資料へたどるための補助データです。</p></section>'
    put(out/"index.html",page("法律のこの一文は、なぜ変わった？",home,form=True))
    about='<h1>LawLODでできること・使い方</h1><p>法案が成立するまでの主要な変更と、その理由を説明する資料を変更点ごとに結び付けています。</p><section><h2>法律の変更を調べる</h2><ol><li>法律名に関する言葉や論点で検索します。</li><li>変更の見出しを開き、何が変わったか、どのような理由が説明されたかを読みます。</li><li>理由の確認状況を見て、原案・修正案・公布法や会議録を開きます。</li></ol><p>'+a("explorer.html","法律の変更を検索する")+'</p></section><section><h2>既存のサービスとの関係</h2><p>'+a("https://laws.e-gov.go.jp/","e-Gov法令検索")+'では法令を、'+a("https://hourei.ndl.go.jp/","日本法令索引")+'では法令・法案の制定改廃や審議経過を、'+a("https://kokkai.ndl.go.jp/","国会会議録検索システム")+'では国会での発言を調べられます。LawLODはこうした資料を利用し、選んだ主要変更と理由の資料を対応付けた独自のデータセットです。公式資料が最終確認先です。</p></section><section><h2>理由の確認状況の読み方</h2><dl>'+''.join('<dt><strong>'+esc(label)+'</strong></dt><dd>'+esc(desc)+'</dd>' for label,desc in [(SCOPE["individual"],"その変更について説明する資料があるとV4で分類しています。すべての関係者の動機や政策効果を確定したものではありません。"),(SCOPE["package-explicit"],"修正全体の目的は説明されていますが、個々の選択理由まで示しているとは限りません。"),(SCOPE["context"],"審議背景や関連する事情を示す資料です。直接の採用理由とは区別します。"),(SCOPE["unconfirmed"],"直接の理由が確認できていません。理由が存在しないという意味ではありません。")])+'</dl><p>変更全体の分類と、各資料がどこまで説明するかは別です。個別ページの根拠資料で追加の判定を確認できます。</p></section><section><h2>データとして再利用する</h2><p>変更・法案・資料に識別子を付けて関連付けているため、複数の法案を比較したり、他のオープンデータと接続したりできます。RDFはその関係を機械で扱う形式の一つです。</p><p>'+a("data.html","目的別のデータ取得")+' ／ '+a("quality.html","調査の限界")+'</p></section>'
    put(out/"about-ui.html",page("LawLODでできること・使い方",about))
    # Search result content is produced from original public rows, not regenerated summaries.
    options='<option value="">すべて</option>'+''.join('<option value="'+esc(k)+'">'+esc(v)+'</option>' for k,v in SCOPE.items())
    sessions=sorted({bi[r["billId"]]["submittedSession"] for r in rd.values()})
    filters='<h1>法律の変更を検索する</h1><p>収録した95件の主要変更を、法律名に関する言葉・論点・法案番号で検索できます。</p><section aria-label="検索条件"><div class="controls"><div><label for="search">法律名・キーワード</label><input id="search" type="search" placeholder="教員、所得税、年金など" autocomplete="off"></div><button id="search-button" type="button" class="primary">検索</button><div><label for="scope">理由の確認状況（変更全体）</label><select id="scope">'+options+'</select></div><div><label for="session">提出された国会</label><select id="session"><option value="">すべて</option>'+''.join('<option value="'+s+'">第'+s+'回</option>' for s in sessions)+'</select></div><button id="reset" type="button">条件をクリア</button></div><p>'+a("about-ui.html","理由の確認状況の読み方")+'</p></section><div class="result-header"><h2 id="results-heading">検索結果</h2><p id="count" role="status">95件（全95件）</p></div><p id="empty" hidden>該当する変更はありません。キーワードを短くするか、検索条件を減らしてください。</p><p>比較したい変更を2件選択してください。別の検索条件に切り替えても選択を保持します。</p><button id="compare" type="button">選択2件を比較</button><p id="message" role="status">0件選択中（最大2件）</p><section id="compare-section" hidden><h2 tabindex="-1" id="comparison-title">選択した2件の比較</h2><div id="comparison" class="grid"></div><button id="close-compare" type="button">比較を閉じる</button></section><div id="records">'
    records=[]
    for k,r in rd.items():
        b=bi[r["billId"]];u=href(ch[k]["changeURI"])
        assert r["scope"] in SCOPE
        search=" ".join([k,r["billId"],r["topic"],r["title"],r["article"],r["description"],r["reasonSummary"],r["reasonLimit"]])
        rc='<div class="record-content"><h3 class="cardtitle">'+a(u,r["title"])+'</h3><p class="meta">第'+esc(b["submittedSession"])+'回国会 · '+esc(r["topic"])+' · '+esc(r["article"])+'</p><p class="scope">'+esc(SCOPE[r["scope"]])+'</p><p>'+esc(r["description"])+'</p><details><summary>説明された理由と確認上の注意</summary><p>'+esc(r["reasonSummary"] or "直接の理由は未確認です。")+'</p>'+('<p class="note">'+esc(r["reasonLimit"])+'</p>' if r["reasonLimit"] else '')+'</details></div>'
        records.append('<article class="record" data-id="'+esc(k)+'" data-scope="'+esc(r["scope"])+'" data-session="'+esc(b["submittedSession"])+'" data-search="'+esc(search)+'">'+rc+'<label class="pick-label"><input type="checkbox" class="pick" aria-label="'+esc(r["title"])+'を比較に追加"> 比較に追加</label></article>')
    put(out/"explorer.html",page("法律の変更を検索する",filters+"".join(records)+"</div>",script="explorer.js"))
    put(out/"explorer.js",EXPLORER)
    # Stable URI pages: retain all technical RDF presentation in a disclosure.
    for k,r in rd.items():
        b=bi[r["billId"]];path=local(ch[k]["changeURI"])+"/index.html";changed.add(path);old=(base/path).read_text(encoding="utf-8")
        dom=BeautifulSoup(old,"html.parser");table=dom.select_one("main .scroll");assert table is not None,k
        prefix="../../../"
        crumb='<nav aria-label="現在位置">'+a(prefix+"index.html","トップ")+' <span aria-hidden="true">›</span> '+a(prefix+"explorer.html","法律の変更")+' <span aria-hidden="true">›</span> <span>'+esc(r["topic"])+'</span></nav>'
        body=crumb+'<h1>'+esc(r["title"])+'</h1><p class="meta">第'+esc(b["submittedSession"])+'回国会 · '+esc(r["topic"])+' · '+esc(r["article"])+'</p><section><h2>何が変わったか</h2><p>'+esc(r["description"])+'</p></section><section><h2>どのような理由が説明されたか</h2><p>'+esc(r["reasonSummary"] or "直接の理由は未確認です。")+'</p><h3>理由の確認状況（変更全体）</h3><p class="scope">'+esc(SCOPE[r["scope"]])+'</p><p class="note">'+esc(r["reasonLimit"] or "国会で示された説明の要約です。政策の実際の効果やすべての関係者の動機を確定したものではありません。")+'</p><p>'+a(prefix+"about-ui.html","分類の読み方")+'</p></section><section><h2>根拠となる資料</h2><h3>変更の内容を確認する</h3>'
        formal={x["role"]:x for x in links[k] if x["role"] in ROLE};assert set(formal)==set(ROLE),k
        body+=li([a(formal[role]["sourceURL"],label) for role,label in ROLE.items()])
        body+='<h3>理由や背景を確認する</h3><p>以下は資料ごとの追加確認結果です。変更全体の分類とは異なります。AI支援の判定を含み、独立した人間による査読ではありません。</p>'
        for l in links[k]:
            if l["role"]!="reason":continue
            key=(k,l["sourceId"]);v=sem[key];sp=speeches.get(key);u=l["sourceURL"]
            assert u==v["sourceURL"]
            label=source_title(u,sp)
            if sp and sp["speechURL"]!=u:label=source_title(sp["speechURL"],sp)
            body+='<article class="source"><h3>'+a(sp["speechURL"] if sp else u,label)+'</h3><p><strong>'+esc(ASSESS[v["assessment"]])+'</strong> — '+esc(STATUS[v["reviewStatus"]])+'</p>'
            if v["finding"]:body+='<p>'+esc(v["finding"])+'</p>'
            if v["limit"]:body+='<p class="muted">'+esc(v["limit"])+'</p>'
            body+='<details><summary>資料の識別子・登録URL</summary><p>'+a(href(l["sourceURI"],prefix),l["sourceId"])+' ／ '+a(u,"登録した公式資料URL")+'</p></details></article>'
        body+='</section><section><h2>関連する変更を調べる</h2>'
        others=[x for x,v in rd.items() if v["billId"]==r["billId"] and x!=k]
        body+=li([a(href(ch[x]["changeURI"],prefix),rd[x]["title"]) for x in others]) if others else '<p>同じ法案のほかの主要変更は現在収録していません。</p>'
        body+='<p>'+a(prefix+"explorer.html?q="+quote(r["billId"]),"同じ法案番号で検索")+'</p></section><section><details><summary>データ・識別子・技術情報</summary><p>識別子：<code>'+esc(ch[k]["changeURI"])+'</code></p><p>'+a("data.ttl","Turtle（RDF）")+' ／ '+a("data.jsonld","JSON-LD")+' ／ '+a(href(ch[k]["billURI"],prefix),"法案データ")+'</p>'+str(table)+'</details></section>'
        put(out/path,page(r["title"],body,prefix=prefix))
    # Keep original data/quality links in a disclosure, add plain-language entry sections.
    old_data=BeautifulSoup((base/"data.html").read_text(encoding="utf-8"),"html.parser")
    original_links=[a(x["href"],x.get_text(strip=True)) for x in old_data.select("main a[href]")]
    data='<h1>データのダウンロード</h1><p>目的に合わせて形式を選べます。独自編集データはCC BY 4.0、独自コードはMITです。</p><section><h2>表計算ソフトで調べる</h2>'+li([a("readable-changes.csv","変更内容・理由の要約（CSV、95件）"),a("bills.csv","成立法案の一覧（CSV、256件）"),a("links.csv","変更と資料の対応（CSV、498件）"),a("review/semantic-review-coverage-2026-12-14.csv","理由資料ごとの追加判定（CSV、213件）")])+'</section><section><h2>他のデータと組み合わせる</h2>'+li([a("law-amendment-linked.ttl","主要データ（RDF / Turtle）"),a("law-amendment-linked.jsonld","主要データ（JSON-LD）"),a("sparql.html","ブラウザでSPARQLを実行する"),a("research-v3/exam-study.html","司法試験LODとの連携例")])+'</section><section><h2>まとめて取得する</h2><p>'+a("LawLOD_PUBLIC.zip","サイト・データ一式（ZIP）")+' ／ '+a("publication-manifest.json","版・ファイルのハッシュ一覧")+'</p><p>'+a("LICENSE-DATA.md","ライセンス・第三者資料の利用条件")+'</p></section><section><details><summary>すべてのデータ・技術資料</summary>'+li(original_links)+'</details></section>'
    put(out/"data.html",page("データのダウンロード",data))
    qold=BeautifulSoup((base/"quality.html").read_text(encoding="utf-8"),"html.parser")
    qdetails="".join(str(x) for x in qold.select("main section"))
    quality='<h1>収録範囲・調査方法・品質</h1><section><h2>何を収録しているか</h2><p>第213〜221回国会の成立法案255件と第211回国会の部分収録1件、選定した主要変更95件です。すべての条文差分や変更理由を網羅していません。</p><p>公開データは法律や会議録の原文を含まず、独自要約と公式資料への参照を提供します。</p></section><section><h2>理由の確認状況</h2><p>全213理由リンクについて、V4に結び付けた追加確認では178行の国会発言全文をAI支援で読み、7行の該当箇所を別経路で確認し、28行は資料取得済みですが全文の意味判定は未実施です。</p><p>'+a("review/index.html","追加確認の結果と確認範囲")+' ／ '+a("about-ui.html","理由分類の読み方")+'</p><p>独立した第三者の利用・査読および実授業の教育効果は未確認です。</p></section><section><h2>調査方法・検証記録・更新</h2><p>以下は基準となった固定V4の記録です。追加確認結果とは版と範囲を分けています。</p><details><summary>固定V4の検証結果・技術資料</summary>'+qdetails+'</details></section>'
    put(out/"quality.html",page("収録範囲・調査方法・品質",quality))
    # Supplement is a public, already assessed dataset, copied unchanged for
    # offline review. Its V4 provenance remains explicit; no recertification.
    supplement_names=["semantic-review-coverage-2026-12-14.csv","full-speech-semantic-review-summary-2026-12-14.json"]+[f"full-speech-semantic-review-2026-12-14-part{i}.csv" for i in range(1,4)]
    for name in supplement_names:
        dest=out/"review"/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(review/name,dest)
    body='<h1>理由資料の追加確認結果</h1><p>固定V4の213理由リンクに対し、国会会議録の発言全文と直前の質疑をAI支援で確認した追加記録です。変更全体の分類を一律に改めるものではありません。</p><section><h2>確認した範囲</h2><p>178行（123固有発言・58会議）の全文意味判定、7行の公式資料の該当箇所確認、28行の本文取得（全文意味判定は未実施）。</p><p>178行の内訳：個別の変更理由114行、修正全体の理由20行、背景・関連情報34行、制度内容のみ10行。これらはリンク行の数であり、独立した発言や理由の数ではありません。</p><p class="note">作者側のAI支援確認です。独立した人間による査読、実際の因果関係・政策効果の確定とは区別します。</p></section><section><h2>確認記録を取得する</h2>'+li([a(supplement_names[0],"全213リンクの確認状況（CSV）"),a(supplement_names[1],"集計・基準版・検証情報（JSON）")]+[a(x,"全文判定の記録 "+str(i+1)+"（CSV）") for i,x in enumerate(supplement_names[2:])])+'</section>'
    put(out/"review/index.html",page("理由資料の追加確認結果",body,prefix="../"))
    # All original data and all unchanged identifier pages must remain byte-identical.
    actual={n for n,v in m["files"].items() if sha((out/n).read_bytes())!=v["sha256"]}
    assert actual==changed,(actual-changed,changed-actual)
    new={p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}-set(m["files"])-{"publication-manifest.json"}
    assert new=={"ui-candidate.css","about-ui.html","review/index.html"}|{"review/"+n for n in supplement_names},new
    m["edition"]="R6.11-public-projection-4-ui-candidate"
    m["previousManifestSha256"]=V4
    m["uiCandidate"]={"scope":"UI and supplementary V4-bound semantic review; no changes to original datasets or URI identifiers","changedHtmlOrJsFiles":len(changed),"sourceReviewLinks":213,"fullSpeechAIReviewedLinks":178,"status":"candidate-not-deployed"}
    m["files"]={p.relative_to(out).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(out.rglob("*")) if p.is_file() and p.name!="publication-manifest.json"}
    jwrite(out/"publication-manifest.json",m)
    with zipfile.ZipFile(out/"LawLOD_PUBLIC.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in sorted(set(m["files"])|{"publication-manifest.json"}):
            info=zipfile.ZipInfo(n,(2026,12,14,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
            z.writestr(info,(out/n).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(out/"LawLOD_PUBLIC.zip") as z:
        assert z.testzip() is None and set(z.namelist())==set(m["files"])|{"publication-manifest.json"}
        assert all(sha(z.read(n))==v["sha256"] for n,v in m["files"].items())
    print("UI_CANDIDATE "+json.dumps({"manifestSha256":sha((out/"publication-manifest.json").read_bytes()),"zipSha256":sha((out/"LawLOD_PUBLIC.zip").read_bytes()),"changed":len(changed),"new":len(new),"unchanged":len(m["files"])-len(changed)-len(new),"counts":m["counts"]},ensure_ascii=False),flush=True)
EXPLORER="""'use strict';
(()=>{
const records=[...document.querySelectorAll('.record')],search=document.querySelector('#search'),scope=document.querySelector('#scope'),session=document.querySelector('#session'),count=document.querySelector('#count'),message=document.querySelector('#message'),box=document.querySelector('#comparison'),section=document.querySelector('#compare-section'),empty=document.querySelector('#empty'),selected=new Set();
function norm(x){return x.normalize('NFKC').toLocaleLowerCase()}
function filter(){const words=norm(search.value).trim().split(/\\s+/).filter(Boolean);let n=0;for(const r of records){r.hidden=!!((scope.value&&scope.value!==r.dataset.scope)||(session.value&&session.value!==r.dataset.session)||!words.every(w=>norm(r.dataset.search).includes(w)));if(!r.hidden)n++}count.textContent=n+'件（全'+records.length+'件）';empty.hidden=n!==0;message.textContent=selected.size+'件選択中（最大2件）'}
function invalidate(){section.hidden=true;box.replaceChildren()}
function setInitial(){const q=new URLSearchParams(location.search).get('q');if(q!==null)search.value=q}
search.addEventListener('input',filter);scope.addEventListener('change',filter);session.addEventListener('change',filter);document.querySelector('#search-button').addEventListener('click',filter);search.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();filter()}});
for(const r of records)r.querySelector('.pick').addEventListener('change',e=>{if(e.target.checked){if(selected.size>=2){e.target.checked=false;message.textContent='3件目は選択できません。先に1件解除してください。';return}selected.add(r.dataset.id)}else selected.delete(r.dataset.id);invalidate();filter()});
document.querySelector('#reset').addEventListener('click',()=>{search.value='';scope.value='';session.value='';selected.clear();for(const r of records)r.querySelector('.pick').checked=false;invalidate();filter();search.focus()});
document.querySelector('#compare').addEventListener('click',()=>{if(selected.size!==2){message.textContent='比較する2件を選択してください。';return}box.replaceChildren();for(const i of selected){const r=records.find(r=>r.dataset.id===i),a=document.createElement('article');a.append(r.querySelector('.record-content').cloneNode(true));box.append(a)}section.hidden=false;document.querySelector('#comparison-title').focus();message.textContent='2件を比較表示しました。'});
document.querySelector('#close-compare').addEventListener('click',()=>{invalidate();document.querySelector('#compare').focus()});
setInitial();filter();
})();
"""
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("base",type=Path);p.add_argument("out",type=Path);p.add_argument("review",type=Path);args=p.parse_args();main(args.base,args.out,args.review)
