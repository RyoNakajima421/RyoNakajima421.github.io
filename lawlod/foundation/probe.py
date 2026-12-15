#!/usr/bin/env python3
"""Source probe for the final article-index extension. Fetch only public data.
Never redistribute external RDF, exam statements, or law body text.
Record evidence for a particular provision, not certification of all motives."""
import csv,hashlib,io,json,re,sys,urllib.request,urllib.parse,unicodedata,zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from rdflib import Graph,URIRef,Literal,Namespace
from rdflib.namespace import RDF
from bs4 import BeautifulSoup
base=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
API="https://laws.e-gov.go.jp/api/2/"
def sha(b):return hashlib.sha256(b).hexdigest()
def get(u,cap=40000000):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD article bridge/1.0","Accept-Encoding":"identity"}),timeout=35) as r:
        b=r.read(cap+1);assert r.status==200 and len(b)<=cap,u
    return b
def rows(n):
    with (base/n).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def norm(t):return re.sub(r"\s+","",unicodedata.normalize("NFKC",t))
def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from walk(v)
    elif isinstance(x,list):
        for v in x:yield from walk(v)
def text(x):
    if isinstance(x,str):return x
    if isinstance(x,list):return "".join(map(text,x))
    if isinstance(x,dict):return text(x.get("children",[]))
    return ""
def article(j,num,para="",section="MainProvision"):
    roots=[v for v in walk(j["law_full_text"]) if v.get("tag")==section]
    aa=[v for root in roots for v in walk(root) if v.get("tag")=="Article" and v.get("attr",{}).get("Num")==num]
    if len(aa)!=1:return None
    if para:
        pp=[v for v in aa[0].get("children",[]) if isinstance(v,dict) and v.get("tag")=="Paragraph" and v.get("attr",{}).get("Num")==para]
        if len(pp)!=1:return None
        return norm(text(pp[0]))
    return norm(text(aa[0]))
def load(u):
    b=get(u);return json.loads(b),{"url":u,"sha256":sha(b),"bytes":len(b)}
# Hand-selected exact relationships from the current record's legal locator;
# markers for specific legal changes, not generic co-occurrence.
# relation="direct" means this selected component changes the target clause.
# relation="explicit-reference" means supplementary provision expressly refers to it.
S=[
("added-213-閣法-26-1","411AC0000000106","30","","direct",["多収"],"食料・農業・農村基本法"),
("added-213-閣法-31-1","322AC0000000067","252_26_5","4","direct",["国会"],"地方自治法"),
("217-kaku-1-basic-deduction","332AC0000000026","41_16_2","1","direct",["基礎控除"],"租税特別措置法"),
("217-kaku-1-year-end","332AC0000000026","41_16_2","2","direct",["年末調整"],"租税特別措置法"),
("217-kaku-1-pension-withholding","332AC0000000026","41_16_2","3","direct",["公的年金"],"租税特別措置法"),
("217-kaku-1-pension-withholding","332AC0000000026","41_16_2","4","direct",["公的年金"],"租税特別措置法"),
("217-kaku-21-advice","323AC0000000205","30_8","2","direct",["助言"],"医療法"),
("217-kaku-21-beds","401AC0000000064","7_2","","direct",["病床"],"地域における医療及び介護の総合的な確保の促進に関する法律"),
("217-kaku-21-beds","401AC0000000064","7_3","","direct",["国"],"地域における医療及び介護の総合的な確保の促進に関する法律"),
("217-kaku-21-ehr","401AC0000000064","12_3","4","direct",["電子診療録"],"地域における医療及び介護の総合的な確保の促進に関する法律"),
("217-kaku-21-records","401AC0000000064","12_3","3","direct",["電子"],"地域における医療及び介護の総合的な確保の促進に関する法律"),
("217-kaku-30-secrecy","323AC0000000131","218","3","direct",["一年"],"刑事訴訟法"),
("217-kaku-30-secrecy","323AC0000000131","219","3","direct",["一年"],"刑事訴訟法"),
("added-213-衆法-13-1","323AC1000000194","12","1","direct",["五万円"],"政治資金規正法"),
("added-213-衆法-13-2","323AC1000000194","13_2","","direct",["政策活動費"],"政治資金規正法"),
("added-213-衆法-13-3","323AC1000000194","21_2","","direct",["寄附"],"政治資金規正法"),
("added-213-閣法-47-2","129AC0000000089","819","1","explicit-reference",["双方又は一方"],"民法"),
("added-213-閣法-47-2","129AC0000000089","824_2","1","explicit-reference",["急迫"],"民法"),
("added-213-閣法-47-2","129AC0000000089","824_2","2","explicit-reference",["日常"],"民法"),
("added-213-閣法-47-3","129AC0000000089","819","1","explicit-reference",["双方又は一方"],"民法"),
("added-213-閣法-47-1","129AC0000000089","766","","explicit-reference",["子の監護"],"民法"),
("217-kaku-34-condo-review","337AC0000000069","26","2","related-not-direct",[],"建物の区分所有等に関する法律"),
("217-kaku-50-deterrence","341AC0000000132","33","1","direct",["抑止"],"労働施策の総合的な推進並びに労働者の雇用の安定及び職業生活の充実等に関する法律"),
("217-kaku-50-deterrence","341AC0000000132","34","1","direct",["抑止"],"労働施策の総合的な推進並びに労働者の雇用の安定及び職業生活の充実等に関する法律"),
]
changes={r["changeId"]:r for r in rows("readable-changes.csv")}
amend={r["billId"]:r["sourceURL"].split("/law/")[-1].split("/")[0].split("?")[0] for r in rows("bill_links.csv") if r["role"]=="egovUrl"}
op=rows("research-v4/operation-map.csv")
def finals(cid):
    return sorted({r["sourceFinal"] for r in op if cid in r["selectedRecordIds"].split("|") and r.get("sourceFinal")})
