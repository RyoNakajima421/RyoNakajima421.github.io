#!/usr/bin/env python3
"""Build a guarded public-only successor from the tested complete append candidate.
This script does not push or deploy. The CI workflow must run acceptance before install.
"""
import csv, hashlib, html, json, shutil, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit, unquote
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert,page
base=Path("lawlod");candidate=Path("full-append-222");audit=Path("closure-audit");out=Path(sys.argv[1])
old=verify(base);c=verify(candidate)
assert sha((base/"publication-manifest.json").read_bytes())=="1223f30127cd34191871df2052c9eccd9a6f82a2950b9e95da4ae8f7517bb156"
assert c["counts"]["bills"]==257 and c["counts"]["identifierPages"]==8213
assert not out.exists();shutil.copytree(candidate,out)
m=json.loads((out/"publication-manifest.json").read_bytes())
m["edition"]="R6.11-public-projection-4-research-ui-2"
m["reviewedAppend"]["publicationAuthorized"]=True
m["reviewedAppend"]["status"]="public-projection"
m["reviewedAppend"]["sourceReceipt"]="review/append-222-receipt.json"
# Do not rewrite the original candidate receipt; it records an earlier test, not authorization.
p=out/"review/closure";p.mkdir()
files=["distribution-license-inventory.csv","license-audit.json","role-use-examples.json","representative-operation-audit.json","residual-url-audit.json","tax-table-diagnostic.json","tax-residual-attribution.json"]
for n in files:shutil.copyfile(audit/n,p/n)
lic=json.loads((p/"license-audit.json").read_bytes());enum=json.loads((p/"representative-operation-audit.json").read_bytes());tax=json.loads((p/"tax-residual-attribution.json").read_bytes());sources=json.loads((p/"residual-url-audit.json").read_bytes())
assert lic["manifestSha256"]==m["previousManifestSha256"] and lic["inventoryRows"]==len(old["files"]) and not lic["namesNotFoundInNotice"]
shutil.copyfile(Path("lawlod-review")/"document-followup-2026-12-14.json",p/"document-followup-2026-12-14.json")
shutil.copyfile(Path("lawlod-review")/"submission-final-draft-2026-12-15.md",p/"submission-draft.md")
def replace(n,a,b):
    f=out/n;s=f.read_text(encoding="utf-8");assert a in s,(n,a);f.write_text(s.replace(a,b),encoding="utf-8")
for n in ("index.html","data.html","quality.html"):
    replace(n,"第222回国会の追加候補","第222回国会の追加")
    replace(n,"追加した検証候補です。","追加した公開データです。")
for n in ("README.md","UPDATE_GUIDE.md"):
    replace(n,"第222回会期の追加候補","第222回会期の追加")
    replace(n,"現候補は257法案","現公開版は257法案")
    replace(n,"採択修正理由の追加・公開承認はありません。","採択修正理由の新規認定はありません。")
# Search queries typed by users travel only as a fragment; never a request query.
replace("index.html","form-action &#x27;self&#x27;","form-action &#x27;none&#x27;")
replace("index.html",'id="home-q" name="q"','id="home-q"')
replace("index.html","</body>",'<script src="home-search.js" defer></script></body>')
(out/"home-search.js").write_text("'use strict';(()=>{const f=document.querySelector('#home-search'),q=document.querySelector('#home-q');f.addEventListener('submit',e=>{e.preventDefault();location.href='explorer.html#q='+encodeURIComponent(q.value)});})();\n",encoding="utf-8")
replace("explorer.js","const q=new URLSearchParams(location.search).get('q');if(q!==null)search.value=q","const fragment=new URLSearchParams(location.hash.slice(1));const q=fragment.has('q')?fragment.get('q'):new URLSearchParams(location.search).get('q');if(q!==null){search.value=q;try{history.replaceState(null,'',location.pathname)}catch(e){}}")
# Candidate's pre-existing research pages and all old identifier pages remain unchanged.
summary="所得税法案の旧再構成差異19イベントは、公式PDFと独立の法律番号資料により全件の原因を説明しました。厳密なHTML全文再生成の一致とは異なります。" if tax["allResidualsExplained"] else "所得税法案の旧再構成差異を追加調査しました。原案・成立法PDFに同じ備考見出しが存在する一方、公布法HTMLでは一箇所欠けています。法律番号の確定に関する確認結果・残りの限界は記録を参照してください。厳密なHTML全文再生成の一致は主張しません。"
op="代表法案では採択修正案の7指示群・10正式操作と既存記録を照合しました。" if enum["status"]=="all-ten-instructions-mapped" else "代表法案の採択修正案を取得し独立の操作列挙を試行しました。全件照合の判定は未完です。"
body='<h1>追加検証・利用別の再現例</h1><p>従来の研究は固定版に基づきます。今回の追加は成立法案台帳1件と、根拠確認・配布物の監査です。</p><section><h2>授業・探究</h2><p>教員の働き方改革について同じ国会発言がどの変更を個別に説明し、どの変更を一括説明するか比較します。</p><p><a href="../../reuse-study/lesson.html">教材と解答</a> ／ <a href="../study/index.html">発言×変更の研究</a></p></section><section><h2>報道・追加調査</h2><p>所得税の修正について、既知の根拠と個別の未確認事項を調べ、取材の問いを絞ります。</p><p><a href="../study/followup-31.csv">31変更の追加調査表</a></p></section><section><h2>法学研究・開発</h2><p>共同親権に関する変更を旧司法試験設問の識別子・民法改正版と照合します。正答の再判定ではありません。</p><p><a href="../../research-v3/exam-study.html">司法試験LODとの連携</a> ／ <a href="role-use-examples.json">3つの実行結果（JSON）</a></p></section><section><h2>根拠・再構成</h2><p>'+html.escape(summary)+'</p><p>'+html.escape(op)+'</p><ul><li><a href="tax-residual-attribution.json">所得税法案の差異帰属</a></li><li><a href="tax-table-diagnostic.json">原案・成立法PDFのハッシュとページ</a></li><li><a href="representative-operation-audit.json">代表法案の正式操作</a></li><li><a href="document-followup-2026-12-14.json">28リンクの該当箇所判定</a> ／ <a href="residual-url-audit.json">原資料URL再取得</a>（'+str(sources["retrieved"])+'/'+str(sources["distinctURLs"])+'件。取得失敗は残す。）</li></ul></section><section><h2>配布物・依存ライブラリ</h2><p>旧固定版全'+str(lic["inventoryRows"])+'ファイルを権利区分し、Oxigraphの保守的構成一覧'+str(lic["conservativeSourceComponentCount"])+'件の名称がNOTICEに含まれることを確認。正確なコンパイル済みSBOMや法務意見ではありません。</p><p><a href="distribution-license-inventory.csv">固定版配布ファイル別台帳</a> ／ <a href="license-audit.json">依存ライブラリの観測結果</a> ／ <a href="../../LICENSE-DATA.md">利用条件</a></p></section><section><h2>利用の証拠</h2><p>以上は作者支援AIによる再利用・確認です。独立利用、独立査読、教育効果は未確認です。</p><p><a href="submission-draft.md">応募説明用の資料</a></p></section>'
(out/"review/closure/index.html").write_text(page("追加検証・利用別の再現例",body,prefix="../../"),encoding="utf-8")
for n in ("index.html","quality.html","data.html"):
    insert(out/n,'<section><h2>利用別の実例・追加検証</h2><p><a href="review/closure/index.html">探究・報道・研究の再利用例、正式操作、一次資料、ライセンスの確認</a></p></section>')
