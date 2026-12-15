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
BASE=Path("lawlod");OUT=Path(sys.argv[1]);PIN="69f03c3d10a76c0cab8fe8eaa527670ad870b79139ffe640de20edd946e69f1c"
URL="https://ryonakajima421.github.io/lawlod/";ED="R6.11-public-projection-8-source-audit"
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
assert set(details)==set(R) and len(R)==95 and len(A)==213
# Retrieve original official HTML and preserve source hashes. A raw HTML change
# is not silently accepted as the identical pinned source.
def source(u):
    b,r=get(u,12000000)
    assert r["sha256"]==receipt["documents"][u]["sha256"],u
    s=BeautifulSoup(b,"html.parser")
    for tag in s(["script","style","noscript","header","footer","nav"]):tag.decompose()
    # Official pages use p, div, td and sometimes br-separated lines. Extract
    # leaf block segments without duplicating nested content.
    for br in s.find_all("br"):br.replace_with("\n")
    blocks=[]
    for x in s.find_all(["p","div","td","pre"]):
        if x.find(["p","div","td","pre"]):continue
        t=x.get_text("",strip=False)
        for l in t.splitlines():
            if l.strip():blocks.append(unicodedata.normalize("NFKC",l))
    if len(blocks)<5:
        blocks=[unicodedata.normalize("NFKC",x) for x in s.get_text("\n",strip=False).splitlines() if x.strip()]
    full=norm(s.get_text("",strip=False))
    assert len(full)>100
    return u,(blocks,full,r)
with ThreadPoolExecutor(max_workers=10) as ex:D=dict(ex.map(source,sorted(receipt["documents"])))
def refs(cid,role):return [v["url"] for v in details[cid]["documents"][role]]
def txt(cid,role):return "\n".join(D[u][1] for u in refs(cid,role))
digits="〇一二三四五六七八九"
def kan(n):
    n=int(n);assert 0<n<10000
    o=""
    for v,c in ((1000,"千"),(100,"百"),(10,"十")):
        q,n=divmod(n,v)
        if q:o+=(digits[q] if q>1 else "")+c
    return o+(digits[n] if n else "")
def label(a):
    n,*parts=a.split("_");return "第"+kan(n)+"条"+"".join("の"+kan(v) for v in parts)
# Whitespace inside Japanese legal labels is common in official HTML, e.g.
# 第 八 条. Capture exactly the article heading, not instructions ending 中.
KAN="〇一二三四五六七八九十百千"
head=re.compile(r"^([ \t]*)(第\s*["+KAN+r"](?:\s*["+KAN+r"])*\s*条(?:\s*の\s*["+KAN+r"](?:\s*["+KAN+r"])*)*)(?:[ \t]+)(\S.*)$")
parhead=re.compile(r"^([ \t]*)([0-9]+)[ \t]+(\S.*)$")
def doc_position(lines,section,article,paragraph):
    marks=[i for i,t in enumerate(lines) if norm(t)=="附則"]
    # Last standalone supplement heading is the document's own boundary;
    # earlier quotations can contain an embedded supplementary provision.
    if section=="supp":
        if not marks:return None
        low,high=marks[-1]+1,len(lines)
    else:
        low,high=0,marks[-1] if marks else len(lines)
    heads=[]
    for i in range(low,high):
        m=head.match(lines[i])
        if m:heads.append((i,len(m[1].expandtabs(2)),norm(m[2])))
    if not heads:return None
    depth=min(x[1] for x in heads)
    hh=[x for x in heads if x[1]==depth]
    matches=[k for k,x in enumerate(hh) if x[2]==label(article)]
    if len(matches)!=1:return None
    k=matches[0];a=hh[k][0];b=hh[k+1][0] if k+1<len(hh) else high
    # Drop site footer and trailing headings from a final article, preserving
    # the location hash as an HTML span rather than a legal-version hash.
    b=min([i for i in range(a+1,b) if any(y in norm(lines[i]) for y in ("ホームページについて","Copyright©","Webアクセシビリティ","お問い合わせ"))]+[b])
    if paragraph:
        pars=[(a,"1")]
        for j in range(a+1,b):
            m=parhead.match(lines[j])
            if m:pars.append((j,m[2]))
        if len({v for i,v in pars})!=len(pars):return None
        pp=[j for j,v in pars if v==paragraph]
        if len(pp)!=1:return None
        a=pp[0];b=min([j for j,v in pars if j>a]+[b])
    t=norm("".join(lines[a:b]))
    if len(t)<15:return None
    return {"heading":label(article),"section":section,"paragraph":paragraph,"firstLine":a+1,"lastLine":b,"spanSha256":sha(t.encode()),"spanCharacters":len(t),"indent":depth},t
