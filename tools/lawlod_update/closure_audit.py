#!/usr/bin/env python3
"""Audit the delivered public package, not a development dependency list.
Raw official documents are kept in memory/temp only; receipts contain hashes.
"""
import csv, hashlib, importlib.metadata as md, json, re, subprocess, tempfile, urllib.request, urllib.error, zipfile
from collections import Counter
from pathlib import Path
from bs4 import BeautifulSoup
from rdflib import Graph
ROOT=Path("lawlod"); REVIEW=Path("lawlod-review"); OUT=Path("closure-audit"); OUT.mkdir()
def sha(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
def rows(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def csvout(p,rr):
    with p.open("w",encoding="utf-8",newline="") as f:w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
def get(url):
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"LawLOD-public-source-audit/1.0","Accept-Encoding":"identity"})
        with urllib.request.urlopen(req,timeout=18) as r:
            b=r.read(40000001)
            if len(b)>40000000:raise ValueError("response too large")
            return b,{"url":url,"finalURL":r.geturl(),"status":r.status,"bytes":len(b),"sha256":sha(b)}
    except urllib.error.HTTPError as e:return None,{"url":url,"status":e.code}
    except Exception as e:return None,{"url":url,"status":type(e).__name__}
def norm(s):return re.sub(r"\s+","",s)
m=load(ROOT/"publication-manifest.json")
# Complete file-by-file attribution inventory with explicit scope; not legal advice.
inv=[]
for n,v in sorted(m["files"].items()):
    p=ROOT/n
    assert sha(p.read_bytes())==v["sha256"],n
    if n.startswith("vendor/oxigraph/"):
        kind="third-party-bundled";lic="MIT OR Apache-2.0; component-specific notices";notice="vendor/oxigraph/NOTICE-THIRD-PARTY.txt"
    elif n in ("LICENSE-CODE.txt","LICENSE-DATA.md"):
        kind="license-text";lic="license text; not a new license grant";notice=n
    elif n.endswith((".py",".js",".css",".rq")) or n=="tools/requirements.txt":
        kind="project-code";lic="MIT";notice="LICENSE-CODE.txt"
    elif n.endswith((".csv",".json",".jsonld",".nt",".ttl",".html",".md")) or n==".nojekyll":
        kind="project-edited-data-documentation";lic="CC BY 4.0 for original edited data; MIT for project code; external references excluded";notice="LICENSE-DATA.md"
    else:raise ValueError("unclassified distribution file "+n)
    inv.append(dict(path=n,sha256=v["sha256"],bytes=v["bytes"],classification=kind,licenseScope=lic,notice=notice))
assert len(inv)==len(m["files"])
assert not [x for x in inv if x["path"].endswith((".pdf",".docx",".xlsx",".png",".jpg",".woff",".woff2"))]
csvout(OUT/"distribution-license-inventory.csv",inv)
pkg=load(ROOT/"vendor/oxigraph/package.json")
vend=load(ROOT/"vendor/oxigraph/NOTICE-INVENTORY.json")
notice=(ROOT/"vendor/oxigraph/NOTICE-THIRD-PARTY.txt").read_text(encoding="utf-8")
assert pkg["name"]=="oxigraph" and pkg["version"]=="0.5.14" and pkg["license"]=="MIT OR Apache-2.0"
components=vend["components"]
# Retain conservative inventory and identify missing literal notice names (not an exact WASM SBOM).
missing=[c["name"] for c in components if c["name"].lower() not in notice.lower()]
deps=[]
for name in ("rdflib","pyparsing","beautifulsoup4","soupsieve","typing-extensions","playwright","pyee","greenlet"):
    try:
        d=md.distribution(name);metadata=d.metadata
    except md.PackageNotFoundError:continue
    licfiles=[str(f) for f in (d.files or []) if "license" in str(f).lower() or "copying" in str(f).lower() or "notice" in str(f).lower()]
    deps.append(dict(name=name,version=d.version,licenseExpression=metadata.get("License-Expression"),licenseMetadata=metadata.get("License"),licenseClassifiers=[s for s in metadata.get_all("Classifier",[]) if s.startswith("License ::")],noticeFiles=licfiles,distributedInLawLOD=False))
