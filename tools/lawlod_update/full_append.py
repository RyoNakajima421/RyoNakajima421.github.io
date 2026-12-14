#!/usr/bin/env python3
"""Preserve the full public projection when adding a reviewed bill. Candidate only.
Requires the output of append_222.py. Never writes the live directory or deploys.
"""
import hashlib, json, shutil, subprocess, sys, csv
from pathlib import Path
from urllib.parse import unquote
from rdflib import Graph
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify, pack, sha, dump, insert
base=Path("lawlod"); delta=Path("append-222-candidate"); out=Path("full-append-222")
old=verify(base)
receipt=json.loads(Path("append-222-receipt.json").read_bytes())
assert receipt["status"]=="passed" and receipt["publicationAuthorized"] is False
assert receipt["baseManifestSha256"]==sha((base/"publication-manifest.json").read_bytes())
assert not out.exists()
shutil.copytree(base,out)
def rows(path):
    with path.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def replace(path,old,new):
    p=out/path;s=p.read_text(encoding="utf-8");assert old in s,(path,old);p.write_text(s.replace(old,new),encoding="utf-8")
def write(p,s):p.write_text(s,encoding="utf-8")
def filehash(p):return sha(p.read_bytes())
assert len(rows(delta/"bills.csv"))==257
new=next(x for x in rows(delta/"bills.csv") if x["billId"]=="222-衆法-2")
newpath=unquote(new["billURI"].split("/lawlod/",1)[1])
assert newpath.startswith("id/bill/") and not (out/newpath).exists()
shutil.copytree(delta/newpath,out/newpath)
# Only changed tables and graphs are replaced; retain exact bytes of everything else.
for n in ["bills.csv","bill_links.csv","core.nt","law-amendment-linked.ttl","law-amendment-linked.jsonld"]:
    shutil.copyfile(delta/n,out/n)
for n in ["changes.csv","sources.csv","links.csv","component-review.csv","readable-changes.csv","reason-sources.csv"]:
    assert (base/n).read_bytes()==(out/n).read_bytes()
for n,fmt in [("core.nt","nt"),("law-amendment-linked.ttl","turtle"),("law-amendment-linked.jsonld","json-ld")]:
    prev=Graph().parse(base/n,format=fmt);now=Graph().parse(out/n,format=fmt)
    assert set(prev)<set(now)
assert (base/"reference-graph.nt").read_bytes()==(out/"reference-graph.nt").read_bytes()
m=json.loads((base/"publication-manifest.json").read_bytes())
m["previousManifestSha256"]=receipt["baseManifestSha256"]
m["edition"]="R6.11-public-projection-4-research-ui-2-append222-candidate"
m["counts"].update(bills=257,coreTriples=3321,mainTriples=4652,identifierPages=8213)
m["reviewedAppend"]={"billId":new["billId"],"scope":"partial-session-ledger-only; no amendment-reason claim","publicationAuthorized":False,"sourceReceipt":"review/append-222-receipt.json"}
dump(out/"review/append-222-receipt.json",receipt)
cat=json.loads((out/"api/v1/catalog.json").read_bytes())
cat["edition"]=m["edition"];cat["triples"]=4652
cat["sha256"]["turtle"]=filehash(out/"law-amendment-linked.ttl");cat["sha256"]["jsonld"]=filehash(out/"law-amendment-linked.jsonld")
cat["reviewedAppend"]={"billId":new["billId"],"uri":new["billURI"],"receipt":"review/append-222-receipt.json","scope":"partial-session-ledger-only","publicationAuthorized":False}
dump(out/"api/v1/catalog.json",cat)
replace("data.html","256件","257件");replace("data.html","256成立法案","257成立法案")
replace("data.html","3,315 triples","3,321 triples");replace("data.html","1,474法案・資料リンク",str(len(rows(out/"bill_links.csv")))+"法案・資料リンク")
replace("quality.html","第213〜221回国会の成立法案255件と第211回国会の部分収録1件、選定した主要変更95件です。","第213〜221回国会の成立法案255件、第211回と第222回の部分収録各1件、選定した主要変更95件です。")
replace("index.html","第213〜221回国会の成立法案と、第211回国会の一部を対象としています。","第213〜221回国会の成立法案と、第211回・第222回国会の一部を対象としています。")
section='<section><h2>第222回国会の追加候補</h2><p>公布が確認された法案1件を追加した検証候補です。第222回国会全体の網羅や採択修正理由の追加ではありません。既存の研究は固定版のデータに基づきます。</p><p><a href="'+newpath+'/index.html">追加法案の識別子</a> ／ <a href="review/append-222-receipt.json">追加・原典確認の記録</a></p></section>'
for p in ["index.html","data.html","quality.html"]:insert(out/p,section)
for n in ["README.md","UPDATE_GUIDE.md"]:
    p=out/n;write(p,p.read_text(encoding="utf-8")+"\n## 第222回会期の追加候補\n旧版の記録は固定版に関するものです。現候補は257法案・95変更。部分収録1法案を追加し、主RDF・構造RDFを再生成。採択修正理由の追加・公開承認はありません。review/append-222-receipt.json を参照。\n")
replace("verify_release.py","==[256,95,401,498]","==[m['counts']['bills'],95,401,498]")
# Include a current candidate citation instead of rewriting old historical receipts.
write(out/"review/APPEND-CITATION.md","旧公開版: https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/b5f3f327549beef22185d44263a184795fb39ccb/lawlod/LawLOD_PUBLIC.zip\n追加候補: 第222回国会1法案の台帳情報のみ。原文を収録しない。公開承認なし。既存の分析は旧固定版の入力ハッシュに拘束される。\n")
# All old resource pages and unrelated files must retain byte identity.
allow={"bills.csv","bill_links.csv","core.nt","law-amendment-linked.ttl","law-amendment-linked.jsonld","api/v1/catalog.json","index.html","data.html","quality.html","README.md","UPDATE_GUIDE.md","verify_release.py"}
for n,v in old["files"].items():
    assert (out/n).is_file(),n
    if n not in allow:assert filehash(out/n)==v["sha256"],n
p=pack(out,m)
oldids={n for n in old["files"] if n.startswith("id/") and n.endswith("/index.html")}
newids={n for n in p["files"] if n.startswith("id/") and n.endswith("/index.html")}
assert len(oldids)==8212 and oldids<newids and len(newids)==8213
assert set(p["files"])-set(old["files"])=={newpath+"/index.html",newpath+"/data.ttl",newpath+"/data.jsonld","review/append-222-receipt.json","review/APPEND-CITATION.md"}
# Reproduce the source-specific study from the appended full package; no input drift.
subprocess.run([sys.executable,"-B",str(out/"verify_release.py")],check=True)
study=Path("append-study-reproduced")
subprocess.run([sys.executable,"-B",str(out/"review/research.py"),str(out),str(study)],check=True)
for pth in study.iterdir():assert pth.read_bytes()==(out/"review/study"/pth.name).read_bytes(),pth.name
result={"status":"passed","oldIdentifierPagesPreserved":len(oldids),"newIdentifierPages":len(newids-oldids),"missingIdentifierPages":len(oldids-newids),"oldReferenceGraphByteIdentical":True,"historicalResearchReproduced":True,"counts":m["counts"],"candidateManifestSha256":filehash(out/"publication-manifest.json"),"candidateZipSha256":filehash(out/"LawLOD_PUBLIC.zip"),"publicationAuthorized":False}
dump(Path("full-append-222-receipt.json"),result)
print("FULL_APPEND_RESULT "+json.dumps(result,ensure_ascii=False),flush=True)
