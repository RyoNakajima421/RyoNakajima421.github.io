#!/usr/bin/env python3
"""Continuity-aware final release. Two different axes: enacted-law history and
parliamentary bill history. An identical article number never proves identity.
Raw documents are read transiently; publish only locations, hashes and judgments."""
import csv,hashlib,html,io,json,re,shutil,sys,urllib.request,urllib.parse,unicodedata,zipfile
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict,Counter
from pathlib import Path
from bs4 import BeautifulSoup
from rdflib import Graph,Namespace,URIRef,Literal
from rdflib.namespace import RDF,DCTERMS
from pyshacl import validate
import fitz
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert
BASE=Path("lawlod");OUT=Path(sys.argv[1]);PIN="95eb0d282e032397e8679b8efa8e7a80837df55ab3da21b65d28def87331f69a"
URL="https://ryonakajima421.github.io/lawlod/";ED="R6.11-public-projection-6-continuity"
API="https://laws.e-gov.go.jp/api/2/"
assert sha((BASE/"publication-manifest.json").read_bytes())==PIN
old=verify(BASE);assert not OUT.exists();shutil.copytree(BASE,OUT)
p=OUT/"foundation";N=Namespace(URL+"foundation/#")
def read(name):
    with (BASE/name).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def write(name,rr):
    assert rr
    with (p/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator="\n");w.writeheader();w.writerows(rr)
def norm(s):return re.sub(r"\s+","",unicodedata.normalize("NFKC",s))
def h(s):return html.escape(str(s),quote=True)
def put(name,s):(p/name).write_text(s,encoding="utf-8")
def get(u,cap=40000000):
    req=urllib.request.Request(u,headers={"User-Agent":"LawLOD source continuity audit/1.0","Accept-Encoding":"identity"})
    with urllib.request.urlopen(req,timeout=35) as r:
        b=r.read(cap+1);assert r.status==200 and len(b)<=cap
        return b,{"url":u,"finalURL":r.geturl(),"status":r.status,"bytes":len(b),"sha256":sha(b)}
def doc(u):
    try:
        b,r=get(u,12000000)
        s=BeautifulSoup(b,"html.parser")
        for tag in s(["script","style","noscript"]):tag.decompose()
        t=norm(s.get_text(" ",strip=True))
        if len(t)<100 or "アクセスが拒否" in t:raise ValueError("not a legal text")
        r["textSha256"]=sha(t.encode());r["normalizedCharacters"]=len(t)
        return u,t,r
    except Exception as e:return u,"",{"url":u,"status":"unavailable","error":str(e)[:160]}
def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)
def children(x):return [v for v in x.get("children",[]) if isinstance(v,dict)]
def text(x):
    if isinstance(x,str):return x
    if isinstance(x,list):return "".join(map(text,x))
    if isinstance(x,dict):return text(x.get("children",[]))
    return ""
def legal_articles(j,section):
    # Walk only structural containers, never quotation/replacement bodies under
    # AmendProvision or NewProvision, and never later amendment-law supplements.
    root=j["law_full_text"]
    bodies=[v for v in walk(root) if v.get("tag")=="LawBody"]
    assert len(bodies)==1
    roots=[v for v in children(bodies[0]) if v.get("tag")==("MainProvision" if section=="main" else "SupplProvision")]
    if section=="supp":
        roots=[v for v in roots if not v.get("attr",{}).get("AmendLawNum")]
    def ar(x):
        if x.get("tag")=="Article":
            yield x;return
        for y in children(x):
            if y.get("tag") in ("MainProvision","SupplProvision","Part","Chapter","Section","Subsection","Division","Article"):
                yield from ar(y)
    return {a["attr"]["Num"]:a for rt in roots for a in ar(rt)}
def clause(j,num,par="",section="main"):
    a=legal_articles(j,section).get(num)
    if not a:return None
    if par:
        aa=[v for v in children(a) if v.get("tag")=="Paragraph" and v.get("attr",{}).get("Num")==par]
        if len(aa)!=1:return None
        a=aa[0]
    # Meaningful text without heading or paragraph numeral. Prefer sentence
    # bodies, including item sentences, not merely an article number.
    t=norm("".join(text(v) for v in walk(a) if v.get("tag")=="Sentence"))
    return t or norm(text(a))
def law(rid,lawid):
    b,r=get(API+"law_data/"+rid);j=json.loads(b)
    assert j["law_info"]["law_id"]==lawid
    actual=j["revision_info"]["law_revision_id"]
    if "_" in rid:assert actual==rid
    r["revisionId"]=actual
    return j,r
def history(lawid):
    b,r=get(API+"law_revisions/"+lawid);j=json.loads(b)
    rr={v["law_revision_id"]:v for v in walk(j) if isinstance(v.get("law_revision_id"),str) and v["law_revision_id"].startswith(lawid+"_")}
    def date(x):
        return x.get("amendment_enforcement_date") or x["law_revision_id"].split("_")[1]
    def dt(s):return s.replace("-","")
    return sorted(rr.values(),key=lambda x:(dt(date(x)),x["law_revision_id"])),r