dump(OUT/"license-audit.json",{"manifestSha256":sha((ROOT/"publication-manifest.json").read_bytes()),"inventoryRows":len(inv),"categories":dict(Counter(x["classification"] for x in inv)),"bundledEngine":{k:pkg[k] for k in ("name","version","license")},"conservativeSourceComponentCount":len(components),"namesNotFoundInNotice":missing,"pythonEnvironment":deps,"scope":"Automated inventory and actual package metadata; not a legal opinion or exact binary SBOM. External URIs are references, not relicensed contents."})
# Execute concrete tasks for three distinct user roles; no human effect claims.
change={r["changeId"]:r for r in rows(ROOT/"readable-changes.csv")}
mixed=rows(ROOT/"review/study/mixed-speech-change-pairs.csv")
teacher=[r for r in mixed if r["speechID"]=="121705124X01320250514_002"]
assert len(teacher)>=2 and len({r["assessment"] for r in teacher})>=2
exams=rows(ROOT/"research-v3/exam-join.csv")
assert len(exams)==2 and all(r["examAnswerRegraded"]=="false" for r in exams)
queue=rows(ROOT/"review/study/followup-31.csv")
assert len(queue)==31 and all(r["unresolvedQuestion"] and r["changeId"] in change for r in queue)
tax=[r for r in queue if r["changeId"].startswith("217-kaku-1-")]
assert tax
dump(OUT/"role-use-examples.json",{"scope":"Author-assisted executable examples, not user testing","education":{"task":"Compare explanation scopes in one teacher-reform speech","rows":teacher},"journalism":{"task":"Locate unresolved tax questions with official source pointers","rows":[{"changeId":r["changeId"],"question":r["unresolvedQuestion"],"sources":r["knownSourceURLs"]} for r in tax]},"legalResearch":{"task":"Find law-revision and old-exam identifier bridges without regrading answers","rows":exams}})
# Independently enumerate top-level adopted amendment instructions for a representative bill.
ops=[r for r in rows(ROOT/"research-v4/operation-map.csv") if r["billId"]=="211-衆法-13"]
assert len(ops)==10
raw,rec=get(ops[0]["sourceAdopted"])
enum={"source":rec,"status":"not-retrieved","wholeLawReplayRepeated":False}
if raw:
    s=norm(BeautifulSoup(raw,"html.parser").get_text())
    start="の一部を次のように修正する。"
    # Seven top-level instruction groups, ten formal operations.
    groups=["題名及び本則（第十一条を除く。）中","第一条中","第六条第二項中","第十条第一項中","第十一条の見出しを","本則に次の一条を加える。","附則第三条中"]
    begin=s.find(start)
    if begin>=0:
        section=s[begin+len(start):]
        offsets=[section.find(g) for g in groups]
        if offsets[0]>=0 and all(a<b for a,b in zip(offsets,offsets[1:])):
            # Distinct clauses at article 10 and article 11 are split; article 12 is a single insertion.
            parts=[section[offsets[i]:offsets[i+1]] for i in range(len(offsets)-1)]
            parts.append(section[offsets[-1]:].split("に改める。",1)[0]+"に改める。")
            checks=[parts[0].count("に改める。")==1,parts[1].count("を加える。")==1,parts[2].count("を加える。")==1,("を削り" in parts[3] and "同条第三項中" in parts[3] and "に改める。" in parts[3]),("見出しを" in parts[4] and "同条中" in parts[4] and "に改める。" in parts[4] and parts[4].count("」を「")==2),"第十二条" in parts[5],parts[6].endswith("に改める。")]
            if all(checks):
                numbering=[[1],[2],[3],[4,5],[6,7,8],[9],[10]]
                mapped=[]
                for i,numbers in enumerate(numbering):
                    for n in numbers:
                        op=next(o for o in ops if o["operationId"].endswith("OP%02d"%n))
                        mapped.append(dict(group=i+1,operationId=op["operationId"],selectedRecordIds=op["selectedRecordIds"],sourceGroupSha256=sha(parts[i].encode()),sourceScope=groups[i]))
                assert len(mapped)==10
                enum.update(status="all-ten-instructions-mapped",topLevelGroups=7,formalOperations=10,rows=mapped,sourceHashMatchesArchive=rec["sha256"]==ops[0]["amendmentRawSha256"])
            else:enum.update(status="structure-not-confirmed",checks=checks,groupLengths=[len(p) for p in parts])
        else:enum.update(status="anchors-not-confirmed",offsets=offsets)
