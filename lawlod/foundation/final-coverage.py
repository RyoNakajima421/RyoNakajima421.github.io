#!/usr/bin/env python3
"""Audit every selected change against the pinned official source triplet.
Separate source document locations, adopted instructions, and legal identity.
Do not upgrade a candidate based on matching article numbers alone."""
import csv,hashlib,html,io,json,re,shutil,sys,urllib.request,urllib.parse,unicodedata,zipfile
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict,Counter
from pathlib import Path
from bs4 import BeautifulSoup
from rdflib import Graph,Namespace,URIRef,Literal
from rdflib.namespace import RDF,DCTERMS
from pyshacl import validate
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert
BASE=Path("lawlod");OUT=Path(sys.argv[1]);PIN="940f93408f8fe9331f7fdfe52dda19104e476e6e994f36c9487cc44077db18ed"
URL="https://ryonakajima421.github.io/lawlod/";ED="R6.11-public-projection-9-final-coverage"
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



# Close the five records that had no verified component in the previous edition.
# Treat a deletion from a bill as an evidenced disposition, not an enacted clause.
bridges=read("foundation/article-bridge.csv");matrix=read("foundation/all-95-mapping-status.csv")
R={r["changeId"]:r for r in read("readable-changes.csv")}
A=read("foundation/current-reason-assessments.csv");AR=defaultdict(list)
for a in A:AR[a["changeId"]].append(a)
receipt=json.loads((p/"continuity-source-receipts.json").read_bytes());details=receipt["records"]
audit=json.loads((p/"expanded-source-audit.json").read_bytes())
res=json.loads((p/"results.json").read_bytes())
assert res["recordsWithAnyVerifiedComponent"]==90
targets=["216-shu-6-disclosure","216-shu-6-payment","A-221-kaku-41-property-rules","added-221-閣法-41-1","added-213-閣法-34-1"]
extra=["217-kaku-30-secrecy","217-kaku-50-deterrence","217-kaku-21-beds","217-kaku-21-records"]
urls=sorted({a["url"] for cid in targets+extra for rr in details[cid]["documents"].values() for a in rr})
def getdoc(u):
    _,t,r=doc(u);assert t and r["sha256"]==receipt["documents"][u]["sha256"],u
    return u,(t,r)
with ThreadPoolExecutor(max_workers=8) as ex:D=dict(ex.map(getdoc,urls))
def refs(cid,role):return [a["url"] for a in details[cid]["documents"][role]]
def txt(cid,role):return "".join(D[u][0] for u in refs(cid,role))
def has(s,*v):return all(norm(x) in s for x in v)
def span(t,start,end):
    start,end=norm(start),norm(end);assert t.count(start)==1,(start,t.count(start))
    a=t.index(start);b=t.index(end,a+len(start));return t[a:b]
def b0(cid):
    z=[r for r in bridges if r["changeId"]==cid and not r["articleKey"]]
    assert len(z)==1,(cid,len(z));return z[0]
def srcurls(cid,more=()):
    return "|".join(sorted(set([a["url"] for rr in details[cid]["documents"].values() for a in rr]+list(more))))
proofs=[];failures=[]
for cid,markers,adopted in [
    ("216-shu-6-disclosure",["公開方法工夫支出","第十三条の二を次のように改める"],["第一条の前の見出し及び同条を削る","附則第二条の前の見出し及び同条を削る","第三条のうち政治資金規正法の一部を改正する法律附則第五条第四項の改正規定中"]),
    ("216-shu-6-payment",["第八条の二の二","渡切りの方法によつては"],["第一条の前の見出し及び同条を削る"])]:
    o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
    assert has(o,*markers) and has(a,*adopted) and has(a,"第二条を第一条とし")
    assert not has(f,*markers),(cid,"proposed language remains")
    z=b0(cid);z.update(mappingStatus="bill-deletion-confirmed",relation="deleted-proposed-provision",change_type="deleted-from-bill",continuity_status="no-enacted-counterpart-asserted",articleKey=z["amendingLawId"]+"/bill-original/1",evidenceURLs=srcurls(cid),proof_scope="原案の対象規定、採択修正による原案第1条等の削除指示、公布法に当該原案規定がないことを照合。",limit="この法案からの削除であり、他の成立法案による規定の成立又は既存法の廃止とは別。")
    proofs.append({"changeId":cid,"bridgeURI":z["bridgeURI"],"status":"bill-deletion-confirmed","sourceURLs":z["evidenceURLs"],"originalMarkerHashes":[sha(norm(x).encode()) for x in markers],"adoptedInstructionHashes":[sha(norm(x).encode()) for x in adopted],"enactedCounterpartAsserted":False})
