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
BASE=Path("lawlod");OUT=Path(sys.argv[1]);PIN="95618ff01eda0262636497c32cefc76396e8e7944263a994f87556efad001548"
URL="https://ryonakajima421.github.io/lawlod/";ED="R6.11-public-projection-10-continuity-replay"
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




# Localize amendment instructions within the correct phase, replay the exact
# text and distinguish an old number's occupant from the newly inserted clause.
bridges=read("foundation/article-bridge.csv");matrix=read("foundation/all-95-mapping-status.csv")
R={r["changeId"]:r for r in read("readable-changes.csv")}
A=read("foundation/current-reason-assessments.csv");AR=defaultdict(list)
for a in A:AR[a["changeId"]].append(a)
receipt=json.loads((p/"continuity-source-receipts.json").read_bytes());details=receipt["records"]
audit=json.loads((p/"expanded-source-audit.json").read_bytes())
res=json.loads((p/"results.json").read_bytes())
assert res["recordsWithVerifiedComponentOrDisposition"]==95 and res["versionComponentContinuityUnresolvedRows"]==3
targets=["217-kaku-30-secrecy","217-kaku-50-deterrence","217-kaku-21-beds","217-kaku-21-records","217-kaku-34-condo-review","added-213-閣法-47-3"]
urls=sorted({a["url"] for cid in targets for rr in details[cid]["documents"].values() for a in rr})
def getdoc(u):
    _,t,r=doc(u);assert t and r["sha256"]==receipt["documents"][u]["sha256"],u
    return u,(t,r)
with ThreadPoolExecutor(max_workers=8) as ex:D=dict(ex.map(getdoc,urls))
def refs(cid,role):return [a["url"] for a in details[cid]["documents"][role]]
def txt(cid,role):return "".join(D[u][0] for u in refs(cid,role))
def has(s,*v):return all(norm(x) in s for x in v)
def phase(t,start,end):
    a=t.index(norm(start));b=t.index(norm(end),a+len(norm(start)));return t[a:b]
def one(t,old,new):
    old,new=norm(old),norm(new);assert t.count(old)==1,(old,t.count(old))
    return t.replace(old,new,1)
def sentence(t,start):
    s=norm(start);assert t.count(s)==1,(start,t.count(s));a=t.index(s)
    # NFKC turns full-width parentheses into ASCII. Skip punctuation
    # inside nested definitions or quoted wording; terminate only at a
    # top-level Japanese full stop.
    pairs={"(":")","「":"」","『":"』","[":"]","【":"】"}
    stack=[]
    for i in range(a,len(t)):
        ch=t[i]
        if ch in pairs:stack.append(pairs[ch])
        elif stack and ch==stack[-1]:stack.pop()
        elif ch=="。" and not stack:return t[a:i+1]
    raise AssertionError("no top-level full stop")
assert sentence(norm("第三十三条本文（定義をいう。以下同じ。）の残り。次項。"),"第三十三条本文")==norm("第三十三条本文（定義をいう。以下同じ。）の残り。")
assert sentence(norm("政府は、（甲（乙。））に対し「丙。」と述べる。次項。"),"政府は、")==norm("政府は、（甲（乙。））に対し「丙。」と述べる。")
lc={};hc={}
def load(rid,l):
    if (rid,l) not in lc:lc[rid,l]=law(rid,l)
    return lc[rid,l]
def history_for(l):
    if l not in hc:hc[l]=history(l)
    return hc[l]
def srcurls(z,extra=()):
    return "|".join(sorted(set(z["evidenceURLs"].split("|")+[a["url"] for rr in details[z["changeId"]]["documents"].values() for a in rr]+list(extra))))
def findrow(cid,art,par):
    rr=[r for r in bridges if r["changeId"]==cid and r["article"]==art and r["paragraph"]==par and r["mappingStatus"] in ("adopted-component-version-confirmed-continuity-unresolved","number-difference-observation-not-continuity")]
    assert len(rr)==1,(cid,art,par);return rr[0]