# Test synthetic document with nested target article and spaced numeral.
assert doc_position(["第一条 本則本文","  第二条 被改正法の本文","第 二 条 次の本文","附 則","第一条 この法律は公布の日から施行するものとする。"],"supp","1","")
# Correct source-position rows from actual parsed official document.
posfail=[];positionproof={}
for r in bridges:
    if not r["document_law_id"] or not r["document_article"]:continue
    cid=r["changeId"];matches=[]
    for u in refs(cid,"sourceFinal"):
        x=doc_position(D[u][0],r["document_section"],r["document_article"],r["document_paragraph"])
        if x:matches.append((u,x))
    if len(matches)!=1:
        posfail.append({"changeId":cid,"bridgeURI":r["bridgeURI"],"reason":"unique heading/paragraph not identified","sourceBlockCounts":[len(D[u][0]) for u in refs(cid,"sourceFinal")]})
        continue
    u,(loc,t)=matches[0];ad=txt(cid,"sourceAdopted")
    # Count exact 32-character local anchors, not number of token matches.
    anchors={t[i:i+32] for i in range(0,len(t)-31,16)}
    hits=sum(x in ad for x in anchors)
    loc.update(url=u,rawSha256=D[u][2]["sha256"],adoptedAnchorCandidates=len(anchors),adoptedExact32CharAnchors=hits)
    positionproof[r["bridgeURI"]]=loc
    # Keep stronger existing explicit bill-operation evidence, if present.
    if r["continuity_status"]!="bill-operation-confirmed":
        r.update(mappingStatus="official-document-position-confirmed",document_clause_sha256=loc["spanSha256"],proof_scope="衆議院公布法の独立条見出しと段落境界から該当文書位置を確認。採択修正内の原文一致数を別途記録。",limit="公布文書の位置確認であり、選定変更の全成分・被改正法の法令版同一性を認定しない。")
# Exact operation anchors for known target components. The original proposed
# insertion and the enacted statute are different axes. Only an absent old
# target component earns new-no-predecessor, unless a separate explicit
# renumbering already establishes a different old occupant.
def contains(s,parts):return all(norm(x) in s for x in parts)
def oldrow(cid,lawid,art,par):
    a=[r for r in bridges if r["changeId"]==cid and r["targetLawId"]==lawid and r["article"]==art and r["paragraph"]==par]
    if a:return a[0]
    b=next(r for r in bridges if r["changeId"]==cid)
    r={k:"" for k in b}
    r.update(bridgeURI=str(N["expanded-"+sha(("|".join([cid,lawid,art,par])).encode())[:24]]),changeURI=b["changeURI"],changeId=cid,billId=b["billId"],amendingLawId=b["amendingLawId"],targetLawId=lawid,article=art,paragraph=par,articleKey=lawid+"/"+art,mappingStatus="candidate",relation="consolidated-clause-candidate",amendmentDocumentLocator=b["amendmentDocumentLocator"],evidenceURLs=b["evidenceURLs"],limit="対象条項候補。",change_type="unresolved",continuity_status="not-established",amendment_operation=b["amendment_operation"],bill_version_before=b["bill_version_before"],bill_version_after=b["bill_version_after"],proof_scope="法案修正に記載された被改正法・条項位置の候補。")
    bridges.append(r);return r
cache={}
def hist(l):
    if l not in cache:cache[l]=history(l)
    return cache[l]
lc={}
def load(rid,l):
    if (rid,l) not in lc:lc[rid,l]=law(rid,l)
    return lc[rid,l]
def versions(l,aid):
    rr,hr=hist(l);own=[x for x in rr if x["law_revision_id"].endswith("_"+aid)]
    assert own;idx=rr.index(own[0]);assert idx>0
    return rr[idx-1],own,hr
# For newly enacted laws, e-Gov's initial revision suffix is fifteen zeros,
# NOT the law's own ID. Only new enactments after the archive baseline may
# be treated as original editions. Official documentation:
# https://laws.e-gov.go.jp/docs/law-data-basic/da91fe9-law-revisions/
B={x["billId"]:x for x in read("bills.csv")}
docversions={};docversion_attempts=[]
def probe_own(item):
    aid,bid=item
    try:
        rr,hr=history(aid)
        orig=[v for v in rr if v["law_revision_id"].endswith("_000000000000000") or v["law_revision_id"].endswith("_"+aid)]
        assert orig,"no original/baseline revision"
        # The original date must be independently established by the law info.
        # For a staged initial law, inspect every original revision, not a
        # later revision introduced by some other law.
        results=[]
        for rv in orig[:12]:
            rid=rv["law_revision_id"];j,r=law(rid,aid)
            promulgated=str(j["law_info"].get("promulgation_date",""))
            if not promulgated:
                # Official revision metadata may carry the promulgation date.
                promulgated=str(j["revision_info"].get("amendment_promulgate_date") or rv.get("amendment_promulgate_date") or "")
            if promulgated.replace("-","")!=B[bid]["published"].replace("-",""):continue
            r["history"]=hr;r["promulgationDate"]=promulgated
            results.append((j,r))
        assert results,"initial revision date not matched"
        return aid,results,None
    except Exception as e:return aid,[],str(e)[:180]
pairs=sorted({(r["document_law_id"],r["billId"]) for r in bridges if r["document_law_id"]})
with ThreadPoolExecutor(max_workers=6) as ex:
    for aid,results,error in ex.map(probe_own,pairs):
        docversions[aid]=results
        docversion_attempts.append({"lawId":aid,"retrievedRevisionIds":[r["revisionId"] for j,r in results],"error":error})
