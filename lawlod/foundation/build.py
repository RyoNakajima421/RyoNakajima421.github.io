#!/usr/bin/env python3
"""Final public foundation projection, using verified existing edition + fresh observations.
Preserve pinned historical tables, RDF, source-review receipts and stable identifiers.
Current layer explicitly supersedes historical assessments for reuse."""
import csv,hashlib,html,json,re,shutil,sys,urllib.parse
from collections import Counter,defaultdict
from pathlib import Path
from rdflib import Graph,URIRef,Literal,Namespace
from rdflib.namespace import RDF,RDFS,XSD,DCTERMS
from pyshacl import validate
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert
base=Path("lawlod");out=Path(sys.argv[1]);obs=Path(sys.argv[2])
old=verify(base)
PIN="2428a49f1f3f00921e71bf3dadb2be66bd69d6e448db612b9bb8f39ecd14b894"
assert sha((base/"publication-manifest.json").read_bytes())==PIN
assert not out.exists()
shutil.copytree(base,out)
p=out/"foundation";p.mkdir()
S=json.loads((obs/"source-observations.json").read_bytes())
N=Namespace("https://ryonakajima421.github.io/lawlod/foundation/#")
BASE="https://ryonakajima421.github.io/lawlod/"
ED="R6.11-public-projection-5-foundation"
def rows(name):
    with (base/name).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def writecsv(name,rr):
    assert rr
    with (p/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator="\n");w.writeheader();w.writerows(rr)
def h(s):return html.escape(str(s),quote=True)
def tidy(s):return s.replace("C独立査読","C段階のAI支援照合").replace("独立査読：","AI支援照合：")
def link(u,label):return '<a href="'+h(u)+'" rel="noreferrer">'+h(label)+'</a>'
def table(headers,rr):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+h(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+x+'</td>' for x in row)+'</tr>' for row in rr)+'</tbody></table></div>'
def page(name,body,js="",csp=""):
    return '<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="'+h("default-src 'none'; style-src 'self'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'")+'"><title>'+h(name)+' | LawLOD</title><link rel="stylesheet" href="../ui-candidate.css"><link rel="stylesheet" href="foundation.css"></head><body><a class="skip" href="#main">本文へ移動</a><header><div><a class="brand" href="../index.html">LawLOD</a><nav><a href="index.html">法令から探す</a><a href="query.html">SPARQL</a><a href="../explorer.html">変更を探す</a><a href="../quality.html">品質</a></nav></div></header><main id="main"><h1>'+h(name)+'</h1>'+body+'</main><footer><a href="../LICENSE-DATA.md">ライセンス</a> ／ <a href="../publication-manifest.json">配布版</a></footer>'+('<script type="module" src="'+h(js)+'"></script>' if js else '')+'</body></html>\n'
def put(name,s):(p/name).write_text(s,encoding="utf-8")
C={r["changeId"]:r for r in rows("changes.csv")}
R={r["changeId"]:r for r in rows("readable-changes.csv")}
B={r["billId"]:r for r in rows("bills.csv")}
assert len(C)==len(R)==95 and len(B)==257
op=rows("research-v4/operation-map.csv")
sel={r["changeId"]:r for r in rows("research-v4/selection.csv")}
bl=rows("bill_links.csv")
amend={r["billId"]:r["sourceURL"].split("/law/")[-1].split("/")[0].split("?")[0] for r in bl if r["role"]=="egovUrl"}
links={(r["changeId"],r["sourceId"]):r for r in rows("links.csv") if r["role"]=="reason"}
assert len(links)==213
full=rows("review/semantic-review-coverage-2026-12-14.csv")
sup=rows("review/source-audit-2026-12-15/source-review.csv")
assert len(full)==213 and len(sup)==35
supp={r["linkURI"]:r for r in sup}; A=[]
G=Graph()
def add(s,pred,val,uri=False):
    if val!="":G.add((s,N[pred],URIRef(val) if uri else Literal(val)))
def uri(x):return URIRef(x)
for r in full:
    k=(r["changeId"],r["sourceId"]);l=links[k]
    q=supp.get(r["linkURI"])
    assessment=q["currentAssessment"] if q else r["assessment"]
    assert assessment not in ("not-reviewed","not-reviewed-at-link-level",""),r
    finding=q["finding"] if q else r["finding"]
    limit=q["limit"] if q else r["limit"]
    basis=q["reviewScope"] if q else r["reviewStatus"]
    locator=q.get("locator","") if q else ""
    receipt=""
    if r["sourceId"]=="C6-meti-20251107":
        receipt=BASE+"review/source-audit-2026-12-15/meti-final-receipt.json"
        basis+="; two preserved original copies verified; origin blocked"
    a={"assessmentURI":str(N["assessment-"+sha(r["linkURI"].encode())[:24]]),"priorLinkURI":r["linkURI"],"changeId":k[0],"changeURI":l["changeURI"],"sourceId":k[1],"sourceURI":l["sourceURI"],"sourceURL":q["registeredSourceURL"] if q else r["sourceURL"],"assessment":assessment,"finding":tidy(finding),"limit":tidy(limit),"reviewBasis":basis,"locator":locator,"receipt":receipt,"recordScope":(C[k[0]]["evidenceScope"] or "not-recorded"),"independentHumanReview":"false","causalCertification":"not-certified"}
    A.append(a);u=uri(a["assessmentURI"])
    G.add((u,RDF.type,N.CurrentReasonAssessment))
    for key,value in a.items():
        if key!="assessmentURI":add(u,key,value,key in {"changeURI","sourceURI","sourceURL","priorLinkURI","receipt"})
    G.add((u,DCTERMS.source,uri(a["sourceURL"])))
