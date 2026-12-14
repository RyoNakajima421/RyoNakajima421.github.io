#!/usr/bin/env python3
"""Rebuild public main/core RDF from reviewed public tables, no private input.
Append is a candidate-only operation. No source retrieval or legal certification.
"""
import argparse,csv,hashlib,html,json,re,shutil,tempfile
from datetime import date
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit,unquote
from rdflib import Graph,URIRef,Literal,RDF,RDFS,DCTERMS
BASE='https://ryonakajima421.github.io/lawlod/'
NS=BASE+'id/'
HOSTS=set('hourei.ndl.go.jp kokkai.ndl.go.jp laws.e-gov.go.jp o-ishin.jp www.jimin.jp www.meti.go.jp www.mhlw.go.jp www.mof.go.jp www.nenkin.go.jp www.nta.go.jp www.sangiin.go.jp www.shugiin.go.jp'.split())
KEYS={'bills.csv':('billId',),'changes.csv':('changeId',),'sources.csv':('sourceId',),'bill_links.csv':('billId','role','sourceURL'),'links.csv':('changeId','role','sourceId'),'readable-changes.csv':('changeId',),'component-review.csv':('changeId','component'),'reason-sources.csv':('sourceId',)}
FIELDS={
'bills.csv':'billId billURI submittedSession enactedSession number kind amendment published egovLinkStatus coverage',
'changes.csv':'changeId changeURI billId billURI reasonStatus evidenceScope recordUnit effectKind',
'sources.csv':'sourceId sourceURI sourceURL',
'bill_links.csv':'billId billURI role sourceURL',
'links.csv':'changeId changeURI role sourceId sourceURI sourceURL',
'readable-changes.csv':'changeId billId scope topic title article description reasonSummary reasonLimit',
'component-review.csv':'changeId component originalScope review reviewJa assessment specificSourceIds recordSourceIds independentCausalCertification',
'reason-sources.csv':'sourceId sourceURL status statusJa confirmedSpeechID meetingID groupKey groupKind causalCertification'}
FIELDS={k:v.split() for k,v in FIELDS.items()}
BROLE=dict(progressUrl='progress_document',listingUrl='official_listing',promulgationSource='promulgation_source',egovUrl='enacted_law_reference_candidate',egovAuditSource='egov_audit_source',senateProgressUrl='senate_progress_document')
CROLE=dict(reason='reason_evidence',reviewOriginal='review_original',reviewAmendment='review_amendment',reviewFinal='review_final')
SCOPE={'individual':'個別変更の直接説明','package-explicit':'一体的修正の説明','context':'関連する審議背景','unconfirmed':'直接理由未確認'}
PROPS={'article':'対象条項の記述','reasonSummary':'独自の理由要約','reasonLimit':'理由の確認範囲','scope':'理由の分類'}
Q='PREFIX l: <'+NS+'>\nPREFIX dct: <http://purl.org/dc/terms/>\nSELECT DISTINCT ?change ?source ?url WHERE { ?change l:reason_evidence ?source . ?source dct:source ?url . } ORDER BY ?change ?source ?url\n'
PRIVATE=re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-[A-Za-z0-9_-]{35,}|AIza[A-Za-z0-9_-]{35})\b|(?:[A-Za-z]:[\\/](?:Users|Documents and Settings)[\\/]|/mnt/data/|/home/oai/)|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',re.I)
def require(x,m):
    if not x:raise ValueError(m)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
def read(p):
    with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def write(p,rs,fields):
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(rs)
def key(n,r):return tuple(r[k] for k in KEYS[n])
def load(root):
    d={}
    for n,fields in FIELDS.items():
        with (root/n).open(encoding='utf-8',newline='') as f:
            q=csv.DictReader(f);require(q.fieldnames==fields,'schema '+n);d[n]=list(q)
        require(all(set(r)==set(fields) and all(isinstance(v,str) for v in r.values()) for r in d[n]),'malformed row '+n)
    return d
