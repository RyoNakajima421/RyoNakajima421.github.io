#!/usr/bin/env python3
"""Final continuity evidence refinement. Official document positions are a separate
axis from consolidated-law revisions. Preserve all original selection/reason data."""
import csv,hashlib,html,io,json,re,shutil,sys,urllib.request,urllib.parse,unicodedata,zipfile
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from pathlib import Path
from bs4 import BeautifulSoup
from rdflib import Graph,Namespace,URIRef,Literal
from rdflib.namespace import RDF,DCTERMS
from pyshacl import validate
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha,dump,insert
BASE=Path("lawlod");OUT=Path(sys.argv[1]);PIN="a3a6b6569a4c15999c374f03041433dd455d619c719b6f2a3137c8d73978f747"
URL="https://ryonakajima421.github.io/lawlod/";ED="R6.11-public-projection-7-final-continuity"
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

bridges=read("foundation/article-bridge.csv");matrix=read("foundation/all-95-mapping-status.csv")
R={r["changeId"]:r for r in read("readable-changes.csv")}
A=read("foundation/current-reason-assessments.csv");AR=defaultdict(list)
for a in A:AR[a["changeId"]].append(a)
receipt=json.loads((p/"continuity-source-receipts.json").read_bytes());details=receipt["records"]
assert len(details)==95 and len(A)==213
# Re-fetch the exact previously observed official documents. Use raw hashes to
# ensure the source did not change between reviews.
def source(u):
    b,r=get(u,12000000)
    assert r["sha256"]==receipt["documents"][u]["sha256"],u
    soup=BeautifulSoup(b,"html.parser")
    for tag in soup(["script","style","noscript"]):tag.decompose()
    ps=[unicodedata.normalize("NFKC",x.get_text("",strip=False)).replace("\xa0"," ") for x in soup.find_all("p") if not x.find("p")]
    # Paragraph tags are the primary source structure. When absent, do not
    # infer a top-level article from flat text.
    return u,(ps,norm(soup.get_text(" ",strip=True)),r)
with ThreadPoolExecutor(max_workers=10) as ex:D=dict(ex.map(source,sorted(receipt["documents"])))
def refs(cid,role):return [v["url"] for v in details[cid]["documents"][role]]
def txt(cid,role):return "\n".join(D[u][1] for u in refs(cid,role))
digits="〇一二三四五六七八九"
def kan(n):
    n=int(n);assert 0<n<10000
    out=""
    for v,c in ((1000,"千"),(100,"百"),(10,"十")):
        q,n=divmod(n,v)
        if q:out+=(digits[q] if q>1 else "")+c
    return out+(digits[n] if n else "")
def label(a):
    parts=a.split("_");return "第"+kan(parts[0])+"条"+"".join("の"+kan(x) for x in parts[1:])
head=re.compile(r"^([ \t]*)?(第[〇一二三四五六七八九十百千]+条(?:の[〇一二三四五六七八九十百千]+)*)(?:[ \t]+)(\S.*)$",re.S)
def position(ps,section,article,paragraph):
    # The standalone 附則 heading is a boundary, not an incidental reference.
    marks=[i for i,x in enumerate(ps) if norm(x)=="附則"]
    if section=="supp":
        if len(marks)!=1:return None
        low,high=marks[0]+1,len(ps)
    else:
        low,high=0,marks[0] if len(marks)==1 else len(ps)
        if len(marks)>1:return None
    hs=[]
    for i in range(low,high):
        m=head.match(ps[i])
        if m:hs.append((i,len(m[1] or ""),m[2]))
    if not hs:return None
    # Japanese amending-law typography indents inserted target-law articles.
    # Only minimum-indent headings qualify as the document's own coordinates.
    depth=min(x[1] for x in hs);hs=[x for x in hs if x[1]==depth]
    hits=[k for k,x in enumerate(hs) if x[2]==label(article)]
    if len(hits)!=1:return None
    k=hits[0];i=hs[k][0];j=hs[k+1][0] if k+1<len(hs) else high
    if paragraph:
        ph=[(i,1)]
        for z in range(i+1,j):
            m=re.match(r"^\s*(\d+)\s+\S",ps[z])
            if m:ph.append((z,int(m[1])))
        pp=[a for a,b in ph if str(b)==paragraph]
        if len(pp)!=1:return None
        i=pp[0];j=min([a for a,b in ph if a>i]+[j])
    chunk=norm("".join(ps[i:j]))
    # Hash the selected official span; not an e-Gov consolidated clause hash.
    if len(chunk)<15:return None
    return {"firstParagraphOrdinal":i+1,"lastParagraphOrdinal":j,"indent":depth,"heading":label(article),"spanSha256":sha(chunk.encode()),"spanCharacters":len(chunk)},chunk