assert len(A)==213 and len({(x["changeId"],x["sourceId"]) for x in A})==213
writecsv("current-reason-assessments.csv",A)
ac=defaultdict(list)
for a in A:ac[a["changeId"]].append(a)
def ops(cid):return [x for x in op if cid in x["selectedRecordIds"].split("|")]
def evidence(cid):
    z=ops(cid);b=C[cid]["billId"]
    return sorted({x["sourceFinal"] for x in z if x["sourceFinal"]}|{x["sourceURL"] for x in bl if x["billId"]==b and x["role"] in ("egovUrl","progressUrl")})
ob=defaultdict(list)
for x in S["articleObservations"]:ob[x["changeId"]].append(x)
bridge=[];matrix=[];index={}
for cid,c in C.items():
    r=R[cid];bid=c["billId"];aid=amend.get(bid,"");rr=ob[cid]
    # Always retain the original legal locator. It identifies the amendment
    # document, not necessarily the consolidated statute or an amended article.
    ev=evidence(cid)
    if not rr:
        rr=[{"targetLawId":"","article":"","paragraph":"","relation":"amendment-document-locator","mappingStatus":"not-verified-consolidated-clause","revisionBefore":"","revisionAfter":"","effectiveDate":"","evidenceURLs":ev,"limit":"改正法本文・附則等の既存位置情報。被改正法の条項への一対一対応は未確認。"}]
    for i,x in enumerate(rr):
        target=x.get("targetLawId","");art=x.get("article","");par=x.get("paragraph","")
        key=target+"/"+art if target and art else ""
        status=x["mappingStatus"]
        z={"bridgeURI":str(N["bridge-"+sha((cid+"|"+str(i)).encode())[:24]]),"changeURI":c["changeURI"],"changeId":cid,"billId":bid,"amendingLawId":aid,"targetLawId":target,"article":art,"paragraph":par,"articleKey":key,"revisionBefore":x.get("revisionBefore",""),"revisionAfter":x.get("revisionAfter",""),"effectiveDate":x.get("effectiveDate",""),"mappingStatus":status,"relation":x["relation"],"amendmentDocumentLocator":r["article"],"evidenceURLs":"|".join(sorted(set(ev+x.get("evidenceURLs",[])))),"beforeClauseSha256":x.get("beforeClauseSha256",""),"afterClauseSha256":x.get("afterClauseSha256",""),"limit":x["limit"]}
        bridge.append(z);u=uri(z["bridgeURI"]);G.add((u,RDF.type,N.ArticleBridge))
        for k,v in z.items():
            if k=="bridgeURI":continue
            if k=="evidenceURLs":
                for e in v.split("|"):
                    if e:G.add((u,DCTERMS.source,uri(e)))
            else:add(u,k,v,k=="changeURI")
        if key:index.setdefault(key,[]).append(z)
    oo=ops(cid);matrix.append({"changeId":cid,"changeURI":c["changeURI"],"billId":bid,"amendingLawId":aid,"amendmentDocumentLocator":r["article"],"mappingRows":len(rr),"verifiedVersionRows":sum(x["mappingStatus"] in ("version-clause-difference-confirmed","referenced-clause-version-difference-confirmed") for x in rr),"mappingStatus":"|".join(sorted({x["mappingStatus"] for x in rr})),"operationIDs":"|".join(x["operationId"] for x in oo),"selectionCriterion":sel[cid]["primaryCriterion"],"selectionScope":sel[cid]["assessmentScope"],"reasonLinkCount":len(ac[cid]),"humanConfirmation":"未実施・本人記入用","evidenceURLs":"|".join(ev)})
assert {b["changeId"] for b in bridge}==set(C)
writecsv("article-bridge.csv",bridge);writecsv("all-95-mapping-status.csv",matrix)
# Reusable per-clause machine index. Include actual current assessment rows with
# each hit; clients need no website navigation or joining on titles.
dump(p/"article-index.json",{"edition":ED,"keyFormat":"targetLawId/article; e-Gov Article Num (e.g. 41_16_2)","entries":{k:[dict(x,title=R[x["changeId"]]["title"],reasons=ac[x["changeId"]]) for x in v] for k,v in sorted(index.items())}})
for cid,r in R.items():
    u=uri(C[cid]["changeURI"])
    G.add((u,RDF.type,N.SelectedChange))
    for k,v in {"changeId":cid,"title":r["title"],"recordScope":(C[cid]["evidenceScope"] or "not-recorded"),"amendmentDocumentLocator":r["article"],"reasonLimit":tidy(r["reasonLimit"]),"billId":C[cid]["billId"],"selectionCriterion":sel[cid]["primaryCriterion"]}.items():add(u,k,v)