groups={}
for x in S:
    groups.setdefault(x[1],[]).append(x)
def probe(group):
    law, specs=group; out=[]; observations=[]
    try:
        hist,hr=load(API+"law_revisions/"+law)
        # API uses a revision array; identify it without assuming response nesting.
        revs=[x for x in walk(hist) if isinstance(x.get("law_revision_id"),str) and x["law_revision_id"].startswith(law+"_")]
        revs=list({x["law_revision_id"]:x for x in revs}.values())
        assert revs,law
        revs.sort(key=lambda x:(x.get("amendment_enforcement_date") or x["law_revision_id"].split("_")[1],x["law_revision_id"]))
        cache={}
        def body(rid):
            if rid not in cache:
                j,rec=load(API+"law_data/"+rid)
                assert j["law_info"]["law_id"]==law and j["revision_info"]["law_revision_id"]==rid
                cache[rid]=(j,rec)
            return cache[rid]
        for cid,l,num,p,relation,markers,title in specs:
            a=amend[changes[cid]["billId"]]
            r={"changeId":cid,"targetLawId":law,"article":num,"paragraph":p,"relation":relation,"amendingLawId":a,"lawTitle":title,"evidenceURLs":finals(cid),"mappingStatus":"candidate","revisionBefore":"","revisionAfter":"","effectiveDate":"","limit":"The selected record may cover additional components. No attribution of the full consolidated change to parliamentary amendment."}
            for i,rv in enumerate(revs):
                if rv["law_revision_id"].split("_")[-1]!=a and rv.get("amendment_law_id")!=a:continue
                if i==0:continue
                rid=rv["law_revision_id"];before=revs[i-1]["law_revision_id"]
                try:
                    bj,br=body(before);aj,ar=body(rid)
                    b=article(bj,num,p);v=article(aj,num,p)
                    if v is None or not all(norm(m) in v for m in markers):continue
                    if b==v:continue
                    if relation=="direct" and not markers:continue
                    r.update(revisionBefore=before,revisionAfter=rid,effectiveDate=rv.get("amendment_enforcement_date") or rid.split("_")[1],mappingStatus="version-clause-difference-confirmed" if relation=="direct" else "referenced-clause-version-difference-confirmed",beforeClauseSha256=sha(b.encode()) if b is not None else "",afterClauseSha256=sha(v.encode()),beforeClauseExists=b is not None,afterClauseExists=True,beforeResponse=br,afterResponse=ar,historyResponse=hr,markerMatches=markers,evidenceURLs=sorted(set(r["evidenceURLs"]+[br["url"],ar["url"],hr["url"]])))
                    break
                except Exception as e:observations.append({"law":law,"change":cid,"revision":rid,"error":str(e)[:150]})
            out.append(r)
    except Exception as e:
        observations.append({"law":law,"error":str(e)[:200]})
        for cid,l,num,p,relation,markers,title in specs:out.append({"changeId":cid,"targetLawId":law,"article":num,"paragraph":p,"relation":relation,"amendingLawId":amend[changes[cid]["billId"]],"lawTitle":title,"mappingStatus":"candidate","revisionBefore":"","revisionAfter":"","effectiveDate":"","evidenceURLs":finals(cid),"limit":"Public law data not retrieved or matched; no verified mapping."})
    return out,observations
with ThreadPoolExecutor(max_workers=5) as ex: results=list(ex.map(probe,groups.items()))
bridges=[v for a,b in results for v in a]
errors=[v for a,b in results for v in b]
# Exact legal reference to the amended clause in supplementary Article 18,
# rather than the former thematic association only.
official="https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21320240524033.htm"
b=get(official);t=norm(BeautifulSoup(b,"html.parser").get_text())
phrase="第十八条政府は、改正後の各法律の円滑な施行のため、新民法第八百十九条各項"
assert phrase in t,"promulgated provision reference not found"
ref={"url":official,"sha256":sha(b),"bytes":len(b),"locator":"改正法附則第18条","explicitReference":"民法第819条各項"}
for x in bridges:
    if x["changeId"]=="added-213-閣法-47-2" and x["relation"]=="explicit-reference":
        x["referenceProof"]=ref
        x["evidenceURLs"]=sorted(set(x["evidenceURLs"]+[official]))
