#!/usr/bin/env python3
"""Verify all 23 submitted-and-enacted observations against the House index,
progress and available official bill/promulgated texts. No legal text exported.
Not a claim that an observed amendment was absent if a comparison fails.
"""
import csv,datetime,hashlib,json,re,time,urllib.request,urllib.parse,concurrent.futures,unicodedata
from pathlib import Path
from bs4 import BeautifulSoup
BASE=Path(__file__).resolve().parent.parent
INDEX="https://www.shugiin.go.jp/Internet/itdb_gian.nsf/html/gian/kaiji222.htm"
FINAL="https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/kaiji222_l.htm"
AMEND="https://www.shugiin.go.jp/Internet/itdb_annai.nsf/html/statics/housei/html/h-shuhou222.html"
MANIFEST="169ff0db273c50e2f1c7da9bb9a9f58bce57ed3fa5c5772f7da826f7883b7f5c"
def sha(b):return hashlib.sha256(b).hexdigest()
def norm(s):return re.sub(r"\s+","",s)
def key(s):return norm(unicodedata.normalize("NFKC",s))
def host(u):return urllib.parse.urlsplit(u).hostname
def get(u):
    assert host(u)=="www.shugiin.go.jp" and u.startswith("https://")
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-session-comparison/1.0"}),timeout=40) as r:
        assert r.status==200 and host(r.geturl())=="www.shugiin.go.jp"
        b=r.read(20000001);assert 0<len(b)<=20000000
        return b,{"url":u,"resolvedURL":r.geturl(),"bytes":len(b),"sha256":sha(b)}
def soup(b):return BeautifulSoup(b,"html.parser")
def tables(b):
    for tr in soup(b).find_all("tr"):
        c=[" ".join(x.stripped_strings) for x in tr.find_all(["td","th"],recursive=False)]
        if c:yield c,tr
def hrefs(tr,u):return [urllib.parse.urljoin(u,a["href"]) for a in tr.select("a[href]")]
def text(b):
    n=soup(b).select_one("#mainlayout");assert n is not None
    for x in n(["script","style","noscript"]):x.decompose()
    return norm(n.get_text())
def strip_original(t,title):
    # Fixed title boundary and proposal-reason heading; no final-derived alignment.
    title=norm(title)
    p=t.rfind(title,0,min(len(t),len(title)*5+200))
    assert p>=0,"bill heading not found"
    v=t[p+len(title):]
    # Some proposals repeat a bill title without 案 in the actual body.
    name=title.removesuffix("案")
    if v.startswith(name):v=v[len(name):]
    # Proposal reason is not legal text. Require an independent heading in DOM
    # when available, otherwise a unique conventional trailing reason marker.
    matches=list(re.finditer(r"理由(?=この法律案|この法律|以上が|これが|現下|最近|我が国|近年|公務員|国家公務員|地方公務員|政府|国会|フュージョン|令和|社会|現在|経済|今般|人事院|地域|国民|子ども|児童|災害|豪雪|官公庁)",v))
    if matches:v=v[:matches[-1].start()]
    return v
def strip_final(t,title):
    title=norm(title).removesuffix("案")
    p=t.rfind(title,0,min(len(t),len(title)*5+200))
    assert p>=0,"law heading not found"
    v=t[p+len(title):]
    # Conventional signature line in parentheses, outside substantive text.
    m=re.search(r"[（(][^（）()]{1,140}大臣署名[）)]$",v)
    if m:v=v[:m.start()]
    return v
def doclinks(b,u):
    return [urllib.parse.urljoin(u,a["href"]) for a in soup(b).select("a[href]") if re.search(r"/houan/[^/]+\.htm$",a["href"],re.I)]