# Target-law revision retrieval, distinguish the first own amendment phase
# and later phases; dates in future revisions are API labels, not current law.
lc={};hc={}
def load(rid,l):
    if (rid,l) not in lc:lc[rid,l]=law(rid,l)
    return lc[rid,l]
def versions(l,aid):
    if l not in hc:hc[l]=history(l)
    rr,hr=hc[l];own=[x for x in rr if x["law_revision_id"].endswith("_"+aid)]
    assert own,"no revision introduced by amending law";idx=rr.index(own[0]);assert idx>0
    pre=rr[idx-1]["law_revision_id"];bj,br=load(pre,l)
    return pre,bj,br,own,hr
def item(j,art,n):
    a=legal_articles(j,"main").get(art)
    if not a:return None
    nodes=[x for y in children(a) if y.get("tag")=="Paragraph" for x in children(y) if x.get("tag")=="Item" and x.get("attr",{}).get("Num")==n]
    return norm("".join(text(v) for v in walk(nodes[0]) if v.get("tag")=="Sentence")) if len(nodes)==1 else None
def verified_target(cid,z,l,art,par,selector,source_final,proof_description):
    # Source proof remains valid even if a future e-Gov body is unavailable.
    z.update(targetLawId=l,article=art,paragraph=par,articleKey=l+"/"+art,after_article=art,after_paragraph=par,mappingStatus="adopted-bill-and-promulgated-component-confirmed",relation="direct-amendment-component",change_type="new-in-promulgated-instruction",continuity_status="enacted-operation-confirmed-version-unresolved",proof_scope=proof_description,limit="公布法の対象成分を確認。法令版が確認されるまで施行済みとは扱わない。",evidenceURLs=srcurls(cid))
    pr={"changeId":cid,"bridgeURI":z["bridgeURI"],"sourceScope":"original-adopted-promulgated exact component","sourceURLs":z["evidenceURLs"],"status":z["mappingStatus"]}
    try:
        pre,bj,br,own,hr=versions(l,z["amendingLawId"])
        assert clause(bj,art) is None,"old same-number article exists: keep source-confirmed only"
        for v in own:
            rid=v["law_revision_id"];aj,ar=load(rid,l);t=selector(aj)
            if t and source_final(t):break
        else:raise AssertionError("matching target component missing")
        date=v.get("amendment_enforcement_date") or rid.split("_")[1]
        z.update(revisionBefore=pre,revisionAfter=rid,effectiveDate=date,before_article="",before_paragraph="",beforeClauseSha256="",afterClauseSha256=sha(t.encode()),mappingStatus="adopted-operation-and-version-confirmed",continuity_status="new-no-predecessor",change_type="new",limit="選定成分の新設と法令版の照合。未施行版は現行法と区別。政策効果や理由全体は認定しない。",evidenceURLs=srcurls(cid,[hr["url"],br["url"],ar["url"]]))
        pr.update(status=z["mappingStatus"],before=br,after=ar,history=hr,oldArticleAbsent=True,revisionStatus=v.get("current_revision_status",""),dateLabel=date)
    except Exception as e:pr["versionLimit"]=str(e)[:180]
    proofs.append(pr)
# New chapter in platform law: compare the exact Article 28 passage rather
# than a generic phrase elsewhere in the bill.
cid="added-213-閣法-34-1";o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
oo=span(o,"第二十八条大規模特定電気通信役務提供者は","第二十九条総務大臣は")
ff=span(f,"第二十八条大規模特定電気通信役務提供者は","第二十九条総務大臣は")
assert has(a,"第二十八条第四号中","同号を同条第六号とし","同条第三号の次に次の二号を加える")
marks=[("4","送信防止措置の実施状況（前三号に掲げる事項を除く。）"),("5","前各号に掲げる事項について自ら行った評価")]
assert all(norm(m) not in oo and has(ff,m) and has(a,m) for n,m in marks)
base=b0(cid)
for i,(n,m) in enumerate(marks):
    z=base if i==0 else dict(base,bridgeURI=str(N["final-item-"+sha((cid+"|"+n).encode())[:24]]))
    if i:bridges.append(z)
    z["amendmentDocumentLocator"]="改正後第28条第"+n+"号";z["bill_version_before"]="原案第28条に当該号なし";z["bill_version_after"]="採択修正により第28条第"+n+"号を追加"
    verified_target(cid,z,"413AC0000000137","28","1",lambda j,n=n:item(j,"28",n),lambda t,m=m:norm(m) in t,"原案・採択修正の2号挿入指示・公布法第28条の当該号を確認。")
