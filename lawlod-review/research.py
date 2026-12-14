#!/usr/bin/env python3
"""Reproduce the full-speech study from the public, hash-bound V4 supplement.
Only source-level AI assessments, never independent causal certification.
Usage: python review/research.py PUBLIC_ROOT OUTPUT_DIRECTORY
Requires rdflib==7.5.0. No network and no nonpublic files.
"""
import argparse,csv,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
from rdflib import Graph,URIRef,Literal,Namespace
from rdflib.namespace import RDF,DCTERMS
V4="169ff0db273c50e2f1c7da9bb9a9f58bce57ed3fa5c5772f7da826f7883b7f5c"
BASE="https://ryonakajima421.github.io/lawlod/"
N=Namespace(BASE+"review/index.html#")
A=("individual-explanation","package-explanation","context-only","description-only")
def read(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def write(p,r,fields):
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");w.writeheader();w.writerows(r)
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(root,out):
    review=root/"review"
    files=[root/"readable-changes.csv",root/"links.csv",root/"research-v4/followup-enriched.csv",review/"semantic-review-coverage-2026-12-14.csv",review/"full-speech-semantic-review-summary-2026-12-14.json"]+[review/f"full-speech-semantic-review-2026-12-14-part{i}.csv" for i in range(1,4)]
    ch={r["changeId"]:r for r in read(files[0])}
    links={(r["changeId"],r["sourceId"]):r for r in read(files[1]) if r["role"]=="reason"}
    follow=read(files[2]);ledger={(r["changeId"],r["sourceId"]):r for r in read(files[3])}
    summary=json.loads(files[4].read_bytes());assert summary["baseManifestSha256"]==V4
    rr=[r for f in files[5:] for r in read(f)]
    assert len(ch)==95 and len(links)==len(ledger)==213 and links.keys()==ledger.keys() and len(rr)==178
    assert len({(r["changeId"],r["sourceId"]) for r in rr})==178
    pairs={};g=Graph()
    for r in rr:
        k=(r["changeId"],r["sourceId"]);p=(r["speechID"],r["changeId"])
        assert r["assessment"] in A and r["assessment"]==ledger[k]["assessment"] and r["sourceURL"]==links[k]["sourceURL"]
        assert r["finding"]==ledger[k]["finding"] and r["causalCertification"]=="not-certified"
        if p in pairs:
            a=pairs[p]
            assert (a["assessment"],a["textSha256"],a["finding"],a["limit"])==(r["assessment"],r["textSha256"],r["finding"],r["limit"])
        pairs[p]=r
        u=URIRef(r["linkURI"])
        for predicate,obj in [(RDF.type,N.SourceSpecificAssessment),(N.change,URIRef(links[k]["changeURI"])),(N.source,URIRef(links[k]["sourceURI"])),(DCTERMS.source,URIRef(r["speechURL"])),(N.assessment,N[r["assessment"]]),(N.speechID,Literal(r["speechID"])),(N.causalCertification,Literal("not-certified")),(N.reviewBasis,Literal(r["reviewBasis"])),(N.finding,Literal(r["finding"],lang="ja")),(N.limit,Literal(r["limit"],lang="ja")),(N.textSha256,Literal(r["textSha256"]))]:
            g.add((u,predicate,obj))
    by=defaultdict(list);tab=Counter();bychange=defaultdict(list)
    for (speech,change),r in sorted(pairs.items()):
        by[speech].append(r);tab[ch[change]["scope"],r["assessment"]]+=1
        bychange[change].append(r)
    shared={k:v for k,v in by.items() if len(v)>1}
    mixed={k:v for k,v in shared.items() if len({r["assessment"] for r in v})>1}
    assert len(pairs)==167 and len(by)==123 and len(shared)==24 and len(mixed)==5
    out.mkdir(parents=True,exist_ok=False)
    field=["speechID","speechURL","changeId","changeURI","title","recordScope","assessment","finding","limit"]
    mix=[]
    for speech,rs in sorted(mixed.items()):
        for r in sorted(rs,key=lambda r:r["changeId"]):
            k=(r["changeId"],r["sourceId"]);c=ch[r["changeId"]]
            mix.append({f:v for f,v in dict(r,changeURI=links[k]["changeURI"],title=c["title"],recordScope=c["scope"]).items() if f in field})
    write(out/"mixed-speech-change-pairs.csv",mix,field)
    write(out/"record-vs-source.csv",[{"recordScope":s,"assessment":a,"distinctChangeSpeechPairs":n} for (s,a),n in sorted(tab.items())],["recordScope","assessment","distinctChangeSpeechPairs"])
    assert len(follow)==31
    ff=[]
    for r in sorted(follow,key=lambda r:r["changeId"]):
        cur=bychange[r["changeId"]]
        known=[x for (c,s),x in ledger.items() if c==r["changeId"]]
        direct=[x for x in cur if x["assessment"]=="individual-explanation"]
        ff.append({"changeId":r["changeId"],"changeURI":r["changeURI"],"title":r["title"],"unresolvedQuestion":r["unresolvedQuestion"],"knownSourceURLs":r["knownSourceURLs"],"fullSpeechPairs":len(cur),"directExplanationPairs":len(direct),"newlyReviewedSpeechURLs":"|".join(sorted({x["speechURL"] for x in cur})),"directExplanationScope":" | ".join(x["finding"]+"（限界："+x["limit"]+"）" for x in direct),"remainingNonFullSpeechRows":sum(x["reviewStatus"]!="full-speech-AI-semantic-review" for x in known),"nextReview":r["nextReview"],"candidateSearch":r["candidateSearch"],"suggestedSearchTerms":r["suggestedSearchTerms"],"reviewDate":"2026-12-14","disposition":"retain-unresolved-component-or-adoption-context; no automatic record-level upgrade"})
    write(out/"followup-31.csv",ff,list(ff[0]))
    (out/"speech-assessments.nt").write_text("".join(sorted(" ".join(v.n3() for v in t)+" .\n" for t in g)),encoding="utf-8")
    q="""PREFIX v: <https://ryonakajima421.github.io/lawlod/review/index.html#>
SELECT ?speech (COUNT(DISTINCT ?change) AS ?changes) (COUNT(DISTINCT ?assessment) AS ?scopes)
WHERE { ?r a v:SourceSpecificAssessment ; v:speechID ?speech ; v:change ?change ; v:assessment ?assessment . }
GROUP BY ?speech HAVING (COUNT(DISTINCT ?change) > 1 && COUNT(DISTINCT ?assessment) > 1)
ORDER BY ?speech
"""
    (out/"mixed-speech.rq").write_text(q,encoding="utf-8")
    assert {str(r[0]) for r in g.query(q)}==set(mixed)
    dump(out/"graph-catalog.jsonld",{"@context":{"dct":"http://purl.org/dc/terms/","v":str(N),"status":"v:graphStatus","basis":"v:reviewBasis","certification":"v:causalCertification"},"@graph":[{"@id":BASE+"review/study/speech-assessments.nt","@type":"dct:Dataset","status":"source-specific-ai-review-not-causal-certification","basis":"full official speech and immediate context; selected V4 links","certification":"not-certified","dct:license":{"@id":"https://creativecommons.org/licenses/by/4.0/"}}]})
    dump(out/"results.json",{"baseV4ManifestSha256":V4,"inputs":{str(p.relative_to(root)):sha(p) for p in files},"selectedChanges":len(ch),"reviewedChanges":len(bychange),"reasonLinkRows":len(links),"fullSpeechLinkRows":len(rr),"distinctChangeSpeechPairs":len(pairs),"distinctSpeeches":len(by),"sharedSpeeches":len(shared),"mixedSharedSpeeches":len(mixed),"pairAssessments":dict(Counter(r["assessment"] for r in pairs.values())),"recordScopeVsSourcePairs":[{"recordScope":s,"assessment":a,"count":n} for (s,a),n in sorted(tab.items())],"followupChanges":len(ff),"followupWithIndividualExplanation":sum(int(r["directExplanationPairs"])>0 for r in ff),"graphTriples":len(g),"limitations":["Selected links only; 35 rows outside full-speech review, not classified by this study","Repeated source IDs are deduplicated by speech ID and change ID","AI-assisted source-specific judgments, not independent human review","Individual explanation may apply to one component or a proposed version, not every component or final adoption","Mixed groups are not a population estimate or measured learning effect"]})
    print("FULL_SPEECH_STUDY "+(out/"results.json").read_text(encoding="utf-8"),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("root",type=Path);a.add_argument("out",type=Path);v=a.parse_args();main(v.root,v.out)