# Parse actual external LOD, verify source ZIP and VoID and exact statement resource.
meta=json.loads((base/"research-v3/inputs.json").read_bytes())["exam"]
zipurl="https://drive.usercontent.google.com/download?id=1kzGKVSv7shgE33KS1nlxrpkRyOkyBZGJ&export=download&confirm=t"
voidurl="https://drive.usercontent.google.com/download?id=1Ko9FM3ky3IEE8iUZEvPmU4QIQBAKqa5m&export=download&confirm=t"
b=get(zipurl,2000000);assert sha(b)==meta["zipSha256"]
with zipfile.ZipFile(io.BytesIO(b)) as z:
    names=[i for i in z.infolist() if i.filename=="barexam.ttl"];assert len(names)==1 and names[0].file_size<50000000
    exam=Graph().parse(data=z.read(names[0]).decode("utf-8-sig"),format="turtle")
assert len(exam)==94840
# Verify external actual original item/question linkage and statement content.
old=rows("research-v3/exam-join.csv")[0]
item,tf,stmt=map(URIRef,[old["examURI"],old["tfURI"],old["statementURI"]])
B=Namespace("http://ds.rois.ac.jp/barexam/property/")
assert (item,B.hasTFQuestion,tf) in exam
assert any(exam.triples((tf,None,None))) and any(exam.triples((stmt,None,None)))
lits=[str(o) for s,p,o in exam.triples((stmt,None,None)) if isinstance(o,Literal)]
st=norm(" ".join(lits));assert "親権" in st and ("離婚" in st or "婚姻" in st)
# Record source evidence but never the statement or answers.
external={"item":str(item),"tfQuestion":str(tf),"statement":str(stmt),"issueURIs":sorted(str(o) for o in exam.objects(item,B.issue)),"statementHash":sha(st.encode()),"statementCharacters":len(st),"observedLegalTopic":"離婚時の親権者の定め方","topicEvidence":"statement contains parental authority and divorce/marriage language; official historical and revised Art.819 plus supplementary Art.18 explicitly referencing it","externalTriples":len(exam),"zipSha256":sha(b),"sourceURL":meta["creatorPage"],"license":meta["license"],"authors":meta["authors"],"version":meta["version"],"externalGraphQuery":"SELECT ?tf WHERE { <"+str(item)+"> <"+str(B.hasTFQuestion)+"> ?tf . }","answersRegraded":False}
try:
    v=get(voidurl,2000000)
    external["voidSha256"]=sha(v);external["voidMatchesPinned"]=sha(v)==meta["voidSha256"]
except Exception as e:external["voidRetrievalError"]=str(e)[:150]
# Execute external-source join locally. Project only independently authored link
# assertions into public release, never original statement or answer triples.
civil=[x for x in bridges if x["changeId"]=="added-213-閣法-47-2" and x["article"]=="819" and x["mappingStatus"]=="referenced-clause-version-difference-confirmed"]
assert civil,"exact historical/new Civil Code article not verified"
N=Namespace("https://ryonakajima421.github.io/lawlod/foundation/#")
g=Graph()
g.add((N["exam-civil-819"],N.examItem,item));g.add((N["exam-civil-819"],N.examTF,tf));g.add((N["exam-civil-819"],N.articleKey,Literal("129AC0000000089/819")))
q="SELECT ?item ?tf ?key WHERE { ?j <"+str(N.examItem)+"> ?item; <"+str(N.examTF)+"> ?tf; <"+str(N.articleKey)+"> ?key . ?item <"+str(B.hasTFQuestion)+"> ?tf . }"
assert len(list((g+exam).query(q)))==1
external["realExternalJoinRows"]=1;external["realExternalJoinQuery"]=q;external["officialReference"]=ref
verified=[x for x in bridges if x["mappingStatus"]=="version-clause-difference-confirmed"]
assert len({changes[x["changeId"]]["billId"] for x in verified})>=2,("insufficient verified representative bills",verified,errors)
result={"articleObservations":bridges,"errors":errors,"external":external,"verifiedDirectClauseRows":len(verified),"verifiedDirectBills":len({changes[x["changeId"]]["billId"] for x in verified})}
(out/"source-observations.json").write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print("FOUNDATION_PROBE",json.dumps({"verifiedDirectClauseRows":result["verifiedDirectClauseRows"],"verifiedDirectBills":result["verifiedDirectBills"],"observations":len(bridges),"externalJoinRows":1,"errors":errors},ensure_ascii=False))
