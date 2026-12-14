"""Bounded diagnostics for the two previously unresolved full-text comparisons.
No raw law text is included in the public observation; no synthetic replay or waiver.
"""
import hashlib,json,re,urllib.request,unicodedata,tempfile,subprocess
from pathlib import Path
from bs4 import BeautifulSoup
from datetime import datetime,timezone
def sha(b):return hashlib.sha256(b).hexdigest()
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-comparison-diagnostics/1.0"}),timeout=45) as r:
        b=r.read(30000001);assert r.status==200 and len(b)<=30000000
        return b
def norm(t,nf=False):return re.sub(r"\s+","",unicodedata.normalize("NFKC",t) if nf else t)
def htmlvariants(raw):
    soup=BeautifulSoup(raw,"html.parser")
    for x in soup(["script","style","noscript"]):x.decompose()
    out={}
    for name,node in [("body",soup.body),("mainlayout",soup.select_one("#mainlayout")),("main",soup.select_one("main")),("all",soup)]:
        if node is None:continue
        for k in (False,True):
            t=norm(node.get_text(),k);out[name+("-nfkc" if k else "")]=t
    return out
def extractpdf(raw):
    assert raw.startswith(b"%PDF-")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"a.pdf";p.write_bytes(raw)
        return subprocess.run(["pdftotext","-layout",str(p),"-"],capture_output=True,check=True,timeout=45).stdout.decode("utf-8")
tax={"original":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/houan/g21709001.htm","adopted":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/syuuseian/15_902.htm","final":"https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21720250331013.htm","adoptedPDF":"https://www.shugiin.go.jp/Internet/itdb_annai.nsf/html/statics/housei/pdf/217shu3an.pdf/$File/217shu3an.pdf"}
fuel={"original":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/houan/g21805001.htm","adopted":"https://www.shugiin.go.jp/internet/itdb_gian.nsf/html/gian/honbun/syuuseian/4_893A.htm","final":"https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/21920251205081.htm","adoptedPDF":"https://www.shugiin.go.jp/Internet/itdb_annai.nsf/html/statics/housei/pdf/219shu1an.pdf/$File/219shu1an.pdf"}
deleted="8f33beac9557be0cda9c22b131061f45e020fe878c249c61f6a00a083b3a5"
rr=[]
for name,urls in [("tax",tax),("fuel",fuel)]:
    raw={k:get(u) for k,u in urls.items()}
    txt={k:htmlvariants(b) for k,b in raw.items() if not k.endswith("PDF")}
    pdf=extractpdf(raw["adoptedPDF"]);pn=norm(pdf)
    row={"case":name,"files":[{"role":k,"url":urls[k],"sha256":sha(b),"bytes":len(b)} for k,b in raw.items()],"adoptedPDFPages":len([p for p in pdf.split("\f") if p.strip()]),"fullReplayRepeated":False,"fullReplayExact":False}
    row["normalizationVariants"]={k:[{"method":n,"length":len(t),"sha256":sha(t.encode())} for n,t in v.items()] for k,v in txt.items()}
    if name=="tax":
        hits={}
        for k in ("original","adopted","final"):
            # Search for the exact historic deletion hash, not a final-derived patch.
            hits[k]=[]
            for method,t in txt[k].items():
                for i in range(len(t)-20):
                    candidate=t[i:i+21]
                    if sha(candidate.encode())==deleted:
                        hits[k].append({"method":method,"offset":i,"pdfOccurrences":pn.count(candidate),"containsTableReference":any(x in candidate for x in ("表","欄","項"))})
        row["historicDeletionHash"]=deleted;row["historicDeletionLength"]=21;row["historicDeletionHits"]=hits
    else:
        row["DEL"]={k:{n:t.count("\x7f") for n,t in v.items()} for k,v in txt.items()}
        row["PDFDELCount"]=pdf.count("\x7f")
        # Two distinct references mentioned by previous diagnostic; count each without redistributing text.
        anchors={"disaster-tax-reference":"災害被害者に対する租税の減免、徴収猶予等に関する法律第七条第一項","numbered-cross-reference":"(2)において同じ。"}
        row["anchorCounts"]={a:{"pdf":norm(pdf,True).count(norm(x,True)),**{k:next(iter(v.values())).count(norm(x)) for k,v in txt.items()}} for a,x in anchors.items()}
    rr.append(row)
print("REPLAY_DIAG "+json.dumps({"observedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),"cases":rr},ensure_ascii=False,separators=(",",":")))