# Match actual content with the official promulgation source, not merely a
# law ID, title, article number or a generic marker. E-Gov clause and exact
# source anchor are recorded separately. Document own-law version != target
# consolidated law history.
for r in bridges:
    if not r["document_law_id"] or not r["document_article"]:continue
    cid=r["changeId"]
    final=txt(cid,"sourceFinal")
    for j,rec in docversions.get(r["document_law_id"],[]):
        t=clause(j,r["document_article"],r["document_paragraph"],r["document_section"])
        if not t:continue
        # Require at least two non-overlapping substantive fragments (or the
        # entire short clause), and unique occurrence in final official source.
        chunks=[t[i:i+24] for i in range(0,len(t)-23,24)]
        hits=[v for v in chunks if len(v)>=24 and final.count(v)==1]
        if not (len(set(hits))>=2 or (len(t)>=12 and final.count(t)==1)):continue
        r.update(document_revision_id=rec["revisionId"],document_clause_sha256=sha(t.encode()),mappingStatus="document-position-cross-source-confirmed",proof_scope="新規制定時等の法令履歴ID（末尾ゼロを含む）・公布日の一致と、e-Gov条項の実本文と公布法の特徴的な原文一致を確認。施行法の同一条項の履歴とは別。",limit="公布文書自身の条項位置と法令版の確認。採択修正による全構成要素や、他の被改正法の条項同一性は認定しない。",evidenceURLs="|".join(sorted(set(r["evidenceURLs"].split("|")+[rec["url"],rec["history"]["url"]]))))
        positionproof[r["bridgeURI"]]={"status":"document-position-cross-source-confirmed","revision":rec,"clauseSha256":sha(t.encode()),"exactDistinct24CharAnchors":len(set(hits)),"fullClauseMatched":final.count(t)==1,"sourceURLs":refs(cid,"sourceFinal")}
        break
def getclause(j,art,par,sub=""):
    if not sub:return clause(j,art,par)
    a=legal_articles(j,"main").get(art)
    if not a:return None
    def pick(a,tag,n):
        q=[x for x in children(a) if x.get("tag")==tag and x.get("attr",{}).get("Num")==n]
        return q[0] if len(q)==1 else None
    a=pick(a,"Paragraph",par)
    if a:a=pick(a,"Item","1")
    if a:a=pick(a,"Subitem1",sub)
    return norm(text(a)) if a else None
attempts=[]
def verify_component(cid,l,art,par,adopted,final,marker,mode="new",oldmarker="",sub=""):
    r=oldrow(cid,l,art,par)
    try:
        assert contains(txt(cid,"sourceAdopted"),adopted),"adopted instruction absent"
        assert contains(txt(cid,"sourceFinal"),final),"promulgated instruction/content absent"
        ori=txt(cid,"sourceOriginal")
        assert norm(marker) not in ori or mode=="delete","new distinctive marker also in original"
        pre,own,hr=versions(l,r["amendingLawId"]);preid=pre["law_revision_id"];bj,br=load(preid,l);prev=getclause(bj,art,par,sub)
        for x in own:
            rid=x["law_revision_id"];aj,ar=load(rid,l);cur=getclause(aj,art,par,sub)
            if mode=="delete":
                good=bool(prev) and cur is None and norm(oldmarker) in prev
            else:
                good=bool(cur) and norm(marker) in cur and (not prev or norm(marker) not in prev)
                if mode=="replace":good=good and bool(prev) and norm(oldmarker) in prev
            if good:break
        else:raise AssertionError("exact component not located in new revision")
        if mode=="new" and prev:
            # Old number occupied: never assert a predecessor or full identity.
            # The distinct introduced component itself is proved by the text.
            status="adopted-component-version-confirmed-continuity-unresolved";ctype="introduced-component";cont="old-number-occupied-identity-unresolved"
        elif mode=="new":
            status="adopted-operation-and-version-confirmed";ctype="new";cont="new-no-predecessor"
        elif mode=="delete":
            status="adopted-operation-and-version-confirmed";ctype="delete";cont="explicit-deletion-confirmed"
        else:
            status="adopted-operation-and-version-confirmed";ctype="replace";cont="explicit-component-replacement-confirmed"
        # Reuse existing URI only at its original specificity. For a subitem
        # check, create a distinct node, leave original broad row a candidate.
        if sub:
            broad=r;r={**broad,"bridgeURI":str(N["subitem-"+sha((broad["bridgeURI"]+"|"+sub).encode())[:24]]),"articleKey":l+"/"+art,"amendmentDocumentLocator":broad["amendmentDocumentLocator"]+"（第1号細分"+sub+"）"}
            bridges.append(r)
        before_ok=mode in ("delete","replace")
        r.update(revisionBefore=preid,revisionAfter=rid,effectiveDate=x.get("amendment_enforcement_date") or rid.split("_")[1],before_article=art if before_ok else "",before_paragraph=par if before_ok else "",after_article="" if mode=="delete" else art,after_paragraph="" if mode=="delete" else par,beforeClauseSha256=sha(prev.encode()) if before_ok and prev else "",afterClauseSha256=sha(cur.encode()) if cur else "",mappingStatus=status,relation="direct-amendment-component",change_type=ctype,continuity_status=cont,bill_version_before="原案の当該改正成分を確認。施行法の旧条項とは別。",bill_version_after="採択修正と公布法の当該成分を照合。",proof_scope="採択修正・公布法の特定文言と被改正法の施行版の該当成分を照合。"+("旧番号の先行規定との同一性は未認定。" if prev and mode=="new" else ""),limit="対象成分のみ。変更レコード全体・理由・法的効果は完全認定しない。",evidenceURLs="|".join(sorted(set(r["evidenceURLs"].split("|")+[br["url"],ar["url"],hr["url"]]))))
        proof={"changeId":cid,"bridgeURI":r["bridgeURI"],"lawId":l,"article":art,"paragraph":par,"subitem":sub,"status":status,"before":br,"after":ar,"history":hr,"originalMarkerAbsent":norm(marker) not in ori,"beforeNumberOccupied":prev is not None,"adoptedAndFinalAnchorsVerified":True,"oldOccupantSha256":sha(prev.encode()) if prev else ""}
        attempts.append(proof)
    except Exception as e:
        attempts.append({"changeId":cid,"lawId":l,"article":art,"paragraph":par,"subitem":sub,"status":"unresolved","reason":str(e)[:180]})