# The new Article 97 is a provision in an added chapter. Compare the full
# proposed and final article span after applying the three adopted edits.
cid="A-221-kaku-41-property-rules";o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
oo=span(o,"第九十七条内閣総理大臣は","第九十八条")
ff=span(f,"第九十七条内閣総理大臣は","第九十八条")
assert has(a,"第五章の次に一章を加える改正規定のうち第九十七条","及び同法第十九条において準用する同法第二十二条","無償で","及び第二十三条から第二十五条まで")
assert has(oo,"及び同法第十九条において準用する同法第二十二条","無償で","、第二十四条及び第二十五条")
assert not has(ff,"及び同法第十九条において準用する同法第二十二条") and not has(ff,"無償で") and has(ff,"及び第二十三条から第二十五条まで")
assert has(o,"行政財産の無償貸付け") and has(f,"行政財産の貸付け")
# Check the complete provision body, ignoring the next article's caption.
body=oo.split(norm("（主務省令への委任）"))[0]
finalbody=ff.split(norm("（主務省令への委任）"))[0]
expected=body.replace(norm("及び同法第十九条において準用する同法第二十二条"),"").replace(norm("無償で"),"").replace(norm("、第二十四条及び第二十五条"),norm("及び第二十三条から第二十五条まで"))
assert expected==finalbody,"Article 97 full replay mismatch"
for cid,pars in [("A-221-kaku-41-property-rules",["1","2"]),("added-221-閣法-41-1",["1"])]:
    base=b0(cid)
    for i,par in enumerate(pars):
        z=base if i==0 else dict(base,bridgeURI=str(N["final-paragraph-"+sha((cid+"|"+par).encode())[:24]]))
        if i:bridges.append(z)
        z["amendmentDocumentLocator"]="改正後第97条第"+par+"項";z["bill_version_before"]="原案の新第97条";z["bill_version_after"]="採択修正により新第97条の貸付け規定を変更"
        marker="及び第二十三条から第二十五条まで" if par=="2" else "を機構に貸し付けることができる"
        verified_target(cid,z,"420AC0100000063","97",par,lambda j,par=par:clause(j,"97",par),lambda t,marker=marker:has(t,marker) and not has(t,"無償で"),"原案の新第97条に採択修正の3操作を適用し、公布法第97条全文と一致。")
# Revisit the four introduced components with previous number occupancy.
# Exact insertion commands establish new components; do not claim the old
# occupant's destination without a separate renumbering proof.
for z in bridges:
    if z["mappingStatus"]!="adopted-component-version-confirmed-continuity-unresolved":continue
    cid=z["changeId"];l=z["targetLawId"];art=z["article"];par=z["paragraph"]
    try:
        o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
        if cid=="217-kaku-30-secrecy":
            lab="第二百十八条" if art=="218" else "第二百十九条"
            assert has(a,lab+"第二項の次に一項を加える改正規定のうち第三項")
            assert any(has(f,x) for x in (lab+"第二項の次に次の一項を加える",lab+"第二項の次に一項を加える",lab+"第二項中")) and has(o,lab+"第二項")
            mark="一年を超えない期間を定めて" if art=="218" else "漏らしてはならない旨を命ずる期間"
        else:
            assert has(a,"第三十条の三を第三十二条とし、同条の次に二条を加える")
            assert any(has(f,x) for x in ("第三十条の三を第三十二条とし、同条の次に次の二条を加える","第三十二条の次に次の二条を加える"))
            mark="その抑止のための措置" if art=="33" else "顧客等言動に"
        bj,br=load(z["revisionBefore"],l);aj,ar=load(z["revisionAfter"],l);prev=clause(bj,art,par);cur=clause(aj,art,par)
        assert prev and cur and not has(prev,mark) and has(cur,mark)
        # Exact insertion in the promulgated text required, not a replacement.
        if cid=="217-kaku-30-secrecy":
            assert any(has(f,x) for x in (lab+"第二項の次に次の一項を加える",lab+"第二項の次に一項を加える")),"insertion command not localized"
        z.update(mappingStatus="adopted-operation-and-version-confirmed",change_type="new",continuity_status="new-no-predecessor",before_article="",before_paragraph="",beforeClauseSha256="",afterClauseSha256=sha(cur.encode()),proof_scope="原案・採択修正・公布法の新設指示と法令版の対象成分を照合。旧同番号の先行規定は別の規定であり移動先はこの行で認定しない。",evidenceURLs=srcurls(cid,[br["url"],ar["url"]]))
        proofs.append({"changeId":cid,"bridgeURI":z["bridgeURI"],"status":z["mappingStatus"],"oldNumberOccupantSha256":sha(prev.encode()),"before":br,"after":ar,"newInsertionCommandVerified":True})
    except Exception as e:failures.append({"changeId":cid,"article":art,"paragraph":par,"reason":str(e)[:180]})
