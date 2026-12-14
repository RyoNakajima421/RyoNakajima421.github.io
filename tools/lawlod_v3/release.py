#!/usr/bin/env python3
"""Check exact release, install only validated update, verify anonymous deployed files."""
import hashlib,json,os,shutil,sys,time,urllib.request,zipfile,io
from pathlib import Path
from urllib.parse import quote
V2="212ba4169496fe332c56dd8f5229605e60475bf3f46bf111a11d1c5bfa0c6535"
V2ZIP="a9d017e4464426e238e1c0e97e60e7d48be83d35c32122c655350779970c271d"
V3="413a582dedec9ff25d9b36f7ee79572a1d45490db48a132229d8466a9de216d1"
V3ZIP="25ddaf9dae508840ad4774e6dfeabfd5dde31bbe76b18762b710ad7323fb10ca"
BASE="https://ryonakajima421.github.io/lawlod/"
def sha(b):return hashlib.sha256(b).hexdigest()
def verify(root,manifest_hash,zip_hash):
    b=(root/"publication-manifest.json").read_bytes()
    assert sha(b)==manifest_hash,"unexpected manifest"
    m=json.loads(b);assert m["baseUrl"]==BASE
    allfiles={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert allfiles==set(m["files"])|{"publication-manifest.json","LawLOD_PUBLIC.zip"}
    for n,v in m["files"].items():
        p=root/n;assert not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and p.stat().st_size==v["bytes"] and sha(p.read_bytes())==v["sha256"],n
    raw=(root/"LawLOD_PUBLIC.zip").read_bytes();assert sha(raw)==zip_hash
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(m["files"])|{"publication-manifest.json"} and z.testzip() is None
        assert sha(z.read("publication-manifest.json"))==manifest_hash
        assert all(sha(z.read(n))==v["sha256"] for n,v in m["files"].items())
    return m
def install(staging):
    new=staging/"lawlod";dest=Path("lawlod")
    m=verify(new,V3,V3ZIP);assert m["edition"]=="R6.11-public-projection-3"
    old_hash=sha((dest/"publication-manifest.json").read_bytes())
    assert old_hash in (V2,V3)
    old=verify(dest,old_hash,V2ZIP if old_hash==V2 else V3ZIP)
    assert set(old["files"])<=set(m["files"]) and old["counts"]==m["counts"]
    if old_hash==V2:
        changed={n for n in old["files"] if old["files"][n]!=m["files"][n]}
        assert changed=={"README.md","api/v1/catalog.json","data.html","index.html","quality.html"}
    assert all((Path(n)).read_bytes()==(staging/n).read_bytes() for n in [".nojekyll","index.html"])
    for p in new.rglob("*"):
        if p.is_file():
            d=dest/p.relative_to(new)
            if not d.exists() or d.read_bytes()!=p.read_bytes():
                d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,d)
    verify(dest,V3,V3ZIP)
    print("RELEASE_INSTALL_OK",V3,V3ZIP,len(m["files"]),flush=True)
def get(n,limit):
    u=BASE+quote(n,safe="/")
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-v3-live-verifier","Accept-Encoding":"identity","Cache-Control":"no-cache"}),timeout=45) as r:
        b=r.read(limit+1);assert r.status==200 and r.geturl()==u and len(b)<=limit,n
        return b
def live():
    for i in range(10):
        try:
            b=get("publication-manifest.json",10000000)
            if sha(b)==V3:break
        except Exception:
            pass
        time.sleep(8)
    else:raise RuntimeError("new manifest not visible")
    m=json.loads(b)
    new=[n for n in m["files"] if n.startswith("research-v3/")]
    sample=new+["index.html","data.html","quality.html","api/v1/catalog.json","LICENSE-DATA.md","main.ttl","changes.csv","sources.csv","sparql.html"]
    sample=[n for n in sample if n in m["files"]]
    for n in sample:
        v=m["files"][n];p=get(n,v["bytes"]);assert len(p)==v["bytes"] and sha(p)==v["sha256"],n
    raw=get("LawLOD_PUBLIC.zip",27638237);assert len(raw)==27638237 and sha(raw)==V3ZIP
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None and set(z.namelist())==set(m["files"])|{"publication-manifest.json"}
        assert sha(z.read("publication-manifest.json"))==V3 and all(sha(z.read(n))==v["sha256"] for n,v in m["files"].items())
    print("V3_LIVE_OK",json.dumps({"url":BASE,"anonymous":True,"manifestSha256":V3,"zipSha256":V3ZIP,"zipPayloadFiles":len(m["files"]),"liveFilesChecked":len(sample),"extension":m["extensionCounts"]},ensure_ascii=False),flush=True)
if __name__=="__main__":
    if sys.argv[1]=="install":install(Path(sys.argv[2]))
    else:live()