# Explicit source-derived reference and version linkage, not equivalence to an
# amended paragraph or an assertion that old examination answers remain valid.
ext=S["external"];u=N["exam-civil-819"]
G.add((u,RDF.type,N.ExamLegalReference))
for k,v in {"examItem":ext["item"],"examTF":ext["tfQuestion"],"examStatement":ext["statement"],"sourceWork":ext["sourceURL"],"articleKey":"129AC0000000089/819","relation":"exam-topic-to-explicitly-referenced-amended-clause","changeURI":C["added-213-閣法-47-2"]["changeURI"],"license":ext["license"],"officialReference":ext["officialReference"]["url"],"answerRegraded":"false"}.items():add(u,k,v,k in {"examItem","examTF","examStatement","sourceWork","changeURI","license","officialReference"})
# Retain earlier 17/32 (record scope) and 5/24 (source assessment) as
# different estimands. Reproduce both from their own inputs.
legacy=json.loads((base/"reuse-study/analysis.json").read_bytes())["counts"]
latest=json.loads((base/"review/study/results.json").read_bytes())
assert legacy["sharedGroups"]==32 and legacy["mixedScopeGroups"]==17
assert latest["sharedSpeeches"]==24 and latest["mixedSharedSpeeches"]==5
legacyG=Graph().parse(base/"law-amendment-linked.ttl")+Graph().parse(base/"reuse-study/source-group-mapping.nt",format="nt")
legacy_rows=list(legacyG.query((base/"reuse-study/group-query.rq").read_text()))
lg=defaultdict(set)
for ch,group,scope in legacy_rows:lg[str(group)].add((str(ch),str(scope)))
shared=[v for v in lg.values() if len({a for a,b in v})>=2]
assert len(shared)==32 and sum(len({b for a,b in v})>=2 for v in shared)==17
# Use the verified speech rows, never classify a whole speech from record scope.
sr=Graph().parse(base/"review/study/speech-assessments.nt",format="nt")
RV=Namespace(BASE+"review/index.html#")
preds=Counter(str(b) for a,b,c in sr)
# Current study query uses official speech IDs; extract actual named predicates.
for pp in [RV.speechId,RV.speechID,RV.speech, RV.officialSpeechID]:
    if any(sr.triples((None,pp,None))):speech_pred=pp;break
else:speech_pred=None
if speech_pred:
    for a,b,c in sr.triples((None,speech_pred,None)):
        if (a,RDF.type,RV.SourceSpecificAssessment) not in sr:continue
        oldlink=str(a);new=next((x for x in A if x["priorLinkURI"]==oldlink),None)
        if new:add(uri(new["assessmentURI"]),"speechID",str(c))
# Current data may also derive exact speech identity from the pinned source table,
# limited to the historical 178 full-speech-reviewed links.
source={x["sourceId"]:x for x in rows("reason-sources.csv")}
for a in A:
    if "full-speech" in a["reviewBasis"]:
        sid=source[a["sourceId"]].get("confirmedSpeechID","")
        if sid:add(uri(a["assessmentURI"]),"speechID",sid)
# SPARQL queries: reverse lookup, source-vs-record, multi-source corroboration,
# unconfirmed scope, and actual external semantic link.
prefix="PREFIX f: <"+str(N)+">\n"
queries={
"reverse":prefix+'''SELECT ?law ?article ?paragraph ?title ?status ?relation ?before ?after ?assessment ?source WHERE {
 ?b a f:ArticleBridge ; f:targetLawId ?law ; f:article ?article ; f:changeURI ?c ; f:mappingStatus ?status ; f:relation ?relation .
 ?c f:title ?title . OPTIONAL { ?b f:paragraph ?paragraph } OPTIONAL { ?b f:revisionBefore ?before } OPTIONAL { ?b f:revisionAfter ?after }
 ?a a f:CurrentReasonAssessment ; f:changeURI ?c ; f:assessment ?assessment ; f:sourceURL ?source .
} ORDER BY ?law ?article ?title ?source''',
"mixed-source":prefix+'''SELECT ?speech (COUNT(DISTINCT ?c) AS ?changes) (COUNT(DISTINCT ?assessment) AS ?scopes)
WHERE { ?a a f:CurrentReasonAssessment ; f:speechID ?speech ; f:changeURI ?c ; f:assessment ?assessment }
GROUP BY ?speech HAVING (COUNT(DISTINCT ?c) > 1 && COUNT(DISTINCT ?assessment) > 1) ORDER BY ?speech''',
"source-scope":prefix+'''SELECT ?scope ?assessment (COUNT(?a) AS ?links) WHERE {
?a a f:CurrentReasonAssessment ; f:recordScope ?scope ; f:assessment ?assessment .
} GROUP BY ?scope ?assessment ORDER BY ?scope ?assessment''',
"multiple-reasons":prefix+'''SELECT ?title (COUNT(DISTINCT ?source) AS ?sources) WHERE {
 ?a a f:CurrentReasonAssessment ; f:changeURI ?c ; f:assessment "individual-explanation" ; f:sourceURI ?source .
 ?c f:title ?title .
} GROUP BY ?title HAVING(COUNT(DISTINCT ?source)>1) ORDER BY DESC(?sources) ?title''',
"external":prefix+'''SELECT ?exam ?statement ?title ?relation ?before ?after ?source WHERE {
 ?j a f:ExamLegalReference ; f:examItem ?exam ; f:examStatement ?statement ; f:articleKey ?key ; f:changeURI ?c .
 ?b a f:ArticleBridge ; f:articleKey ?key ; f:changeURI ?c ; f:relation ?relation ; f:revisionBefore ?before ; f:revisionAfter ?after .
 ?c f:title ?title .
 ?a a f:CurrentReasonAssessment ; f:changeURI ?c ; f:sourceURL ?source .
} ORDER BY ?source''',
"unknown":prefix+'''SELECT ?title ?source ?assessment ?limit WHERE {
 ?a a f:CurrentReasonAssessment ; f:changeURI ?c ; f:assessment ?assessment ; f:sourceURL ?source ; f:limit ?limit .
 ?c f:title ?title .
 FILTER(?assessment IN ("context-only","description-only","package-explanation"))
} ORDER BY ?title ?source'''
}
qr={}
for k,q in queries.items():
    put(k+".rq",q+"\n");rr=G.query(q);qr[k]={"columns":[str(x) for x in rr.vars],"rows":[[str(x) if x is not None else "" for x in r] for r in rr]}
