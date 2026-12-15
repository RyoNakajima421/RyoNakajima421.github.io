#!/usr/bin/env python3
"""Verify the submission draft against the fixed, actually deployed V9.
Historical audits remain separate; no human review is inferred.
"""
import csv, hashlib, io, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
V9="518c7cda4bf64e0947ece0cc83613e2a82187bb0"
MANIFEST="95618ff01eda0262636497c32cefc76396e8e7944263a994f87556efad001548"
ZIP="4c1c72c6c6defa3471eea8380e6ed9519371bcc0041007a5cfdf38fe947ca092"
def read(name):
    return subprocess.check_output(["git","show",V9+":lawlod/"+name],cwd=ROOT)
def digest(b):return hashlib.sha256(b).hexdigest()
def rows(name):return list(csv.DictReader(io.StringIO(read(name).decode("utf-8"),newline="")))
m=read("publication-manifest.json")
assert digest(m)==MANIFEST and digest(read("LawLOD_PUBLIC.zip"))==ZIP
m=json.loads(m)
assert m["edition"]=="R6.11-public-projection-9-final-coverage" and len(m["files"])==24857
for name in ("foundation/results.json","foundation/all-95-mapping-status.csv","foundation/article-bridge.csv","foundation/current-reason-assessments.csv","foundation/expanded-source-audit.json"):
    assert digest(read(name))==m["files"][name]["sha256"],name
r=json.loads(read("foundation/results.json"))
a=json.loads(read("foundation/expanded-source-audit.json"))
matrix=rows("foundation/all-95-mapping-status.csv")
bridges=rows("foundation/article-bridge.csv")
reasons=rows("foundation/current-reason-assessments.csv")
assert len(matrix)==len({x["changeId"] for x in matrix})==95
assert len(bridges)==235 and len(reasons)==213
assert all(x["verifiedComponentOrDisposition"]=="yes" and x["authorConfirmation"]=="not-recorded" for x in matrix)
for key,val in {"selectedChanges":95,"bridgeRows":235,"reasonLinks":213,"recordsWithVerifiedComponentOrDisposition":95,"officialSourceTripletsRetrieved":95,"documentSourcesRetrieved":84,"documentPositionRows":128,"documentPositionChanges":88,"documentPositionBills":24,"strictDirectRows":18,"strictDirectChanges":14,"strictDirectBills":8,"ownDocumentVersionRows":25,"billDeletionConfirmedRows":2,"versionComponentContinuityUnresolvedRows":3,"humanAuthorConfirmed":0,"allComponentsFullyCertified":False,"shaclConforms":True,"negativeSHACLTest":True,"awardJudgmentDatasetJoinVerified":True}.items():
    assert r[key]==val,key
assert a["officialDocumentHashesRechecked"]==84 and a["sourceTriplets"]==95
assert len(a["finalResidualCoverage"]["continuityStillUnresolved"])==3
assert a["finalResidualCoverage"]["allComponentsFullyCertified"] is False
draft=subprocess.check_output(["git","show","f70872cce727d49475c0aab12e25d03dfd816bbb:lawlod-review/submission-final-draft-2026-12-15.md"],cwd=ROOT).decode("utf-8")
for required in (V9,MANIFEST,ZIP,r["edition"],"235行","128行・88変更・24法案","18行・14変更・8法案","25行","24,857ファイル","49453965720","本人確認0件"):
    assert required in draft,required
print("PASS fixed V9 evidence, 95 dispositions, 235 bridge rows, 213 reasons; human review 0; complete component certification false")