# Source-specific distinctive phrases; all tests fail closed.
verify_component("217-kaku-21-advice","323AC0000000205","30_8","2",["第三十条の八","必要な助言を行うものとする"],["第三十条の八に次の一項を加える","必要な助言を行うものとする"],"都道府県に対し、必要な助言を行うものとする")
verify_component("217-kaku-21-beds","401AC0000000064","7_2","",["第七条の二","病床の削減"],["第七条の二","病床の削減"],"病床の削減")
verify_component("217-kaku-21-beds","401AC0000000064","7_3","",["第七条の三","予算の範囲内"],["第七条の三","予算の範囲内"],"国は、予算の範囲内")
verify_component("217-kaku-21-ehr","401AC0000000064","12_3","4",["第十二条の三","令和十二年十二月三十一日"],["第十二条の三","令和十二年十二月三十一日"],"令和十二年十二月三十一日")
verify_component("217-kaku-21-records","401AC0000000064","12_3","3",["第十二条の三","電子診療録等情報"],["第十二条の三","電子診療録等情報"],"電子診療録等情報を電子的に提供")
verify_component("217-kaku-30-secrecy","323AC0000000131","218","3",["第二百十八条第二項の次に一項を加える","一年を超えない期間を定めて"],["第二百十八条","一年を超えない期間を定めて"],"一年を超えない期間を定めて")
verify_component("217-kaku-30-secrecy","323AC0000000131","219","3",["第二百十九条第二項の次に一項を加える","漏らしてはならない旨を命ずる期間"],["第二百十九条","漏らしてはならない旨を命ずる期間"],"漏らしてはならない旨を命ずる期間")
verify_component("217-kaku-50-deterrence","341AC0000000132","33","1",["第三十条の三を第三十二条とし","第三十三条第一項","その抑止のための措置"],["第三十三条","その抑止のための措置"],"その抑止のための措置")
verify_component("217-kaku-50-deterrence","341AC0000000132","34","1",["第三十条の三を第三十二条とし","第三十四条第一項","顧客等言動に"],["第三十四条","顧客等言動に"],"顧客等言動に")
for sub in ("7","8"):
    verify_component("added-213-衆法-13-1","323AC1000000194","12","1",["第十二条第一項第一号ト及びチ中","二十万円","五万円"],["第十二条第一項第一号ト及びチ中","二十万円","五万円"],"五万円",mode="replace",oldmarker="二十万円",sub=sub)
verify_component("added-213-衆法-13-3","323AC1000000194","21_2","2",["第二十一条の二第二項を削る"],["第二十一条の二第二項を削る"],"第二十一条の二第二項を削る",mode="delete",oldmarker="政党")
verify_component("added-213-衆法-13-2","323AC1000000194","13_2","1",["第十三条の二第一項中","及び年月"],["第十三条の二","項目別の金額及び年月"],"項目別の金額及び年月")
# More explicit references within the already identified family-law provisions.
reference_attempts=[]
for cid,art,par,anchor in [
("added-213-閣法-47-1","766","","新民法第七百六十六条"),
("added-213-閣法-47-2","824_2","1","第八百二十四条の二"),
("added-213-閣法-47-2","824_2","2","第八百二十四条の二")]:
    r=oldrow(cid,"129AC0000000089",art,par)
    try:
        assert any(anchor in span for u in refs(cid,"sourceFinal") for proof,span in [doc_position(D[u][0],"supp","17" if cid.endswith("-1") else "18","") or ({}, "")]),"reference not localized to selected supplementary article"
        assert r["revisionBefore"] and r["revisionAfter"]
        j0,b=load(r["revisionBefore"],r["targetLawId"]);j1,a=load(r["revisionAfter"],r["targetLawId"])
        c0=clause(j0,art,par);c1=clause(j1,art,par);assert c1 and c0!=c1
        r.update(mappingStatus="explicit-reference-and-versions-confirmed",relation="explicit-reference-not-direct-amendment",change_type="reference",continuity_status="referenced-provision-not-identity-claim",before_article=art if c0 else "",before_paragraph=par if c0 else "",after_article=art,after_paragraph=par,beforeClauseSha256=sha(c0.encode()) if c0 else "",afterClauseSha256=sha(c1.encode()),proof_scope="公布法の明示参照と取得した法令版の該当条項を確認。",limit="当該参照を国会修正による被参照条項の直接改正とは扱わない。")
        reference_attempts.append({"changeId":cid,"article":art,"paragraph":par,"status":"confirmed","before":b,"after":a})
    except Exception as e:reference_attempts.append({"changeId":cid,"article":art,"paragraph":par,"status":"unresolved","reason":str(e)[:180]})
