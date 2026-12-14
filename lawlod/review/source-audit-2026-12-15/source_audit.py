#!/usr/bin/env python3
"""Evidence-bound follow-up of all 35 non-full-speech reason links.
No raw source text or source images are emitted. Source status, exact
speech identity, prior semantic judgments and new manual judgments are
separate fields. HTTP failure is never converted to an HTTP success."""
import csv,hashlib,json,re,sys,urllib.request,urllib.error,urllib.parse
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import fitz

BASE=Path(sys.argv[1]);OUT=Path(sys.argv[2]);OUT.mkdir(parents=True,exist_ok=False)
PIN="5869fe4196f3c30d30f6d9e84deba7beb122d682ac0f54b3ee097e9e3c9595c0"
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def js(p):return json.loads(p.read_bytes())
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
def norm(s):return re.sub(r"\s+","",s)
assert sha((BASE/"publication-manifest.json").read_bytes())==PIN
r=BASE/"review"
coverage=read(r/"semantic-review-coverage-2026-12-14.csv")
old=[x for x in coverage if x["reviewStatus"]=="full-speech-AI-semantic-review"]
pending=[x for x in coverage if x["reviewStatus"]!="full-speech-AI-semantic-review"]
assert len(coverage)==213 and len(old)==178 and len(pending)==35
assert len({(x["changeId"],x["sourceId"]) for x in coverage})==213
doc=js(r/"closure/document-followup-2026-12-14.json")["rows"]
display=js(r/"source-display-followup-2026-12-14.json")["records"]
manual={x["linkURI"]:x for x in doc+display}
assert len(doc)==28 and len(display)==7 and set(manual)=={x["linkURI"] for x in pending}
full=[x for i in range(1,4) for x in read(r/f"full-speech-semantic-review-2026-12-14-part{i}.csv")]
assert len(full)==178
historic={x["sourceId"]:x for x in js(r/"historical-law-api-review-2026-12-14.json")["records"]}
def get(u):
    url=urllib.parse.urldefrag(u)[0]
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"LawLOD public provenance audit/1.0","Accept-Encoding":"identity"})
        with urllib.request.urlopen(req,timeout=18) as f:
            b=f.read(30000001)
            if len(b)>30000000:raise ValueError("too large")
            return b,{"url":url,"status":f.status,"finalURL":f.geturl(),"bytes":len(b),"sha256":sha(b),"mediaType":f.headers.get("Content-Type","")}
    except urllib.error.HTTPError as e:return None,{"url":url,"status":e.code}
    except Exception as e:return None,{"url":url,"status":type(e).__name__}
def textof(b):
    if b.startswith(b"%PDF"):
        with fitz.open(stream=b,filetype="pdf") as d:return "\n".join(p.get_text() for p in d),len(d)
    return BeautifulSoup(b,"html.parser").get_text(" ",strip=True),None
AGREE="https://storage2.jimin.jp/pdf/news/information/211748.pdf"
METI_ALT="https://www.enecho.meti.go.jp/about/special/johoteikyo/zanteizeiritsu.html"
METI_4="https://www.meti.go.jp/speeches/kaiken/2025/20251104001.html"
METI_7="https://www.meti.go.jp/speeches/kaiken/2025/20251107001.html"
METI_PDF="https://www.hkd.meti.go.jp/hokno/20251204/data01.pdf"
NDL_ALT="https://www.shugiin.go.jp/Internet/itdb_kaigiroku.nsf/html/kaigiroku/001821920251107002.htm"
urls=sorted({urllib.parse.urldefrag(x["sourceURL"])[0] for x in pending}|{AGREE,METI_ALT,METI_4,METI_PDF,NDL_ALT}|{x["apiURL"] for x in historic.values()})
def document(u):
    b,info=get(u)
    if b:
        try:
            if "api/2/law_data/" in u:
                d=json.loads(b)
                info["revisionId"]=d.get("revision_info",{}).get("law_revision_id")
                info["bodyAvailable"]=bool(d.get("law_full_text"))
            else:
                t,pages=textof(b)
                info["extractedCharacters"]=len(t)
                info["normalizedTextSha256"]=sha(norm(t).encode())
                if pages is not None:info["pages"]=pages
                if u==AGREE:
                    info["agreementMarkersPresent"]=all(k in norm(t) for k in ["地方財政","安定財源","令和７年","廃止"])
                if u==METI_PDF or u==METI_ALT or u==METI_7:
                    info["transitionMarkersPresent"]=all(k in norm(t) for k in ["流通","混乱","補助金","暫定税率"])
        except Exception as e:info["extractionError"]=type(e).__name__
    return info