def is_frag(t,frags):return all(norm(x) in t for x in frags)
pos_verified=[]
for r in bridges:
    if not r["document_law_id"] or not r["document_article"]:continue
    cid=r["changeId"];hits=[]
    for u in refs(cid,"sourceFinal"):
        pp=position(D[u][0],r["document_section"],r["document_article"],r["document_paragraph"])
        if pp:hits.append((u,pp))
    if len(hits)!=1:continue
    u,(loc,span)=hits[0]
    adopted=txt(cid,"sourceAdopted")
    chunks=[span[i:i+32] for i in range(0,len(span)-31,16)]
    count=sum(x in adopted for x in chunks)
    # Location + adopted-text overlap are distinct proof levels; a lexical
    # overlap does not establish all selected change content or identity.
    loc.update(url=u,rawSha256=D[u][2]["sha256"],adoptedExact32CharAnchors=count,adoptedAnchorCandidates=len(chunks))
    details[cid].setdefault("officialDocumentPositionProofs",[]).append(dict(loc,bridgeURI=r["bridgeURI"]))
    r.update(mappingStatus="official-document-position-confirmed",document_clause_sha256=loc["spanSha256"],proof_scope="衆議院公布法の段落構造・附則境界・最小字下げの条見出しで位置を確認。採択修正との文字列一致は別記録。",limit="公布文書内の位置と原文ハッシュ。e-Gov法令版ID・変更内容全体・被改正法の条項同一性の認定ではない。")
    pos_verified.append(r)
# Exact explicit bill operations, independent of availability of e-Gov's
# amending-law body. Use specific selected anchors and final article heading.
teacher={
"217-kaku-9-working-hours":("3","new",["附則第二条の次に","平均三十時間程度"],["第三条政府は","平均三十時間程度"],"原案に当該新設規定なし"),
"217-kaku-9-class-size":("4","new",["附則第二条の次に","三十五人"],["第四条政府は","三十五人"],"原案に当該新設規定なし"),
"217-kaku-9-management":("5","new",["附則第二条の次に","管理職員"],["第五条政府は","管理職員"],"原案に当該新設規定なし"),
"217-kaku-9-work-survey":("6","move-and-rewrite",["同条を附則第六条とし","勤務の状況について調査"],["第六条","勤務の状況について調査"],"原案附則第3条")
}
for cid,(art,typ,af,ff,bl) in teacher.items():
    rr=[r for r in bridges if r["changeId"]==cid and r["document_article"]==art]
    if len(rr)==1 and is_frag(txt(cid,"sourceAdopted"),af) and is_frag(txt(cid,"sourceFinal"),ff):
        r=rr[0]
        r.update(mappingStatus="official-document-position-confirmed",change_type=typ,continuity_status="bill-operation-confirmed",bill_version_before=bl,bill_version_after="採択修正後・公布法附則第"+art+"条",proof_scope="原案の位置・採択修正の新設又は移動指示・公布法の条項と特徴的文言を照合。施行法の同一性とは別。",limit="改正法自身の附則の国会修正。被改正法の条項の改正を意味しない。")
        details[cid]["explicitBillOperationProof"]={"before":bl,"after":"附則第"+art+"条","type":typ,"adoptedAndFinalAnchorsConfirmed":True,"adoptedSources":refs(cid,"sourceAdopted"),"finalSources":refs(cid,"sourceFinal")}
