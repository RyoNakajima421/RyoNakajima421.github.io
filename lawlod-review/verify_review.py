#!/usr/bin/env python3
"""Validate supplementary observations against the pinned public V4 data.

No private data, no participant data and no causal certification.
Run from repository root: python3 lawlod-review/verify_review.py
"""
import csv, hashlib, json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
R=ROOT/"lawlod-review"
V=ROOT/"lawlod"
def load(path):return json.loads(path.read_bytes())
def rows(path):
    with path.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    o=load(R/"fresh-source-observation-2026-12-14.json")
    assert sha(V/"publication-manifest.json")==o["baseManifestSha256"],"Supplement must be checked against V4, not a different release"
    assert sha(V/"LawLOD_PUBLIC.zip")=="a869595ee1fda41273ee3140ff03df317a9cc195e1a9e81e828189826a261d1d"
    public={(x["changeId"],x["sourceId"]):x for x in rows(V/"links.csv") if x["role"]=="reason"}
    scope={(x["changeId"],x["sourceId"]):x for x in rows(V/"research-v3/scope-links.csv")}
    src={x["sourceId"]:x for x in o["sourceRows"]}
    fresh=rows(R/"fresh-reason-links-2026-12-14.csv")
    assert len(fresh)==len(public)==len(scope)==213
    assert len(src)==len(o["sourceRows"])==182
    assert {(x["changeId"],x["sourceId"]) for x in fresh}==public.keys()
    assert src.keys()=={x["sourceId"] for x in fresh}
    assert Counter(x["status"] for x in src.values())==o["sourceStatusCounts"]
    assert Counter(x["freshRetrievalStatus"] for x in fresh)==o["linkStatusCounts"]
    assert sum(x["priorLinkScope"]=="not-reviewed-at-link-level" for x in fresh)==204
    for x in fresh:
        k=(x["changeId"],x["sourceId"]);p=public[k];s=scope[k];a=src[x["sourceId"]]
        for field in ("changeURI","sourceURI","sourceURL"):assert x[field]==p[field]
        assert x["linkURI"]==s["linkURI"]
        assert x["priorLinkScope"]==s["linkScope"] and x["priorLinkReviewDate"]==s["reviewDate"]
        assert x["freshRetrievalStatus"]==a["status"] and int(x["storedQuoteFields"])==a["quoteFields"]
        assert x["completeSpeechRetrieved"].lower()==str(a["completeSpeechRetrieved"]).lower()
        assert x["causalCertification"]=="not-certified"
    replay=load(R/"replay-observation-2026-12-14.json")
    assert replay["exactReplayCount"]==9 and replay["attemptedReplayCount"]==11
    assert len(replay["exceptions"])==2 and all(not x["fullReplayExact"] for x in replay["exceptions"])
    fuel,tax=replay["exceptions"]
    assert len(fuel["comparisons"][0]["differences"])==3 and not fuel["pdfReadingConfirmed"]
    assert len(tax["occurrences"]["original"])==2 and len(tax["occurrences"]["final"])==1 and not tax["occurrences"]["adopted"]
    assert rows(R/"evaluation-record-template.csv")==[]
    print(json.dumps({"status":"PASS","edition":o["edition"],"sourceRows":len(src),"reasonLinks":len(fresh),"freshStatusCounts":o["linkStatusCounts"],"semanticUnreviewed":204,"exactReplay":9,"evaluation":"not-measured"},ensure_ascii=False))
if __name__=="__main__":main()