dump(OUT/"representative-operation-audit.json",enum)
# Re-check all distinct original URLs among the 28 remaining document-level rows and the exceptional METI URL.
doc=load(REVIEW/"document-followup-2026-12-14.json")["rows"]
from concurrent.futures import ThreadPoolExecutor
urls=sorted({x["registeredSourceURL"] for x in doc}|{"https://www.meti.go.jp/speeches/kaiken/2025/20251107001.html","https://www.meti.go.jp/speeches/kaiken/2025/20251104001.html"})
def sourcecheck(u):
    b,r=get(u)
    if b:
        s=norm(BeautifulSoup(b,"html.parser").get_text()) if not b.startswith(b"%PDF") else ""
        r["contentType"]="PDF" if b.startswith(b"%PDF") else "HTML-or-other"
        if "20251107" in u:r["supportsTransitionRationale"]=all(norm(x) in s for x in ["流通の混乱","12月31日","11月13日"])
        r["fullMeaningReviewed"]=False
    return r
with ThreadPoolExecutor(max_workers=6) as pool:source_results=list(pool.map(sourcecheck,urls))
dump(OUT/"residual-url-audit.json",{"scope":"HTTP retrieval and fingerprints, not semantic certification; existing targeted judgments preserved","documentLinkRows":len(doc),"distinctURLs":len(urls),"retrieved":sum(r["status"]==200 for r in source_results),"rows":source_results})
# Locate the historic 21-character deletion in independent official HTML/PDF representations.
# Only hashes, page numbers and table-cell geometry are written; no raw legal text.
taxurls={"originalHTML":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/houan/g21709001.htm","adoptedHTML":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/syuuseian/15_902.htm","finalHTML":"https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21720250331013.htm","originalPDF":"https://www.sangiin.go.jp/japanese/joho1/kousei/gian/217/pdf/t0802170012170.pdf","finalPDF":"https://www.sangiin.go.jp/japanese/joho1/kousei/gian/217/pdf/s0802170012170.pdf"}
deleted="8f33beac9557be0cda9c22b131061f60145e020fe878c249c61f6a00a083b3a5"
def taxprobe(item):
    name,u=item;b,r=get(u);r["role"]=name
    if b is None:return r
    if name.endswith("HTML"):
        soup=BeautifulSoup(b,"html.parser")
        for x in soup(["script","style","noscript"]):x.decompose()
        s=norm(soup.get_text())
        r["hashHits"]=[i for i in range(len(s)-20) if sha(s[i:i+21].encode())==deleted]
        r["exactCellHits"]=[{"table":i,"row":j,"cell":k,"rowspan":c.get("rowspan","1"),"colspan":c.get("colspan","1")} for i,t in enumerate(soup.find_all("table")) for j,tr in enumerate(t.find_all("tr")) for k,c in enumerate(tr.find_all(["td","th"],recursive=False)) if sha(norm(c.get_text()).encode())==deleted]
    else:
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"source.pdf";p.write_bytes(b)
            text=subprocess.run(["pdftotext","-layout",str(p),"-"],capture_output=True,check=True,timeout=45).stdout.decode("utf-8")
            r["pdfHashHits"]=[{"page":j+1,"count":sum(sha(s[i:i+21].encode())==deleted for i in range(len(s)-20))} for j,page in enumerate(text.split("\f")) if (s:=norm(page)) and any(sha(s[i:i+21].encode())==deleted for i in range(len(s)-20))]
    return r
