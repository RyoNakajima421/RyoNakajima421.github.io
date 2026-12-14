#!/usr/bin/env python3
"""Stage only the already-shared, hash-pinned LawLOD public V2.
No private input, tokens, Git history, or access to private repositories.
"""
import argparse,hashlib,json,os,re,shutil,stat,tempfile,urllib.request,zipfile
from pathlib import Path,PurePosixPath
ZIP_SHA="a9d017e4464426e238e1c0e97e60e7d48be83d35c32122c655350779970c271d"
MANIFEST_SHA="212ba4169496fe332c56dd8f5229605e60475bf3f46bf111a11d1c5bfa0c6535"
ZIP_SIZE=27527774
BASE="https://ryonakajima421.github.io/lawlod/"
URL="https://drive.usercontent.google.com/download?id=1d45nAkMiPD4tqzfLvopEq_nTaa4FbYmv&export=download&confirm=t"
EDITION="R6.11-public-projection-2"
def sha(b):return hashlib.sha256(b).hexdigest()
def fetch(p):
    assert not p.exists(), "Refusing to overwrite download"
    request=urllib.request.Request(URL,headers={"User-Agent":"LawLOD-public-release-verifier/2","Accept":"application/zip,application/octet-stream,*/*"})
    with urllib.request.urlopen(request,timeout=80) as r:
        assert r.status==200,"Unexpected HTTP status"
        raw=r.read(ZIP_SIZE+1)
    assert len(raw)==ZIP_SIZE and sha(raw)==ZIP_SHA,"Anonymous Drive response is not the verified ZIP"
    p.write_bytes(raw)
    return True
def stage(archive,root):
    assert archive.is_file() and archive.stat().st_size==ZIP_SIZE and sha(archive.read_bytes())==ZIP_SHA,"ZIP hash mismatch"
    assert not root.exists(),"Output already exists"
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        assert len(names)==24704 and len(names)==len(set(names)) and z.testzip() is None
        for i in z.infolist():
            n=i.filename;p=PurePosixPath(n)
            assert not p.is_absolute() and not i.is_dir() and not any(x in ("",".","..") for x in n.split("/")) and "\\" not in n and not re.search(r'[\x00-\x1f]',n) and not any(x.lower()==".git" for x in p.parts)
            assert not stat.S_ISLNK(i.external_attr>>16)
        mb=z.read("publication-manifest.json");assert sha(mb)==MANIFEST_SHA
        m=json.loads(mb);assert m["edition"]==EDITION and m["baseUrl"]==BASE and len(m["files"])==24703
        assert set(names)==set(m["files"])|{"publication-manifest.json"}
        assert m["counts"]=={"bills":256,"changes":95,"components":137,"coreTriples":3315,"identifierPages":8212,"mainTriples":4645,"reasonLinks":213,"referenceTriples":49002,"sources":401}
        assert all(z.getinfo(n).file_size==v["bytes"] and sha(z.read(n))==v["sha256"] for n,v in m["files"].items())
        root.mkdir(parents=True)
        target=root/"lawlod";target.mkdir()
        for i in z.infolist():
            p=target/i.filename;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(i))
    shutil.copyfile(archive,target/"LawLOD_PUBLIC.zip")
    (root/".nojekyll").write_bytes(b"")
    (root/"index.html").write_text('<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LawLOD</title></head><body><main><h1>法律のこの一文は、なぜ変わった？</h1><p><a href="lawlod/">立法過程LODを開く</a></p><p><a href="lawlod/LawLOD_PUBLIC.zip">公開データ一式を取得</a></p></main></body></html>\n',encoding="utf-8")
    assert set(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())==set(m["files"])|{"publication-manifest.json","LawLOD_PUBLIC.zip"}
    assert all((target/n).stat().st_size==v["bytes"] and sha((target/n).read_bytes())==v["sha256"] for n,v in m["files"].items())
    assert sha((target/"LawLOD_PUBLIC.zip").read_bytes())==ZIP_SHA
    return {"edition":EDITION,"zipSha256":ZIP_SHA,"manifestSha256":MANIFEST_SHA,"verifiedFiles":24703,"siteFiles":24707,"publicOnly":True,"plannedUrl":BASE}
def main():
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);p.add_argument("--zip",type=Path);args=p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        archive=args.zip or Path(t)/"LawLOD_PUBLIC.zip"
        downloaded=fetch(archive) if args.zip is None else False
        result=stage(archive,args.output)
        print(json.dumps({**result,"anonymousDriveDownloadVerified":downloaded,"actualDeploymentVerified":False},ensure_ascii=False))
if __name__=="__main__":main()