# Tax: exact adopted addition to a new target article. Earlier original-text
# anchor checked the wrong provision. The actual original proposal adds 41-15-4;
# the adopted operation expressly inserts 41-16-2. Require absent predecessor,
# verified target-law revision, and source anchors in both amendment/final.
tax_fail=[]
for cid,par,mark in [("217-kaku-1-basic-deduction","1","基礎控除"),("217-kaku-1-year-end","2","第百九十条"),("217-kaku-1-pension-withholding","3","公的年金"),("217-kaku-1-pension-withholding","4","公的年金")]:
    try:
        rr=[r for r in bridges if r["changeId"]==cid and r["article"]=="41_16_2" and r["paragraph"]==par and r["targetLawId"]=="332AC0000000026"]
        assert len(rr)==1,(cid,par)
        r=rr[0];l=r["targetLawId"];aid=r["amendingLawId"]
        assert is_frag(txt(cid,"sourceOriginal"),["第四十一条の十五の四"])
        assert "第四十一条の十六の次に次の一条を加える" not in txt(cid,"sourceOriginal")
        assert is_frag(txt(cid,"sourceAdopted"),["第四十一条の十六の次に次の一条を加える","第四十一条の十六の二",mark])
        assert is_frag(txt(cid,"sourceFinal"),["第四十一条の十六の次に次の一条を加える","第四十一条の十六の二",mark])
        revisions,hr=history(l);own=[x for x in revisions if x["law_revision_id"].endswith("_"+aid)]
        assert own;ix=revisions.index(own[0]);assert ix>0
        pre=revisions[ix-1]["law_revision_id"];before,brec=law(pre,l);assert clause(before,"41_16_2",par) is None
        for x in own:
            rid=x["law_revision_id"];after,arec=law(rid,l);c=clause(after,"41_16_2",par)
            if c and norm(mark) in c:break
        else:raise AssertionError("new clause not retrieved")
        r.update(revisionBefore=pre,revisionAfter=rid,effectiveDate=x.get("amendment_enforcement_date") or rid.split("_")[1],before_article="",before_paragraph="",after_article="41_16_2",after_paragraph=par,beforeClauseSha256="",afterClauseSha256=sha(c.encode()),mappingStatus="adopted-operation-and-version-confirmed",relation="direct-amendment-component",change_type="new",continuity_status="new-no-predecessor",bill_version_before="原案に当該新設成分なし",bill_version_after="採択修正により租税特別措置法第41条の16の2第"+par+"項",proof_scope="原案の既存追加指示、採択修正の新設指示、公布法の新設指示、改正前の不存在、導入法令版の対象項を確認。",limit="新設の当該成分の確認。選定変更全体の因果や適用実務は認定しない。",evidenceURLs="|".join(sorted(set(r["evidenceURLs"].split("|")+[hr["url"],brec["url"],arec["url"]]))))
        details[cid].setdefault("strictConsolidatedProofs",[]).append({"bridgeURI":r["bridgeURI"],"before":brec,"after":arec,"history":hr,"oldNumberOccupied":False,"originalAdoptedFinalAnchorsVerified":True})
    except Exception as e:tax_fail.append({"change":cid,"paragraph":par,"reason":str(e)[:180]})