# Update all representations and source-audit query, including explicit
# dispositions. No fabricated author or independent reviewer records.
def ispos(r):return r["mappingStatus"] in ("official-document-position-confirmed","document-position-cross-source-confirmed")
def strict(r):return r["mappingStatus"]=="adopted-operation-and-version-confirmed"
def ref(r):return r["mappingStatus"]=="explicit-reference-and-versions-confirmed"
def comp(r):return r["mappingStatus"] in ("adopted-component-version-confirmed-continuity-unresolved","adopted-bill-and-promulgated-component-confirmed")
def deleted(r):return r["mappingStatus"]=="bill-deletion-confirmed"
by=defaultdict(list)
for r in bridges:by[r["changeId"]].append(r)
assert len(by)==95 and len({r["bridgeURI"] for r in bridges})==len(bridges)
verified={cid for cid,rr in by.items() if any(ispos(r) or strict(r) or ref(r) or comp(r) or deleted(r) for r in rr)}
assert len(verified)==95,(95-len(verified),set(by)-verified)
for r in matrix:
    zz=by[r["changeId"]];r.update(mappingRows=len(zz),mappingStatus="|".join(sorted({x["mappingStatus"] for x in zz})),verifiedVersionRows=sum(strict(x) or ref(x) for x in zz),verifiedDocumentPositions=sum(ispos(x) for x in zz),strictDirectRows=sum(strict(x) for x in zz),versionComponentContinuityUnresolvedRows=sum(comp(x) for x in zz),billDeletionConfirmedRows=sum(deleted(x) for x in zz),verifiedComponentOrDisposition="yes")
write("all-95-mapping-status.csv",matrix);write("article-bridge.csv",bridges)
idx=defaultdict(list)
for r in bridges:
    if r["articleKey"]:idx[r["articleKey"]].append(dict(r,title=R[r["changeId"]]["title"],reasons=AR[r["changeId"]]))
ix=json.loads((p/"article-index.json").read_bytes());ix.update(edition=ED,entries=dict(sorted(idx.items())),keyFormat="lawId/article (target law); lawId/main/article or lawId/supp/article (promulgated document); lawId/bill-original/article (deleted proposal)");dump(p/"article-index.json",ix)
audit["finalResidualCoverage"]={"previousEdition":res["edition"],"officialDocumentsRechecked":len(D),"proofs":proofs,"continuityStillUnresolved":failures,"recordsWithVerifiedComponentOrDisposition":95,"allComponentsFullyCertified":False}
audit["edition"]=ED;dump(p/"expanded-source-audit.json",audit)
G=Graph().parse(p/"foundation.ttl")
for u in list(G.subjects(RDF.type,N.ArticleBridge)):G.remove((u,None,None))
for r in bridges:
    u=URIRef(r["bridgeURI"]);G.add((u,RDF.type,N.ArticleBridge))
    for k,v in r.items():
        if not v or k=="bridgeURI":continue
        if k=="evidenceURLs":
            for e in v.split("|"):
                if e:G.add((u,DCTERMS.source,URIRef(e)))
        else:G.add((u,N[k],URIRef(v) if k=="changeURI" else Literal(v)))
    if r["continuity_status"]=="new-no-predecessor":assert not r["before_article"] and not r["beforeClauseSha256"]
    if deleted(r):assert not r["targetLawId"] and not r["revisionAfter"] and not r["after_article"]
