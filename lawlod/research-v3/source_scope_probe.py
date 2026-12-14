import hashlib,json,urllib.request,urllib.parse
from datetime import datetime,timezone
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-public-source-verification/1.0"}),timeout=45) as r:
        b=r.read(10000001);assert r.status==200 and len(b)<=10000000
    return json.loads(b),{"url":u,"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)}
tests={
"121705124X01320250514_002":["勤務環境","三十時間程度","三十五人","管理職員が重要な役割","勤務の状況について調査"],
"121705124X01220250509_195":["勤務の状況を正確に把握","継続的に調査"],
"121305254X02120240416_017":["重要な判断基準","国民への周知"]
}
records=[]
for sid,needles in tests.items():
    j,r=get("https://kokkai.ndl.go.jp/api/speech?speechID="+sid+"&recordPacking=json")
    a=[x for x in j["speechRecord"] if x["speechID"]==sid];assert len(a)==1
    x=a[0];speech="".join(x["speech"].split())
    hits=[n for n in needles if "".join(n.split()) in speech]
    assert len(hits)==len(needles),(sid,hits)
    records.append({"speechID":sid,"date":x["date"],"speaker":x["speaker"],"speechURL":x["speechURL"],"checkedAnchorCount":len(hits),"sha256":r["sha256"],"apiURL":r["url"]})
j,r=get("https://laws.e-gov.go.jp/api/2/law_revisions/129AC0000000089")
assert j["law_info"]["law_id"]=="129AC0000000089"
rv=[{k:x.get(k) for k in ("law_revision_id","amendment_law_id","amendment_enforcement_date")} for x in j["revisions"] if x.get("amendment_law_id")=="506AC0000000033"]
assert any(x["law_revision_id"]=="129AC0000000089_20260401_506AC0000000033" for x in rv)
print("VERIFIED "+json.dumps({"observedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),"speeches":records,"civilCodeRevisions":rv,"civilCodeApi":r},ensure_ascii=False,separators=(",",":")))