def idx(d,n):return {key(n,x):x for x in d[n]}
def by(d,n,k):return {x[k]:x for x in d[n]}
def url(u):
    try:
        p=urlsplit(u);return p.scheme in ('http','https') and p.hostname in HOSTS and not(p.username or p.password) and not re.search(r'[\x00-\x20<>"{}|\\^]',u) and not re.search(r'(?i)(?:token|password|secret|api[_-]?key|signature)=',p.query)
    except ValueError:return False
def uri(u,kind):
    pref=NS+kind+'/';p=urlsplit(u);part=unquote(u[len(pref):]);return u.startswith(pref) and not p.query and not p.fragment and bool(part) and part not in ('.','..') and not re.search(r'[\x00-\x20/\\<>"{}|^]',part)
def scope(c):return c['evidenceScope'] or c['reasonStatus']
def validate(d):
    for n,rs in d.items():
        require(len(idx(d,n))==len(rs),'duplicate key '+n)
        for r in rs:
            require(all(r[k] for k in KEYS[n]),'empty key '+n)
            require(all(not v.startswith(('=','+','-','@','\t','\r')) and not PRIVATE.search(v) for v in r.values()),'unsafe CSV field '+n)
    b=by(d,'bills.csv','billId');c=by(d,'changes.csv','changeId');s=by(d,'sources.csv','sourceId');h=by(d,'readable-changes.csv','changeId');rs=by(d,'reason-sources.csv','sourceId')
    require(set(h)==set(c),'readable table coverage')
    for n,rows,field in [('bill',b,'billURI'),('change',c,'changeURI'),('evidence',s,'sourceURI')]:
        require(len({r[field] for r in rows.values()})==len(rows) and all(uri(r[field],n) for r in rows.values()),'identifier '+n)
        require(len({unquote(r[field]).casefold() for r in rows.values()})==len(rows),'case-folded path collision '+n)
    for i,r in b.items():
        require(r['submittedSession'].isdigit() and r['enactedSession'].isdigit() and r['number'].isdigit() and r['kind'] in ('閣法','衆法','参法') and i==r['submittedSession']+'-'+r['kind']+'-'+r['number'],'bill ID '+i)
        require(r['amendment'] in ('yes','no') and r['coverage'] in ('complete-session-ledger','partial-session-case') and re.fullmatch(r'\d{4}-\d{2}-\d{2}',r['published']),'bill fields '+i)
        date.fromisoformat(r['published'])
    br=defaultdict(Counter)
    for r in d['bill_links.csv']:
        require(r['billId'] in b and r['billURI']==b[r['billId']]['billURI'] and r['role'] in BROLE and url(r['sourceURL']),'bill link');br[r['billId']][r['role']]+=1
    for i in b:require(all(br[i][k]==1 for k in BROLE if k!='senateProgressUrl') and br[i]['senateProgressUrl']<=1,'bill role completeness '+i)
    require(all(url(r['sourceURL']) for r in s.values()),'source URL')
    cr=defaultdict(Counter);reasonids=defaultdict(set);linked=set()
    for r in d['links.csv']:
        i,j=r['changeId'],r['sourceId'];require(i in c and j in s and r['changeURI']==c[i]['changeURI'] and all(r[k]==s[j][k] for k in ('sourceURI','sourceURL')) and r['role'] in CROLE,'change link');cr[i][r['role']]+=1;linked.add(j)
        if r['role']=='reason':reasonids[i].add(j)
    require(set(rs)==set().union(*reasonids.values()) if reasonids else not rs,'reason source coverage')
    for i,r in rs.items():
        require(i in s and r['sourceURL']==s[i]['sourceURL'] and r['groupKind'] in ('speech','meeting','document') and r['groupKey'].startswith(r['groupKind']+':') and r['causalCertification']=='not-certified','reason source scope')
        if r['groupKind']=='speech':require(bool(re.fullmatch(r'[A-Za-z0-9]{21}_\d{3,4}',r['confirmedSpeechID'])) and r['groupKey']=='speech:'+r['confirmedSpeechID'],'speech group')
        else:require(not r['confirmedSpeechID'],'unconfirmed speech mislabeled')
    comp=defaultdict(list)
    for r in d['component-review.csv']:
        i=r['changeId'];require(i in c and r['originalScope']==scope(c[i]) and r['independentCausalCertification']=='not-certified' and set(filter(None,r['specificSourceIds'].split('|')))<=reasonids[i] and set(filter(None,r['recordSourceIds'].split('|')))==reasonids[i],'component provenance');comp[i].append(int(r['component']))
    for i,r in c.items():
        require(r['billId'] in b and r['billURI']==b[r['billId']]['billURI'] and b[r['billId']]['amendment']=='yes','change bill '+i)
        require((r['reasonStatus'],r['evidenceScope']) in {('direct','individual'),('direct','package-explicit'),('context',''),('unconfirmed','')},'reason classification '+i)
        require(all(cr[i][k]==1 for k in CROLE if k!='reason') and (cr[i]['reason']>0 or r['reasonStatus']=='unconfirmed'),'change role completeness '+i)
        require(h[i]['billId']==r['billId'] and h[i]['scope']==scope(r) and all(h[i][k] for k in ('title','topic','description','reasonSummary')),'readable row '+i)
        require(sorted(comp[i])==list(range(1,len(comp[i])+1)) and bool(comp[i]),'component indices '+i)
    return b,c,s,h,rs,reasonids