assert qr["reverse"]["rows"] and qr["external"]["rows"] and qr["source-scope"]["rows"]
# If a historical full-speech link maps to a new alternative citation, preserve
# the fixed study independently rather than forcing the new query to 5.
assert len(qr["mixed-source"]["rows"])>0
put("external-real-input.rq",ext["realExternalJoinQuery"]+"\n")
dump(p/"query-results.json",qr)
G.serialize(p/"foundation.ttl",format="turtle")
G.serialize(p/"foundation.jsonld",format="json-ld")
assert set(Graph().parse(p/"foundation.ttl"))==set(G)
assert set(Graph().parse(p/"foundation.jsonld",format="json-ld"))==set(G)
# Basic shape constraints for the actual public graph; additional conditional
# validation below handles verified/candidate status and temporal edges.
SH=Namespace("http://www.w3.org/ns/shacl#")
shapes=Graph()
for typ,props in {
"CurrentReasonAssessment":{"changeURI":"iri","sourceURI":"iri","sourceURL":"iri","assessment":"literal","finding":"literal","limit":"literal","reviewBasis":"literal","causalCertification":"literal"},
"ArticleBridge":{"changeURI":"iri","billId":"literal","amendingLawId":"literal","relation":"literal","mappingStatus":"literal","amendmentDocumentLocator":"literal"},
"SelectedChange":{"changeId":"literal","title":"literal","recordScope":"literal"},
"ExamLegalReference":{"examItem":"iri","examStatement":"iri","articleKey":"literal","changeURI":"iri","sourceWork":"iri","license":"iri"}
}.items():
    shape=N[typ+"Shape"];shapes.add((shape,RDF.type,SH.NodeShape));shapes.add((shape,SH.targetClass,N[typ]))
    for pred,kind in props.items():
        pp=N[typ+"Shape-"+pred];shapes.add((shape,SH.property,pp));shapes.add((pp,SH.path,N[pred]));shapes.add((pp,SH.minCount,Literal(1)));shapes.add((pp,SH.maxCount,Literal(1)));shapes.add((pp,SH.nodeKind,SH.IRI if kind=="iri" else SH.Literal))
shapes.serialize(p/"shapes.ttl",format="turtle")
ok,report,rt=validate(G,shacl_graph=shapes,advanced=True)
assert ok,rt
report.serialize(p/"shacl-report.ttl",format="turtle")
# Also confirm shapes detect an invalid row, not just vacuous conformance.
bad=Graph()
for tr in G:bad.add(tr)
testnode=next(bad.subjects(RDF.type,N.CurrentReasonAssessment));bad.remove((testnode,N.assessment,None))
assert not validate(bad,shacl_graph=shapes,advanced=True)[0]
for z in bridge:
    if "version-difference-confirmed" in z["mappingStatus"] or z["mappingStatus"]=="version-clause-difference-confirmed":
        assert z["revisionBefore"]!=z["revisionAfter"] and z["revisionAfter"].startswith(z["targetLawId"]+"_") and z["afterClauseSha256"] and z["effectiveDate"]
assert len({z["changeId"] for z in matrix})==95
dump(p/"source-observations.json",S)
# Separate user confirmation: never populate unobserved human confirmation.
confirm=[]
for cid,r in R.items():
    confirm.append({"changeId":cid,"changeURI":C[cid]["changeURI"],"title":r["title"],"amendmentDocumentLocator":r["article"],"primarySourceURLs":"|".join(evidence(cid)),"selectionCriterion":sel[cid]["primaryCriterion"],"AIReviewBasis":"current-reason-assessments.csv / article-bridge.csv","authorConfirmed":"","authorConfirmedDate":"","authorNotes":""})
