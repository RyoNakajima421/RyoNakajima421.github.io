#!/usr/bin/env python3
"""Verify the current draft and release pin; never infer independent or human review."""
import csv,hashlib,json,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def check(root,require_v10=False):
    m=json.loads((root/"publication-manifest.json").read_bytes())
    r=json.loads((root/"foundation/results.json").read_bytes())
    assert m["foundation"]==r and (m["edition"]==r["edition"] or m.get("dataEdition")==r["edition"] and m["edition"] in (r["edition"]+"-judge-1",r["edition"]+"-judge-2",r["edition"]+"-judge-3",r["edition"]+"-judge-4",r["edition"]+"-judge-5"))
    assert r["selectedChanges"]==95 and r["bridgeRows"]==235 and r["reasonLinks"]==213
    assert r["humanAuthorConfirmed"]==0 and r["allComponentsFullyCertified"] is False
    assert r["recordsWithVerifiedComponentOrDisposition"]==95
    assert r["shaclConforms"] and r["negativeSHACLTest"] and r["awardJudgmentDatasetJoinVerified"]
    if m["edition"]=="R6.11-public-projection-9-final-coverage":
        assert not require_v10
        return m,r
    assert r["edition"]=="R6.11-public-projection-10-continuity-replay"
    if m["edition"].endswith(("-judge-1","-judge-2","-judge-3","-judge-4","-judge-5")):
        j=json.loads((root/"judge/comparison.json").read_bytes())
        assert j["comparisonCounts"]=={"both-individual":70,"neither-individual":37,"record-only-individual":22,"source-only-individual":38}
        assert j["independentHumanReview"] is False and j["humanTimeOrErrorMeasured"] is False
        assert m["judgePresentation"]["sourceDataUnchanged"] is True and len(rows(root/"judge/pairs.csv"))==167
        for n,h in j["inputs"].items():assert sha(root/n)==h,n
    assert r["originalThreeContinuityUnresolved"]==0 and r["versionComponentContinuityUnresolvedRows"]==0
    assert r["additionalComponentAttemptsUnresolved"]==0
    assert r["strictDirectRows"]>=21
    mat=rows(root/"foundation/all-95-mapping-status.csv")
    bridge=rows(root/"foundation/article-bridge.csv")
    audit=rows(root/"foundation/row-audit-v10.csv")
    assert len(mat)==95 and all(x["verifiedComponentOrDisposition"]=="yes" and x["authorConfirmation"]=="not-recorded" for x in mat)
    b={x["bridgeURI"]:x for x in bridge}
    assert len(audit)==len(b)==235 and {x["bridgeURI"] for x in audit}==set(b)
    assert all(x["mappingStatus"]==b[x["bridgeURI"]]["mappingStatus"] and x["relation"]==b[x["bridgeURI"]]["relation"] for x in audit)
    counts=Counter(x["disposition"] for x in audit)
    assert counts==r["rowAuditDispositions"] and counts["unresolved-legal-component"]==0
    data=json.loads((root/"foundation/expanded-source-audit.json").read_bytes())["v10ContinuityReplay"]
    assert data["remainingOriginalThree"]==0 and data["additionalAttemptsUnresolved"]==[]
    assert data["allComponentsFullyCertified"] is False and data["rowDispositions"]==dict(counts)
    expected={("217-kaku-30-secrecy","219","3"),("217-kaku-50-deterrence","33","1"),("217-kaku-50-deterrence","34","1")}
    proven=set()
    for x in data["proofs"]:
        z=b[x["bridgeURI"]]
        assert z["mappingStatus"]==x["status"]
        if x.get("newParagraphFullReplay") and x.get("oldOccupantFullReplay"):
            proven.add((z["changeId"],z["article"],z["paragraph"]))
            assert z["continuity_status"]=="new-no-predecessor" and not z["before_article"] and not z["beforeClauseSha256"]
            assert x["newParagraphSha256"]==z["afterClauseSha256"]
    assert expected<=proven
    return m,r
def draft_check(root):
    m,r=check(root)
    draft=(ROOT/"lawlod-review/submission-final-draft-2026-12-15.md").read_text(encoding="utf-8")
    for val in (m["edition"],"manifest SHA-256: "+sha(root/"publication-manifest.json"),"ZIP SHA-256: "+sha(root/"LawLOD_PUBLIC.zip"),f'{r["strictDirectRows"]}行・{r["strictDirectChanges"]}変更・{r["strictDirectBills"]}法案',f'{len(m["files"]):,}ファイル',"本人確認0件"):
        assert val in draft,val
    if r["edition"].endswith("continuity-replay"):
        assert "235行すべての判定範囲" in draft and "全構成要素の完全確認ではない" in draft
    print("CURRENT_SUBMISSION_OK",m["edition"],sha(root/"publication-manifest.json"),sha(root/"LawLOD_PUBLIC.zip"))
if __name__=="__main__":
    if len(sys.argv)>1:check(Path(sys.argv[1]),require_v10=True);print("V10_RELEASE_GATE_OK")
    else:draft_check(ROOT/"lawlod")
