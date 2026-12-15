#!/usr/bin/env python3
"""Compare two explicit coarse data models with source-specific LawLOD labels.
This is a model-information comparison, NOT human accuracy, timing, or a causal test.
Run: python judge/compare.py . OUTPUT_DIRECTORY (requires rdflib==7.5.0).
"""
import csv,hashlib,json,sys
from collections import Counter
from pathlib import Path
from rdflib import Graph
BASE="https://ryonakajima421.github.io/lawlod/"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
QUERY="""PREFIX v: <https://ryonakajima421.github.io/lawlod/review/index.html#>
SELECT DISTINCT ?speech ?change ?assessment
WHERE { ?r a v:SourceSpecificAssessment ; v:speechID ?speech ;
 v:change ?change ; v:assessment ?assessment . }
ORDER BY ?speech ?change ?assessment
"""
def main(root,out):
    files=[root/"readable-changes.csv",root/"links.csv",root/"foundation/current-reason-assessments.csv",root/"review/study/speech-assessments.nt",root/"review/study/results.json"]+[root/f"review/full-speech-semantic-review-2026-12-14-part{i}.csv" for i in range(1,4)]
    ch={r["changeId"]:r for r in rows(files[0])}
    links={(r["changeId"],r["sourceId"]):r for r in rows(files[1]) if r["role"]=="reason"}
    current={(r["changeId"],r["sourceId"]):r for r in rows(files[2])}
    assert len(ch)==95 and len(current)==len(links)==213 and current.keys()==links.keys()
    raw=[r for f in files[5:] for r in rows(f)]
    assert len(raw)==178 and len({(x["changeId"],x["sourceId"]) for x in raw})==178
    pairs={}
    for r in raw:
        k=(r["changeId"],r["sourceId"]);a=current[k];l=links[k];c=ch[k[0]]
        assert a["assessment"]==r["assessment"] and a["finding"]==r["finding"] and a["limit"]==r["limit"]
        assert a["sourceURL"]==r["sourceURL"]==l["sourceURL"]
        # The historical change-level scope comes from readable-changes.csv.
        # A current assessment may explicitly omit that legacy metadata.
        # Do not infer a current reason label from an absent record scope.
        assert a["recordScope"] in (c["scope"],"not-recorded"),(k,a["recordScope"],c["scope"])
        assert a["independentHumanReview"]=="false" and a["causalCertification"]=="not-certified"
        key=(r["speechID"],l["changeURI"])
        v={"speechID":r["speechID"],"changeURI":l["changeURI"],"changeId":k[0],"title":c["title"],"sourceURL":r["speechURL"],"recordScope":c["scope"],"sourceAssessment":r["assessment"],"finding":r["finding"],"limit":r["limit"]}
        if key in pairs:assert pairs[key]==v
        pairs[key]=v
    g=Graph().parse(files[3],format="nt")
    rdf={(str(s),str(c),str(a).rsplit("#",1)[-1]) for s,c,a in g.query(QUERY)}
    assert rdf=={(x["speechID"],x["changeURI"],x["sourceAssessment"]) for x in pairs.values()}
    assert len(pairs)==167
    study=json.loads(files[4].read_bytes())
    assert Counter((x["recordScope"],x["sourceAssessment"]) for x in pairs.values())==Counter({(x["recordScope"],x["assessment"]):x["count"] for x in study["recordScopeVsSourcePairs"]})
    a="individual-explanation"
    tt=Counter();outrows=[]
    for key,r in sorted(pairs.items()):
        coarse=r["recordScope"]=="individual";source=r["sourceAssessment"]==a
        state="both-individual" if coarse and source else "record-only-individual" if coarse else "source-only-individual" if source else "neither-individual"
        tt[state]+=1;outrows.append(dict(r,comparison=state))
    assert tt=={"both-individual":70,"record-only-individual":22,"source-only-individual":38,"neither-individual":37}
    assert sum(tt.values())==167
    categories=Counter(r["sourceAssessment"] for r in outrows if r["comparison"]=="record-only-individual")
    assert categories=={"context-only":12,"description-only":4,"package-explanation":6}
    direct=sum(r["sourceAssessment"]==a for r in outrows)
    result={"scope":"AI-assisted source labels as comparison reference, not independent ground truth or observed user errors","dataEdition":"R6.11-public-projection-10-continuity-replay","inputs":{f.relative_to(root).as_posix():sha(f) for f in files},"fullSpeechLinks":178,"distinctPairs":167,"distinctSpeeches":123,"sharedSpeeches":24,"mixedSpeeches":5,"reasonLinksOutsideSpeechSubset":35,"anyRelatedAsIndividual":{"selected":167,"nonIndividualBySourceLabel":167-direct},"recordLabelCopiedToEachSource":{"selected":92,"sourceLabelAlsoIndividual":70,"notIndividualBySourceLabel":22,"missedIndividualBySourceLabel":38,"nonIndividualBreakdown":dict(categories)},"sourceSpecific":{"selectedIndividual":direct,"other":167-direct},"comparisonCounts":dict(tt),"independentHumanReview":False,"humanTimeOrErrorMeasured":False,"causalCertification":False}
    out.mkdir(parents=True,exist_ok=True)
    (out/"comparison.json").write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    with (out/"pairs.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(outrows[0]),lineterminator="\n");w.writeheader();w.writerows(outrows)
    (out/"source-pairs.rq").write_text(QUERY,encoding="utf-8")
    print("JUDGE_COMPARISON_OK "+json.dumps(result,ensure_ascii=False),flush=True)
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