writecsv("author-confirmation-template.csv",confirm)
# Snapshot-compatible canonical data kept immutable. New current CSV and RDF
# are the clearly advertised interface, with latest assessment summary.
current=[]
for cid,r in R.items():
    z={k:tidy(v) for k,v in r.items()};z.update(changeURI=C[cid]["changeURI"],currentAssessmentCount=len(ac[cid]),currentSourceAssessmentKinds="|".join(sorted({a["assessment"] for a in ac[cid]})),currentAssessmentTable="current-reason-assessments.csv",authorConfirmation="not-recorded")
    current.append(z)
writecsv("readable-changes-current.csv",current)
# Make an individually accessible current table on all 95 stable detail pages.
for cid,c in C.items():
    f=out/(urllib.parse.unquote(urllib.parse.urlsplit(c["changeURI"]).path.removeprefix("/lawlod/")))/"index.html"
    assert f.exists(),f
    arows=[[link(a["sourceURL"],a["sourceId"]),h(a["assessment"]),h(a["finding"]),h(a["limit"])+(('<br>'+link(a["receipt"],"取得記録")) if a["receipt"] else "")] for a in ac[cid]]
    insert(f,'<section><h2>現行版の理由リンク別判定</h2><p>変更全体の旧分類と資料単位の最新判定は別です。AI支援による照合であり独立した人間の査読ではありません。</p>'+table(["資料","資料単位の説明範囲","確認できたこと","限界"],arows)+'<p>'+link("../../../foundation/index.html","法令条項・現行CSV/RDFへ")+'</p></section>')
# Correct misleading historical language in all displayed HTML without altering
# original snapshot CSV/RDF inputs (old reproduction hashes remain intact).
revised=0
for f in out.rglob("*.html"):
    s=f.read_text(encoding="utf-8");t=tidy(s)
    if t!=s:f.write_text(t,encoding="utf-8");revised+=1
# Explain the two numerical results as different estimands.
comparison='<section><h2>17/32と5/24は別の分析</h2>'+table(["分析","対象・分類","結果"],[["旧分析", "複数変更に共通する発言・文書32グループ。変更レコード全体の分類を比較。","17/32（53.1%）"],["資料単位再評価","国会の全文発言178リンクのうち重複を除いた167発言×変更組。複数変更に対応する24発言の資料単位評価。","5/24（20.8%）"]])+'<p>母集団・分類単位が異なるため改善率や時系列比較ではない。どちらも選定データの記述統計であり全法案への一般化不可。</p>'+link("../reuse-study/analysis.json","旧集計の再現記録")+' ／ '+link("../review/study/results.json","資料単位再評価の再現記録")+'</section>'
# A concrete enquiry with same-source, distinct assessment and original
# receipts. Select verified study examples from actual source data.
teacher=[a for a in A if a["changeId"].startswith("217-kaku-9-") and "121705124X01320250514/2" in a["sourceURL"]]
if len({a["assessment"] for a in teacher})<2:
    # Use an observed speech with mixed classifications, never a guessed match.
    for row in qr["mixed-source"]["rows"]:
        sid=row[0]
        hit=[a for a in A if (uri(a["assessmentURI"]),N.speechID,Literal(sid)) in G]
        if len({a["assessment"] for a in hit})>=2:
            teacher=hit;break
assert len({a["assessment"] for a in teacher})>=2
lesson='<section><h2>同じ発言から、変更ごとに違う説明範囲を読む</h2><figure class="branch"><div class="source-box">'+link(teacher[0]["sourceURL"],"共通する一次資料（国会発言）")+'</div><div class="branches">'
for a in teacher:
    cid=a["changeId"];lesson+='<article><div class="arrow" aria-hidden="true">↓</div><h3>'+link(C[cid]["changeURI"],R[cid]["title"])+'</h3><strong>'+h(a["assessment"])+'</strong><p>'+h(a["finding"])+'</p><p class="muted">'+h(a["limit"])+'</p></article>'
lesson+='</div><figcaption>同一発言への資料単位の判定を図示。変更全体の理由分類とは区別する。</figcaption></figure></section>'
lesson+='<section><h2>調査・授業の実例：教員の勤務時間30時間の目標を調べる</h2><p>原案・採択修正案・公布法と提出者の説明を比較し、修正全体の趣旨と数値自体の理由を区別する。'+link("../cases.html","一次資料の調査例")+' ／ '+link("../reuse-study/lesson.html","30分の探究教材")+'</p>'
lesson+='<h3>確認課題</h3><ol><li>同じ発言の対象となる変更を二つ以上選ぶ。</li><li>各変更について原文のどの箇所が理由を説明するか示す。</li><li>数値・時期の選択や政策効果の未確認点を一つ書く。</li></ol><p>解答の照合先：'+link("../review/study/index.html","実際の資料単位判定・分析")+'。人間による授業実施・学習効果測定は未実施。</p></section>'
verified=[x for x in bridge if x["mappingStatus"]=="version-clause-difference-confirmed"]
nverified=len({x["billId"] for x in verified})
assert nverified>=2
samples=[]
for x in verified:
    if x["billId"] in {y[0] for y in samples}:continue
    samples.append([x["billId"],link(C[x["changeId"]]["changeURI"],R[x["changeId"]]["title"]),h(x["articleKey"]),link("https://laws.e-gov.go.jp/api/2/law_data/"+x["revisionBefore"],"前版"),link("https://laws.e-gov.go.jp/api/2/law_data/"+x["revisionAfter"],"後版"),h(x["effectiveDate"])])
