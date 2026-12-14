#!/usr/bin/env python3
"""Aggregate actual consented classroom observations locally; never emit individual rows.
Empty input reports not-measured. Synthetic self-tests are not study data.
"""
import argparse,csv,io,json,statistics
from collections import Counter,defaultdict
FIELDS=("study_id","participant_code","group","period","task","condition","status","elapsed_seconds","change_score","source_identity_score","evidence_score","inference_limit_score","reproducibility_score","missing_reason")
SCORES=FIELDS[8:13]
DESIGN={1:[("A","official-only"),("B","lawlod")],2:[("A","lawlod"),("B","official-only")],3:[("B","official-only"),("A","lawlod")],4:[("B","lawlod"),("A","official-only")]}
def parse(f):
    rr=csv.DictReader(f)
    if tuple(rr.fieldnames or [])!=FIELDS:raise ValueError("Incorrect CSV schema")
    data=[];seen=set()
    for x in rr:
        assert x["study_id"].strip() and x["participant_code"].strip()
        key=(x["study_id"],x["participant_code"],int(x["period"]));assert key not in seen,"Duplicate observation";seen.add(key)
        g=int(x["group"]);p=int(x["period"]);assert g in DESIGN and p in (1,2)
        assert (x["task"],x["condition"])==DESIGN[g][p-1],"Assignment mismatch"
        assert x["status"] in ("complete","incomplete","missing","withdrawn")
        if x["status"]=="complete":
            v=[int(x[k]) for k in SCORES];assert all(0<=s<=2 for s in v)
            sec=float(x["elapsed_seconds"]);assert 0<sec<=600
            x["total"]=sum(v);x["seconds"]=sec
        else:
            assert x["missing_reason"].strip(),"Non-completion requires a reason"
            assert all(not x[k].strip() for k in SCORES),"Do not impute a score for missing/incomplete data"
        data.append(x)
    return data
def mean(a):return round(statistics.mean(a),4) if a else None
def med(a):return round(statistics.median(a),4) if a else None
def summarize(rows):
    if not rows:return {"status":"not-measured","participants":0,"pairedComplete":0,"reason":"no actual records"}
    by=defaultdict(dict);groups={}
    for r in rows:
        k=(r["study_id"],r["participant_code"]);g=int(r["group"])
        assert k not in groups or groups[k]==g,"Group changed"
        groups[k]=g;by[k][r["condition"]]=r
    pairs=[];withdrawn=0
    for k,v in by.items():
        if any(x["status"]=="withdrawn" for x in v.values()):
            withdrawn+=1;continue
        if len(v)==2 and all(x["status"]=="complete" for x in v.values()):
            a,b=v["lawlod"],v["official-only"];pairs.append((groups[k],a["total"]-b["total"],a["seconds"]-b["seconds"],int(a["source_identity_score"])-int(b["source_identity_score"]),int(a["inference_limit_score"])-int(b["inference_limit_score"])))
    # Small cells and individual records must not be published. This output is
    # for local review; only consented sufficiently aggregated values are shared.
    counts={c:dict(Counter(r["status"] for r in rows if r["condition"]==c)) for c in ("lawlod","official-only")}
    return {"status":"observations-present-not-causal-proof","participants":len(by),"pairedComplete":len(pairs),"withdrawnParticipants":withdrawn,"conditionStatusCounts":counts,"pairedScoreDifferenceMean":mean([p[1] for p in pairs]),"pairedScoreDifferenceMedian":med([p[1] for p in pairs]),"pairedSecondsDifferenceMedian":med([p[2] for p in pairs]),"pairedSourceIdentityDifferenceMean":mean([p[3] for p in pairs]),"pairedInferenceLimitDifferenceMean":mean([p[4] for p in pairs]),"groupPairedCounts":{str(g):sum(p[0]==g for p in pairs) for g in DESIGN},"notes":["LawLOD minus official-only; pair-complete descriptive statistics only","Do not publish small cells or records without consent","Selection, task difficulty, order, prior knowledge and missingness may confound comparisons"]}
def selftest():
    assert summarize([])["status"]=="not-measured"
    s=io.StringIO();w=csv.writer(s,lineterminator="\n");w.writerow(FIELDS)
    # Synthetic fixture used exclusively by the executable test.
    w.writerow(["SYNTHETIC","TEST",1,1,"A","official-only","complete",400,1,1,1,1,1,""])
    w.writerow(["SYNTHETIC","TEST",1,2,"B","lawlod","complete",300,2,2,1,2,1,""])
    s.seek(0);x=summarize(parse(s));assert x["pairedComplete"]==1 and x["pairedScoreDifferenceMean"]==3 and x["pairedSecondsDifferenceMedian"]==-100
    print("SYNTHETIC_TEST_PASS (not a human study)")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("csv",nargs="?");p.add_argument("--self-test",action="store_true");a=p.parse_args()
    if a.self_test:selftest()
    if a.csv:
        with open(a.csv,encoding="utf-8-sig",newline="") as f:print(json.dumps(summarize(parse(f)),ensure_ascii=False,indent=2))
    if not a.self_test and not a.csv:p.error("provide CSV or --self-test")