# Record-level audit: source retrieval and all candidate/confirmed components,
# not a blanket 'all verified' assertion.
def ispos(r):return r["mappingStatus"] in ("official-document-position-confirmed","document-position-cross-source-confirmed")
def strict(r):return r["mappingStatus"]=="adopted-operation-and-version-confirmed"
def ref(r):return r["mappingStatus"]=="explicit-reference-and-versions-confirmed"
def component(r):return r["mappingStatus"]=="adopted-component-version-confirmed-continuity-unresolved"
by=defaultdict(list)
for r in bridges:by[r["changeId"]].append(r)
assert len({r["bridgeURI"] for r in bridges})==len(bridges)
assert set(by)==set(R)
for r in matrix:
    zz=by[r["changeId"]]
    r.update(mappingRows=len(zz),mappingStatus="|".join(sorted({x["mappingStatus"] for x in zz})),verifiedVersionRows=sum(strict(x) or ref(x) for x in zz),verifiedDocumentPositions=sum(ispos(x) for x in zz),strictDirectRows=sum(strict(x) for x in zz),billOperationsConfirmed=sum(x["continuity_status"]=="bill-operation-confirmed" for x in zz),versionComponentContinuityUnresolvedRows=sum(component(x) for x in zz))
write("all-95-mapping-status.csv",matrix);write("article-bridge.csv",bridges)
ix=json.loads((p/"article-index.json").read_bytes());idx=defaultdict(list)
for r in bridges:
    if r["articleKey"]:idx[r["articleKey"]].append(dict(r,title=R[r["changeId"]]["title"],reasons=AR[r["changeId"]]))
ix.update(edition=ED,entries=dict(sorted(idx.items())));dump(p/"article-index.json",ix)
audit={"edition":ED,"baseManifestSha256":PIN,"officialDocumentHashesRechecked":len(D),"sourceTriplets":95,"positionProofs":positionproof,"unresolvedPositions":posfail,"ownDocumentVersionAttempts":docversion_attempts,"consolidatedComponentAttempts":attempts,"explicitReferenceAttempts":reference_attempts,"scope":"文書位置、改正成分、条項同一性、参照を区別。候補を確定数に含めない。"}
dump(p/"expanded-source-audit.json",audit)
# Rebuild RDF with all bridge nodes; add explicit audit-node provenance.
G=Graph().parse(p/"foundation.ttl")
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
    if r["continuity_status"]=="explicit-deletion-confirmed":assert not r["after_article"] and not r["afterClauseSha256"]
    if component(r):assert not r["before_article"]
# Each selected record has a retrievable source-triplet audit resource.
review=[]
for cid in sorted(R):
    rr=R[cid];d=details[cid];zz=by[cid];u=N["source-audit-"+sha(cid.encode())[:24]]
    G.add((u,RDF.type,N.SourceTripletAudit));G.add((u,N.changeURI,URIRef(zz[0]["changeURI"])))
    source_groups={}
    for role in ("sourceOriginal","sourceAdopted","sourceFinal"):
        ss=[]
        for a in d["documents"][role]:
            url=a["url"];assert D[url][2]["sha256"]==a["sha256"]
            ss.append({"url":url,"sha256":a["sha256"]})
            G.add((u,N[role],URIRef(url)))
        assert ss
        source_groups[role]=ss
    G.add((u,N.auditStatus,Literal("all-three-official-documents-retrieved-not-author-confirmed")))
    G.add((u,N.strictComponentCount,Literal(sum(strict(r) for r in zz))))
    G.add((u,N.documentPositionCount,Literal(sum(ispos(r) for r in zz))))
    G.add((u,N.referenceCount,Literal(sum(ref(r) for r in zz))))
    review.append({"changeId":cid,"changeURI":zz[0]["changeURI"],"billId":rr["billId"],"title":rr["title"],"article":rr["article"],"description":rr["description"],"reasonSummary":rr["reasonSummary"],"reasonLimit":rr["reasonLimit"].replace("C独立査読","C段階のAI支援照合"),"documents":source_groups,"operationIDs":d["operationIDs"],"mappingStatus":[{"key":r["articleKey"],"status":r["mappingStatus"],"relation":r["relation"],"limit":r["limit"]} for r in zz],"reasons":[{k:a[k] for k in ("sourceURL","assessment","finding","limit","sourceId")} for a in AR[cid]],"authorConfirmation":"not-recorded"})
assert len(review)==95 and sum(len(x["reasons"]) for x in review)==213
dump(p/"author-review-data.json",{"edition":ED,"records":review,"notice":"自己確認記録用。公開データは未確認を維持し、個人情報・送信は不要。"})
# SHACL: reject false predecessor, false deletion successor, and a direct
# identity claim for an occupied-but-unresolved position.
SH=Namespace("http://www.w3.org/ns/shacl#");sh=Graph().parse(p/"shapes.ttl")
for name,cond,props in [("DeletedSuccessor","explicit-deletion-confirmed",["after_article","afterClauseSha256"]),("UnresolvedPredecessor","old-number-occupied-identity-unresolved",["before_article","beforeClauseSha256"])]:
    shape=N[name+"Shape"];sp=N[name+"Constraint"];sh.add((shape,RDF.type,SH.NodeShape));sh.add((shape,SH.targetClass,N.ArticleBridge));sh.add((shape,SH.sparql,sp));sh.add((sp,SH.message,Literal("Do not assert a false predecessor or successor.")))
    q="SELECT $this WHERE { $this <"+str(N.continuity_status)+"> \""+cond+"\" . "+" UNION ".join("{ $this <"+str(N[k])+"> ?x }" for k in props)+" }"
    sh.add((sp,SH.select,Literal(q)))
