#!/usr/bin/env python3
"""Reproduce the scoped CaseLaw LOD V1.1 lexical audit from its original ZIP.

Usage: python scan.py hanrei.ttl.zip receipt.json
This recognizes the pinned dump's standalone reflaw triples, not arbitrary Turtle.
It retains only IDs, dates and official PDF links; never writes source text.
"""
import argparse, collections, hashlib, json, re, zipfile
from pathlib import Path
BASE="http://ds.rois.ac.jp/caselaw/resource/"
LAW="http://lod4all.net/law/resource/"
TARGETS={"129AC0000000089":{"766","819","820","824","825"},"402AC1000000049":{"15"}}
ZIP_HASH="d726e15e9648e31a187fc8007c60d1474584013947aba2556f951cfb06c85cb6"
TTL_HASH="30bc7365962fe804e9276e60050f38fb19d349fdaaa5be2612f2bcc4136b3025"
REF=re.compile(rb"^caselaw:(D[0-9]+) caselawp:reflaw law:((?:129AC0000000089|402AC1000000049)(?:_[0-9]+)*?)\s*\.\s*$")
SUB=re.compile(rb"^caselaw:([JD][0-9]+)\s*$")
DATE=re.compile(rb'^\s*caselawp:judgmentdate "(\d{4}-\d{2}-\d{2})"\^\^xsd:date;')
LINK=re.compile(rb"^\s*caselawp:rulingdocument caselaw:(D[0-9]+);")
PDF=re.compile(rb"^\s*foaf:primaryTopic <(https://www\.courts\.go\.jp/[^>]+)>;")
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(p):
    assert digest(p)==ZIP_HASH,"Use the pinned V1.1 source archive"
    refs=collections.defaultdict(set);dates={};documents={};pdfs={};current=None
    n=lines=0;raw=hashlib.sha256()
    with zipfile.ZipFile(p) as z:
        assert z.namelist()==["hanrei.ttl"]
        info=z.getinfo("hanrei.ttl")
        with z.open(info) as f:
            for line in f:
                raw.update(line);n+=len(line);lines+=1
                if line.startswith(b"caselaw:D") and b" caselawp:reflaw law:" in line:
                    match=REF.fullmatch(line)
                    if match:
                        d,l=map(bytes.decode,match.groups());refs[l].add(d)
                if line.startswith((b"caselaw:J",b"caselaw:D")) and b" " not in line.rstrip():
                    match=SUB.fullmatch(line);current=match[1].decode() if match else None
                elif line.strip()==b".":current=None
                elif current and line.lstrip().startswith(b"caselawp:judgmentdate "):
                    match=DATE.match(line)
                    if match:dates[current]=match[1].decode()
                elif current and line.lstrip().startswith(b"caselawp:rulingdocument "):
                    match=LINK.match(line)
                    if match:documents[current]=match[1].decode()
                elif current and line.lstrip().startswith(b"foaf:primaryTopic "):
                    match=PDF.match(line)
                    if match:pdfs[current]=match[1].decode()
        assert n==info.file_size==1856893190 and raw.hexdigest()==TTL_HASH
    by_doc={d:dates[j] for j,d in documents.items() if j in dates}
    result={"datasetVersion":"V1.1 (2024-12-12)","distribution":"https://idea.linkdata.org/idea/idea1s4030i","archive":"https://drive.google.com/file/d/1FP0Bhst5m-ovxmFm_vcUctmaCKi4gEds/view","void":"https://drive.google.com/file/d/1y8jSDMCX0_lkc5lQ8Z4kADJ9EtoS7yth/view","license":"https://creativecommons.org/licenses/by/4.0/","zipSha256":ZIP_HASH,"turtleSha256":TTL_HASH,"turtleBytes":n,"turtleLines":lines,"scope":"Full archive streamed; exact standalone lexical reflaw triples only, unique document identifiers. Article prefix grouping includes paragraphs; not legal applicability or holdings. 2024 snapshot predates later revisions. No names, party details, or case text retained in outputs.","lawResults":[]}
    for law,articles in TARGETS.items():
        all_docs=set().union(*(ds for k,ds in refs.items() if k==law or k.startswith(law+"_")))
        rec={"lawId":law,"eGovURI":"https://laws.e-gov.go.jp/law/"+law,"lawLODURI":LAW+law,"distinctDocumentsAnyReference":len(all_docs),"distinctDocumentsLawOnly":len(refs[law]),"datedDocuments":sum(d in by_doc for d in all_docs),"articles":[]}
        for art in sorted(articles,key=int):
            exact=law+"_"+art;keys=sorted(k for k in refs if k==exact or k.startswith(exact+"_"));docs=set().union(*(refs[k] for k in keys))
            dated=sorted((by_doc[d],d) for d in docs if d in by_doc and d in pdfs)
            examples=[{"documentURI":BASE+d,"judgmentDate":date,"officialPDF":pdfs[d],"referenceURIs":[LAW+k for k in keys if d in refs[k]]} for date,d in dated[-2:]]
            rec["articles"].append({"article":art,"distinctDocuments":len(docs),"datedDocuments":sum(d in by_doc for d in docs),"examples":examples})
        result["lawResults"].append(rec)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive",type=Path);p.add_argument("receipt",type=Path);a=p.parse_args()
    a.receipt.write_text(json.dumps(run(a.archive),ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