with ThreadPoolExecutor(max_workers=5) as pool:taxresult=list(pool.map(taxprobe,taxurls.items()))
dump(OUT/"tax-table-diagnostic.json",{"historicDeletionSha256":deleted,"sources":taxresult,"fullReplayExact":False,"scope":"Compare independent representations and locate residual; no final-derived patch or full-text equivalence claim."})
# Explain the exact archived 19 residual events, using independent legal-number
# evidence and original/final PDFs, without changing the prior literal replay.
historic=load(REVIEW/"source-directed-replay-v2-2026-12-14.json")["tax"]
byrole={x["role"]:x for x in taxresult}
assert historic["differencesTruncated"] is False
hashes_ok=all(byrole[r].get("sha256")==historic["sourceHashes"][k] for r,k in [("originalHTML","original"),("adoptedHTML","adopted"),("finalHTML","final")])
body,src=get(taxurls["originalHTML"])
original=norm(BeautifulSoup(body,"html.parser").get_text()) if body else ""
laws=[
    ("医療法等の一部を改正する法律","八十七","https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21920251212087.htm",3),
    ("食品等の流通の合理化及び取引の適正化に関する法律及び卸売市場法の一部を改正する法律","六十九","https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21720250618069.htm",1),
    ("所得税法等の一部を改正する法律","十三","https://www.sangiin.go.jp/japanese/joho1/kousei/gian/217/meisai/m217080217001.htm",5)]
resolved=[]
for title,num,url,count in laws:
    b,rec=get(url);s=norm(BeautifulSoup(b,"html.parser").get_text()) if b else ""
    # Independent enactment source, not the replay final-text insertion.
    valid=title in s and ("法律第"+num+"号" in s or (num=="十三" and "法律番号13" in s and "令和7年3月31日" in s))
    hits=original.count(title+"（令和七年法律第▼▼▼")
    expected_insert_hash=sha(num.encode())
    diff_hits=sum(x["op"]=="insert" and x["sha256"]==expected_insert_hash for x in historic["differences"])
    resolved.append({"title":title,"lawNumberKanji":num,"independentSource":rec,"enactmentIdentityConfirmed":valid,"originalPlaceholderCount":hits,"expectedCount":count,"historicalInsertionHashCount":diff_hits,"insertedNumberSha256":expected_insert_hash,"explained":valid and hits==count==diff_hits})
pdf_ok=byrole["originalPDF"].get("pdfHashHits")==byrole["finalPDF"].get("pdfHashHits")==[{"page":21,"count":1},{"page":34,"count":1}]
html_ok=len(byrole["originalHTML"].get("exactCellHits",[]))==2 and len(byrole["finalHTML"].get("exactCellHits",[]))==1 and byrole["adoptedHTML"].get("hashHits")==[]
d=historic["differences"]
placeholder_deletions=sum(x["op"]=="delete" and x["sha256"]==sha("▼▼▼".encode()) for x in d)
table_deletions=sum(x["op"]=="delete" and x["sha256"]==deleted for x in d)
all_explained=hashes_ok and pdf_ok and html_ok and all(x["explained"] for x in resolved) and placeholder_deletions==9 and table_deletions==1 and len(d)==19
replay={"historicalReplayReceipt":"lawlod-review/source-directed-replay-v2-2026-12-14.json","historicalCandidateSha256":historic["candidateSha256"],"historicalFinalSha256":historic["finalSha256"],"sameRawHTMLHashes":hashes_ok,"originalAndFinalPDFHeadingOccurrencesEqual":pdf_ok,"htmlTableHeadingOmission":html_ok,"lawNumberResolution":resolved,"placeholderDeletionEvents":placeholder_deletions,"tableDeletionEvents":table_deletions,"historicalDifferenceEvents":len(d),"allResidualsExplained":all_explained,"literalFullReplayExact":False,"freshFullReplayRepeated":False,"scope":"Prior source-directed replay residual attribution using official PDF and independent enactment records. Does not overwrite the literal HTML result or claim a new exact whole-law replay."}
dump(OUT/"tax-residual-attribution.json",replay)
print("TAX_RESIDUAL_RESULT "+json.dumps(replay,ensure_ascii=False),flush=True)
print("REPRESENTATIVE_ENUM_RESULT "+json.dumps(enum,ensure_ascii=False),flush=True)
print("CLOSURE_AUDIT_RESULT "+json.dumps({"inventoryRows":len(inv),"noticeComponents":len(components),"noticeNamesMissing":missing,"useCases":3,"representativeEnumeration":enum["status"],"retrievedSourceURLs":sum(r["status"]==200 for r in source_results),"sourceURLs":len(urls),"tax":taxresult},ensure_ascii=False),flush=True)