for u in G.subjects(RDF.type,N.SourceTripletAudit):
    c=str(G.value(u,N.changeURI));zz=next(v for v in by.values() if v[0]["changeURI"]==c)
    for pred,count in [(N.strictComponentCount,sum(strict(r) for r in zz)),(N.documentPositionCount,sum(ispos(r) for r in zz)),(N.referenceCount,sum(ref(r) for r in zz)),(N.verifiedComponentOrDispositionCount,sum(strict(r) or ispos(r) or ref(r) or comp(r) or deleted(r) for r in zz)),(N.billDeletionCount,sum(deleted(r) for r in zz))]:G.set((u,pred,Literal(count)))
put("source-audit.rq","PREFIX f: <"+str(N)+">\nSELECT ?change ?direct ?positions ?references ?deletions ?verified WHERE { ?a a f:SourceTripletAudit; f:changeURI ?change; f:strictComponentCount ?direct; f:documentPositionCount ?positions; f:referenceCount ?references; f:billDeletionCount ?deletions; f:verifiedComponentOrDispositionCount ?verified } ORDER BY ?change\n")
qr={}
for k in json.loads((p/"query-results.json").read_bytes()):
    rs=G.query((p/(k+".rq")).read_text());qr[k]={"columns":[str(v) for v in rs.vars],"rows":[[str(v) if v is not None else "" for v in row] for row in rs]}
assert len(qr["source-audit"]["rows"])==95 and all(int(r[-1])>=1 for r in qr["source-audit"]["rows"])
dump(p/"query-results.json",qr)
G.serialize(p/"foundation.ttl",format="turtle");G.serialize(p/"foundation.jsonld",format="json-ld")
assert set(Graph().parse(p/"foundation.ttl"))==set(G)==set(Graph().parse(p/"foundation.jsonld",format="json-ld"))
SH=Namespace("http://www.w3.org/ns/shacl#");sh=Graph().parse(p/"shapes.ttl")
shape=N.BillDeletionShape;sp=N.BillDeletionConstraint
sh.add((shape,RDF.type,SH.NodeShape));sh.add((shape,SH.targetClass,N.ArticleBridge));sh.add((shape,SH.sparql,sp));sh.add((sp,SH.message,Literal("Deleted proposal must not have an enacted successor.")));sh.add((sp,SH.select,Literal("SELECT $this WHERE { $this <"+str(N.mappingStatus)+"> \"bill-deletion-confirmed\" . { $this <"+str(N.targetLawId)+"> ?v } UNION { $this <"+str(N.revisionAfter)+"> ?v } UNION { $this <"+str(N.after_article)+"> ?v } }")))
sh.serialize(p/"shapes.ttl",format="turtle");ok,rep,rt=validate(G,shacl_graph=sh,advanced=True);assert ok,rt;rep.serialize(p/"shacl-report.ttl",format="turtle")
for r,k,v in [(next(r for r in bridges if r["continuity_status"]=="new-no-predecessor"),N.before_article,"30"),(next(r for r in bridges if deleted(r)),N.after_article,"1")]:
    u=URIRef(r["bridgeURI"]);G.add((u,k,Literal(v)));assert not validate(G,shacl_graph=sh,advanced=True)[0];G.remove((u,k,Literal(v)))
