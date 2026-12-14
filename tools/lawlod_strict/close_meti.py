#!/usr/bin/env python3
"""Close residual source verification using the original METI page's public archival copies.
Preserve the original audit and all legal data. Never publish source HTML or full text."""
import hashlib,html,json,re,shutil,sys,urllib.request,unicodedata
from pathlib import Path
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert
base=Path("lawlod");out=Path(sys.argv[1])
old=verify(base)
PIN="9afb7c547325d2fce2cef59997d23b64a53525ff31461aa3a5414125a134fbf0"
assert sha((base/"publication-manifest.json").read_bytes())==PIN
receipt=json.loads(Path("lawlod-review/meti-final-receipt-2026-12-15.json").read_bytes())
assert receipt["archivedOriginalContentVerified"] and not receipt["directOriginalVerified"]
assert receipt["basePublicManifestSha256"]==PIN
proof=[r for r in receipt["observations"] if r.get("japaneseConferenceContentVerified")]
assert {r["label"] for r in proof}=={"warp-public-frame","wayback-snapshot"}
def extract(r):
    with urllib.request.urlopen(urllib.request.Request(r["finalURL"],headers={"User-Agent":"LawLOD provenance verification/1.0","Accept-Encoding":"identity"}),timeout=40) as res:
        b=res.read(3000001);assert res.status==200 and len(b)<3000001
        assert res.geturl()==r["finalURL"]
    soup=BeautifulSoup(b,"html.parser")
    for tag in soup(["script","style","noscript"]):tag.decompose()
    text=re.sub(r"\s+","",soup.get_text(" ",strip=True))
    assert all(m in text for m in r["markers"])
    text=unicodedata.normalize("NFKC",text)
    # Select the substantive transcript, not web-archive navigation/footer.
    start=text.index("初めに私から1点申し上げます。")
    end_phrase="時期が来たらお話をさせていただきたいと思います。"
    end=text.index(end_phrase,start)+len(end_phrase)
    body=text[start:end]
    assert len(body)>1000 and "ガソリンスタンドへの支援" in body
    return body,{"label":r["label"],"url":r["finalURL"],"status":200,"responseBytes":len(b),"responseSha256":sha(b),"normalizedTranscriptSha256":sha(body.encode()),"normalizedTranscriptCharacters":len(body)}
a,ar=extract(proof[0]);b,br=extract(proof[1])
assert a==b,("archived transcript mismatch",ar,br)
receipt["crossArchiveTranscriptComparison"]={"status":"identical","scope":"opening statement through last answer, whitespace removed and NFKC normalized; archive wrappers excluded","observations":[ar,br]}
receipt["disposition"]="original-source-content-confirmed-via-two-public-archives; live-origin-HTTP-403-remains"
receipt["causalCertification"]="not-certified"
receipt["independentHumanReview"]=False
old_review=json.loads((base/"review/source-audit-2026-12-15/source-review.json").read_bytes())
summary=old_review["summary"]
assert summary["distinctRegisteredURLs"]==25 and summary["registeredURLsRetrieved"]==24
missing=[x for x in old_review["rows"] if x["sourceId"]=="C6-meti-20251107"]
assert len(missing)==1 and missing[0]["registeredSourceURL"]==receipt["originalURL"]
receipt["linkURI"]=missing[0]["linkURI"]
receipt["residualSourceCoverage"]={"registeredSourceIdentities":25,"directOriginRetrieved":24,"archivedOriginalRetrieved":1,"sourceIdentitiesRetrievedViaOriginOrArchive":25,"assessedReasonLinks":213,"fullOriginalDocumentSemanticReviewAll":False}
assert not out.exists()
shutil.copytree(base,out)
p=out/"review/source-audit-2026-12-15"
dump(p/"meti-final-receipt.json",receipt)
warp=next(x for x in receipt["observations"] if x["label"]=="warp-latest")
way=next(x for x in proof if x["label"]=="wayback-snapshot")
warplink=html.escape(warp["finalURL"],quote=True);waylink=html.escape(way["finalURL"],quote=True)
fragment='<section><h2>最終追補：登録原資料25種類の取得確認</h2><p>原提供元から24種類を取得し、経済産業省の2025年11月7日会見については国立国会図書館WARPとInternet Archiveに保存された元の日本語ページを取得。両保存版で16条件を確認し、冒頭発言から最後の回答までの正規化本文も完全一致しました。登録原資料25種類すべてについて原資料内容を確認できています。経産省の現行サーバーへの直接取得は403のため、直接取得24/25と保存原本による補完1/25を区別します。</p><p><a href="'+warplink+'" rel="noreferrer">国立国会図書館インターネット資料収集保存事業（WARP）</a> ／ <a href="'+waylink+'" rel="noreferrer">Internet Archiveの保存版</a> ／ <a href="meti-final-receipt.json">取得・照合記録（JSON）</a></p><p>会見は補助金拡充の実施目的を説明する資料です。廃止日固有の選択理由、全原資料の全文意味査読、独立人間査読は認定しません。</p></section>'
insert(p/"index.html",fragment)
insert(out/"quality.html",'<section><h2>残存原資料の取得確認（最終追補）</h2><p>原URL直接取得24/25、経産省会見の保存原本取得1/25。二つのアーカイブ間で会見本文を照合し、原資料の取得対象25種類を確認しました。<a href="review/source-audit-2026-12-15/index.html">取得・判定範囲</a>。</p></section>')
m=json.loads((out/"publication-manifest.json").read_bytes())
m["previousManifestSha256"]=PIN;m["edition"]="R6.11-public-projection-4-research-ui-4"
m["finalSourceVerification"]=dict(receipt["residualSourceCoverage"],directMETIOriginHTTPStatus=403,crossArchiveTranscriptIdentical=True,receipt="review/source-audit-2026-12-15/meti-final-receipt.json")
cat=json.loads((out/"api/v1/catalog.json").read_bytes());cat["edition"]=m["edition"];cat["finalSourceVerification"]=m["finalSourceVerification"];dump(out/"api/v1/catalog.json",cat)
allowed={"quality.html","review/source-audit-2026-12-15/index.html","api/v1/catalog.json"}
for n,v in old["files"].items():
    if n not in allowed:assert sha((out/n).read_bytes())==v["sha256"],n
assert m["counts"]==old["counts"]
m=pack(out,m)
assert set(m["files"])-set(old["files"])=={"review/source-audit-2026-12-15/meti-final-receipt.json"}
print("METI_FINAL_PACKAGE "+json.dumps({"edition":m["edition"],"files":len(m["files"]),"manifestSha256":sha((out/"publication-manifest.json").read_bytes()),"zipSha256":sha((out/"LawLOD_PUBLIC.zip").read_bytes()),"coverage":m["finalSourceVerification"],"comparison":receipt["crossArchiveTranscriptComparison"]},ensure_ascii=False),flush=True)