proofs=[];failures=[]
def replay_new(z,expected,scope,old_destination=None,old_replay=None):
    cid=z["changeId"];l=z["targetLawId"];art=z["article"];par=z["paragraph"]
    bj,br=load(z["revisionBefore"],l);aj,ar=load(z["revisionAfter"],l)
    prev=clause(bj,art,par);cur=clause(aj,art,par)
    assert cur==expected,(cid,art,par,"full paragraph replay not equal",sha((cur or "").encode()),sha(expected.encode()))
    if old_destination:
        assert prev and prev!=cur
        da,dp=old_destination
        successor=clause(aj,da,dp);assert successor and successor!=cur
        if old_replay is not None:assert old_replay(prev)==successor,(cid,"old paragraph replay mismatch")
    else:assert not prev,(cid,"old provision exists")
    old_number=sha(prev.encode()) if prev else ""
    z.update(mappingStatus="adopted-operation-and-version-confirmed",relation="direct-amendment-component",change_type="new",continuity_status="new-no-predecessor",before_article="",before_paragraph="",beforeClauseSha256="",after_article=art,after_paragraph=par,afterClauseSha256=sha(cur.encode()),proof_scope=scope,limit="対象成分の新設のみ。旧同番号は別規定であり、法的効果・理由全体の認定ではない。",evidenceURLs=srcurls(z,[br["url"],ar["url"]]))
    proofs.append({"changeId":cid,"bridgeURI":z["bridgeURI"],"status":z["mappingStatus"],"before":br,"after":ar,"oldNumberOccupantSha256":old_number,"oldOccupantDestination":list(old_destination) if old_destination else None,"oldOccupantDestinationSha256":sha(successor.encode()) if old_destination else None,"oldOccupantFullReplay":old_replay is not None,"newParagraphFullReplay":True,"newParagraphSha256":sha(expected.encode()),"sourceURLs":z["evidenceURLs"]})
# Criminal procedure 219(3): the first amending article uses "same article"
# after other instructions. The later phase inserts a DIFFERENT paragraph.
cid="217-kaku-30-secrecy";z=findrow(cid,"219","3")
o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
assert has(a,"第二百十九条第二項の次に一項を加える改正規定のうち第三項中","その旨","及び同項の規定により漏らしてはならない旨を命ずる期間")
op=phase(o,"第二百十九条第一項中","第二百二十二条第一項中")
fp=phase(f,"第二百十九条第一項中","第二百二十二条第一項中")
command="同条第三項中「これを」を削り、同条第二項の次に次の一項を加える。"
assert has(op,command) and has(fp,command)
start="裁判官は、前条第三項の許可をするときは"
expected=one(sentence(op,start),"その旨","その旨及び同項の規定により漏らしてはならない旨を命ずる期間")
assert expected==sentence(fp,start)
replay_new(z,expected,"改正法第1条の同条第二項後の挿入指示を局所化。採択修正を原案第219条第3項に適用し、公布法とe-Gov第3項全文を照合。旧第3項は新第4項へ移動し、削除指示も照合。",("219","4"),lambda t:one(t,"これを",""))
# Labor law: the former 33/34 are explicitly moved to 42/43 before
# the new customer-harassment provisions are inserted after new Article 32.
cid="217-kaku-50-deterrence";o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
for t in (o,f):
    assert has(t,"同条を第四十二条とする。","第三十四条を第四十三条とする。","同条を第三十二条とし、同条の次に次の二条を加える。")