with ThreadPoolExecutor(max_workers=6) as ex:observations={x["url"]:x for x in ex.map(document,urls)}
def speechid(u):
    m=re.fullmatch(r"https://kokkai\.ndl\.go\.jp/(?:simple/)?txt/([A-Za-z0-9]+)/(\d+)",u)
    assert m,u
    return m[1]+"_"+m[2].zfill(3)
speechids=sorted({speechid(u) for x in doc for u in x["alternateSpeechURLs"]})
def speech(sid):
    url="https://kokkai.ndl.go.jp/api/speech?"+urllib.parse.urlencode({"speechID":sid,"recordPacking":"json"})
    b,info=get(url);info["speechID"]=sid;info["exactSpeechRetrieved"]=False
    if b:
        try:
            d=json.loads(b);records=d["speechRecord"]
            found=[v for v in records if v["speechID"]==sid]
            assert len(found)==1
            x=found[0];t=x["speech"];assert isinstance(t,str) and len(t)>20
            info.update(exactSpeechRetrieved=True,speaker=x["speaker"],speechDate=x["date"],textSha256=sha(t.encode()),normalizedTextSha256=sha(norm(t).encode()),strippedTextSha256=sha(t.strip().encode()),characters=len(t))
        except Exception as e:info["extractionError"]=type(e).__name__
    return info
with ThreadPoolExecutor(max_workers=4) as ex:speeches={x["speechID"]:x for x in ex.map(speech,speechids)}
# Explicit manual follow-up from the actual published pages (not automated semantic inference).
# Full speech 250/315/318 read from the NDL meeting text; exact hashes are measured above.
# Full agreement page images inspected, including signature page.
overrides={
    ("216-shu-6-payment","216-political-reason"):("package-explanation","250番発言は、透明性向上と会期内成立を修正案全体の目的とし、渡し切り禁止規定の削除を列挙する。","この発言だけでは別法による重複解消という具体的因果を説明していない。禁止そのものの撤廃と解釈しない。"),
    ("added-218-衆法-1-4","A3-fuel-agreement-report"):("context-only","党報告の本文とリンク先の署名入り六党合意書第4項を確認。財源の三方針を附則に盛り込む合意で、地方財政措置、暫定的な財源対応も明記。","期限の個別選択理由や原案の即時全額補填規定を削除した固有理由は認定しない。別の一次資料での補強であり、元報告の発言者と合意書の主体を同一視しない。"),
}
viewed={"C4-nta-pension":"公式HTML本文を直接表示し改正概要1(2)を確認",
        "C6-nta-pension-qa-20250530":"公式31頁PDFを表示しPDF第5頁の紙面3頁を画像で確認",
        "A3-politics-agreement-0531":"公式署名入り合意書の全1頁を画像確認",
        "C6-meti-20251107":"公式検索収録の関連冒頭発言を確認。直接ページ表示は失敗",
        "A3-fuel-agreement-report":"党報告本文を直接表示。リンクされた署名入り合意書の全3頁を画像で確認"}