sh.serialize(p/"shapes.ttl",format="turtle")
ok,report,rt=validate(G,shacl_graph=sh,advanced=True);assert ok,rt;report.serialize(p/"shacl-report.ttl",format="turtle")
bad=Graph()
for t in G:bad.add(t)
target=next(URIRef(r["bridgeURI"]) for r in bridges if r["continuity_status"]=="new-no-predecessor")
bad.add((target,N.before_article,Literal("30")));assert not validate(bad,shacl_graph=sh,advanced=True)[0]
G.serialize(p/"foundation.ttl",format="turtle");G.serialize(p/"foundation.jsonld",format="json-ld")
assert set(Graph().parse(p/"foundation.ttl"))==set(G)==set(Graph().parse(p/"foundation.jsonld",format="json-ld"))
# Add a query that returns all source-triplet audits with distinct coverage
# counts. The existing three-graph external join is rerun on the real exam input.
queries=json.loads((p/"query-results.json").read_bytes())
newq="PREFIX f: <"+str(N)+">\nSELECT ?change ?direct ?positions ?references WHERE { ?a a f:SourceTripletAudit; f:changeURI ?change; f:strictComponentCount ?direct; f:documentPositionCount ?positions; f:referenceCount ?references } ORDER BY ?change\n"
put("source-audit.rq",newq);queries["source-audit"]={}
for k in queries:
    rs=G.query((p/(k+".rq")).read_text());queries[k]={"columns":[str(v) for v in rs.vars],"rows":[[str(v) if v is not None else "" for v in row] for row in rs]}
assert len(queries["source-audit"]["rows"])==95 and queries["external"]["rows"] and queries["continuity"]["rows"]
dump(p/"query-results.json",queries)
ext=json.loads((p/"external-continuity-results.json").read_bytes());eb,er=get(ext["source"]["examSource"]["url"],2000000);assert er["sha256"]==ext["source"]["examSource"]["sha256"]
with zipfile.ZipFile(io.BytesIO(eb)) as z:eg=Graph().parse(data=z.read("barexam.ttl").decode("utf-8-sig"),format="turtle")
assert len(eg)==94840
erows=list((G+eg).query(ext["source"]["actualExternalQuery"]));assert erows
ext["source"]["actualExternalResultRows"]=len(erows);ext["rows"]=[[str(v) for v in rr] for rr in erows];dump(p/"external-continuity-results.json",ext)
obs=json.loads((p/"source-observations.json").read_bytes());obs.update(edition=ED,external=ext["source"],expandedAudit="expanded-source-audit.json");dump(p/"source-observations.json",obs)
res=json.loads((p/"results.json").read_bytes());direct=[r for r in bridges if strict(r)];pos=[r for r in bridges if ispos(r)];references=[r for r in bridges if ref(r)];components=[r for r in bridges if component(r)]
res.update(edition=ED,baseManifest=PIN,bridgeRows=len(bridges),strictDirectRows=len(direct),strictDirectChanges=len({r["changeId"] for r in direct}),strictDirectBills=len({r["billId"] for r in direct}),documentPositionRows=len(pos),documentPositionChanges=len({r["changeId"] for r in pos}),documentPositionBills=len({r["billId"] for r in pos}),explicitReferenceRows=len(references),versionComponentContinuityUnresolvedRows=len(components),recordsWithAnyVerifiedComponent=len({r["changeId"] for r in direct+pos+references+components}),currentGraphTriples=len(G),queryRows={k:len(v["rows"]) for k,v in queries.items()},externalRealJoinRows=len(erows),officialSourceTripletsRetrieved=95,authorReviewPrepared=95,authorConfirmed=0,ownDocumentVersionRows=sum(bool(r["document_revision_id"]) and ispos(r) for r in bridges))
dump(p/"results.json",res)
# Author review page, available offline after initial load. No remote forms or
# trackers; local decisions are deliberately not committed to public RDF.
header='<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src &#x27;none&#x27;; style-src &#x27;self&#x27;; script-src &#x27;self&#x27;; connect-src &#x27;self&#x27;; base-uri &#x27;none&#x27;; form-action &#x27;none&#x27;"><title>作者確認ガイド | LawLOD</title><link rel="stylesheet" href="../ui-candidate.css"><link rel="stylesheet" href="foundation.css"></head><body><header><div><a class="brand" href="../index.html">LawLOD</a><nav><a href="index.html">法令から探す</a><a href="../quality.html">品質</a></nav></div></header><main id="main">'
def link(u,label):return '<a href="'+h(u)+'" rel="noreferrer">'+h(label)+'</a>'
out=[header,'<h1>一次資料確認ガイド（全95変更）</h1><p>応募規定上の全件本人確認義務ではなく、研究内容の自己点検です。AIの確認と作者本人の確認を区別します。判断は端末内だけで記録し、公開データへ自動反映しません。氏名・連絡先などを書かないでください。</p><section><h2>確認の進め方</h2><ol><li>原案・採択修正案・公布法で、何が変わったかを確認。</li><li>理由資料で、説明が個別変更・修正全体・背景のどれに当たるか判断。</li><li>記載と異なる場合は「要修正」、判断できない場合は「保留」。自分で資料を読んだ場合に限り「確認」を選択。</li></ol><p>まず代表例から確認：'+link("#review-"+sha("added-213-閣法-26-1".encode())[:20],"農業基本法")+ ' ／ '+link("#review-"+sha("added-213-閣法-47-2".encode())[:20],"民法819条・親権")+ ' ／ '+link("#review-"+sha("217-kaku-9-working-hours".encode())[:20],"教員の勤務時間")+'</p><p><label for="filter">検索</label> <input id="filter" type="search" placeholder="変更名・法案ID"></p><p id="progress" role="status">記録なし（0/95）</p><button id="export" type="button">端末の確認記録をJSONで保存</button> <label for="import">以前の記録を読み込む</label> <input type="file" id="import" accept="application/json,.json"><p id="notice" role="status"></p></section>']
for rr in review:
    cid=rr["changeId"];rid="review-"+sha(cid.encode())[:20]
    out.append('<details class="review-item" id="'+rid+'" data-id="'+h(cid)+'"><summary>'+h(rr["billId"]+' — '+rr["title"])+'</summary><p><strong>確認する条項：</strong>'+h(rr["article"])+'</p><p>'+link(rr["changeURI"],"LawLODの変更詳細")+'</p><p><strong>変更内容：</strong>'+h(rr["description"])+'</p><h3>公式資料</h3><ul>')
    for role,name in [("sourceOriginal","原案"),("sourceAdopted","採択修正案"),("sourceFinal","公布法")]:
        for d in rr["documents"][role]:out.append('<li>'+link(d["url"],name)+'</li>')
    out.append('</ul><p><strong>AIによる理由判定：</strong>'+h(rr["reasonSummary"])+'</p><p><strong>限界：</strong>'+h(rr["reasonLimit"])+'</p><h3>理由資料（本文と前後の文脈を読む）</h3><ul>')
    for a in rr["reasons"]:out.append('<li>'+link(a["sourceURL"],a["assessment"]+" — "+a["sourceId"])+'：'+h(a["finding"])+'（限界：'+h(a["limit"])+'）</li>')
    out.append('</ul><h3>自分の判断</h3><label>変更内容 <select data-field="change"><option value="">未確認</option><option value="confirmed">資料を読み確認</option><option value="revise">要修正</option><option value="hold">保留</option></select></label> <label>理由の説明範囲 <select data-field="reason"><option value="">未確認</option><option value="confirmed">資料を読み確認</option><option value="revise">要修正</option><option value="hold">保留</option></select></label><p><label>根拠箇所・修正メモ（個人情報を書かない）<textarea data-field="notes" rows="3"></textarea></label></p></details>')