def try_house(url):
    errors=[]
    for u in dict.fromkeys([url,url.replace("/Internet/","/internet/"),url.replace("/internet/","/Internet/")]):
        try:
            b,r=get(u);return b,r,errors
        except Exception as e:
            errors.append({"url":u,"errorType":type(e).__name__,"httpStatus":getattr(e,"code",None),"error":str(e)[:120]})
            if getattr(e,"code",None)!=404:break
    return None,None,errors
def one(r,final_rows):
    out={"billId":r["billId"],"title":r["title"],"priorPublished":r["published"],"priorLawNumber":r["lawNumber"],"comparisonStatus":"not-attempted"}
    try:
        b,p=get(r["progressUrl"]);out["progress"]=p
        d={c[0]:c[1] for c,_ in tables(b) if len(c)==2}
        assert d["議案提出回次"]=="222" and d["議案番号"]==r["number"] and key(d["議案件名"])==key(r["title"])
        out["houseResult"]=d["衆議院審議終了年月日／衆議院審議結果"].split("／")[-1].strip()
        out["senateResult"]=d["参議院審議終了年月日／参議院審議結果"].split("／")[-1].strip()
        out["promulgationField"]=d.get("公布年月日／法律番号","")
        pm=re.search(r"令和\s*8年\s*(\d+)月\s*(\d+)日\s*／\s*(\d+)",out["promulgationField"])
        expected=None
        if pm:
            month,day,num=map(int,pm.groups())
            expected=f"2222026{month:02d}{day:02d}{num:03d}.htm"
            out["observedLawNumber"]=num;out["observedPromulgationDate"]=f"2026-{month:02d}-{day:02d}"
        candidates=[(title,u) for title,u in final_rows if (expected and u.lower().endswith("/"+expected)) or key(r["title"].removesuffix("案"))==key(title)]
        finals=sorted({u for title,u in candidates})
        out["finalIndexMatches"]=len(finals)
        if not finals and expected:
            finals=[urllib.parse.urljoin(FINAL,expected)];out["finalLocatorMethod"]="official progress date/law number; candidate direct URL, verify body title"
        elif len(finals)==1:out["finalLocatorMethod"]="official promulgation index anchor"
        if expected and finals:assert finals[0].lower().endswith("/"+expected),"law number/date conflict"
        # Always inspect original text, even when final is not yet available.
        ob,rr,err=try_house(r["textIndexUrl"]);out["textIndexErrors"]=err
        orig=[]
        if ob:
            out["textIndex"]=rr
            orig=sorted(set(doclinks(ob,r["textIndexUrl"])))
            out["originalIndexMatches"]=len(orig)
        if not orig:
            if "/houan/" in r["textIndexUrl"]:orig=[r["textIndexUrl"]]
            elif re.search(r"/honbun/g222(?:05|06|09)\d{3}\.htm$",r["textIndexUrl"],re.I):
                orig=[r["textIndexUrl"].replace("/honbun/","/honbun/houan/").replace("/Internet/","/internet/")]
                out["originalLocatorMethod"]="official text-index bill ID; candidate direct original URL, verify body title"
        a=None;f=None
        if len(orig)==1:
            a,ap,ae=try_house(orig[0]);out["originalErrors"]=ae
            if a:
                at=soup(a).title
                if not at or key(r["title"]) not in key(at.get_text()):out["originalStatus"]="title-mismatch";a=None
                else:out["original"]=ap;out["originalStatus"]="retrieved-title-confirmed"
            else:out["originalStatus"]="not-retrieved"
        else:out["originalStatus"]="no-unique-original-locator"
        if len(finals)==1:
            f,fp,fe=try_house(finals[0]);out["finalErrors"]=fe
            if f:
                actual_title=soup(f).title
                if not actual_title or key(r["title"].removesuffix("案")) not in key(actual_title.get_text()):out["finalStatus"]="title-mismatch";f=None
                else:out["final"]=fp;out["finalStatus"]="retrieved-title-confirmed"
            else:out["finalStatus"]="not-retrieved"
        else:out["finalStatus"]="no-unique-promulgated-text-locator"
        if not a or not f:
            out["comparisonStatus"]="both-texts-unavailable" if not a and not f else "original-only" if a else "final-only"
            return out
        x=strip_original(text(a),r["title"]);y=strip_final(text(f),r["title"])
        out.update(originalNormalizedLength=len(x),finalNormalizedLength=len(y),originalNormalizedSha256=sha(x.encode()),finalNormalizedSha256=sha(y.encode()))
        if not x or not y:out["comparisonStatus"]="empty-boundary-extraction";return out
        out["comparisonStatus"]="exact-whitespace-normalized-body-match" if x==y else "body-difference-needs-source-directed-review"
        out["nfkcMatch"]=key(x)==key(y)
        n=0
        while n<min(len(x),len(y)) and x[n]==y[n]:n+=1
        out["sharedPrefixLength"]=n
        if x!=y:
            print("BOUNDARY_DIAGNOSTIC "+json.dumps({"billId":r["billId"],"originalStart":x[:50],"finalStart":y[:50],"originalEnd":x[-60:],"finalEnd":y[-60:],"firstDifferenceOriginal":x[max(0,n-15):n+50],"firstDifferenceFinal":y[max(0,n-15):n+50]},ensure_ascii=False),flush=True)
        return out
    except Exception as e:
        out.update(comparisonStatus="retrieval-or-extraction-error",errorType=type(e).__name__,error=str(e)[:200]);return out