new=[]
for x in pending:
    v=manual[x["linkURI"]];k=(x["changeId"],x["sourceId"])
    assert v["changeId"]==k[0] and v["sourceId"]==k[1]
    obs=observations[urllib.parse.urldefrag(x["sourceURL"])[0]]
    alts=[]
    for u in v.get("alternateSpeechURLs",[]):
        sid=speechid(u);o=speeches[sid]
        prior=[z for z in full if z["speechID"]==sid and z["changeId"]==k[0]]
        hashes={o.get(h) for h in ("textSha256","normalizedTextSha256","strippedTextSha256")}-{None}
        alts.append({"speechURL":u,"speechID":sid,"exactSpeechRetrieved":o["exactSpeechRetrieved"],"textSha256":o.get("textSha256"),"sameChangePriorFullReview":[{"sourceId":z["sourceId"],"assessment":z["assessment"],"priorHash":z["textSha256"],"hashMatches":z["textSha256"] in hashes} for z in prior]})
    ass,find,lim=overrides.get(k,(v["assessment"],v["finding"],v["limit"]))
    row={"linkURI":x["linkURI"],"changeId":k[0],"sourceId":k[1],"registeredSourceURL":x["sourceURL"],"registeredURLObservation":obs,"previousAssessment":x["assessment"],"currentAssessment":ass,"finding":find,"limit":lim,"locator":v["locator"],"exactSpeechAlternatives":alts,"causalCertification":"not-certified","independentHumanReview":False,"wholeRegisteredDocumentSemanticReview":False}
    if k[1] in viewed:row["displayReview"]=viewed[k[1]]
    if alts:row["reviewScope"]="specific relevant complete speech where retrieved; prior source-specific judgment retained except explicit correction; not the whole meeting"
    else:row["reviewScope"]="specific relevant document section; not every unrelated section"
    if k[1]=="A3-politics-agreement-0531":row["wholeRegisteredDocumentSemanticReview"]=True
    if k[1]=="A3-fuel-agreement-report":row["additionalPrimarySource"]={"url":AGREE,"locator":"全3頁、第4項と署名欄","wholeAgreementImageReview":True,"retrieval":observations[AGREE]}
    if k[1]=="C6-meti-20251107":row["additionalPrimarySource"]={"url":METI_PDF,"locator":"12頁（PDF第13頁）","retrieval":observations[METI_PDF],"notSameDocument":True,"claim":"段階的補助金拡充と流通混乱防止という実施目的。日付選択の固有理由は別。"}
    if k[1] in historic:
        h=historic[k[1]];o=observations[h["apiURL"]]
        row["historicalVersion"]={"priorVerifiedReceipt":h,"freshAPIObservation":o,"sameRevision":o.get("revisionId")==h["requestedRevision"],"sameResponseSha256":o.get("sha256")==h["responseSha256"]}
        row["limit"]="版ID・該当条文の取得済み記録と今回のAPI観測。既存罰則の比較であり、新設罰則の採択理由ではない。"
    new.append(row)
assert len(new)==35 and len({x["linkURI"] for x in new})==35 and all(x["currentAssessment"]!="not-reviewed" for x in new)
summary={"baseManifestSha256":PIN,"reasonLinks":213,"unchangedPriorFullSpeechLinks":178,"supplementalAssessedLinks":len(new),"all213HaveAssessment":True,"supplementalLinksWithExactSpeechAlternatives":sum(bool(x["exactSpeechAlternatives"]) for x in new),"supplementalLinksAllAlternateSpeechesRetrieved":sum(bool(x["exactSpeechAlternatives"]) and all(y["exactSpeechRetrieved"] for y in x["exactSpeechAlternatives"]) for x in new),"distinctAlternateSpeeches":len(speeches),"retrievedExactAlternateSpeeches":sum(x["exactSpeechRetrieved"] for x in speeches.values()),"distinctRegisteredURLs":len({urllib.parse.urldefrag(x["sourceURL"])[0] for x in pending}),"registeredURLsRetrieved":sum(observations[u]["status"]==200 for u in {urllib.parse.urldefrag(x["sourceURL"])[0] for x in pending}),"signedAgreementImagePagesReviewed":3,"signedAgreementDirectHTTPStatus":observations[AGREE]["status"],"originalDocumentsNotAllFullSemanticReview":True,"independentHumanReview":False,"causalCertification":False}
dump(OUT/"source-review.json",{"summary":summary,"rows":new,"additionalSourceObservations":observations,"exactSpeechObservations":speeches})
fields=["linkURI","changeId","sourceId","registeredSourceURL","currentAssessment","finding","limit","locator","reviewScope"]
with (OUT/"source-review.csv").open("w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(new)
print("STRICT_SOURCE_RESULT "+json.dumps(summary,ensure_ascii=False),flush=True)
print("SOURCE_FAILURES "+json.dumps([{"url":o["url"],"status":o["status"]} for o in observations.values() if o["status"]!=200],ensure_ascii=False),flush=True)
print("SPEECH_FAILURES "+json.dumps([{"id":s["speechID"],"status":s["status"],"error":s.get("extractionError")} for s in speeches.values() if not s["exactSpeechRetrieved"]],ensure_ascii=False),flush=True)