receipt["finalPositionRefinement"]={"sourcesReobtained":len(D),"officialDocumentPositionsConfirmed":sum(r["mappingStatus"]=="official-document-position-confirmed" for r in bridges),"taxAttemptFailures":tax_fail,"method":"official paragraph topology, explicit bill instruction and separate consolidated version checks"}
# Select the exact paragraph-2 edge, not a nondeterministic choice from the
# three actual 819-related edges in the original award subset.
G=Graph().parse(p/"foundation.ttl");jnode=N["court-90204"];award=URIRef("http://ds.rois.ac.jp/caselaw/resource/D090204");pr=URIRef("http://ds.rois.ac.jp/caselaw/property/reflaw");obj=URIRef("http://lod4all.net/law/resource/129AC0000000089_819_2")
assert (award,pr,obj) in G
G.set((jnode,N.awardEvidenceObject,obj))
ext=json.loads((p/"external-continuity-results.json").read_bytes());ext["source"]["awardIdentityEdge"]=[str(award),str(pr),str(obj)]
ext["source"]["awardIdentityScope"]="actual award RDF reference to Civil Code Article 819 paragraph 2; the official court PDF independently confirms that exact paragraph"
# Retain genuine source query and row; re-run with actual exam input and exact award subset.
eb,er=get(ext["source"]["examSource"]["url"],2000000);assert er["sha256"]==ext["source"]["examSource"]["sha256"]
with zipfile.ZipFile(io.BytesIO(eb)) as zz:eg=Graph().parse(data=zz.read("barexam.ttl").decode("utf-8-sig"),format="turtle")
assert len(eg)==94840
for u in list(G.subjects(RDF.type,N.ArticleBridge)):G.remove((u,None,None))
for r in bridges:
    u=URIRef(r["bridgeURI"]);G.add((u,RDF.type,N.ArticleBridge))
    for k,v in r.items():
        if not v or k=="bridgeURI":continue
        if k=="evidenceURLs":
            for uri in v.split("|"):
                if uri:G.add((u,DCTERMS.source,URIRef(uri)))
        else:G.add((u,N[k],URIRef(v) if k=="changeURI" else Literal(v)))
    if r["continuity_status"]=="new-no-predecessor":assert not r["before_article"] and not r["beforeClauseSha256"]
erows=list((G+eg).query(ext["source"]["actualExternalQuery"]));assert erows
ext["source"]["actualExternalResultRows"]=len(erows);ext["rows"]=[[str(v) for v in rr] for rr in erows]
dump(p/"external-continuity-results.json",ext)
obs=json.loads((p/"source-observations.json").read_bytes());obs["edition"]=ED;obs["external"]=ext["source"];dump(p/"source-observations.json",obs)
write("article-bridge.csv",bridges)
idx=defaultdict(list)
for r in bridges:
    if r["articleKey"]:idx[r["articleKey"]].append(dict(r,title=R[r["changeId"]]["title"],reasons=AR[r["changeId"]]))
ix=json.loads((p/"article-index.json").read_bytes());ix.update(edition=ED,entries=dict(sorted(idx.items())));dump(p/"article-index.json",ix)
def ispos(r):return r["mappingStatus"] in ("official-document-position-confirmed","document-position-cross-source-confirmed")
for r in matrix:
    zz=[x for x in bridges if x["changeId"]==r["changeId"]]
    r.update(mappingStatus="|".join(sorted({x["mappingStatus"] for x in zz})),verifiedVersionRows=sum(x["mappingStatus"] in ("adopted-operation-and-version-confirmed","explicit-reference-and-versions-confirmed") for x in zz),verifiedDocumentPositions=sum(ispos(x) for x in zz),strictDirectRows=sum(x["mappingStatus"]=="adopted-operation-and-version-confirmed" for x in zz),billOperationsConfirmed=sum(x["continuity_status"]=="bill-operation-confirmed" for x in zz))
write("all-95-mapping-status.csv",matrix);dump(p/"continuity-source-receipts.json",receipt)
G.serialize(p/"foundation.ttl",format="turtle");G.serialize(p/"foundation.jsonld",format="json-ld")
assert set(Graph().parse(p/"foundation.ttl"))==set(G)==set(Graph().parse(p/"foundation.jsonld",format="json-ld"))
sh=Graph().parse(p/"shapes.ttl");ok,report,rt=validate(G,shacl_graph=sh,advanced=True);assert ok,rt;report.serialize(p/"shacl-report.ttl",format="turtle")
bad=Graph()
for t in G:bad.add(t)
target=next(URIRef(r["bridgeURI"]) for r in bridges if r["continuity_status"]=="new-no-predecessor")
bad.add((target,N.before_article,Literal("30")));assert not validate(bad,shacl_graph=sh,advanced=True)[0]
qr={}
for k in json.loads((p/"query-results.json").read_bytes()):
    rs=G.query((p/(k+".rq")).read_text());qr[k]={"columns":[str(v) for v in rs.vars],"rows":[[str(v) if v is not None else "" for v in row] for row in rs]}