assert has(a,"第三十条の三を第三十二条とし、同条の次に二条を加える改正規定のうち第三十三条第一項","第三十四条第一項")
for art,start,ops,dst in [
    ("33","第三十三条事業主は、職場において行われる",[
        ("超えたもの","超えたもの（以下この項及び次条第一項において「顧客等言動」という。）"),
        ("体制の整備","体制の整備、労働者の就業環境を害する当該顧客等言動への対応の実効性を確保するために必要なその抑止のための措置")],"42"),
    ("34","第三十四条国は、労働者の就業環境を害する",[
        ("前条第一項に規定する言動","顧客等言動"),("当該言動に","当該顧客等言動に")],"43")]:
    z=findrow(cid,art,"1");lab="第三十三条" if art=="33" else "第三十四条"
    expected=sentence(o,start)[len(norm(lab)):]
    for oldtext,newtext in ops:expected=one(expected,oldtext,newtext)
    assert expected==sentence(f,start)[len(norm(lab)):],(art,"promulgated replay mismatch")
    # Old 33 paragraph 1 is unchanged by its move; old 34 is simply renumbered.
    replay_new(z,expected,"改正法第2条の第33・34条新設と旧第33・34条の第42・43条への移動を区別。採択修正を原案第1項に適用し、公布法及びe-Govの第1項全文一致を確認。",(dst,"1"),lambda t:t)
assert len(proofs)==3
# Additional historical observations: use the actual source wording and the
# appropriate staged versions. Failures stay visible, not promoted.
def attempt(fn,z):
    original=dict(z);proof_count=len(proofs)
    try:fn(z)
    except Exception as e:
        z.clear();z.update(original);del proofs[proof_count:]
        failures.append({"bridgeURI":z["bridgeURI"],"changeId":z["changeId"],"article":z["article"],"paragraph":z["paragraph"],"reason":str(e)[:250]})
def medical(z):
    cid=z["changeId"];art=z["article"];par=z["paragraph"]
    o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
    l=z["targetLawId"];bj,br=load(z["revisionBefore"],l);aj,ar=load(z["revisionAfter"],l)
    prev=clause(bj,art,par);cur=clause(aj,art,par)
    assert prev is None and cur,(art,"not an absent-before component")
    if art=="7_2":
        markers=["医療機関がその経営の安定を図るために緊急に病床数を削減することを支援する事業","基準病床数を削減するものとする"]
        command="第七条の次に次の二条を加える。"
    elif art=="7_3":
        markers=["医療保険の保険料に係る国民の負担の抑制","前条第一項に規定する事業に要する費用を負担するものとする"]
        command="第七条の次に次の二条を加える。"
    else:
        markers=["電子診療録等情報の電磁的方法による提供を実現しなければならない"]
        command="第十二条の三に次の二項を加える。"
    assert has(a,command) and has(a,*markers) and has(f,*markers) and has(cur,*markers)
    assert not any(has(o,m) for m in markers)
    # Compare the actual complete inserted provision against both sources.
    # Article 7-2 has two paragraphs; the API omits their printed numbers.
    if art=="7_2":
        start="第七条の二都道府県は";s1=sentence(a,start)[len(norm("第七条の二")):]
        s2=sentence(a,"都道府県は、医療機関が前項に規定する事業に基づき病床数を削減したときは")
        assert cur==s1+s2 and has(f,s1,s2)
    elif art=="7_3":
        start="第七条の三国は";s1=sentence(a,start)[len(norm("第七条の三")):]
        assert cur==s1 and has(f,s1)
    else:
        s1=sentence(a,"政府は、医療情報の共有を通じた効率的な医療提供体制の構築を促進するため")
        assert cur==s1 and has(f,s1)
    replay_new(z,cur,"採択修正・公布法の新設規定の全文と、当該施行段階のe-Gov本文・旧版不在を確認。病床削減規定には別の施行段階に削除指示がある。")
    if art in ("7_2","7_3"):
        assert has(a,"第七条の二及び第七条の三を削る。") and has(f,"第七条の二及び第七条の三を削る。")
        rr,hr=history_for(l)
        later=[]
        for rv in rr:
            rid=rv["law_revision_id"]
            if rid>z["revisionAfter"] and rid.endswith("_"+z["amendingLawId"]):
                j,rec=load(rid,l)
                if clause(j,art) is None:later.append(rec);break
        proofs[-1]["laterDeletionInstructionVerified"]=True
        proofs[-1]["laterDeletionVersion"]=later[0] if later else None
        z["limit"]="新設時点の条項。公布法第6条に後続削除指示があり、永続的な現行規定とは扱わない。"