def graphs(d):
    b,c,s,h,rs,reasonids=validate(d);g=Graph();u=URIRef;l=lambda x:URIRef(NS+x)
    for rows,k,t in [(b,'billURI','_bill'),(c,'changeURI','_change'),(s,'sourceURI','_evidence')]:
        for r in rows.values():g.add((u(r[k]),RDF.type,l(t)))
    for r in s.values():g.add((u(r['sourceURI']),DCTERMS.source,u(r['sourceURL'])))
    for r in d['bill_links.csv']:g.add((u(r['billURI']),l(BROLE[r['role']]),u(r['sourceURL'])))
    for r in c.values():
        g.add((u(r['changeURI']),l('bill'),u(r['billURI'])));g.add((u(r['changeURI']),l('reason_status'),l('reason-status/'+r['reasonStatus'])))
    for r in d['links.csv']:g.add((u(r['changeURI']),l(CROLE[r['role']]),u(r['sourceURI'])))
    m=Graph()
    for t in g:m.add(t)
    for k,label in PROPS.items():m.add((l('public_'+k),RDF.type,RDF.Property));m.add((l('public_'+k),RDFS.label,Literal(label,lang='ja')))
    for i,r in h.items():
        for k,p in [('title',DCTERMS.title),('description',DCTERMS.description),('topic',DCTERMS.subject)]+[(k,l('public_'+k)) for k in PROPS]:m.add((u(c[i]['changeURI']),p,Literal(r[k],lang='ja' if k!='scope' else None)))
    for rows,k,idk in [(b,'billURI','billId'),(s,'sourceURI','sourceId')]:
        for r in rows.values():m.add((u(r[k]),DCTERMS.identifier,Literal(r[idk])))
    return g,m
def nt(g,p):p.write_text(''.join(sorted(' '.join(v.n3() for v in t)+' .\n' for t in g)),encoding='utf-8')
def verify_manifest(root):
    p=root/'publication-manifest.json';m=json.loads(p.read_bytes());require(m['baseUrl']==BASE,'base URL');files=m['files']
    for k,v in files.items():
        pth=root/k;require(pth.resolve().is_relative_to(root.resolve()) and pth.is_file() and not pth.is_symlink() and pth.stat().st_size==v['bytes'] and sha(pth)==v['sha256'],'manifest '+k)
    require(set(FIELDS)<=set(files),'manifest tables');return sha(p)