C={r["changeId"]:r for r in read("changes.csv")};R={r["changeId"]:r for r in read("readable-changes.csv")}
B={r["billId"]:r for r in read("bills.csv")}
AM={r["billId"]:r["sourceURL"].split("/law/")[-1].split("?")[0].rstrip("/") for r in read("bill_links.csv") if r["role"]=="egovUrl"}
ops=read("research-v4/operation-map.csv")
OP={cid:[x for x in ops if cid in x["selectedRecordIds"].split("|")] for cid in C}
assert len(C)==95 and all(OP.values())
urls=sorted({x[k] for x in ops for k in ("sourceOriginal","sourceAdopted","sourceFinal") if x[k]})
with ThreadPoolExecutor(max_workers=8) as ex:D={u:(t,r) for u,t,r in ex.map(doc,urls)}
def docset(cid):
    o=OP[cid]
    def refs(k):
        return sorted({x[k] for x in o if x[k]})
    return {k:refs(k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")}
def contents(cid,k):return "\n".join(D[u][0] for u in docset(cid)[k])
def docproof(cid):
    ret={}
    for role,hashkey in [("sourceOriginal","originalRawSha256"),("sourceAdopted","amendmentRawSha256"),("sourceFinal","finalRawSha256")]:
        rr=[]
        for u in docset(cid)[role]:
            expected=sorted({v[hashkey] for v in OP[cid] if v[role]==u and v[hashkey]})
            r=D[u][1]
            rr.append(dict(r,priorHashes=expected,priorHashMatches=r.get("sha256") in expected))
        ret[role]=rr
    return ret
# Explicit final-document coordinates, NOT equivalent to consolidated
# provisions. Map both original and final when the known locator is moved or
# deleted. Codes m/s designate original MainProvision or SupplProvision.
# Article locators with a paragraph or item specify the recorded component.
M={}
def spec(cid,*positions):M[cid]=list(positions)
def group(prefix,entries):
    for suffix,v in entries.items():spec(prefix+suffix,*v.split(","))
group("211-衆法-13-H6-",{"328d06b3ef7d61862195":"m:12","3592726d655164fd7a57":"m:2:2,m:11,s:3","59ef1991788524bb18db":"m:1","7973d374b553c0efc5e5":"m:6:2,m:10:3","860b0fb2093a1ff358b8":"m:12","9b104d2e428968bc5e31":"m:10:1"})
for cid,v in {
"213-kaku-15-review":"s:2","213-kaku-24-designation":"s:9","213-kaku-24-diet-protection":"m:9:1,s:10","213-kaku-24-pm-report":"m:18:3","213-kaku-27-oversight":"m:19",
"216-shu-6-date":"s:1","216-shu-6-disclosure":"","216-shu-6-payment":"",
"217-kaku-1-basic-deduction":"m:8","217-kaku-1-correction":"s:37_2:3","217-kaku-1-funding-review":"s:82","217-kaku-1-pension-withholding":"m:8,s:37_2:2","217-kaku-1-tax-review":"s:81","217-kaku-1-year-end":"m:8,s:37_2:1",
"217-kaku-21-advice":"m:1,s:1","217-kaku-21-beds":"m:4,m:6,s:1","217-kaku-21-care":"s:2:4,s:1","217-kaku-21-ehr":"m:4,s:1","217-kaku-21-insurers":"s:2:2,s:1","217-kaku-21-records":"m:4,s:1",
"217-kaku-3-repayment":"m:1,m:2","217-kaku-3-repayment-period":"m:1,m:2",
"217-kaku-30-counsel-video":"s:41","217-kaku-30-personal-information":"s:40","217-kaku-30-secrecy":"m:1,m:2","217-kaku-32-review-time":"s:9",
"217-kaku-33-plan":"m:14:3","217-kaku-33-purpose":"m:1","217-kaku-34-condo-review":"s:8:1","217-kaku-39-review-scope":"s:9","217-kaku-39-review-time":"s:9",
"217-kaku-4-authority":"m:2_2","217-kaku-4-oversight":"m:61:2,s:1","217-kaku-4-review":"s:7","217-kaku-48-start-date":"s:1",
"217-kaku-50-deterrence":"m:2","217-kaku-50-freelance":"s:8_2,s:1","217-kaku-59-pension-adjustment":"s:3_2:1,m:1","217-kaku-59-pension-mitigation":"s:3_2:2",
"217-kaku-9-class-size":"s:4","217-kaku-9-management":"s:5","217-kaku-9-start":"s:1","217-kaku-9-work-survey":"s:6","217-kaku-9-working-hours":"s:3","219-kaku-12-medical-review":"s:2:1,s:1",
"A-213-kaku-47-promulgation":"s:1","A-213-shu-13-promulgation":"s:1","A-216-shu-6-staged-repeal":"m:2,s:1,s:7,s:8","A-221-kaku-41-property-rules":"",
"A2-213-kaku-24-promulgation":"s:1","A2-217-kaku-30-staged-start":"s:1","F-218-shu-1-importer-eligibility":"s:2:9,s:2:10","F-218-shu-1-relief-interaction":"s:2:11",
"added-213-衆法-13-1":"m:2,s:1,s:3:2,s:3:3,s:11","added-213-衆法-13-2":"m:1,s:3:1","added-213-衆法-13-3":"m:1,s:6","added-213-衆法-13-4":"s:13","added-213-衆法-13-5":"s:14","added-213-衆法-13-6":"s:15","added-213-衆法-13-7":"s:16:1","added-213-衆法-13-8":"s:16:2,s:16:3","added-213-衆法-13-9":"s:16:4",
"added-213-閣法-26-1":"","added-213-閣法-31-1":"","added-213-閣法-34-1":"",
"added-213-閣法-47-1":"s:17","added-213-閣法-47-2":"s:18","added-213-閣法-47-3":"s:19:1","added-213-閣法-47-4":"s:19:2",
"added-213-閣法-59-1":"s:24:1","added-213-閣法-59-2":"s:24:2","added-213-閣法-59-3":"s:24:3","added-213-閣法-59-4":"s:24:4","added-213-閣法-59-5":"s:25","added-213-閣法-59-6":"s:26:1",
"added-218-衆法-1-1":"s:1","added-218-衆法-1-2":"s:2:1,s:2:2,s:2:3,s:2:4,s:2:5,s:2:6,s:2:7,s:2:8,s:2:12","added-218-衆法-1-3":"s:5","added-218-衆法-1-4":"s:6","added-218-衆法-1-5":"s:3",
"added-221-衆法-27-1":"m:3:5","added-221-衆法-27-2":"m:8:2","added-221-衆法-27-3":"m:12","added-221-衆法-27-4":"m:13","added-221-衆法-27-5":"s:3:2",
"added-221-閣法-30-1":"s:7:1,s:1","added-221-閣法-41-1":"","added-221-閣法-61-1":"s:2","added-221-閣法-61-2":"s:4:2"
}.items():spec(cid,*v.split(",") if v else [])
assert set(M)==set(C),(set(C)-set(M),set(M)-set(C))
# The amending-law revision at promulgation, not a random contemporary
# consolidated law. For standalone laws select the first available revision
# introduced by this law ID, never another amendment's current version.
def amending(item):
    bid,aid=item
    try:
        rr,hr=history(aid)
        own=[r for r in rr if r["law_revision_id"].endswith("_"+aid)]
        assert own,"own original revision absent"
        rid=own[0]["law_revision_id"]
        j,r=law(rid,aid)
        r["history"]=hr;r["scope"]="first available own-law revision; not necessarily all provisions already effective"
        return bid,(j,r)
    except Exception as e:
        return bid,(None,{"url":API+"law_revisions/"+aid,"status":"unavailable","error":str(e)[:160]})
bids=sorted({x["billId"] for x in C.values()})
with ThreadPoolExecutor(max_workers=6) as ex:AL=dict(ex.map(amending,[(b,AM[b]) for b in bids]))
# All 95 audit rows retain separate source documents and exact operation IDs.
A=read("foundation/current-reason-assessments.csv");AR=defaultdict(list)
for a in A:AR[a["changeId"]].append(a)
prior=read("foundation/article-bridge.csv")
prior_obs=json.loads((BASE/"foundation/source-observations.json").read_bytes())
# Preserve historical receipt in the repository's pinned prior commit; not as
# a current status. Every old URI survives as a candidate or corrected record.
extra=["before_article","after_article","before_paragraph","after_paragraph","change_type","continuity_status","amendment_operation","bill_version_before","bill_version_after","document_law_id","document_revision_id","document_section","document_article","document_paragraph","document_clause_sha256","proof_scope"]
def row(cid,urid,**kw):
    c=C[cid]
    z={k:"" for k in list(prior[0])+extra}
    z.update(bridgeURI=urid,changeURI=c["changeURI"],changeId=cid,billId=c["billId"],amendingLawId=AM[c["billId"]],amendmentDocumentLocator=R[cid]["article"],amendment_operation="|".join(x["operationId"] for x in OP[cid]),bill_version_before="原案: "+("|".join(docset(cid)["sourceOriginal"]) or "未取得"),bill_version_after="採択修正・公布: "+("|".join(docset(cid)["sourceAdopted"]+docset(cid)["sourceFinal"]) or "未取得"),change_type="unresolved",continuity_status="not-established",proof_scope="選定変更の位置候補。法令履歴の同一性・国会修正による個別差分とは区別。")
    z.update(kw);return z
bridges=[];details={}
for z in prior:
    cid=z["changeId"]
    r=row(cid,z["bridgeURI"],targetLawId=z["targetLawId"],article=z["article"],paragraph=z["paragraph"],articleKey=z["articleKey"],revisionBefore=z["revisionBefore"],revisionAfter=z["revisionAfter"],effectiveDate=z["effectiveDate"],evidenceURLs=z["evidenceURLs"],beforeClauseSha256=z["beforeClauseSha256"],afterClauseSha256=z["afterClauseSha256"],before_article=z["article"] if z["revisionBefore"] else "",after_article=z["article"],before_paragraph=z["paragraph"] if z["revisionBefore"] else "",after_paragraph=z["paragraph"],mappingStatus="number-difference-observation-not-continuity" if z["revisionBefore"] else "candidate",relation="consolidated-clause-candidate" if z["targetLawId"] else "amendment-document-locator",limit="旧版の同番号差分は履歴観測。採択修正との対応・同一規定の連続性を証明しない。",proof_scope="歴史的な同番号比較または候補。現在の確認済み対応には数えない。")
    bridges.append(r)
# Additional verified document positions from actual e-Gov law bodies. Position
# and source anchor only, not a direct amendment to the underlying statute.
for cid,positions in M.items():
    bid=C[cid]["billId"];aid=AM[bid];j,rec=AL[bid];d=docproof(cid)
    details[cid]={"changeId":cid,"operationIDs":[v["operationId"] for v in OP[cid]],"originalLocator":R[cid]["article"],"documents":d,"lawDocument":rec,"positions":[]}
    final=contents(cid,"sourceFinal");adopted=contents(cid,"sourceAdopted");original=contents(cid,"sourceOriginal")
    for v in positions:
        q=v.split(":");section="main" if q[0]=="m" else "supp";num=q[1];par=q[2] if len(q)>2 else ""
        c=clause(j,num,par,section) if j else None
        # Full body may contain e-Gov whitespace/orthography differences;
        # exact anchors are local fragments of real sentence content, not article
        # numbers alone. No text or snippets are stored in published receipts.
        chunks=[c[i:i+24] for i in range(0,len(c)-23,24)] if c else []
        hit=sum(x in final for x in chunks);ah=sum(x in adopted for x in chunks);oh=sum(x in original for x in chunks)
        position_ok=bool(c and hit>=1 and final)
        proof={"section":section,"article":num,"paragraph":par,"bodyExists":bool(c),"officialFinalExact24CharAnchors":hit,"adoptedExact24CharAnchors":ah,"originalExact24CharAnchors":oh,"anchorCount":len(chunks),"clauseSha256":sha(c.encode()) if c else "","status":"document-position-cross-source-confirmed" if position_ok else "document-position-candidate"}
        details[cid]["positions"].append(proof)
        u=str(N["doc-"+sha((cid+"|"+v).encode())[:24]])
        bridges.append(row(cid,u,articleKey=aid+"/"+section+"/"+num,mappingStatus=proof["status"],relation="amendment-law-document-position",document_law_id=aid,document_revision_id=rec.get("revisionId","") if c else "",document_section=section,document_article=num,document_paragraph=par,document_clause_sha256=proof["clauseSha256"],evidenceURLs="|".join(sorted(set(docset(cid)["sourceFinal"]+[rec["url"]]))),proof_scope="公布法の文書内の位置とe-Gov本文断片の一致。被改正法の同一条項の履歴とは別。",limit="変更レコードの全構成要素や法案修正との完全一致を証明するものではない。"))
# Reuse old URIs for precise consolidated matches. Verify exact source wording
# and fetch the actual law data by revision ID. New clause has no predecessor;
# old occupant, when present, is recorded separately (not linked as rationale).
def existing(cid,num,par):
    z=[x for x in bridges if x["changeId"]==cid and x["article"]==num and x["paragraph"]==par and x["targetLawId"]]
    assert len(z)==1,(cid,num,par)
    return z[0]
def check_frag(cid,role,frags):
    s=contents(cid,role)
    return bool(s) and all(norm(v) in s for v in frags)
def clause_by_id(lawid,rid,num,par):
    j,r=law(rid,lawid);return clause(j,num,par),r
def verified_new(cid,num,par,original_frags,adopted_frags,final_frags,newmarkers,old_to="",billtype="new-clause"):
    z=existing(cid,num,par);l=z["targetLawId"]
    assert check_frag(cid,"sourceOriginal",original_frags),(cid,"original")
    assert check_frag(cid,"sourceAdopted",adopted_frags),(cid,"adopted")
    assert check_frag(cid,"sourceFinal",final_frags),(cid,"final")
    rr,hr=history(l);aid=z["amendingLawId"];own=[r for r in rr if r["law_revision_id"].endswith("_"+aid)]
    assert own
    # First revision where selected exact component is present; predecessor must
    # predate introduction, rather than the same amendment's later phase.
    after=None
    for rv in own:
        rid=rv["law_revision_id"]
        j,r=law(rid,l);c=clause(j,num,par)
        if c and all(norm(m) in c for m in newmarkers):
            after=(rid,c,r,rv);break
    assert after,(cid,"new provision absent")
    rid,c,r,rv=after
    idx=next(i for i,x in enumerate(rr) if x["law_revision_id"]==own[0]["law_revision_id"])
    assert idx>0
    predecessor=rr[idx-1]["law_revision_id"];bj,br=law(predecessor,l)
    previous=clause(bj,num,par)
    if old_to:
        assert previous and not all(norm(m) in previous for m in newmarkers)
    else:assert previous is None,(cid,"prior same-number provision exists; do not claim new",predecessor)
    z.update(revisionBefore=predecessor,revisionAfter=rid,effectiveDate=rv.get("amendment_enforcement_date") or rid.split("_")[1],before_article="",before_paragraph="",after_article=num,after_paragraph=par,beforeClauseSha256="",afterClauseSha256=sha(c.encode()),mappingStatus="adopted-operation-and-version-confirmed",relation="direct-amendment-component",change_type="new",continuity_status="new-no-predecessor",bill_version_before=("原案の予定新第"+num+"条" if billtype=="rewrite-proposed-new" else "原案に当該成分なし"),bill_version_after="採択修正による第"+num+"条"+("第"+par+"項" if par else ""),proof_scope="原案・採択修正・公布法と法令履歴の該当成分を照合。旧法には当該成分の先行規定なし。",limit="施行版の当該成分の確認。変更レコード全体・採択理由の完全証明ではない。",evidenceURLs="|".join(sorted(set(z["evidenceURLs"].split("|")+[r["url"],br["url"],hr["url"]]))))
    details[cid].setdefault("strictConsolidatedProofs",[]).append({"bridgeURI":z["bridgeURI"],"before":br,"after":r,"history":hr,"oldNumberOccupied":previous is not None,"oldNumberOccupantSha256":sha(previous.encode()) if previous else "","originalAdoptedFinalAnchorsVerified":True})
    return z,bj,br
# Agriculture: two separate axes, real adopted operation and old occupant move.
ag="added-213-閣法-26-1"
z,bj,br=verified_new(ag,"30","",["第三十条","省力化等に資する新品種の育成"],["第三十条中","省力化又は多収化等","及び導入の促進"],["省力化又は多収化等に資する新品種の育成及び導入の促進","同条を第三十九条とする"],["多収化","導入の促進"],old_to="39",billtype="rewrite-proposed-new")
aj,ar=law(z["revisionAfter"],z["targetLawId"])
old30=clause(bj,"30");new39=clause(aj,"39")
assert old30 and new39 and "農産物" in old30 and "農産物" in new39 and "価格" in old30 and "価格" in new39
# The old article is not another LawLOD change and must not inherit the reason
# of the new productivity article. Separate graph node with no changeURI.
movement={"uri":str(N["agriculture-old-30-to-39"]),"targetLawId":z["targetLawId"],"before_article":"30","after_article":"39","revisionBefore":z["revisionBefore"],"revisionAfter":z["revisionAfter"],"change_type":"move-and-rewrite","continuity_status":"explicit-renumbering-confirmed","beforeClauseSha256":sha(old30.encode()),"afterClauseSha256":sha(new39.encode()),"evidenceURL":docset(ag)["sourceFinal"][0],"relatedSelectedChange":False,"limit":"番号移動の説明用。多収化の国会修正の理由リンクを付けない。"}
# Local autonomy: the original new article did not have the added paragraph.
# Tax: adopted amendment creates entirely new Article 41-16-2, paras 1-4.
# If a new source cannot be verified, fail closed per component; keep audit.
failures=[]
def attempt(*args,**kw):
    try:return verified_new(*args,**kw)
    except Exception as e:
        failures.append({"change":args[0],"article":args[1],"paragraph":args[2],"reason":str(e)[:180]})
        return None
attempt("added-213-閣法-31-1","252_26_5","4",["第二百五十二条の二十六の五"],["第二百五十二条の二十六の五に次の一項を加える","国会に報告するものとする"],["国会に報告するものとする"],["各大臣","国会に報告"])
for cid,par,mark in [("217-kaku-1-basic-deduction","1","基礎控除"),("217-kaku-1-year-end","2","第百九十条"),("217-kaku-1-pension-withholding","3","公的年金"),("217-kaku-1-pension-withholding","4","公的年金")]:
    attempt(cid,"41_16_2",par,["第四十一条の十六"],["第四十一条の十六の次に次の一条を加える",mark],["第四十一条の十六の二",mark],[mark])
# Exact published bill-level moves/new provisions for the teacher case.
teacher={
"217-kaku-9-working-hours":("3","","new",["附則第二条の次に","平均三十時間程度"],["平均三十時間程度"],"原案に当該新設規定なし"),
"217-kaku-9-class-size":("4","","new",["附則第二条の次に","三十五人"],["三十五人"],"原案に当該新設規定なし"),
"217-kaku-9-management":("5","","new",["附則第二条の次に","管理職員"],["管理職員"],"原案に当該新設規定なし"),
"217-kaku-9-work-survey":("6","","move-and-rewrite",["同条を附則第六条とし","勤務の状況について調査"],["勤務の状況について調査"],"原案附則第3条")
}
for cid,(art,par,typ,af,ff,bl) in teacher.items():
    hits=[r for r in bridges if r["changeId"]==cid and r["document_article"]==art and r["mappingStatus"]=="document-position-cross-source-confirmed"]
    if hits and check_frag(cid,"sourceAdopted",af) and check_frag(cid,"sourceFinal",ff):
        r=hits[0];r.update(change_type=typ,continuity_status="bill-operation-confirmed",bill_version_before=bl,bill_version_after="採択修正後・公布法附則第"+art+"条",proof_scope="採択修正の新設・移動指示と公布法の位置を確認。被改正法の条項履歴と区別。")
# Civil reference is explicit for Art 819, not a direct modification.
civil="added-213-閣法-47-2";ref_url=docset(civil)["sourceFinal"][0]
assert check_frag(civil,"sourceFinal",["新民法第八百十九条各項"])
cv=existing(civil,"819","1")
assert cv["revisionBefore"] and cv["revisionAfter"]
c0,cr0=clause_by_id(cv["targetLawId"],cv["revisionBefore"],"819","1")
c1,cr1=clause_by_id(cv["targetLawId"],cv["revisionAfter"],"819","1")
assert c0 and c1 and c0!=c1 and "双方又は一方" in c1
cv.update(mappingStatus="explicit-reference-and-versions-confirmed",relation="explicit-reference-not-direct-amendment",change_type="reference",continuity_status="referenced-provision-not-identity-claim",before_article="819",after_article="819",before_paragraph="1",after_paragraph="1",beforeClauseSha256=sha(c0.encode()),afterClauseSha256=sha(c1.encode()),limit="附則18条による民法819条各項の明示参照。周知規定が819条を改正したという意味ではない。",proof_scope="公布法の明示参照と法令版の実本文を確認。")
# Explicitly do not accept other old alleged references without proving target.
# For former proposed deletions, keep document chronology without a false repeal.
for cid in ("216-shu-6-disclosure","216-shu-6-payment"):
    for r in bridges:
        if r["changeId"]==cid and not r["targetLawId"] and not r["document_law_id"]:
            r.update(change_type="deleted-from-bill",continuity_status="no-enacted-counterpart-asserted",bill_version_before=R[cid]["article"],bill_version_after="当該原案規定の削除（既存法の廃止とは別）",limit="法案からの削除。別法による成立や現行法の廃止と同一視しない。")
# External awards dataset access and rights: record observed listing, do not
# access controlled IDR download or assert license based on page license.
award="https://idea.linkdata.org/idea/idea1s4030i"
folder="https://drive.google.com/drive/folders/1avzj2A7O9o9sVF6FCYljgI1uu43klyqL?usp=sharing"
policy="https://www.nii.ac.jp/dsc/idr/rdata/HANREI/documents/HANREI-policy.html"
external_access={}
for u in (award,folder,policy):
    _,tt,receipt=doc(u);external_access[u]=receipt
    if u==policy:external_access[u]["academicOnlyMarker"]="学術研究" in tt;external_access[u]["redistributionProhibitionMarker"]="再配布" in tt
# Actual independent official judgment and exam graph, joined through 819.
# The judgment is NOT attributed to the prize-winning database.
judgment_url="https://www.courts.go.jp/assets/hanrei/hanrei-pdf-90204.pdf"
jb,jr=get(judgment_url,15000000)
with fitz.open(stream=jb,filetype="pdf") as pdf:
    pages=[norm(pg.get_text()) for pg in pdf]
    assert len(pages)>1
    found=[i+1 for i,t in enumerate(pages) if "民法819条2項" in t or "民法819条第2項" in t]
    assert found and "平成31年(ワ)第7514号" in pages[0]
    jr.update(pages=len(pages),referencePages=found,reference="民法819条2項",decisionDate="2021-02-17",caseNumber="平成31年(ワ)第7514号")
# Exact civil-law versions at examination and judgment dates. History list
# gives date; preserve ambiguity if more than one revision at a boundary.
rr,hr=history("129AC0000000089")
def atdate(day,paragraph):
    eligible=[r for r in rr if (r.get("amendment_enforcement_date") or r["law_revision_id"].split("_")[1]).replace("-","")<=day.replace("-","")]
    # e-Gov historical coverage starts in 2017; do not pretend the 2015 revision is available.
    assert rr
    r=eligible[-1] if eligible else rr[0];rid=r["law_revision_id"];j,rec=law(rid,"129AC0000000089");t=clause(j,"819",paragraph)
    assert t and "一方" in t and "双方又は一方" not in t
    return {"date":day,"versionScope":"applicable-revision-observed" if eligible else "earliest-available-post-exam-comparison","revisionId":rid,"paragraph":paragraph,"article":"819","clauseSha256":sha(t.encode()),"response":rec}
exam_at=atdate("2015-05-17","1");case_at=atdate("2021-02-17","2")
# Verify exact external graph relationship, including actual TF->statement.
meta=prior_obs["external"]
zipurl="https://drive.usercontent.google.com/download?id=1kzGKVSv7shgE33KS1nlxrpkRyOkyBZGJ&export=download&confirm=t"
eb,er=get(zipurl,2000000);assert er["sha256"]==meta["zipSha256"]
with zipfile.ZipFile(io.BytesIO(eb)) as zz:
    assert zz.getinfo("barexam.ttl").file_size<50000000
    eg=Graph().parse(data=zz.read("barexam.ttl").decode("utf-8-sig"),format="turtle")
assert len(eg)==94840
item,tf,stmt=map(URIRef,[meta["item"],meta["tfQuestion"],meta["statement"]])
P=Namespace("http://ds.rois.ac.jp/barexam/property/")
assert (item,P.hasTFQuestion,tf) in eg
edges=[str(pr) for pr in eg.predicates(tf,stmt)]
# If graph doesn't link the exact statement directly, find a true shared node
# or record the identifier-only limit. No synthetic external triples.
statement_literals=[str(o) for s,pr,o in eg.triples((stmt,None,None)) if isinstance(o,Literal)]
s=norm(" ".join(statement_literals));assert "親権" in s and ("離婚" in s or "婚姻" in s)
ext={"awardDataset":award,"awardFolder":folder,"access":external_access,"awardDatasetReuse":"not-verified; public folder contents/license not established; no controlled IDR data used","officialJudgment":jr,"judgmentLawVersion":case_at,"examLawVersion":exam_at,"revisedCivilLaw":cr1,"examSource":er,"examGraphTriples":len(eg),"examItem":str(item),"examTF":str(tf),"examStatement":str(stmt),"tfToStatementPredicates":edges,"examStatementSha256":sha(s.encode()),"sourceWork":meta["sourceURL"],"license":meta["license"],"limit":"判決の参照条項と旧司法試験の論点、公布法の周知参照を法令ID・条番号で結合。判決が後の国会修正の原因であるとは認定しない。判例受賞作品のRDF自体は利用していない。"}
# The original award edition is CC BY 4.0, independent of the NII controlled
# dataset. The downloaded archive was real, but full parsing encountered
# malformed Turtle. A target-only receipt must contain an actual source edge
# linking the court record to its official identifier before a join is claimed.
ext["awardDatasetReuse"]="2024 original archive obtained; VoID CC BY 4.0 verified; strict full parse failed; no NII restricted data used"
ext["awardOriginalEdition"]={"version":"V1.1 (2024-12-12)","license":"https://creativecommons.org/licenses/by/4.0/","authors":"西野文人・佐藤健","archiveBytes":191776687,"voidURL":"https://drive.google.com/file/d/1y8jSDMCX0_lkc5lQ8Z4kADJ9EtoS7yth/view","voidSha256":"73548e2676d589f7480585c3c80e5587daa84d982c63775dadc7e6b726aa8aa9","readmeSha256":"63b8f6660898a73880551620d396a70586f0d15c8b92f0f1166a8effb10fa8c4","fullParseRun":"https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49444037937","targetProbeRun":"https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49444543974"}
award_graph=Graph();award_identity=None
receipt_path=Path("lawlod-review/award-case-receipt-2026-12-15.json")
if not receipt_path.exists():
    # Optional, exact CI artifact from the target-only source probe.
    import os,subprocess,tempfile
    if os.environ.get("GH_TOKEN"):
        try:
            temp=Path(tempfile.mkdtemp())
            subprocess.run(["gh","run","download","49444543974","-n","award-case-receipt","-D",str(temp)],check=True,timeout=35,stdout=subprocess.DEVNULL)
            receipt_path=temp/"receipt.json"
        except Exception:pass
if receipt_path.exists():
    ap=json.loads(receipt_path.read_bytes())
    assert ap["sourceWork"]==award and ap["license"]=="https://creativecommons.org/licenses/by/4.0/" and ap["void"]["sha256"]==ext["awardOriginalEdition"]["voidSha256"] and ap["archive"]["size"]==191776687
    ext["awardTargetProbe"]={"archive":ap["archive"],"members":ap["members"],"scope":ap["scope"],"candidateEdges":len(ap["candidateIRIEdges"])}
    # Only actual official-document URL edges or exact case-law clause IRIs.
    # Never publish other case metadata or unrelated parties' personal data.
    def is_case(u):
        return bool(re.search(r"[/#][TJD]0?90204$",u))
    def is_official(u):
        return bool(re.search(r"^https?://(?:www\.)?courts\.go\.jp/.*(?:hanrei-pdf-90204\.pdf|[?&]id=90204(?:$|&)|[/]90204(?:$|/))",u))
    def is_clause(u):
        v=urllib.parse.unquote(u)
        return ("129AC0000000089" in v or "民法" in v) and bool(re.search(r"(?:[/_#]|第)819(?:$|[/_#条])",v))
    for x in ap["candidateIRIEdges"]:
        if "o" not in x:continue
        a,b,c=x["s"],x["p"],x["o"]
        if is_case(a) and (is_official(c) or is_clause(c)):
            award_graph.add(tuple(map(URIRef,(a,b,c))))
            if is_official(c) and award_identity is None:award_identity=(a,b,c)
    # Explicit same-case law edge can establish the narrower clause-reference
    # join if the original resource ID convention and cited clause both match.
    if award_identity is None:
        for a,b,c in award_graph:
            if is_case(str(a)) and is_clause(str(c)):
                award_identity=tuple(map(str,(a,b,c)));break
    if award_identity:
        ext["awardDatasetReuse"]="exact target-only RDF edge retrieved from original CC BY 4.0 release; full archive not conformant"
        ext["awardIdentityEdge"]=list(award_identity)
        ext["awardIdentityScope"]="case identifier and official document URI or cited article IRI; independent PDF verifies exact paragraph"
        ext["limit"]=ext["limit"].replace("判例受賞作品のRDF自体は利用していない。","受賞版の対象判決の実RDF辺を限定再利用。")
        award_graph.serialize(p/"award-case-extract.ttl",format="turtle")

# Reconstruct current graph in place, preserving stable bridge resource IDs and
# all original reason judgments. Historical layer only in prior fixed commit.
G=Graph().parse(BASE/"foundation/foundation.ttl")
for u in list(G.subjects(RDF.type,N.ArticleBridge)):G.remove((u,None,None))
def add(u,k,v,iri=False):
    if v!="":G.add((u,N[k],URIRef(v) if iri else Literal(v)))
for r in bridges:
    u=URIRef(r["bridgeURI"]);G.add((u,RDF.type,N.ArticleBridge))
    for k,v in r.items():
        if k=="bridgeURI":continue
        if k=="evidenceURLs":
            for url in v.split("|"):
                if url:G.add((u,DCTERMS.source,URIRef(url)))
        else:add(u,k,v,k=="changeURI")
    # SHACL requires existing legal identity but not a fictional before article.
    assert r["changeURI"] and r["amendingLawId"] and r["amendment_operation"]
    if r["continuity_status"]=="new-no-predecessor":assert not r["before_article"] and not r["beforeClauseSha256"] and r["after_article"]
    if r["mappingStatus"]=="adopted-operation-and-version-confirmed":assert r["continuity_status"]=="new-no-predecessor"
mu=URIRef(movement["uri"]);G.add((mu,RDF.type,N.ProvisionMovement))
for k,v in movement.items():
    if k!="uri":add(mu,k,str(v),k=="evidenceURL")
assert not list(G.objects(mu,N.changeURI))
# Provenance graph for actual court PDF and historical exam context.
jnode=N["court-90204"];G.add((jnode,RDF.type,N.OfficialJudgmentReference))
for k,v in {"judgmentURL":judgment_url,"articleKey":"129AC0000000089/819","historicalRevision":case_at["revisionId"],"historicalParagraph":"2","decisionDate":"2021-02-17","referenceRole":"cited-law-not-cause-of-amendment","sourceSha256":jr["sha256"]}.items():add(jnode,k,v,k=="judgmentURL")
if award_identity:
    for t in award_graph:G.add(t)
    add(jnode,"awardCaseResource",award_identity[0],True);add(jnode,"awardEvidencePredicate",award_identity[1],True);add(jnode,"awardEvidenceObject",award_identity[2],True)
    G.add((jnode,DCTERMS.source,URIRef(award)))
    G.add((jnode,DCTERMS.license,URIRef("https://creativecommons.org/licenses/by/4.0/")))
e=N["exam-civil-819"];add(e,"examComparisonRevision",exam_at["revisionId"]);add(e,"examComparisonParagraph","1");add(e,"examVersionScope",exam_at["versionScope"])
# Actual external SPARQL uses both graphs + verified temporal association.
external_q="""PREFIX f: <"""+str(N)+""">
SELECT DISTINCT ?item ?tf ?statement ?examVersion ?judgment ?caseVersion ?revision ?change ?source WHERE {
 ?x a f:ExamLegalReference; f:examItem ?item; f:examTF ?tf; f:examStatement ?statement; f:examComparisonRevision ?examVersion; f:articleKey ?key; f:changeURI ?change .
 ?item <http://ds.rois.ac.jp/barexam/property/hasTFQuestion> ?tf .
 ?statement ?p ?literal . FILTER(isLiteral(?literal))
 ?j a f:OfficialJudgmentReference; f:articleKey ?key; f:judgmentURL ?judgment; f:historicalRevision ?caseVersion .
 ?b a f:ArticleBridge; f:articleKey ?key; f:changeURI ?change; f:mappingStatus "explicit-reference-and-versions-confirmed"; f:revisionAfter ?revision .
 ?r a f:CurrentReasonAssessment; f:changeURI ?change; f:sourceURL ?source .
} ORDER BY ?source"""
if award_identity:
    external_q=external_q.replace("?caseVersion ?revision","?caseVersion ?awardCase ?revision").replace(" ?b a f:ArticleBridge;", " ?j f:awardCaseResource ?awardCase; f:awardEvidencePredicate ?ap; f:awardEvidenceObject ?ao .\n ?awardCase ?ap ?ao .\n ?b a f:ArticleBridge;")
erows=list((G+eg).query(external_q));assert erows
ext["actualExternalQuery"]=external_q;ext["actualExternalResultRows"]=len(erows)
# No external copyrighted literal output. Query results consist of identifiers.
put("external-real-input.rq",external_q+"\n")
dump(p/"external-continuity-results.json",{"source":ext,"rows":[[str(v) for v in rr] for rr in erows]})
# Final interface: actual law and bill axes remain separate.
write("article-bridge.csv",bridges)
index=defaultdict(list)
for r in bridges:
    if r["articleKey"]:index[r["articleKey"]].append(dict(r,title=R[r["changeId"]]["title"],reasons=AR[r["changeId"]]))
dump(p/"article-index.json",{"edition":ED,"keyFormat":"lawId/article for consolidated law; lawId/main/article or lawId/supp/article for promulgated document","entries":dict(sorted(index.items())),"continuityWarning":"Same article number is not evidence of identical legal provision."})
matrix=read("foundation/all-95-mapping-status.csv")
for r in matrix:
    cid=r["changeId"];zz=[x for x in bridges if x["changeId"]==cid]
    r.update(mappingRows=len(zz),verifiedVersionRows=sum(x["mappingStatus"] in ("adopted-operation-and-version-confirmed","explicit-reference-and-versions-confirmed") for x in zz),mappingStatus="|".join(sorted({x["mappingStatus"] for x in zz})),verifiedDocumentPositions=sum(x["mappingStatus"]=="document-position-cross-source-confirmed" for x in zz),strictDirectRows=sum(x["mappingStatus"]=="adopted-operation-and-version-confirmed" for x in zz),billOperationsConfirmed=sum(x["continuity_status"]=="bill-operation-confirmed" for x in zz),sourceDocumentsRetrieved=sum(bool(v.get("sha256")) for a in details[cid]["documents"].values() for v in a),authorConfirmation="not-recorded")
write("all-95-mapping-status.csv",matrix)
dump(p/"continuity-source-receipts.json",{"baseManifestSha256":PIN,"documents":{u:r for u,(t,r) in D.items()},"records":details,"movement":movement,"failedStrictComponents":failures,"priorFoundationCommit":"4a03192517374402fc50205dd0339f2087d8b3c4"})
# No stale source-observations as current. Preserve the former values only via
# pinned old commit. New receipts point to exact evidence.
dump(p/"source-observations.json",{"edition":ED,"previousEdition":"4a03192517374402fc50205dd0339f2087d8b3c4","currentContinuityReceipts":"continuity-source-receipts.json","external":ext,"warning":"The prior edition's same-number clause observations were not continuity proof."})
# Queries: browser examples and executed results are generated from this graph.
pre="PREFIX f: <"+str(N)+">\n"
queries={}
for name in ("mixed-source","source-scope","multiple-reasons","unknown"):
    queries[name]=(p/(name+".rq")).read_text()
queries["reverse"]=pre+"""SELECT ?key ?title ?status ?relation ?type ?continuity ?before ?after ?source WHERE {
 ?b a f:ArticleBridge; f:articleKey ?key; f:changeURI ?c; f:mappingStatus ?status; f:relation ?relation; f:change_type ?type; f:continuity_status ?continuity .
 OPTIONAL { ?b f:before_article ?before } OPTIONAL { ?b f:after_article ?after } ?c f:title ?title .
 ?a a f:CurrentReasonAssessment; f:changeURI ?c; f:sourceURL ?source .
} ORDER BY ?key ?title ?source"""
queries["external"]=pre+"""SELECT ?exam ?examVersion ?judgment ?caseVersion ?title ?after ?source WHERE {
 ?x a f:ExamLegalReference; f:examItem ?exam; f:articleKey ?key; f:changeURI ?c; f:examComparisonRevision ?examVersion .
 ?j a f:OfficialJudgmentReference; f:articleKey ?key; f:judgmentURL ?judgment; f:historicalRevision ?caseVersion .
 ?b a f:ArticleBridge; f:articleKey ?key; f:changeURI ?c; f:mappingStatus "explicit-reference-and-versions-confirmed"; f:revisionAfter ?after .
 ?c f:title ?title . ?r a f:CurrentReasonAssessment; f:changeURI ?c; f:sourceURL ?source .
} ORDER BY ?source"""
if award_identity:
    queries["external"]=queries["external"].replace("?caseVersion ?title","?caseVersion ?awardCase ?title").replace(" ?b a f:ArticleBridge;", " ?j f:awardCaseResource ?awardCase; f:awardEvidencePredicate ?ap; f:awardEvidenceObject ?ao .\n ?awardCase ?ap ?ao .\n ?b a f:ArticleBridge;")
queries["continuity"]=pre+"""SELECT ?law ?before ?after ?type ?status WHERE {
 ?m a f:ProvisionMovement; f:targetLawId ?law; f:before_article ?before; f:after_article ?after; f:change_type ?type; f:continuity_status ?status .
 UNION_DUMMY
}""".replace(" UNION_DUMMY","")
# SPARQL syntax direct movement query.
queries["continuity"]=pre+"""SELECT ?law ?before ?after ?type ?status WHERE {
 ?m a f:ProvisionMovement; f:targetLawId ?law; f:before_article ?before; f:after_article ?after; f:change_type ?type; f:continuity_status ?status .
}"""
qr={}
for k,q in queries.items():
    put(k+".rq",q.rstrip()+"\n");rs=G.query(q);qr[k]={"columns":[str(v) for v in rs.vars],"rows":[[str(v) if v is not None else "" for v in row] for row in rs]}
assert qr["continuity"]["rows"]==[["411AC0000000106","30","39","move-and-rewrite","explicit-renumbering-confirmed"]]
assert qr["external"]["rows"] and qr["mixed-source"]["rows"] and qr["reverse"]["rows"]
dump(p/"query-results.json",qr)
G.serialize(p/"foundation.ttl",format="turtle");G.serialize(p/"foundation.jsonld",format="json-ld")
assert set(Graph().parse(p/"foundation.ttl"))==set(G)==set(Graph().parse(p/"foundation.jsonld",format="json-ld"))
# Stronger SHACL: shape requires continuity and operation fields; conditional
# test ensures new rows cannot assert a predecessor. Verify invalid data fails.
SH=Namespace("http://www.w3.org/ns/shacl#")
sh=Graph().parse(p/"shapes.ttl")
shape=N.ArticleBridgeShape
for key in ("change_type","continuity_status","amendment_operation","proof_scope","bill_version_before","bill_version_after"):
    node=N["ArticleBridgeShape-"+key];sh.add((shape,SH.property,node));sh.add((node,SH.path,N[key]));sh.add((node,SH.minCount,Literal(1)));sh.add((node,SH.maxCount,Literal(1)))
constraint=N.NewProvisionShape;sh.add((constraint,RDF.type,SH.NodeShape));sh.add((constraint,SH.targetClass,N.ArticleBridge))
sp=N.NewProvisionConstraint;sh.add((constraint,SH.sparql,sp));sh.add((sp,SH.message,Literal("A new provision must not claim an old article or old clause hash.")))
sh.add((sp,SH.select,Literal("SELECT $this WHERE { $this <"+str(N.continuity_status)+"> \"new-no-predecessor\" . { $this <"+str(N.before_article)+"> ?x } UNION { $this <"+str(N.beforeClauseSha256)+"> ?x } }")))
sh.serialize(p/"shapes.ttl",format="turtle")
ok,report,rt=validate(G,shacl_graph=sh,advanced=True);assert ok,rt
report.serialize(p/"shacl-report.ttl",format="turtle")
bad=Graph()
for t in G:bad.add(t)
bad.add((URIRef(z["bridgeURI"]),N.before_article,Literal("30")))
assert not validate(bad,shacl_graph=sh,advanced=True)[0]
# Final public statistics. Distinct records/bills and rows are not conflated.
strict=[r for r in bridges if r["mappingStatus"]=="adopted-operation-and-version-confirmed"]
positions=[r for r in bridges if r["mappingStatus"]=="document-position-cross-source-confirmed"]
refrows=[r for r in bridges if r["mappingStatus"]=="explicit-reference-and-versions-confirmed"]
results={"edition":ED,"baseManifest":PIN,"selectedChanges":95,"reasonLinks":213,"bridgeRows":len(bridges),"strictDirectRows":len(strict),"strictDirectChanges":len({r["changeId"] for r in strict}),"strictDirectBills":len({r["billId"] for r in strict}),"documentPositionRows":len(positions),"documentPositionChanges":len({r["changeId"] for r in positions}),"documentPositionBills":len({r["billId"] for r in positions}),"explicitReferenceRows":len(refrows),"documentSourcesRetrieved":sum("sha256" in r for _,r in D.values()),"documentSourcesTargeted":len(D),"billOperationConfirmedRows":sum(r["continuity_status"]=="bill-operation-confirmed" for r in bridges),"currentGraphTriples":len(G),"shaclConforms":True,"negativeSHACLTest":True,"queryRows":{k:len(v["rows"]) for k,v in qr.items()},"externalRealJoinRows":len(erows),"historicalRecordMixed":[17,32],"speechSpecificMixed":[5,24],"humanAuthorConfirmed":0,"awardJudgmentDatasetJoinVerified":bool(award_identity),"officialJudgmentJoinVerified":True,"limitations":["公布法の文書位置と被改正法の履歴を区別。","旧同番号比較は連続性を示さないため候補に戻した。","原案からの削除は既存法の廃止ではない。","未確認の条項対応と本人確認を認定しない。"]}
dump(p/"results.json",results)
# Update front and foundation, with exact counts and accessible links.
def link(url,label):return '<a href="'+h(url)+'" rel="noreferrer">'+h(label)+'</a>'
f=OUT/"index.html";s=f.read_text()
s=re.sub(r'<section><h2>法令の条項から変更理由を調べる</h2>.*?</section>',"",s,count=1,flags=re.S)
feature='<section id="legal-foundation"><h2>法律情報をつなぐ立法過程LOD</h2><p>法令の条項・法令版から国会での変更経緯と理由資料を調べることができます。同じ番号でも別の規定の場合を区別します。</p><p><a href="foundation/index.html">法令条項から逆引き・他のLODとの連携</a> ／ <a href="foundation/query.html">SPARQL実行</a> ／ <a href="foundation/all-95-mapping-status.csv">全95件の対応状況</a></p></section>'
assert "</form>" in s;s=s.replace("</form>","</form>"+feature,1);f.write_text(s)
f=p/"index.html";s=f.read_text()
start=s.index("<section><h2>法令条項から逆引き");end=s.index("</section>",start)+len("</section>")
new='<section><h2>法令条項から逆引き</h2><p>全95変更の対応可否を記録。公布法の文書位置を照合した変更は'+str(results["documentPositionChanges"])+'件（'+str(results["documentPositionRows"])+'行）、採択修正と法令履歴を厳密に照合した直接改正成分は'+str(results["strictDirectRows"])+'行・'+str(results["strictDirectChanges"])+'変更・'+str(results["strictDirectBills"])+'法案です。前版の14行は同番号比較を含むため同一の確定件数として引き継ぎません。</p><label for="key">法令ID / 条番号（公布法内位置は lawId/main/article または lawId/supp/article）</label><input id="key" value="129AC0000000089/819"><button id="find">調べる</button><div id="lookup" role="status"></div><p>'+link("all-95-mapping-status.csv","全95変更の確認状況")+' ／ '+link("article-bridge.csv","位置・新設・移動・根拠表")+'</p></section>'
new+='<section><h2>条番号の移動と新設を区別する</h2><div class="scroll"><table><thead><tr><th>比較軸</th><th>前</th><th>後</th><th>判定</th></tr></thead><tbody><tr><td>施行法の履歴</td><td>旧30条（農産物価格）</td><td>39条</td><td>移動・文言変更</td></tr><tr><td>施行法の履歴</td><td>先行規定なし</td><td>新30条（生産性向上）</td><td>新設</td></tr><tr><td>国会の修正</td><td>原案の新30条</td><td>成立法の新30条</td><td>多収化・導入促進の追加</td></tr></tbody></table></div><p>旧30条の移動先と新30条を同一視しない。旧30条→39条には多収化修正の理由を付与していません。'+link(movement["evidenceURL"],"公布法")+' ／ '+link(docset(ag)["sourceAdopted"][0],"採択修正案")+' ／ '+link("continuity-source-receipts.json","取得・照合記録")+'</p></section>'
s=s[:start]+new+s[end:]
s=s.replace("検証済みの直接改正成分と参照条項、未確認の位置を混同しません。","施行法の条項履歴、公布法内の文書位置、国会の原案・採択修正、参照条項を区別します。")
# Replace old external description with exact new case/exam chronology.
a=s.index('<section><h2>受賞作品「司法試験問題LOD」');b=s.index("</section>",a)+len("</section>")
s=s[:a]+'<section><h2>司法試験・判決・立法過程を法令版で接続</h2><p>2015年司法試験民法第29問第3ステートメントは民法819条1項に関する論点。e-Govの履歴提供範囲外のため2015年時点の版IDは未確認であり、取得可能な最古版を旧法比較用に使用します。2021年2月17日判決は旧819条2項を参照。2026年施行の819条と、それを明示参照する令和6年法律第33号附則18条を区別して結合します。旧設問の再採点や判決が法改正の原因だったとの認定はしません。</p><p>'+link(judgment_url,"裁判所公開判決（実PDF）")+' ／ '+link(meta["sourceURL"],"司法試験問題LOD")+' ／ '+link("external-continuity-results.json","外部RDF実結合・歴史版・判決出典")+'。外部グラフ94,840トリプルを実取得し横断SPARQLを実行しました。</p><p>2024年度受賞「日本の判例データ」の原版ZIPを取得し、VoIDのCC BY 4.0を確認しました。全件の厳密パースは元データの構文エラーで失敗しました。IDRの研究限定データは使用しません。'+("対象判決の受賞版RDF辺を実際に取り出し、一次資料と併せて横断結合しました。"+link("award-case-extract.ttl","限定再利用したRDF")+"。" if award_identity else "対象判決の受賞版RDF実結合は未確定です。裁判所の一次資料からの接続とは区別します。")+''+link(award,"受賞作品")+' ／ '+link(policy,"IDR利用規約")+'</p></section>'+s[b:]
f.write_text(s)
f=p/"query.html";s=f.read_text().replace('</select>','<option value="continuity">明示された条番号の移動</option></select>',1);f.write_text(s)
# Local lookup exposes distinct axes and status; search term never transmitted.
f=p/"lookup.js";s=f.read_text()
s=s.replace('x.relation+" / "+x.mappingStatus+" / "+(x.revisionBefore||"前版未確認")+" → "+(x.revisionAfter||"後版未確認")','x.relation+" / "+x.mappingStatus+" / "+x.change_type+" / "+x.continuity_status+" / "+(x.before_article||"先行条項未認定")+" → "+(x.after_article||x.document_article||"未確認")+" / "+(x.document_revision_id||x.revisionAfter||"版未確認")')
f.write_text(s)
# Link every current detail to a record-specific table. The original reason
# block remains unchanged; no new incorrect causal edges.
for cid,c in C.items():
    f=OUT/urllib.parse.unquote(urllib.parse.urlsplit(c["changeURI"]).path.removeprefix("/lawlod/"))/"index.html"
    insert(f,'<section><h2>法令版・条項の対応状況（現行版）</h2><p>'+link("../../../foundation/index.html","現行の逆引きと連続性の説明")+' ／ '+link("../../../foundation/all-95-mapping-status.csv","全95件の確認状況")+'。変更と根拠資料の関係は、条項の法的同一性とは別です。</p></section>')
insert(OUT/"quality.html",'<section><h2>条番号の連続性の修正</h2><p>同番号比較を同一規定の改正とは扱いません。前版の直接改正14行は過去の差分観測として留保し、現行版では原案・採択修正・公布法・法令履歴の照合水準を分離しています。<a href="foundation/index.html">現行版の確認範囲</a>。</p></section>')
# Rebuild documentation; old construction scripts are explicitly historical.
put("CONTINUITY.md","""# 連続性対応の現行版
旧 Foundation版は固定コミット 4a03192517374402fc50205dd0339f2087d8b3c4。
旧版の同番号差分は同一規定の証明ではない。新版の article-bridge.csv は
before_article/after_article、change_type、continuity_status、amendment_operation、
bill_version_before/bill_version_after を含む。文書位置は document_* 列に分離。
document-position-cross-source-confirmed は公布文書位置のe-Gov本文断片照合であり、
採択修正や被改正法の連続性を保証しない。adopted-operation-and-version-confirmed は
指定成分の採択修正と法令版を照合したもの。参照条項は別の関係。
source-observations.json と continuity-source-receipts.json が現行の来歴。
build.py/probe.py は旧 Foundation 版の再現用。現行の構築コードは continuity-build.py。
作者本人の確認は未記録。独立査読は認定しない。受賞判例LODの利用可否と限定再利用の有無は external-continuity-results.json を参照。
""")
shutil.copy2(Path(__file__),p/"continuity-build.py")
m=json.loads((OUT/"publication-manifest.json").read_bytes());m["previousManifestSha256"]=PIN;m["edition"]=ED;m["foundation"]=results
cat=json.loads((OUT/"api/v1/catalog.json").read_bytes());cat["edition"]=ED;cat["foundation"]["resultsSummary"]=results;cat["foundation"]["continuityReceipts"]=URL+"foundation/continuity-source-receipts.json";cat["foundation"]["externalContinuity"]=URL+"foundation/external-continuity-results.json";dump(OUT/"api/v1/catalog.json",cat)
for n in ("changes.csv","links.csv","bills.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt","review/study/results.json","reuse-study/analysis.json","foundation/current-reason-assessments.csv"):
    assert sha((OUT/n).read_bytes())==old["files"][n]["sha256"],n
m=pack(OUT,m)
assert set(old["files"]).issubset(m["files"])
print("CONTINUITY_BUILD "+json.dumps(dict(results,files=len(m["files"]),manifestSha256=sha((OUT/"publication-manifest.json").read_bytes()),zipSha256=sha((OUT/"LawLOD_PUBLIC.zip").read_bytes())),ensure_ascii=False),flush=True)
