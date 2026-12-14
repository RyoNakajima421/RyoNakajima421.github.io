"""Collect enacted submitted-session-222 bills from official sources.
Output only structured factual metadata and URLs; never archive raw texts.
"""
import hashlib,json,re,time,urllib.request,concurrent.futures
from datetime import date,datetime,timezone
from urllib.parse import urljoin,urlsplit
from bs4 import BeautifulSoup
LIST="https://www.shugiin.go.jp/Internet/itdb_gian.nsf/html/gian/kaiji222.htm"
FINAL="https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/kaiji222_l.htm"
REV="https://laws.e-gov.go.jp/api/2/law_revisions/402AC1000000049"
def get(u):
    assert urlsplit(u).hostname in {"www.shugiin.go.jp","laws.e-gov.go.jp"}
    t=time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-public-ledger/1.0"}),timeout=30) as r:
        b=r.read(5000001);assert r.status==200 and len(b)<=5000000 and urlsplit(r.geturl()).hostname in {"www.shugiin.go.jp","laws.e-gov.go.jp"}
    return b,{"url":u,"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"elapsedSeconds":round(time.monotonic()-t,3)}
def table(b):
    for tr in BeautifulSoup(b,"html.parser").find_all("tr"):
        cells=tr.find_all(["td","th"],recursive=False)
        if cells:yield [" ".join(c.stripped_strings) for c in cells],tr
def progress(row):
    raw,receipt=get(row["progressUrl"])
    d={c[0]:c[1] for c,_ in table(raw) if len(c)==2}
    assert d["議案提出回次"]=="222" and d["議案番号"]==row["number"] and d["議案種類"]==row["kind"] and d["議案件名"]==row["title"],row
    pub=re.fullmatch(r"令和\s*8年\s*(\d+)月\s*(\d+)日\s*／\s*(\d+)",d["公布年月日／法律番号"])
    if pub:
        row["published"]=date(2026,int(pub[1]),int(pub[2])).isoformat()
        row["lawNumber"]=pub[3]
        assert row["published"]<="2026-12-14"
    else:
        row["published"]="";row["lawNumber"]=""
    row["houseResult"]=d["衆議院審議終了年月日／衆議院審議結果"].split("／")[-1].strip()
    row["senateResult"]=d["参議院審議終了年月日／参議院審議結果"].split("／")[-1].strip()
    row["amendmentObservation"]="amended-in-progress" if "修正" in row["houseResult"]+row["senateResult"] else "no-amended-result-observed" if row["houseResult"]==row["senateResult"]=="可決" else "unknown"
    row["progressSha256"]=receipt["sha256"]
    row["progressElapsedSeconds"]=receipt["elapsedSeconds"]
    return row
def main():
    t=time.monotonic();raw,lr=get(LIST);rows=[]
    assert "第222回国会" in BeautifulSoup(raw,"html.parser").get_text()
    for c,tr in table(raw):
        if len(c)!=6 or c[0]!="222" or c[3]!="成立":continue
        a=tr.select("a[href]");assert len(a)==2
        p,u=[urljoin(LIST,x["href"]) for x in a]
        m=re.search(r"/g222(05|06|09)(\d{3})\.htm$",u,re.I)
        if not m:continue
        assert int(m[2])==int(c[1])
        kind={"05":"衆法","06":"参法","09":"閣法"}[m[1]]
        rows.append({"billId":"222-"+kind+"-"+c[1],"kind":kind,"number":c[1],"title":c[2],"status":c[3],"progressUrl":p,"textIndexUrl":u,"textIndexLabel":c[5]})
    assert len(rows)>=1 and len({r["billId"] for r in rows})==len(rows)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e:rows=list(e.map(progress,rows))
    rows.sort(key=lambda r:(r["kind"],int(r["number"])))
    final,fr=get(FINAL)
    finals=[]
    for c,tr in table(final):
        if any("国会議員の秘書の給与等に関する法律" in s for s in c):
            finals.append({"cells":c,"links":[urljoin(FINAL,a["href"]) for a in tr.select("a[href]")]})
    rev,rr=get(REV);j=json.loads(rev)
    assert j["law_info"]["law_id"]=="402AC1000000049"
    revisions=[{k:x.get(k) for k in ("law_revision_id","amendment_law_id","amendment_enforcement_date")} for x in j["revisions"] if x.get("amendment_law_id")=="508AC1000000081"]
    assert {x["amendment_enforcement_date"] for x in revisions}=={"2026-11-18","2027-04-01"}
    s={"observedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),"scope":"Submitted in session 222; listed as enacted; progress identity matched; not all bills enacted in session 222, no clause-level review.", "listing":lr,"promulgationIndex":fr,"rows":rows,"secretaryFinalMatches":finals,"revisionApi":rr,"revisionRecords":revisions,"elapsedSeconds":round(time.monotonic()-t,3)}
    print("OBSERVATION "+json.dumps(s,ensure_ascii=False,separators=(",",":")))
if __name__=="__main__":main()