ext=json.loads((p/"external-continuity-results.json").read_bytes());eb,er=get(ext["source"]["examSource"]["url"],2000000);assert er["sha256"]==ext["source"]["examSource"]["sha256"]
with zipfile.ZipFile(io.BytesIO(eb)) as z:eg=Graph().parse(data=z.read("barexam.ttl").decode("utf-8-sig"),format="turtle")
assert len(eg)==94840
erows=list((G+eg).query(ext["source"]["actualExternalQuery"]));assert erows
ext["rows"]=[[str(v) for v in rr] for rr in erows];ext["source"]["actualExternalResultRows"]=len(erows);dump(p/"external-continuity-results.json",ext)
obs=json.loads((p/"source-observations.json").read_bytes());obs.update(edition=ED,external=ext["source"]);dump(p/"source-observations.json",obs)
direct=[r for r in bridges if strict(r)];pos=[r for r in bridges if ispos(r)];refs0=[r for r in bridges if ref(r)];comps=[r for r in bridges if comp(r)];dels=[r for r in bridges if deleted(r)]
res.update(edition=ED,baseManifest=PIN,bridgeRows=len(bridges),strictDirectRows=len(direct),strictDirectChanges=len({r["changeId"] for r in direct}),strictDirectBills=len({r["billId"] for r in direct}),explicitReferenceRows=len(refs0),versionComponentContinuityUnresolvedRows=len(comps),recordsWithAnyVerifiedComponent=len(verified),recordsWithVerifiedComponentOrDisposition=95,billDeletionConfirmedRows=len(dels),currentGraphTriples=len(G),queryRows={k:len(v["rows"]) for k,v in qr.items()},externalRealJoinRows=len(erows),allComponentsFullyCertified=False)
dump(p/"results.json",res)
# Update the self-review page's edition and detailed per-record mapping data.
a=json.loads((p/"author-review-data.json").read_bytes());a["edition"]=ED
for r in a["records"]:r["mappingStatus"]=[{"key":z["articleKey"],"status":z["mappingStatus"],"relation":z["relation"],"limit":z["limit"]} for z in by[r["changeId"]]]
dump(p/"author-review-data.json",a)
f=p/"author-review.js";f.write_text(f.read_text().replace("R6.11-public-projection-8-source-audit",ED))
f=p/"index.html";s=f.read_text();s=re.sub(r"採択修正と法令履歴を厳密に照合した直接改正成分は\d+行・\d+変更・\d+法案です。","採択修正と法令履歴を厳密に照合した直接改正成分は"+str(res["strictDirectRows"])+"行・"+str(res["strictDirectChanges"])+"変更・"+str(res["strictDirectBills"])+"法案です。",s)
s=s.replace("90変更に、文書位置・直接改正成分・参照の少なくとも一つの確認があります。","全95変更に、文書位置・直接改正成分・参照・原案からの削除の少なくとも一つの確認があります。")
s=s.replace("全構成要素の確定とは異なります。","全構成要素の確定とは異なります。原案から削除された2変更には成立法条項を付与せず、採択修正の削除指示を確認済みと記録しました。")
f.write_text(s)
insert(OUT/"quality.html",'<section><h2>全95変更の確認範囲</h2><p>全95件に少なくとも一つの文書位置・法令版・明示参照・原案からの削除の確認。すべての被改正法条項や全構成要素の同一性を確定したわけではありません。<a href="foundation/all-95-mapping-status.csv">確認範囲</a> ／ <a href="foundation/expanded-source-audit.json">一次資料照合記録</a></p></section>')
with (p/"CONTINUITY.md").open("a",encoding="utf-8") as f:f.write("\n第9版: 前版の未確認5変更について原案・採択修正・公布法の実照合。原案からの削除は成立条項と区別。全95変更に少なくとも一つの確認済み成分又は処分。全構成要素の完全確認ではない。final-coverage.py と expanded-source-audit.json を参照。\n")
shutil.copy2(Path(__file__),p/"final-coverage.py")
m=json.loads((OUT/"publication-manifest.json").read_bytes());m.update(previousManifestSha256=PIN,edition=ED,foundation=res)
cat=json.loads((OUT/"api/v1/catalog.json").read_bytes());cat["edition"]=ED;cat["foundation"]["resultsSummary"]=res;dump(OUT/"api/v1/catalog.json",cat)
for n in ("changes.csv","links.csv","bills.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt","review/study/results.json","reuse-study/analysis.json","foundation/current-reason-assessments.csv"):
    assert sha((OUT/n).read_bytes())==old["files"][n]["sha256"],n
m=pack(OUT,m);assert set(old["files"]).issubset(m["files"])
print("FINAL_COVERAGE "+json.dumps(dict(res,files=len(m["files"]),manifestSha256=sha((OUT/"publication-manifest.json").read_bytes()),zipSha256=sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),residualProofs=[{k:x.get(k) for k in ("changeId","status","versionLimit","revisionStatus")} for x in proofs],failures=failures),ensure_ascii=False),flush=True)
