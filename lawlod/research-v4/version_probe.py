import hashlib,json,urllib.request,re,unicodedata
from datetime import datetime,timezone
from bs4 import BeautifulSoup
from urllib.parse import quote
BASE="https://laws.e-gov.go.jp/api/2/law_data/"
RIDS=["402AC1000000049_20260401_507AC1000000092","402AC1000000049_20261118_508AC1000000081","402AC1000000049_20270401_508AC1000000081"]
URLS={"original":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/houan/g22205002.htm","promulgated":"https://www.shugiin.go.jp/Internet/itdb_housei.nsf/html/housei/22220261118081.htm","tax-adopted-pdf":"https://www.shugiin.go.jp/Internet/itdb_annai.nsf/html/statics/housei/pdf/217shu3an.pdf/$File/217shu3an.pdf","fuel-adopted-pdf":"https://www.shugiin.go.jp/Internet/itdb_annai.nsf/html/statics/housei/pdf/219shu1an.pdf/$File/219shu1an.pdf"}
def get(u,cap=25000000):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-version-research/1.0"}),timeout=35) as r:
        b=r.read(cap+1);assert r.status==200 and len(b)<=cap
        return b
def sha(b):return hashlib.sha256(b).hexdigest()
def walk(v):
    if isinstance(v,dict):
        yield v
        for x in v.values():yield from walk(x)
    elif isinstance(v,list):
        for x in v:yield from walk(x)
def text(x):
    if isinstance(x,str):return x
    if isinstance(x,dict):return "".join(text(v) for k,v in x.items() if k in ("children",))
    if isinstance(x,list):return "".join(map(text,x))
    return ""
def norm(x):return re.sub(r"\s+","",unicodedata.normalize("NFKC",x))
obs=[];bodies={}
for k,u in URLS.items():
    try:
        b=get(u);rec={"role":k,"url":u,"sha256":sha(b),"bytes":len(b),"status":"retrieved"}
        if k.endswith("pdf"):
            assert b.startswith(b"%PDF-")
        else:
            s=BeautifulSoup(b,"html.parser")
            rec["title"]=s.title.get_text(strip=True)
            assert "国会議員の秘書の給与等に関する法律" in s.get_text()
            # Test normalized body only when a true bill text is found.
            p=s.select_one("#mainlayout") or s.select_one("main") or s.body
            t=norm(p.get_text());rec["bodyNormalizedSha256"]=sha(t.encode())
        obs.append(rec)
    except Exception as e:obs.append({"role":k,"url":u,"status":"not-retrieved","errorType":type(e).__name__,"error":str(e)})
for rid in RIDS:
    u=BASE+quote(rid)
    try:
        b=get(u);j=json.loads(b);li=j.get("law_info",{});rv=j.get("revision_info",{})
        assert li["law_id"]=="402AC1000000049" and rv["law_revision_id"]==rid
        law=j.get("law_full_text")
        print("SCHEMA "+json.dumps({"rid":rid,"fullTextType":type(law).__name__,"keys":list(law) if isinstance(law,dict) else [],"revision":{k:rv.get(k) for k in ("law_revision_id","amendment_enforcement_date","amendment_law_id")}},ensure_ascii=False))
        if isinstance(law,dict):
            articles=[x for x in walk(law) if x.get("tag")=="Article" and x.get("attr",{}).get("Num")=="15"]
            main=[x for x in walk(law) if x.get("tag")=="MainProvision"]
            assert len(main)==1
            article=[x for x in walk(main[0]) if x.get("tag")=="Article" and x.get("attr",{}).get("Num")=="15"];assert len(article)==1
            t=norm(text(article[0]));assert t
            rec={"lawRevisionId":rid,"apiURL":u,"sourceSha256":sha(b),"article15Sha256":sha(t.encode()),"article15Chars":len(t),"article15Numbers":re.findall(r"百分の[一二三四五六七八九〇零十百・．.0-9]+",t)[:30],"status":"retrieved-identity-confirmed"}
            obs.append(rec)
        else:obs.append({"lawRevisionId":rid,"apiURL":u,"sourceSha256":sha(b),"status":"identity-confirmed-unparsed-text"})
    except Exception as e:obs.append({"lawRevisionId":rid,"apiURL":u,"status":"not-verified","error":str(e)})
print("VERSION_OBS "+json.dumps({"observedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),"observations":obs},ensure_ascii=False,separators=(",",":")))
