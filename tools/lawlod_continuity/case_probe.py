#!/usr/bin/env python3
"""Probe only the public 2024 award dataset, not the restricted NII release.
Do not publish the archive or unrelated parties' data."""
import hashlib,io,json,re,sys,urllib.request,zipfile
from pathlib import Path
from pyoxigraph import parse,RdfFormat,NamedNode,Literal
from rdflib import Graph,Namespace,URIRef
from rdflib.namespace import DCTERMS
def download(id,path,limit):
    u="https://drive.usercontent.google.com/download?id="+id+"&export=download&confirm=t"
    req=urllib.request.Request(u,headers={"User-Agent":"LawLOD public data reuse/1.0","Accept-Encoding":"identity"})
    h=hashlib.sha256();n=0
    with urllib.request.urlopen(req,timeout=90) as r,open(path,"wb") as f:
        assert r.status==200
        while True:
            b=r.read(1024*1024)
            if not b:break
            n+=len(b);assert n<=limit
            h.update(b);f.write(b)
    return {"url":u,"size":n,"sha256":h.hexdigest()}
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
v=download("1y8jSDMCX0_lkc5lQ8Z4kADJ9EtoS7yth",out/"void.ttl",100000)
assert v["sha256"]=="73548e2676d589f7480585c3c80e5587daa84d982c63775dadc7e6b726aa8aa9"
g=Graph().parse(out/"void.ttl")
licenses={str(o) for s,o in g.subject_objects(DCTERMS.license)}
assert "http://creativecommons.org/licenses/by/4.0/" in licenses
r=download("1kWgI_va7GQD3QkaZhI4_AybbQ1R-NHso",out/"README.txt",100000)
assert r["sha256"]=="63b8f6660898a73880551620d396a70586f0d15c8b92f0f1166a8effb10fa8c4"
a=download("1FP0Bhst5m-ovxmFm_vcUctmaCKi4gEds",out/"case.zip",220000000)
assert a["size"]==191776687,a
case_re=re.compile(r"(?:^|[/#])(?:[TJD])?0?90204(?:$|[_/#])")
# Capture only IRI triples for this court document's unique resource ID;
# no judgment prose, parties' names, or unrelated case records.
hits=[];members=[];n=0
with zipfile.ZipFile(out/"case.zip") as z:
    assert sum(i.file_size for i in z.infolist())<2300000000
    for i in z.infolist():
        if not i.filename.lower().endswith((".ttl",".nt")):continue
        members.append({"name":i.filename,"bytes":i.file_size})
        if i.file_size==0:continue
        count=0
        with z.open(i) as f:
            for t in parse(input=f,format=RdfFormat.TURTLE if i.filename.lower().endswith(".ttl") else RdfFormat.N_TRIPLES,lenient=False):
                count+=1
                sv=t.subject.value if isinstance(t.subject,NamedNode) else ""
                ov=t.object.value if isinstance(t.object,NamedNode) else ""
                if case_re.search(sv) or case_re.search(ov):
                    if isinstance(t.object,NamedNode):
                        hits.append({"s":sv,"p":t.predicate.value,"o":ov,"member":i.filename})
                    # Only official metadata date/number and URI-shaped law strings.
                    elif isinstance(t.object,Literal) and re.search(r"(?:date|number|caseNo|id|law|article)",t.predicate.value,re.I):
                        val=t.object.value
                        if len(val)<=100 and re.search(r"90204|7514|2021-02-17|819|８１９",val):
                            hits.append({"s":sv,"p":t.predicate.value,"literal":val,"member":i.filename})
        n+=count;print("CASE_MEMBER",i.filename,count,flush=True)
result={"sourceWork":"https://idea.linkdata.org/idea/idea1s4030i","version":"V1.1 (2024-12-12)","license":"https://creativecommons.org/licenses/by/4.0/","readme":r,"void":v,"archive":a,"members":members,"parsedTriples":n,"caseId":"90204","candidateIRIEdges":hits}
(out/"receipt.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print("CASE_RESULT "+json.dumps(result,ensure_ascii=False),flush=True)
