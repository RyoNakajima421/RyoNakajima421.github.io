#!/usr/bin/env python3
"""Check exact release, install only validated update, verify anonymous deployed files."""
import hashlib,json,os,shutil,sys,time,urllib.request,zipfile,io,tempfile,subprocess
from pathlib import Path
from urllib.parse import quote
V3="413a582dedec9ff25d9b36f7ee79572a1d45490db48a132229d8466a9de216d1"
V3ZIP="25ddaf9dae508840ad4774e6dfeabfd5dde31bbe76b18762b710ad7323fb10ca"
V4="169ff0db273c50e2f1c7da9bb9a9f58bce57ed3fa5c5772f7da826f7883b7f5c"
V4ZIP="a869595ee1fda41273ee3140ff03df317a9cc195e1a9e81e828189826a261d1d"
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
    m=verify(new,V4,V4ZIP);assert m["edition"]=="R6.11-public-projection-4"
    old_hash=sha((dest/"publication-manifest.json").read_bytes())
    assert old_hash in (V3,V4)
    old=verify(dest,old_hash,V3ZIP if old_hash==V3 else V4ZIP)
    assert set(old["files"])<=set(m["files"]) and old["counts"]==m["counts"]
    if old_hash==V3:
        changed={n for n in old["files"] if old["files"][n]!=m["files"][n]}
        assert changed=={"LICENSE-DATA.md","README.md","UPDATE_GUIDE.md","api/v1/catalog.json","data.html","index.html","quality.html","research-v3/QUICKSTART.md"}
        assert len(set(m["files"])-set(old["files"]))==31 and all(n.startswith("research-v4/") for n in set(m["files"])-set(old["files"]))
    assert all((Path(n)).read_bytes()==(staging/n).read_bytes() for n in [".nojekyll","index.html"])
    for p in new.rglob("*"):
        if p.is_file():
            d=dest/p.relative_to(new)
            if not d.exists() or d.read_bytes()!=p.read_bytes():
                d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,d)
    verify(dest,V4,V4ZIP)
    print("RELEASE_INSTALL_OK",V4,V4ZIP,len(m["files"]),flush=True)
def get(n,limit):
    u=BASE+quote(n,safe="/")
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-v4-live-verifier","Accept-Encoding":"identity","Cache-Control":"no-cache"}),timeout=45) as r:
        b=r.read(limit+1);assert r.status==200 and r.geturl()==u and len(b)<=limit,n
        return b
def live():
    for i in range(10):
        try:
            b=get("publication-manifest.json",10000000)
            if sha(b)==V4:break
        except Exception:
            pass
        time.sleep(8)
    else:raise RuntimeError("new manifest not visible")
    m=json.loads(b)
    new=[n for n in m["files"] if n.startswith("research-v4/")]
    sample=new+["index.html","data.html","quality.html","api/v1/catalog.json","LICENSE-DATA.md","README.md","UPDATE_GUIDE.md","research-v3/QUICKSTART.md","main.ttl","changes.csv","sources.csv","sparql.html"]
    sample=[n for n in sample if n in m["files"]]
    for n in sample:
        v=m["files"][n];p=get(n,v["bytes"]);assert len(p)==v["bytes"] and sha(p)==v["sha256"],n
    raw=get("LawLOD_PUBLIC.zip",27836207);assert len(raw)==27836207 and sha(raw)==V4ZIP
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None and set(z.namelist())==set(m["files"])|{"publication-manifest.json"}
        assert sha(z.read("publication-manifest.json"))==V4 and all(sha(z.read(n))==v["sha256"] for n,v in m["files"].items())
    # Reproduce from the anonymously downloaded ZIP, not a repository checkout.
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/"public";root.mkdir()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for n in z.namelist():
                p=root/n;assert p.resolve().is_relative_to(root.resolve()) and not n.endswith("/")
                p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
        out=Path(tmp)/"reproduced"
        subprocess.run([sys.executable,"-B",str(root/"research-v4/build_v4.py"),str(root),str(out),"--research-only"],check=True)
        files=sorted(p for p in out.iterdir() if p.is_file());assert len(files)==22
        assert all(p.read_bytes()==(root/"research-v4"/p.name).read_bytes() for p in files)
        print("V4_ANONYMOUS_REPRODUCED",len(files),flush=True)
    print("V4_LIVE_OK",json.dumps({"url":BASE,"anonymous":True,"manifestSha256":V4,"zipSha256":V4ZIP,"zipPayloadFiles":len(m["files"]),"liveFilesChecked":len(sample),"extension":m["researchV4Counts"]},ensure_ascii=False),flush=True)
if __name__=="__main__":
    if sys.argv[1]=="install":install(Path(sys.argv[2]))
    else:live()