def append(base,delta,review):
    require(review.get('schemaVersion')==1 and review.get('mode') in ('reviewed-append','historical-replay') and review.get('publicationAuthorized') is False and all(review.get(k) is True for k in ('sourceIdentityReviewed','reasonScopeReviewed','privacyAndRightsScreened','noRawQuotationFields')) and bool(review.get('scopeNote')),'explicit review record required')
    validate(base);out={n:list(rows) for n,rows in base.items()}
    for n,rows in delta.items():
        z=idx(base,n);seen=set()
        for r in rows:
            k=key(n,r);require(k not in seen,'duplicate incoming '+n);seen.add(k)
            if k in z:require(z[k]==r,'conflicting prior key '+n)
            else:out[n].append(r)
    validate(out)
    if review['mode']=='reviewed-append':
        for x in delta['readable-changes.csv']:
            if key('readable-changes.csv',x) not in idx(base,'readable-changes.csv'):
                require(bool(x['reasonLimit'].strip()),'new change requires explicit reason limit')
    return out
def htmlpage(title,body):return '<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>'+html.escape(title)+'</title><style>body{font:16px/1.7 system-ui;max-width:900px;margin:auto;padding:22px;color:#193341;background:#fff}article{border-top:1px solid #b6c6cc;padding:12px 0}a{color:#045d72;overflow-wrap:anywhere}</style></head><body><h1>'+html.escape(title)+'</h1>'+body+'</body></html>\n'
def build(d,out,provenance):
    require(not out.exists(),'output already exists');g,m=graphs(d);b,c,s,h,rs,reasonids=validate(d);out.mkdir(parents=True)
    for n,rows in d.items():write(out/n,sorted(rows,key=lambda r:key(n,r)),FIELDS[n])
    nt(g,out/'core.nt');nt(m,out/'law-amendment-linked.ttl');obj=json.loads(m.serialize(format='json-ld'))
    for row in obj:
        for k,v in row.items():
            if isinstance(v,list):v.sort(key=lambda v:json.dumps(v,sort_keys=True,ensure_ascii=False))
    dump(out/'law-amendment-linked.jsonld',sorted(obj,key=lambda r:r.get('@id','')))
    require(set(Graph().parse(out/'law-amendment-linked.jsonld',format='json-ld'))==set(m),'JSON-LD equivalence')
    (out/'reason_paths.rq').write_text(Q,encoding='utf-8')
    qrows=sorted({tuple(map(str,x)) for x in m.query(Q)});expected={(x['changeURI'],x['sourceURI'],x['sourceURL']) for x in d['links.csv'] if x['role']=='reason'};require(set(qrows)==expected,'reason query equivalence')
    write(out/'reason_paths.csv',[dict(zip(('changeURI','sourceURI','sourceURL'),r)) for r in qrows],['changeURI','sourceURI','sourceURL'])
    gp=[]
    for i,r in sorted(c.items()):
        keys={rs[j]['groupKey'] for j in reasonids[i]};gp.append(dict(changeId=i,scope=scope(r),sourceLinks=len(reasonids[i]),provenanceGroups=len(keys),confirmedSpeechGroups=sum(k.startswith('speech:') for k in keys),unresolvedGroupCount=sum(not k.startswith('speech:') for k in keys),notIndependentSourceCount='true',unretrievedSources=sum(rs[j]['status']=='not-confirmed' for j in reasonids[i])))
    write(out/'provenance-counts.csv',gp,list(gp[0]) if gp else ['changeId','scope','sourceLinks','provenanceGroups','confirmedSpeechGroups','unresolvedGroupCount','notIndependentSourceCount','unretrievedSources'])
    # All in-scope core/main resource paths are regenerated, no private reference graph required.
    terms={v for t in m for v in t if isinstance(v,URIRef) and str(v).startswith(NS)}
    for term in sorted(terms,key=str):
        name=unquote(str(term)[len(BASE):]);require(all(x not in ('','.','..') for x in name.split('/')),'resource path');p=out/name;p.mkdir(parents=True,exist_ok=True);gg=Graph()
        for t in m.triples((term,None,None)):gg.add(t)
        if not gg:gg.add((term,RDFS.label,Literal(name.rsplit('/',1)[-1])))
        nt(gg,p/'data.ttl');(p/'data.jsonld').write_text(gg.serialize(format='json-ld'),encoding='utf-8')
        (p/'index.html').write_text(htmlpage(name,'<p><a href="data.ttl">Turtle</a> / <a href="data.jsonld">JSON-LD</a></p><ul>'+''.join('<li>'+html.escape(str(pred))+' : '+html.escape(str(o))+'</li>' for _,pred,o in sorted(gg,key=lambda t:tuple(map(str,t))))+'</ul>'),encoding='utf-8')
    e=html.escape;body='<p>公開データから再生成した更新候補。外部参照グラフの再生成・一次資料取得・権利承認・公開は含まれません。</p><p><a href="law-amendment-linked.ttl">Turtle</a> / <a href="law-amendment-linked.jsonld">JSON-LD</a> / <a href="readable-changes.csv">CSV</a></p>'
    for i,r in sorted(h.items()):
        rr=c[i];href=rr['changeURI'][len(BASE):]+'/';body+='<article><h2><a href="'+e(href,quote=True)+'">'+e(r['title'])+'</a></h2><p>'+e(SCOPE[r['scope']])+' — '+e(r['billId'])+'</p><p>'+e(r['description'])+'</p><p>'+e(r['reasonSummary'])+'</p><p>'+e(r['reasonLimit'])+'</p></article>'
    (out/'index.html').write_text(htmlpage('立法過程LOD・再生成候補',body),encoding='utf-8')
    (out/'LICENSE-DATA.md').write_text('独自編集データ：CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)。出典：法律のこの一文は、なぜ変わった？ https://ryonakajima421.github.io/lawlod/ 。再生成・改変を明示すること。外部資料は参照であり再許諾しない。追加データについては個別の権利確認が必要。公開承認なし。\n',encoding='utf-8')
    counts=dict(bills=len(b),changes=len(c),sources=len(s),components=len(d['component-review.csv']),reasonLinks=len(qrows),coreTriples=len(g),mainTriples=len(m),identifierPages=len(terms))
    dump(out/'rebuild-result.json',{'counts':counts,'provenance':provenance,'publicationAuthorized':False,'referenceGraphRegenerated':False,'scope':'public main and core only; candidate, not independently revalidated legal data'})
    dump(out/'publication-manifest.json',{'edition':'public-rebuild-candidate','baseUrl':BASE,'counts':counts,'files':{p.relative_to(out).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(out.rglob('*')) if p.is_file()}})
    return counts

def main():
    a=argparse.ArgumentParser();a.add_argument('base',type=Path);a.add_argument('out',type=Path);a.add_argument('--append',type=Path);a.add_argument('--review',type=Path);x=a.parse_args();digest=verify_manifest(x.base);d=load(x.base);p={'inputManifestSha256':digest,'mode':'rebuild'}
    if x.append:
        require(x.review is not None,'review required');review=json.loads(x.review.read_bytes());require(review.get('baseManifestSha256')==digest,'review base binding');delta=load(x.append);require(review.get('deltaSha256')=={n:sha(x.append/n) for n in FIELDS},'review delta binding');d=append(d,delta,review);p.update(mode=review['mode'],deltaSha256=review['deltaSha256'],scopeNote=review['scopeNote'])
    elif x.review:raise ValueError('review needs --append')
    print(json.dumps(build(d,x.out,p),ensure_ascii=False))
if __name__=='__main__':main()