for cid,art,par in [("217-kaku-21-beds","7_2",""),("217-kaku-21-beds","7_3",""),("217-kaku-21-records","12_3","3")]:
    z=findrow(cid,art,par);attempt(medical,z)
# Explicit references are not direct amendments. Localize the full selected
# supplementary clause in the adopted text and promulgated source.
def reference(z):
    cid=z["changeId"];l=z["targetLawId"];art=z["article"];par=z["paragraph"]
    o,a,f=[txt(cid,k) for k in ("sourceOriginal","sourceAdopted","sourceFinal")]
    if art=="26":
        anchor="附則第八条を同条第二項とし、同条に第一項として次の一項を加える。"
        s=sentence(a,"政府は、この法律の施行後五年を目途として、この法律による改正後の建物の区分所有等に関する法律第二十六条第二項")
    else:
        anchor="附則に次の三条を加える。"
        s=sentence(a,"政府は、施行日までに、父母が協議上の離婚をする場合における新民法第八百十九条第一項")
    assert has(a,anchor) and has(f,s) and not has(o,s)
    bj,br=load(z["revisionBefore"],l);aj,ar=load(z["revisionAfter"],l);prev=clause(bj,art,par);cur=clause(aj,art,par);assert cur
    z.update(mappingStatus="explicit-reference-and-versions-confirmed",relation="explicit-reference-not-direct-amendment",change_type="reference",continuity_status="referenced-provision-not-identity-claim",before_article=art if prev else "",before_paragraph=par if prev else "",after_article=art,after_paragraph=par,beforeClauseSha256=sha(prev.encode()) if prev else "",afterClauseSha256=sha(cur.encode()),evidenceURLs=srcurls(z,[br["url"],ar["url"]]),proof_scope="採択修正に追加された附則の全文と公布法の一致、参照先のe-Gov本文を確認。",limit="附則からの参照であり、採択修正が被参照条項を直接改正したことを意味しない。")
    proofs.append({"changeId":cid,"bridgeURI":z["bridgeURI"],"status":z["mappingStatus"],"sourceReferenceClauseSha256":sha(s.encode()),"before":br,"after":ar,"sourceURLs":z["evidenceURLs"]})
for cid,art,par in [("217-kaku-34-condo-review","26","2"),("added-213-閣法-47-3","819","1")]:
    z=findrow(cid,art,par);attempt(reference,z)
# Every historical candidate must have a transparent disposition. A locator
# is metadata; a broad old observation may be superseded by narrower proof.
# Neither is counted as a confirmed new legal mapping.
row_audit=[]
for z in bridges:
    state=z["mappingStatus"]
    if state=="candidate" and z["relation"]=="amendment-document-locator":
        related=[r["bridgeURI"] for r in bridges if r["changeId"]==z["changeId"] and r["mappingStatus"] in ("official-document-position-confirmed","document-position-cross-source-confirmed","bill-deletion-confirmed","adopted-operation-and-version-confirmed","explicit-reference-and-versions-confirmed","adopted-bill-and-promulgated-component-confirmed")]
        assert related
        disposition="locator-metadata-not-legal-identity"
    elif state in ("candidate","number-difference-observation-not-continuity"):
        related=[r["bridgeURI"] for r in bridges if r["changeId"]==z["changeId"] and r["targetLawId"]==z["targetLawId"] and r["article"]==z["article"] and r["mappingStatus"]=="adopted-operation-and-version-confirmed"]
        disposition="narrower-component-proved-broad-row-not-certified" if related else "unresolved-legal-component"
    else:
        related=[]
        disposition="verified-at-recorded-scope"
    row_audit.append({"bridgeURI":z["bridgeURI"],"changeId":z["changeId"],"mappingStatus":state,"relation":z["relation"],"disposition":disposition,"relatedVerifiedBridges":"|".join(related),"limit":z["limit"]})