out.append('</main><script src="author-review.js" defer></script></body></html>')
put("author-review.html","".join(out))
js=r"""(()=>{"use strict";const edition="EDITION",key="lawlod-author-review-"+edition,items=[...document.querySelectorAll(".review-item")],ids=new Set(items.map(e=>e.dataset.id));let state={};try{const x=JSON.parse(localStorage.getItem(key)||"{}");if(x&&typeof x==="object"&&!Array.isArray(x))state=x}catch(e){}const valid=new Set(["","confirmed","revise","hold"]);function clean(v){return {change:valid.has(v?.change)?v.change:"",reason:valid.has(v?.reason)?v.reason:"",notes:typeof v?.notes==="string"?v.notes.slice(0,4000):"",date:typeof v?.date==="string"?v.date.slice(0,32):""}}function progress(){const rows=Object.values(state),done=rows.filter(v=>v.change==="confirmed"&&v.reason==="confirmed").length,rev=rows.filter(v=>v.change==="revise"||v.reason==="revise").length,hold=rows.filter(v=>v.change==="hold"||v.reason==="hold").length;document.querySelector("#progress").textContent="両項目を確認 "+done+"/95・要修正 "+rev+"・保留 "+hold+"（自己記録。公開データには未反映）"}function persist(){try{localStorage.setItem(key,JSON.stringify(state))}catch(e){document.querySelector("#notice").textContent="端末への保存不可。JSON保存を利用してください。"}progress()}function render(){for(const el of items){const v=clean(state[el.dataset.id]);for(const f of el.querySelectorAll("[data-field]"))f.value=v[f.dataset.field];}progress()}for(const el of items)for(const f of el.querySelectorAll("[data-field]"))f.addEventListener("change",()=>{let v=clean(state[el.dataset.id]);v[f.dataset.field]=f.value;v.date=new Date().toISOString();state[el.dataset.id]=clean(v);persist()});document.querySelector("#filter").addEventListener("input",e=>{const q=e.target.value.toLowerCase().trim();for(const el of items)el.hidden=!el.textContent.toLowerCase().includes(q)});document.querySelector("#export").addEventListener("click",()=>{for(const el of items){const v=clean(state[el.dataset.id]);const n=el.querySelector('[data-field="notes"]').value;if(n!==v.notes){v.notes=n;v.date=new Date().toISOString();state[el.dataset.id]=clean(v)}}persist();const blob=new Blob([JSON.stringify({edition,reviewType:"self-reported-not-certified",records:state},null,2)],{type:"application/json"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="lawlod-author-review.json";a.click();URL.revokeObjectURL(url)});document.querySelector("#import").addEventListener("change",async e=>{try{const f=e.target.files[0];if(!f||f.size>1000000)throw Error("ファイルサイズ");const x=JSON.parse(await f.text());if(x.edition!==edition||!x.records||typeof x.records!=="object")throw Error("版が異なります");const cleanState={};for(const [id,v] of Object.entries(x.records))if(ids.has(id))cleanState[id]=clean(v);state=cleanState;persist();render();document.querySelector("#notice").textContent="端末内に読み込みました。"}catch(err){document.querySelector("#notice").textContent="読み込みできません："+err.message}});render();if(location.hash){const el=document.getElementById(location.hash.slice(1));if(el?.matches("details"))el.open=true}})();"""
put("author-review.js",js.replace("EDITION",ED))
f=p/"index.html";s=f.read_text()
s=re.sub(r"公布法内の文書位置を確認した変更は\d+件（\d+行）、採択修正と法令履歴を厳密に照合した直接改正成分は\d+行・\d+変更・\d+法案です。","公布法内の文書位置を確認した変更は"+str(res["documentPositionChanges"])+"件（"+str(res["documentPositionRows"])+"行）、採択修正と法令履歴を厳密に照合した直接改正成分は"+str(res["strictDirectRows"])+"行・"+str(res["strictDirectChanges"])+"変更・"+str(res["strictDirectBills"])+"法案です。",s)
s=s.replace("全95変更について原案・採択修正・公布法を取得しました。","全95変更について原案・採択修正・公布法の84原本をハッシュ再照合しました。"+str(res["recordsWithAnyVerifiedComponent"])+"変更に、文書位置・直接改正成分・参照の少なくとも一つの確認があります。全構成要素の確定とは異なります。")
s=s.replace('本人確認用95件一覧</a>。','本人確認用95件一覧</a> ／ <a href="author-review.html">一次資料確認ガイド（端末内記録）</a>。')
s=s.replace('位置・新設・移動・根拠表</a>','位置・新設・移動・根拠表</a> ／ <a href="expanded-source-audit.json">今回の原本照合・未確認一覧</a>')
f.write_text(s)
f=p/"query.html";s=f.read_text();assert "</select>" in s;s=s.replace("</select>",'<option value="source-audit">全95件の原本・対応状況</option></select>',1);f.write_text(s)
# Better labels on reverse lookup; never show reason claims for a candidate
# without a visible warning and source evidence.
f=p/"lookup.js";s=f.read_text();s=s.replace('d.append(p);for(const r of x.reasons)', 'd.append(p);const lim=document.createElement("p");lim.textContent=x.proof_scope+"／限界："+x.limit;d.append(lim);const ev=document.createElement("p");for(const u of x.evidenceURLs.split("|").filter(Boolean)){const l=document.createElement("a");l.href=u;l.rel="noreferrer";l.textContent="一次資料";ev.append(l,document.createTextNode("　"))}d.append(ev);for(const r of x.reasons)');f.write_text(s)
for rr in review:
    f=OUT/urllib.parse.unquote(urllib.parse.urlsplit(rr["changeURI"]).path.removeprefix("/lawlod/"))/"index.html"
    insert(f,'<section><h2>一次資料を自分で確認する</h2><p>'+link("../../../foundation/author-review.html#review-"+sha(rr["changeId"].encode())[:20],"この変更の原案・採択修正案・公布法・理由資料の確認ガイド")+'。</p></section>')