def main(out):
    assert sha((BASE/"lawlod/publication-manifest.json").read_bytes())==MANIFEST
    with (BASE/"lawlod/research-v3/session222.csv").open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f))
    assert len(rows)==23 and len({r["billId"] for r in rows})==23
    listing,lr=get(INDEX);final,fr=get(FINAL);amend,ar=get(AMEND)
    live=[(c,hrefs(tr,INDEX)) for c,tr in tables(listing) if len(c)==6 and c[0].isdigit() and c[3]=="成立"]
    observed=[c for c,_ in live if c[0]=="222"]
    assert len(observed)==23
    assert {key(c[2]) for c in observed}=={key(r["title"]) for r in rows}
    final_rows=[]
    for a in soup(final).select("a[href]"):
        u=urllib.parse.urljoin(FINAL,a["href"])
        if re.search(r"/housei/\d{3}\d{8}\d{3}\.htm$",u,re.I):
            final_rows.append((" ".join(a.stripped_strings),u))
    print("FINAL_INDEX_LINKS "+json.dumps(final_rows,ensure_ascii=False),flush=True)
    amend_rows=[c for c,tr in tables(amend) if len(c)>=6 and any("修正案" in s for s in c[:-1]) and c[-1] in ("可決","修正可決") and bool(tr.select("a[href]"))]
    print("ADOPTED_AMENDMENT_INDEX_ROWS "+json.dumps(amend_rows,ensure_ascii=False),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:result=list(ex.map(lambda r:one(r,final_rows),rows))
    from collections import Counter
    x={"edition":"R6.11-public-projection-4","manifestSha256":MANIFEST,"observedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"scope":"23 enacted bills submitted in session 222, fixed cohort; official index, progress and available original/final documents; comparison is whitespace-only after declared heading/reason/signature removal; differences not automatically amendments","listing":lr,"promulgationIndex":fr,"amendmentIndex":ar,"enactedSubmittedCount":len(observed),"carriedOverEnactedCount":sum(c[0]!="222" for c,_ in live),"adoptedAmendmentIndexRows":len(amend_rows),"officialPromulgationLinks":len(final_rows),"statusCounts":dict(Counter(r["comparisonStatus"] for r in result)),"rows":result,"newReasonClaims":0}
    out.write_text(json.dumps(x,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("SESSION_COMPARE "+json.dumps(x,ensure_ascii=False,separators=(",",":")),flush=True)
if __name__=="__main__":
    import sys;main(Path(sys.argv[1]))