assert qr["external"]["rows"] and qr["continuity"]["rows"];dump(p/"query-results.json",qr)
res=json.loads((p/"results.json").read_bytes());direct=[r for r in bridges if r["mappingStatus"]=="adopted-operation-and-version-confirmed"];pos=[r for r in bridges if ispos(r)]
res.update(edition=ED,baseManifest=PIN,strictDirectRows=len(direct),strictDirectChanges=len({r["changeId"] for r in direct}),strictDirectBills=len({r["billId"] for r in direct}),documentPositionRows=len(pos),documentPositionChanges=len({r["changeId"] for r in pos}),documentPositionBills=len({r["billId"] for r in pos}),billOperationConfirmedRows=sum(r["continuity_status"]=="bill-operation-confirmed" for r in bridges),currentGraphTriples=len(G),queryRows={k:len(v["rows"]) for k,v in qr.items()},externalRealJoinRows=len(erows),officialSourceTripletsRetrieved=95,documentPositionScope="official promulgated document position; not target-law version identity")
dump(p/"results.json",res)
f=p/"index.html";s=f.read_text();s=re.sub(r"公布法の文書位置を照合した変更は\d+件（\d+行）、採択修正と法令履歴を厳密に照合した直接改正成分は\d+行・\d+変更・\d+法案です。","公布法内の文書位置を確認した変更は"+str(res["documentPositionChanges"])+"件（"+str(res["documentPositionRows"])+"行）、採択修正と法令履歴を厳密に照合した直接改正成分は"+str(res["strictDirectRows"])+"行・"+str(res["strictDirectChanges"])+"変更・"+str(res["strictDirectBills"])+"法案です。",s)
s=s.replace("前版の14行は同番号比較を含むため同一の確定件数として引き継ぎません。","初期Foundation版の14行は同番号比較を含むため同一の確定件数として引き継ぎません。公布法内の位置確認は、衆議院の正式文書の段落構造や採択修正の指示に基づき、e-Gov法令版IDの確定とは区別します。全95変更について原案・採択修正・公布法を取得しました。")
f.write_text(s)
with (p/"CONTINUITY.md").open("a",encoding="utf-8") as f:f.write("\n最終版の official-document-position-confirmed は衆議院公布法の文書内位置、又は採択修正・公布法の明示指示の確認。e-Gov版IDと被改正法の連続性の確認ではない。final-refinement.py が最終版構築コード。受賞判例RDFの819条2項への実参照を選択。\n")
shutil.copy2(Path(__file__),p/"final-refinement.py")
m=json.loads((OUT/"publication-manifest.json").read_bytes());m.update(previousManifestSha256=PIN,edition=ED,foundation=res)
cat=json.loads((OUT/"api/v1/catalog.json").read_bytes());cat["edition"]=ED;cat["foundation"]["resultsSummary"]=res;dump(OUT/"api/v1/catalog.json",cat)
for n in ("changes.csv","links.csv","bills.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt","review/study/results.json","reuse-study/analysis.json","foundation/current-reason-assessments.csv"):
    assert sha((OUT/n).read_bytes())==old["files"][n]["sha256"],n
m=pack(OUT,m);assert set(old["files"]).issubset(m["files"])
print("CONTINUITY_FINAL "+json.dumps(dict(res,files=len(m["files"]),manifestSha256=sha((OUT/"publication-manifest.json").read_bytes()),zipSha256=sha((OUT/"LawLOD_PUBLIC.zip").read_bytes())),ensure_ascii=False),flush=True)
