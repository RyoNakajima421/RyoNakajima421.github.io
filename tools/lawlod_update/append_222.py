"""Exercise the real append path on a new, officially observed bill. Never deploy."""
import csv, hashlib, importlib.util, json, pathlib, time, urllib.request
from urllib.parse import quote
from rdflib import Graph
root=pathlib.Path("lawlod")
spec=importlib.util.spec_from_file_location("rebuild",root/"tools/rebuild_public.py")
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
t=time.perf_counter()
basehash=r.verify_manifest(root)
base=r.load(root)
obs=next(x for x in r.read(root/"research-v3/session222.csv") if x["billId"]=="222-衆法-2")
assert obs["houseResult"]==obs["senateResult"]=="可決"
assert obs["published"]=="2026-11-18" and obs["lawNumber"]=="81"
api="https://laws.e-gov.go.jp/api/2/law_data/402AC1000000049_20261118_508AC1000000081"
req=urllib.request.Request(api,headers={"Accept":"application/json","User-Agent":"LawLOD/1.0 public update verification"})
with urllib.request.urlopen(req,timeout=45) as res:
    body=res.read()
doc=json.loads(body)
info=doc["law_info"]
assert info["law_id"]=="402AC1000000049"
assert doc["revision_info"]["law_revision_id"]=="402AC1000000049_20261118_508AC1000000081"
assert "国会議員の秘書の給与等" in json.dumps(doc,ensure_ascii=False)
fetchSeconds=time.perf_counter()-t
bid=obs["billId"];uri=r.NS+"bill/"+quote(bid,safe="-")
assert bid not in r.by(base,"bills.csv","billId")
delta={n:[] for n in r.FIELDS}
delta["bills.csv"]=[dict(billId=bid,billURI=uri,submittedSession="222",enactedSession="222",number="2",kind="衆法",amendment="no",published=obs["published"],egovLinkStatus="revision-history-id-confirmed-body-not-verified",coverage="partial-session-case")]
for role,url in {"progressUrl":obs["progressUrl"],"listingUrl":obs["listingURL"],"promulgationSource":obs["progressUrl"],"egovUrl":"https://laws.e-gov.go.jp/law/508AC1000000081","egovAuditSource":api}.items():
    delta["bill_links.csv"].append(dict(billId=bid,billURI=uri,role=role,sourceURL=url))
d=pathlib.Path("append-222-delta");d.mkdir()
for n in r.FIELDS:r.write(d/n,delta[n],r.FIELDS[n])
review=dict(schemaVersion=1,mode="reviewed-append",publicationAuthorized=False,sourceIdentityReviewed=True,reasonScopeReviewed=True,privacyAndRightsScreened=True,noRawQuotationFields=True,scopeNote="One official partial-session bill ledger entry; no amended result observed, not a textual identity assertion. Direct amending-law API returned 404; affected-law revision ID confirms relationship, not direct amending-law text. No amendment-reason entry added. Source URLs and independently written metadata only. AI review, not independent human certification.",baseManifestSha256=basehash,deltaSha256={n:r.sha(d/n) for n in r.FIELDS})
r.dump(d/"review.json",review)
begin=time.perf_counter()
new=r.append(base,delta,review)
for n in base:
    assert all(r.idx(new,n).get(k)==v for k,v in r.idx(base,n).items()),n
g0,m0=r.graphs(base);g1,m1=r.graphs(new)
assert set(g0)<=set(g1) and set(m0)<=set(m1)
out=pathlib.Path("append-222-candidate")
counts=r.build(new,out,{"inputManifestSha256":basehash,"mode":"reviewed-append","deltaSha256":review["deltaSha256"],"scopeNote":review["scopeNote"]})
r.verify_manifest(out)
# A data-only rebuild must never be mistaken for the complete deployable site.
# Compare actual manifest-backed URI paths, not just graph counts.
def release_scope(base_dir, candidate_dir):
    old=json.loads((base_dir/"publication-manifest.json").read_bytes())
    new=json.loads((candidate_dir/"publication-manifest.json").read_bytes())
    def identifier_pages(m):
        return {p for p in m["files"] if p.startswith("id/") and p.endswith("/index.html")}
    before=identifier_pages(old)
    after=identifier_pages(new)
    missing=sorted(before-after)
    new_pages=sorted(after-before)
    required={"index.html","explorer.html","data.html","quality.html","reference-graph.nt","api/v1/catalog.json"}
    missing_features=sorted(required-set(new["files"]))
    # This is a negative release test; passing data invariants is not deployment approval.
    return dict(baseIdentifierPages=len(before),candidateIdentifierPages=len(after),
                retainedIdentifierPages=len(before&after),missingIdentifierPages=len(missing),
                missingIdentifierPathSha256=hashlib.sha256("\\n".join(missing).encode("utf-8")).hexdigest(),
                newIdentifierPages=len(new_pages),missingReleaseFeatures=missing_features,
                completeSiteEligible=not missing and not missing_features)
scope_guard=release_scope(root,out)
assert scope_guard["baseIdentifierPages"]==8212,scope_guard
assert scope_guard["candidateIdentifierPages"]==counts["identifierPages"],scope_guard
assert scope_guard["missingIdentifierPages"]>0 and not scope_guard["completeSiteEligible"],scope_guard
assert "reference-graph.nt" in scope_guard["missingReleaseFeatures"],scope_guard
assert counts["bills"]==257 and counts["changes"]==95 and counts["reasonLinks"]==213
receipt=dict(status="passed",counts=counts,oldRowsPreserved=True,oldMainAndCoreTriplesPreserved=True,addedMainTriples=len(m1)-len(m0),addedCoreTriples=len(g1)-len(g0),affectedLawId=info["law_id"],amendingLawId="508AC1000000081",directAmendingLawAPIStatus="404 in preceding run",sourceResponseSha256=hashlib.sha256(body).hexdigest(),baseManifestSha256=basehash,sourceProgressSha256=obs["progressSha256"],sourceApi=api,sourceCheckSeconds=round(fetchSeconds,3),appendAndBuildSeconds=round(time.perf_counter()-begin,3),publicationAuthorized=False,scope=review["scopeNote"])
receipt["releaseScopeGuard"]=scope_guard
r.dump(pathlib.Path("append-222-receipt.json"),receipt)
print("APPEND_222_RESULT",json.dumps(receipt,ensure_ascii=False))