insert(OUT/"index.html",'<section><h2>一次資料確認と研究の追試</h2><p><a href="foundation/author-review.html">全95件の原案・採択修正案・公布法と理由資料を読む</a> ／ <a href="foundation/expanded-source-audit.json">原本照合記録</a>。本人の確認結果は自動公開しません。</p></section>')
with (p/"CONTINUITY.md").open("a",encoding="utf-8") as f:f.write("\n第8版: expanded-source-audit.json に原本ハッシュの再照合・文書位置・被改正法成分の追加検査を保存。author-review.html は作者の実際の判断を端末内で記録する支援ページであり、公開版の本人確認済み件数は0のまま。source-audit.rq は95変更の確認範囲の一覧。\n")
shutil.copy2(Path(__file__),p/"expanded-audit.py")
m=json.loads((OUT/"publication-manifest.json").read_bytes());m.update(previousManifestSha256=PIN,edition=ED,foundation=res)
cat=json.loads((OUT/"api/v1/catalog.json").read_bytes());cat["edition"]=ED;cat["foundation"]["resultsSummary"]=res;cat["foundation"]["expandedAudit"]=URL+"foundation/expanded-source-audit.json";cat["foundation"]["authorReview"]=URL+"foundation/author-review.html";dump(OUT/"api/v1/catalog.json",cat)
for n in ("changes.csv","links.csv","bills.csv","bill_links.csv","law-amendment-linked.ttl","law-amendment-linked.jsonld","reference-graph.nt","review/study/results.json","reuse-study/analysis.json","foundation/current-reason-assessments.csv"):
    assert sha((OUT/n).read_bytes())==old["files"][n]["sha256"],n
m=pack(OUT,m);assert set(old["files"]).issubset(m["files"])
print("EXPANDED_AUDIT "+json.dumps(dict(res,files=len(m["files"]),manifestSha256=sha((OUT/"publication-manifest.json").read_bytes()),zipSha256=sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),attempts=[{k:x.get(k) for k in ("changeId","article","paragraph","subitem","status","reason")} for x in attempts]),ensure_ascii=False),flush=True)