insert(out/"review/index.html",'<section><h2>2026年12月15日の追加確認</h2><p><a href="closure/index.html">新規資料・所得税法案の差異帰属・正式操作・権利表示の確認</a></p></section>')
replace("quality.html","28行は資料取得済みですが全文の意味判定は未実施です。","28行は該当箇所の追加判定を行いましたが全文の意味査読は未実施です。")
for n in ("LICENSE-DATA.md","README.md"):
    f=out/n;f.write_text(f.read_text(encoding="utf-8")+"\n追補版：第222回国会の部分収録1法案と独自編集の監査・利用実例。追加の独自編集データはCC BY 4.0、コードはMIT、公式資料・外部データの原本は配布しない。固定版のファイル別監査と依存ライブラリ観測は review/closure/index.html。追加ファイルのSHA-256は現版manifestに記録。\n",encoding="utf-8")
cat=json.loads((out/"api/v1/catalog.json").read_bytes());cat["edition"]=m["edition"];cat["reviewedAppend"]["publicationAuthorized"]=True;cat["reviewedAppend"]["status"]="public-projection";cat["closureAudit"]={"path":"review/closure/index.html","licenseInventory":"review/closure/distribution-license-inventory.csv","taxResidualAttribution":"review/closure/tax-residual-attribution.json","scope":"fixed-base audit plus public partial-session append"}
dump(out/"api/v1/catalog.json",cat)
m["closureAudit"]={"baseManifestSha256":lic["manifestSha256"],"fixedBaseInventoryRows":lic["inventoryRows"],"taxResidualsExplained":tax["allResidualsExplained"],"literalTaxReplayExact":False,"operationAuditStatus":enum["status"],"documentURLsRetrieved":sources["retrieved"],"documentURLsAttempted":sources["distinctURLs"],"humanTesting":"not-measured"}
# Every old URI, and the old reference graph, remain byte-identical.
for n,v in old["files"].items():
    if n.startswith("id/") or n=="reference-graph.nt":assert sha((out/n).read_bytes())==v["sha256"],n
for n in ("bills.csv","bill_links.csv","core.nt","law-amendment-linked.ttl","law-amendment-linked.jsonld","changes.csv","sources.csv","links.csv","readable-changes.csv","reference-graph.nt"):
    assert (out/n).read_bytes()==(candidate/n).read_bytes(),n
# Check all changed/new HTML's local link destinations.
for f in out.rglob("*.html"):
    rel=f.relative_to(out).as_posix()
    if rel in old["files"] and sha(f.read_bytes())==old["files"][rel]["sha256"]:continue
    for e in BeautifulSoup(f.read_bytes(),"html.parser").select("a[href],link[href],script[src],form[action]"):
        u=urlsplit(e.get("href",e.get("src",e.get("action",""))))
        if u.scheme or u.netloc or not u.path:continue
        target=(f.parent/unquote(u.path)).resolve()
        assert target.is_relative_to(out.resolve()),(rel,u.path)
        if target.is_dir():target=target/"index.html"
        assert target.is_file(),(rel,u.path)
m=pack(out,m)
subprocess.run([sys.executable,"-B",str(out/"verify_release.py")],check=True)
print("PROMOTION_PACKAGE "+json.dumps({"edition":m["edition"],"counts":m["counts"],"files":len(m["files"]),"manifestSha256":sha((out/"publication-manifest.json").read_bytes()),"zipSha256":sha((out/"LawLOD_PUBLIC.zip").read_bytes()),"closure":m["closureAudit"]},ensure_ascii=False),flush=True)