assert len(row_audit)==len(bridges)==235
write("row-audit-v10.csv",row_audit)
dispositions=dict(Counter(r["disposition"] for r in row_audit))
assert not any(r["mappingStatus"]=="adopted-component-version-confirmed-continuity-unresolved" for r in bridges)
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
audit["v10ContinuityReplay"]={"previousEdition":res["edition"],"officialDocumentsRechecked":len(D),"proofs":proofs,"remainingOriginalThree":0,"additionalAttemptsUnresolved":failures,"rowDispositions":dispositions,"allComponentsFullyCertified":False}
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
res.update(originalThreeContinuityUnresolved=0,rowAuditDispositions=dispositions,additionalComponentAttemptsUnresolved=len(failures))
dump(p/"results.json",res)
# Update the self-review page's edition and detailed per-record mapping data.
a=json.loads((p/"author-review-data.json").read_bytes());a["edition"]=ED
for r in a["records"]:r["mappingStatus"]=[{"key":z["articleKey"],"status":z["mappingStatus"],"relation":z["relation"],"limit":z["limit"]} for z in by[r["changeId"]]]
dump(p/"author-review-data.json",a)
f=p/"author-review.js";f.write_text(f.read_text().replace("R6.11-public-projection-9-final-coverage",ED))
f=p/"index.html";s=f.read_text();s=re.sub(r"採択修正と法令履歴を厳密に照合した直接改正成分は\d+行・\d+変更・\d+法案です。","採択修正と法令履歴を厳密に照合した直接改正成分は"+str(res["strictDirectRows"])+"行・"+str(res["strictDirectChanges"])+"変更・"+str(res["strictDirectBills"])+"法案です。",s)
s=s.replace("全構成要素の確定とは異なります。","全構成要素の確定とは異なります。前版の条項同一性未確定3行は原案・採択修正・公布法・施行版の全文照合で解消。<a href=\"row-audit-v10.csv\">全235橋渡し行の判定範囲と残存候補</a>。")

f.write_text(s)
insert(OUT/"quality.html",'<section><h2>全95変更の確認範囲</h2><p>全95件に少なくとも一つの文書位置・法令版・明示参照・原案からの削除の確認。すべての被改正法条項や全構成要素の同一性を確定したわけではありません。<a href="foundation/all-95-mapping-status.csv">確認範囲</a> ／ <a href="foundation/expanded-source-audit.json">一次資料照合記録</a></p></section>')
with (p/"CONTINUITY.md").open("a",encoding="utf-8") as f:f.write("\n第10版: 旧番号の占有を理由とした未確定3成分を、改正指示の局所化と採択修正の全文再現で照合。全235行の判定範囲を row-audit-v10.csv に明示。追加成分の未確定は expanded-source-audit.json の v10ContinuityReplay を参照。本人確認0件・全成分完全認定なし。\n")
shutil.copy2(Path(__file__),p/"continuity-replay-v10.py")
m=json.loads((OUT/"publication-manifest.json").read_bytes());m.update(previousManifestSha256=PIN,edition=ED,foundation=res)
cat=json.loads((OUT/"api/v1/catalog.json").read_bytes());cat["edition"]=ED;cat["foundation"]["resultsSummary"]=res;dump(OUT/"api/v1/catalog.json",cat)
for n in ("changes.csv","links.csv","bills.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt","review/study/results.json","reuse-study/analysis.json","foundation/current-reason-assessments.csv"):
    assert sha((OUT/n).read_bytes())==old["files"][n]["sha256"],n
m=pack(OUT,m);assert set(old["files"]).issubset(m["files"])
print("V10_CONTINUITY_REPLAY "+json.dumps(dict(res,files=len(m["files"]),manifestSha256=sha((OUT/"publication-manifest.json").read_bytes()),zipSha256=sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),residualProofs=[{k:x.get(k) for k in ("changeId","status","versionLimit","revisionStatus")} for x in proofs],failures=failures),ensure_ascii=False),flush=True)