summary='<p>法律の変更を、公式法令の条項と立法過程の理由資料から横断利用できる知識基盤です。現行版は95主要変更・257成立法案・213理由リンク。すべての変更の条項対応状況を示し、検証済みの直接改正成分と参照条項、未確認の位置を混同しません。</p>'
summary+='<section><h2>法令条項から逆引き</h2><p>代表'+str(nverified)+'法案・'+str(len(verified))+'条項対応行でe-Gov改正前後版の該当箇所の差を確認。法案修正に対応する成分のみで、法改正全体の理由認定ではありません。</p><label for="key">法令ID / 条番号（e-Gov Article Num）</label><input id="key" value="129AC0000000089/819"><button id="find">調べる</button><div id="lookup" role="status"></div>'+table(["法案","変更","条項キー","前版","後版","版施行日"],samples)+'</section>'
summary+='<section><h2>受賞作品「司法試験問題LOD」と法令条項で接続</h2><p>2015年民法第29問・第3ステートメントに含まれる離婚時の親権者の論点を、改正前後の民法819条に結び付け、公布された令和6年法律第33号附則18条が同条各項の周知を明示することを原文で確認しました。周知規定と民法819条自体の変更を同一視しません。旧司法試験答案の再採点はしません。</p><p>'+link(ext["item"],"外部設問識別子")+' ／ '+link(ext["officialReference"]["url"],"公布法・附則18条")+' ／ '+link(ext["sourceURL"],"元の受賞作品")+'</p><p>実外部グラフ94,840トリプルとの識別子結合を再実行し、実データの横断SPARQLで1行の対応を確認しました。'+link("source-observations.json","実行記録・ハッシュ")+' ／ '+link("external-real-input.rq","外部入力用クエリ")+'</p></section>'
summary+=comparison+lesson
summary+='<section><h2>再利用の入口</h2><p>'+link("query.html","ブラウザ内SPARQLで実行")+' ／ '+link("article-bridge.csv","条項橋渡しCSV")+' ／ '+link("all-95-mapping-status.csv","95件の対応状況")+' ／ '+link("article-index.json","静的逆引きAPI (JSON)")+'</p><p>'+link("current-reason-assessments.csv","213理由リンクの現行判定CSV")+' ／ '+link("foundation.ttl","現行RDF")+' ／ '+link("foundation.jsonld","JSON-LD")+' ／ '+link("shapes.ttl","SHACL")+' ／ '+link("query-results.json","クエリの実行結果")+'</p><p>旧版の入力は再現性維持のため固定し、現行利用には上記の追加層を使用してください。</p></section><section><h2>確認主体・出典・ライセンス</h2><p>作者は作品の企画・改善方針の指示・公開と提出の判断を担当。資料収集・整理・照合・実装・テストにAI支援を利用。個々の本人確認は実施記録に基づき別に扱う。独立した第三者査読、作者本人による全95件の最終確認、実利用の効果は未確認。'+link("author-confirmation-template.csv","本人確認用95件一覧")+'。</p><p>LawLOD独自編集データ CC BY 4.0、独自コード MIT。司法試験問題LOD（'+h(ext["authors"])+'、'+h(ext["version"])+'）'+link(ext["license"],"CC BY 4.0")+'。原問題・正答・外部RDF全体は配布せず、独自の関係と出典のみ。'+link("../LICENSE-DATA.md","詳しい利用条件")+'。</p></section>'
put("index.html",page("法令条項から立法過程をたどる",summary,"lookup.js"))
# Front page foregrounds achievement; quality page labels historical layer.
front=out/"index.html";front_text=front.read_text(encoding="utf-8")
front_feature='<section><h2>法令の条項から変更理由を調べる</h2><p>法令ID・条項・改正前後の版から、選定した変更と国会発言を横断検索。司法試験問題LODとの法令条項による接続も実証しました。</p><p><a href="foundation/index.html">法令条項から調べる・研究結果を見る</a> ／ <a href="foundation/query.html">SPARQLで調べる</a></p></section>'
front.write_text(front_text.replace("</h1>","</h1>"+front_feature,1),encoding="utf-8")
insert(out/"quality.html",'<section><h2>現行の資料単位判定・条項対応</h2><p>歴史的な集計・旧分類は再現用に固定。現行利用には213理由リンクの資料単位判定と95変更の条項対応表を使ってください。<a href="foundation/index.html">現行データと集計条件</a>。本人による最終確認は未記録。</p></section>')
insert(out/"data.html",'<section><h2>現行版：法令条項・理由の横断利用</h2><p><a href="foundation/article-index.json">静的逆引きJSON</a> ／ <a href="foundation/article-bridge.csv">条項CSV</a> ／ <a href="foundation/current-reason-assessments.csv">現行判定CSV</a> ／ <a href="foundation/foundation.ttl">RDF</a> ／ <a href="foundation/query.html">クエリ実行</a></p></section>')
# Re-label conflicting display in cases page with exact interpretation.
f=out/"cases.html";s=f.read_text(encoding="utf-8")
s=s.replace("同じ発言・資料が複数の変更に対応する32グループを抽出し、17グループで理由分類が混在することを確認しました。","旧分析では、同じ発言・資料に複数変更が対応する32グループ中17で変更レコード全体の分類が混在しました。全文発言の資料単位判定（24発言中5）とは対象と分類が異なります。")
f.write_text(s,encoding="utf-8")
# CSS uses the existing public information design. All scripts local.
put("foundation.css",".source-box{border:2px solid #415b73;padding:14px;text-align:center;border-radius:6px;background:#edf3f6}.branches{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}.branch{margin:1em 0}.arrow{text-align:center;font-size:1.4em;color:#415b73}article{border:1px solid #ccd5db;padding:12px 16px;margin:10px 0;border-radius:6px}input,textarea,select{max-width:100%;font:inherit;padding:8px}textarea{width:100%;box-sizing:border-box}button{font:inherit;padding:8px 12px;margin:5px}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{padding:8px;border:1px solid #ccd5db;vertical-align:top;overflow-wrap:anywhere}th{background:#edf3f6}.result{padding:10px 0;overflow-wrap:anywhere}.muted{color:#4c5660}\n")
put("lookup.js",'''const q=document.getElementById("key"),box=document.getElementById("lookup");let data;
async function search(){try{if(!data){const r=await fetch("article-index.json",{credentials:"omit"});if(!r.ok)throw Error("HTTP "+r.status);data=await r.json()}box.replaceChildren();const v=q.value.trim(),rows=data.entries[v]||[];if(!rows.length){box.textContent="対応行なし。全95件の対応状況表を参照してください。";return}for(const x of rows){const d=document.createElement("article"),a=document.createElement("a");a.href=x.changeURI;a.textContent=x.title;d.append(a);const p=document.createElement("p");p.textContent=x.relation+" / "+x.mappingStatus+" / "+(x.revisionBefore||"前版未確認")+" → "+(x.revisionAfter||"後版未確認");d.append(p);for(const r of x.reasons){const p=document.createElement("p"),l=document.createElement("a");l.href=r.sourceURL;l.rel="noreferrer";l.textContent=r.assessment+" — "+r.sourceId;p.append(l,document.createTextNode(" "+r.finding+"（限界："+r.limit+"）"));d.append(p)}box.append(d)}}catch(e){box.textContent=String(e)}}document.getElementById("find").addEventListener("click",search);q.addEventListener("keydown",e=>{if(e.key==="Enter")search()});search();''')
labels={"reverse":"法令条項から理由を逆引き","mixed-source":"同じ発言の説明範囲の混在","source-scope":"変更全体と資料単位判定の比較","multiple-reasons":"複数資料で説明された変更","external":"司法試験LODとの条項接続","unknown":"未確認・背景・一括説明"}
put("query.html",page("現行RDFのSPARQL実行",'<p>公開グラフを端末内で実行するため、入力クエリを外部サービスに送信しません。外部LODの全原データは含まず、実結合で確認した関係を提供します。</p><label for="preset">クエリ例</label><select id="preset">'+''.join('<option value="'+k+'">'+h(v)+'</option>' for k,v in labels.items())+'</select><button id="load">例を入力</button><label for="query">SPARQL</label><textarea id="query" rows="10"></textarea><button id="run" disabled>実行</button><p id="status" role="status">読込中</p><div id="results" class="scroll"></div><p><a href="query-results.json">検証済み実行結果</a> ／ <a href="foundation.ttl">RDF</a></p>',"query.js"))
put("query.js",'''import init,{Store} from "../vendor/oxigraph/web.js";const $=id=>document.getElementById(id);let store,queries;async function preset(){const k=$("preset").value;if(!Object.hasOwn(queries,k))throw Error("unknown preset");const r=await fetch(k+".rq",{credentials:"omit"});if(!r.ok)throw Error("HTTP "+r.status);$("query").value=await r.text()}$("load").onclick=()=>preset().catch(e=>$("status").textContent=String(e));$("run").onclick=()=>{try{const q=$("query").value;if(q.length>65536||/\\b(?:SERVICE|FROM|LOAD|INSERT|DELETE|CLEAR|DROP|CREATE|MOVE|COPY|ADD)\\b/i.test(q.replace(/<[^>]*>|"[^"]*"/g,""))||!/^\\s*(?:(?:PREFIX|BASE)\\s+[^\\n]*\\n\\s*)*(?:SELECT|ASK)\\b/i.test(q))throw Error("ローカルのSELECT/ASKのみ");const j=JSON.parse(store.query(q,{results_format:"application/sparql-results+json"}));const out=$("results");out.replaceChildren();if(typeof j.boolean==="boolean"){out.textContent=String(j.boolean);$("status").textContent="実行完了";return}const tab=document.createElement("table"),head=tab.createTHead().insertRow();for(const v of j.head.vars){const t=document.createElement("th");t.textContent=v;head.append(t)}const body=tab.createTBody();for(const r of j.results.bindings.slice(0,200)){const tr=body.insertRow();for(const v of j.head.vars){const td=tr.insertCell();td.textContent=r[v]?.value||""}}out.append(tab);$("status").textContent="実行完了："+j.results.bindings.length+"件（最大200行表示）"}catch(e){$("status").textContent=String(e)}};async function boot(){await init();const [r,m]=await Promise.all([fetch("foundation.ttl",{credentials:"omit"}),fetch("../publication-manifest.json",{credentials:"omit"})]);if(!r.ok||!m.ok)throw Error("公開版取得失敗");const b=await r.arrayBuffer(),man=await m.json();const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",b)),x=>x.toString(16).padStart(2,"0")).join("");if(digest!==man.files["foundation/foundation.ttl"].sha256)throw Error("ハッシュ不一致");store=new Store();store.load(new TextDecoder().decode(b),{format:"text/turtle"});queries=JSON.parse(await(await fetch("query-results.json")).text());await preset();$("run").disabled=false;$("status").textContent="読込完了"}boot().catch(e=>$("status").textContent=String(e));''')
# Publish source/rebuild code, including dependencies and attribution.
shutil.copy2(Path(__file__),p/"build.py")
shutil.copy2(Path(__file__).with_name("probe.py"),p/"probe.py")
put("README.md","""# 現行版の法令条項連携と資料単位判定
現行の機械可読入口は article-index.json、article-bridge.csv、current-reason-assessments.csv、foundation.ttl。
元版は固定コミット dc660e362032e8378d2ec0df4ad0c661a4fe8761 の lawlod ディレクトリ。
build.py は作業リポジトリ tools/lawlod_foundation から実行する。probe.py lawlod <observations-dir> は e-Gov と司法試験問題LOD の公開実データを取得し原本文を配布しない。
旧データの選定・説明範囲は固定。条項の正確な位置・新旧版を確認した成分と候補、未確認、明示参照を区別する。
17/32は変更全体の分類、5/24は全文発言の資料単位判定であり別集計。
現行資料単位判定はAI支援。作者本人確認欄は空欄、本人・第三者の確認や教育効果を代行して認定しない。
依存: rdflib==7.5.0, pyshacl==0.31.0, beautifulsoup4==4.14.3.
独自データ CC BY 4.0、コード MIT、外部LODの出典と利用条件は source-observations.json と index.html。
""")
results={"edition":ED,"baseManifest":PIN,"selectedChanges":95,"reasonLinks":213,"bridgeRows":len(bridge),"verifiedDirectClauseRows":len(verified),"verifiedDirectBills":nverified,"externalRealJoinRows":ext["realExternalJoinRows"],"currentGraphTriples":len(G),"shaclConforms":True,"negativeSHACLTest":True,"queryRows":{k:len(v["rows"]) for k,v in qr.items()},"historicalRecordMixed":[17,32],"speechSpecificMixed":[5,24],"humanAuthorConfirmed":0,"humanIndependentReviewed":0,"correctedVisibleHTML":revised,"limitations":["条項照合は成分単位。全95変更の確定条項対応ではない。","著者本人確認は記録なし。","元の公開版を再現用の歴史層として保持。"]}
dump(p/"results.json",results)
m=json.loads((out/"publication-manifest.json").read_bytes())
m["previousManifestSha256"]=PIN;m["edition"]=ED;m["foundation"]=results
cat=json.loads((out/"api/v1/catalog.json").read_bytes());cat["edition"]=ED;cat["foundation"]={"entry":BASE+"foundation/index.html","articleIndex":BASE+"foundation/article-index.json","articleBridge":BASE+"foundation/article-bridge.csv","currentReasonAssessments":BASE+"foundation/current-reason-assessments.csv","graph":BASE+"foundation/foundation.ttl","results":BASE+"foundation/results.json","legacyDataRole":"historical immutable inputs","resultsSummary":results};dump(out/"api/v1/catalog.json",cat)
# Canonical old CSV/RDF remain exactly hash-bound; previous URI files are not removed.
for key in ("changes.csv","links.csv","bills.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt","review/study/results.json","reuse-study/analysis.json"):
    if key in old["files"]:assert sha((out/key).read_bytes())==old["files"][key]["sha256"],key
m=pack(out,m)
assert set(old["files"]).issubset(m["files"])
print("FOUNDATION_BUILD "+json.dumps(dict(results,files=len(m["files"]),manifestSha256=sha((out/"publication-manifest.json").read_bytes()),zipSha256=sha((out/"LawLOD_PUBLIC.zip").read_bytes())),ensure_ascii=False),flush=True)
