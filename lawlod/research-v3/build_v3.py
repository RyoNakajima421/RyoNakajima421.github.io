#!/usr/bin/env python3
"""Reproduce the LawLOD research extension from public V2 and external public sources.
No original exam or debate text is redistributed. No private input. No new causal certification.
"""
import argparse,csv,hashlib,html,io,json,os,re,shutil,sys,urllib.request,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import quote,urlsplit
from rdflib import Graph,URIRef,Literal,RDF,RDFS,DCTERMS,Namespace,XSD
sys.dont_write_bytecode=True
BASE="https://ryonakajima421.github.io/lawlod/"
V2="212ba4169496fe332c56dd8f5229605e60475bf3f46bf111a11d1c5bfa0c6535"
V2ZIP="a9d017e4464426e238e1c0e97e60e7d48be83d35c32122c655350779970c271d"
VERSION="R6.11-public-projection-3"
NS=Namespace(BASE+"research-v3/index.html#")
L=Namespace(BASE+"id/")
E=Namespace(BASE+"id/external-education/")
B=Namespace("http://ds.rois.ac.jp/barexam/property/")
Q=Namespace("http://www.imsglobal.org/xsd/imsqti_v3p0#")
PROV=Namespace("http://www.w3.org/ns/prov#")
CIVIL="213-閣法-47"
CIVIL_CHANGE="added-213-閣法-47-2"
OLD_ARCHIVE="https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/f5b92cab16585bc456610a726b8c865f42625c3a/lawlod/LawLOD_PUBLIC.zip"
CSS="body{font:16px/1.75 system-ui,sans-serif;margin:0;background:#f4f7f8;color:#183241}main,nav{max-width:1000px;margin:auto;padding:18px 22px}nav{display:flex;gap:14px;flex-wrap:wrap}h1{font-size:clamp(1.65rem,4vw,2.6rem);line-height:1.4}section{background:#fff;border:1px solid #cbd7dd;border-radius:9px;padding:17px 20px;margin:16px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:14px}.stat{font-size:1.8rem;font-weight:700}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.93rem}th,td{padding:.6em;border:1px solid #cbd7dd;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#eaf1f4}a{color:#045c76;overflow-wrap:anywhere}a:focus-visible,summary:focus-visible{outline:3px solid #ad6000}.note{border-left:4px solid #587d8b;padding-left:12px}code,pre{white-space:pre-wrap;overflow-wrap:anywhere}li{margin:.4em 0}"
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):return sha(p.read_bytes())
def jwrite(p,o):p.write_text(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
def rows(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def csvwrite(p,rs):
    assert rs
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]),lineterminator="\n");w.writeheader();w.writerows(rs)
def nt(g,p):
    p.write_text("".join(sorted(" ".join(x.n3() for x in t)+" .\n" for t in g)),encoding="utf-8")
    assert set(Graph().parse(p,format="nt"))==set(g)
def h(v):return html.escape(str(v),quote=True)
def a(u,label):return '<a rel="noreferrer" href="'+h(u)+'">'+h(label)+'</a>'
def table(head,rr):return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+h(x)+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+x+'</td>' for x in r)+'</tr>' for r in rr)+'</tbody></table></div>'
def page(t,b):return '<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>'+h(t)+'</title><style>'+CSS+'</style></head><body><nav>'+a('../index.html','LawLODトップ')+' '+a('index.html','研究と再利用')+' '+a('../data.html','データ')+' '+a('../quality.html','品質')+'</nav><main><h1>'+h(t)+'</h1>'+b+'</main></body></html>\n'
def relid(prefix,*keys):return NS[prefix+sha("\0".join(keys).encode())[:32]]
def put(g,node,k,v):g.add((node,NS[k],v if isinstance(v,URIRef) else Literal(v)))
def graph_resource(g,node,typ,source):
    g.add((node,RDF.type,NS[typ]));g.add((node,PROV.wasDerivedFrom,URIRef(source)))
def download_exam(meta):
    u="https://drive.usercontent.google.com/download?id=1kzGKVSv7shgE33KS1nlxrpkRyOkyBZGJ&export=download&confirm=t"
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"LawLOD-reproduce/3"}),timeout=65) as r:
        b=r.read(2000001);assert r.status==200 and len(b)<=2000000
    assert sha(b)==meta["zipSha256"],"External dataset version changed: do not reuse old result"
    g=Graph()
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        items=[i for i in z.infolist() if i.filename.endswith(".ttl") and not i.filename.startswith("__MACOSX/") and not i.filename.rsplit("/",1)[-1].startswith("._")]
        assert [i.filename for i in items]==["barexam.ttl"] and items[0].file_size<50000000
        text=z.read(items[0]).decode("utf-8-sig")
        g.parse(data=text,format="turtle")
    assert len(g)==94840
    return g
def baseverify(base):
    mb=(base/"publication-manifest.json").read_bytes()
    m=json.loads(mb);assert m["baseUrl"]==BASE and m["counts"]["changes"]==95
    assert m["edition"] in ("R6.11-public-projection-2",VERSION)
    if m["edition"]=="R6.11-public-projection-2":assert sha(mb)==V2
    for n,v in m["files"].items():
        p=base/n;assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(base.resolve()) and p.stat().st_size==v["bytes"] and filehash(p)==v["sha256"],n
    return m
# These are separate, targeted source-level judgements. They are not copied from
# record scope. The actual three speech identities and anchor checks are in inputs.
ASSESS={
("217-kaku-9-management","121705124X01320250514_002"):("individual-explanation","管理職が勤務と生活の調和に果たす役割を、業務管理の検討を求める理由として説明。効果の証明ではない。"),
("217-kaku-9-class-size","121705124X01320250514_002"):("package-explanation","修正全体の法制化の目的に含まれる。35人と年度の選択理由はこの説明だけでは確認できない。"),
("217-kaku-9-working-hours","121705124X01320250514_002"):("package-explanation","目標を法律に明示する共通目的と措置の列挙。30時間や年度の選択の独立理由ではない。"),
("217-kaku-9-start","121705124X01320250514_002"):("context-only","勤務環境改善の全体目的は説明するが、追加条項を公布日施行とした選択を説明していない。"),
("217-kaku-9-work-survey","121705124X01320250514_002"):("description-only","採用修正の調査追加を紹介。別発言が述べた調査の必要性をこの発言単独に帰属しない。"),
("217-kaku-9-work-survey","121705124X01220250509_195"):("individual-explanation","勤務条件改善に国民の理解を得るには勤務状況の正確な継続把握が必要だと、修正提案に対応して説明。採用案の内容との照合も必要。"),
(CIVIL_CHANGE,"121305254X02120240416_017"):("individual-explanation","判断基準が明確でない条項について速やかな周知が必要と説明。発言会派の説明であり全会派の動機ではない。")
}
LABEL={"individual-explanation":"個別の説明","package-explanation":"修正全体の説明","context-only":"関連背景","description-only":"変更内容の紹介のみ","not-reviewed-at-link-level":"資料単位では未判定"}
SCOPE={"individual":"個別説明","package-explicit":"一体的説明","context":"背景","unconfirmed":"未確認"}
def generate(base,out,inputs,external=None):
    m=baseverify(base);assert not out.exists();out.mkdir(parents=True)
    data={n:rows(base/n) for n in ["bills.csv","changes.csv","readable-changes.csv","sources.csv","links.csv","reason-sources.csv","component-review.csv","bill_links.csv","exam-links.csv"]}
    changes={x["changeId"]:x for x in data["changes.csv"]};hum={x["changeId"]:x for x in data["readable-changes.csv"]};bills={x["billId"]:x for x in data["bills.csv"]};reason={x["sourceId"]:x for x in data["reason-sources.csv"]}
    assert len(changes)==95 and len(bills)==256 and len(reason)==182
    main=Graph().parse(base/"law-amendment-linked.ttl",format="turtle")
    core=Graph().parse(base/"core.nt",format="nt")
    ref=Graph().parse(base/"reference-graph.nt",format="nt")
    assert len(main)==4645 and len(core)==3315 and len(ref)==49002
    assert set(main)==set(Graph().parse(base/"law-amendment-linked.jsonld",format="json-ld"))
    # Independent rebuild from the public tables, not any private developer data.
    sys.path.insert(0,str(base/"tools"));import rebuild_public as rebuild
    rg,rm=rebuild.graphs(rebuild.load(base))
    assert set(rg)==set(core) and set(rm)==set(main)
    links=[x for x in data["links.csv"] if x["role"]=="reason"]
    expected={(x["changeURI"],x["sourceURI"]) for x in links}
    actual={(str(s),str(o)) for s,_,o in main.triples((None,L.reason_evidence,None))}
    assert len(expected)==213 and expected==actual
    spe={x["speechID"]:x for x in inputs["sources"]["speeches"]}
    assert set(spe)=={sid for _,sid in ASSESS}
    scopegraph=Graph();scope_rows=[];known=set()
    for x in sorted(links,key=lambda x:(x["changeId"],x["sourceId"])):
        i,sid=x["changeId"],x["sourceId"];p=reason[sid];speech=p["confirmedSpeechID"]
        key=(i,speech);status,note=ASSESS.get(key,("not-reviewed-at-link-level","変更全体の分類を、この資料単独の説明範囲として転記しない。"))
        if key in ASSESS:
            assert speech in spe and p["groupKey"]=="speech:"+speech;known.add(key)
            review_source=spe[speech]["speechURL"];review_date=inputs["sources"]["observedAt"][:10]
        else:review_source="";review_date=""
        node=relid("link-",i,sid);graph_resource(scopegraph,node,"ReasonLinkAssessment",BASE+"links.csv")
        fields={"linkURI":str(node),"changeId":i,"changeURI":x["changeURI"],"sourceId":sid,"sourceURI":x["sourceURI"],"sourceURL":x["sourceURL"],"recordScope":hum[i]["scope"],"groupKey":p["groupKey"],"sourceIdentityStatus":p["status"],"linkScope":status,"assessment":note,"reviewSource":review_source,"reviewDate":review_date,"causalCertification":"not-certified"}
        scope_rows.append(fields)
        for k in ("changeURI","sourceURI","sourceURL","reviewSource"):
            if fields[k]:put(scopegraph,node,k,URIRef(fields[k]))
        for k in ("changeId","sourceId","recordScope","groupKey","sourceIdentityStatus","linkScope","assessment","reviewDate","causalCertification"):put(scopegraph,node,k,fields[k])
    assert known==set(ASSESS) and len(scope_rows)==213
    csvwrite(out/"scope-links.csv",scope_rows);nt(scopegraph,out/"scope-links.nt")
    sq="PREFIX v: <"+str(NS)+">\nSELECT ?link ?change ?source ?recordScope ?linkScope WHERE { ?link a v:ReasonLinkAssessment; v:changeURI ?change; v:sourceURI ?source; v:recordScope ?recordScope; v:linkScope ?linkScope . FILTER(?linkScope != 'not-reviewed-at-link-level') } ORDER BY ?change ?source\n"
    (out/"scope-query.rq").write_text(sq,encoding="utf-8")
    reviewed=[x for x in scope_rows if x["reviewSource"]]
    assert {(str(x[1]),str(x[2]),str(x[3]),str(x[4])) for x in scopegraph.query(sq)}=={(x["changeURI"],x["sourceURI"],x["recordScope"],x["linkScope"]) for x in reviewed}
    # Explicit component review candidates, never promote to individual source certification.
    comp=[]
    for x in data["component-review.csv"]:
        assert x["independentCausalCertification"]=="not-certified"
        for sid in filter(None,x["specificSourceIds"].split("|")):
            assert (changes[x["changeId"]]["changeURI"],next(y["sourceURI"] for y in data["sources.csv"] if y["sourceId"]==sid)) in expected
            comp.append({"changeId":x["changeId"],"component":x["component"],"sourceId":sid,"review":x["review"],"assessment":x["assessment"],"certainty":"component-review-candidate-not-causal-certification"})
    csvwrite(out/"component-source-candidates.csv",comp)
    # Reusable follow-up queue: scope, source coverage, all known links and explicit investigation target.
    queue=[]
    for x in sorted(hum.values(),key=lambda x:x["changeId"]):
        if x["scope"] not in ("context","unconfirmed"):continue
        ll=[y for y in links if y["changeId"]==x["changeId"]]
        known_sources=sorted({y["sourceURL"] for y in ll})
        queue.append({"changeId":x["changeId"],"changeURI":changes[x["changeId"]]["changeURI"],"title":x["title"],"article":x["article"],"recordScope":x["scope"],"unresolvedQuestion":x["reasonLimit"] or "個別理由の確認範囲を再調査","knownSourceCount":len(known_sources),"knownSourceURLs":"|".join(known_sources),"candidateSearch":"https://kokkai.ndl.go.jp/","suggestedSearchTerms":x["topic"]+" "+x["article"],"searchCoverage":"既存理由出典のみ。追加検索未実施","reviewStatus":"open"})
    assert len(queue)==31;csvwrite(out/"followup.csv",queue)
    # Source observation from an actually new session, kept separate from V2 canonical ledger.
    ob=inputs["session222"];obs=ob["rows"];assert len(obs)==23 and len({x["billId"] for x in obs})==23 and not set(bills)&{x["billId"] for x in obs}
    assert sum(bool(x["published"]) for x in obs)==15
    sg=Graph();newrows=[]
    for x in obs:
        assert x["billId"].startswith("222-") and x["status"]=="成立" and x["houseResult"]==x["senateResult"]=="可決"
        assert all(urlsplit(x[k]).hostname=="www.shugiin.go.jp" for k in ("progressUrl","textIndexUrl"))
        node=relid("session222-",x["billId"]);graph_resource(sg,node,"SessionBillObservation",x["progressUrl"]);g=sg
        y={"observationURI":str(node),**{k:x[k] for k in ("billId","title","kind","number","published","lawNumber","houseResult","senateResult","amendmentObservation","progressUrl","textIndexUrl","progressSha256")},"observedAt":ob["observedAt"],"listingURL":ob["listing"]["url"],"status":"enacted-listed-promulgation-confirmed" if x["published"] else "enacted-listed-promulgation-not-recorded"}
        newrows.append(y)
        for k,v in y.items():
            if k!="observationURI" and v:put(g,node,k,URIRef(v) if k.endswith(("URL","Url")) else v)
    csvwrite(out/"session222.csv",newrows);nt(sg,out/"session222.nt")
    # Join official e-Gov law-revision identifiers; preserve distinct promulgation vs effective dates.
    revrows=[];rvgraph=Graph()
    for bill,law,act,published,records,api in [(CIVIL,"129AC0000000089","506AC0000000033","2024-05-24",inputs["sources"]["civilCodeRevisions"],inputs["sources"]["civilCodeApi"]["url"]),("222-衆法-2","402AC1000000049","508AC1000000081","2026-11-18",ob["revisionRecords"],ob["revisionApi"]["url"])]:
        assert all(x["amendment_law_id"]==act for x in records)
        target=URIRef(bills[bill]["billURI"]) if bill in bills else relid("session222-",bill)
        if bill in bills:assert bills[bill]["published"]==published
        for r in sorted(records,key=lambda x:x["amendment_enforcement_date"]):
            revision=r["law_revision_id"];d=r["amendment_enforcement_date"];assert revision==law+"_"+d.replace("-","")+"_"+act
            revURL="https://laws.e-gov.go.jp/law/"+law+"/"+revision.split("_",1)[1]
            node=relid("revision-",revision);graph_resource(rvgraph,node,"OfficialRevisionLink",api)
            y={"relationURI":str(node),"billId":bill,"billOrObservationURI":str(target),"amendingLawId":act,"affectedLawId":law,"promulgated":published,"enforcementDate":d,"lawRevisionId":revision,"revisionURL":revURL,"sourceAPI":api,"status":"official-revision-history-identity-confirmed"}
            revrows.append(y)
            for k,v in y.items():
                if k!="relationURI":put(rvgraph,node,k,URIRef(v) if k in ("billOrObservationURI","revisionURL","sourceAPI") else v)
    assert len(revrows)==4;csvwrite(out/"revision-bridge.csv",revrows);nt(rvgraph,out/"revision-bridge.nt")
    # Actual two-dataset join against creator's RDF, with separate scope and timing.
    exam=external if external is not None else download_exam(inputs["exam"])
    extlinks=Graph();expected_exam={x["record"]:x for x in data["exam-links.csv"]}
    for rec,x in expected_exam.items():
        u=URIRef(rec)
        for t in ref.triples((u,None,None)):
            if t[1] in (E.change,E.exam_item,E.tf_question,E.statement,E.exam_source,E.answer_source,E.provision,E.statutory_source):extlinks.add(t)
        assert (u,E.change,URIRef(x["change"])) in extlinks and (u,E.exam_item,URIRef(x["exam"])) in extlinks
    combined=main+extlinks
    for x in expected_exam.values():
        u=URIRef(x["exam"])
        for t in exam.triples((u,None,None)):
            if t[1] in (RDF.type,B.hasTFQuestion,B.issue):combined.add(t)
    # Join statement/TF identifiers and assert they exist in the original graph.
    query="""PREFIX e: <"""+str(E)+""">
PREFIX l: <"""+str(L)+""">
PREFIX b: <"""+str(B)+""">
PREFIX qti: <"""+str(Q)+""">
SELECT DISTINCT ?record ?change ?bill ?scope ?exam ?tf ?stmt ?officialQuestion WHERE {
 ?record e:change ?change; e:exam_item ?exam; e:tf_question ?tf; e:statement ?stmt; e:exam_source ?officialQuestion .
 ?change l:bill ?bill; l:public_scope ?scope .
 ?exam a qti:AssessmentItem; b:hasTFQuestion ?tf .
} ORDER BY ?record
"""
    (out/"exam-join.rq").write_text(query,encoding="utf-8")
    erows=[];eg=Graph()
    for row in combined.query(query):
        rec,ch,bill,scope,item,tf,stmt,official=map(str,row)
        assert any(exam.triples((URIRef(tf),None,None))) and any(exam.triples((URIRef(stmt),None,None)))
        tags=sorted(str(x) for x in exam.objects(URIRef(item),B.issue))
        # Topic metadata is evidence of external tagging, not a definitive legal mapping.
        tag_match=any("親権" in x for x in tags);year=int(re.search(r"SA_(\d{4})_",item)[1])
        assert year in (2015,2017) and ch==changes[CIVIL_CHANGE]["changeURI"] and year<2024
        stxt=" ".join(str(o) for s,p,o in exam.triples((URIRef(stmt),None,None)) if isinstance(o,Literal))
        statement_has_parental="親権" in stxt
        z={"record":rec,"changeURI":ch,"billURI":bill,"recordScope":scope,"examURI":item,"tfURI":tf,"statementURI":stmt,"examYear":year,"officialQuestionSource":official,"itemIssueURIs":"|".join(tags),"itemIssueMentionsParentalAuthority":str(tag_match).lower(),"statementLiteralMentionsParentalAuthority":str(statement_has_parental).lower(),"lawRevisionId":"129AC0000000089_20260401_506AC0000000033","mainEnforcementDate":"2026-04-01","relationStatus":"external-identities-verified-thematic-and-legal-review-required","examAnswerRegraded":"false"}
        erows.append(z);node=relid("exam-",rec);graph_resource(eg,node,"VerifiedExamIdentityBridge",inputs["exam"]["zip"])
        for k,v in z.items():
            if k!="record":put(eg,node,k,URIRef(v) if k.endswith("URI") or k=="officialQuestionSource" else v)
    assert len(erows)==2 and {x["examURI"] for x in erows}=={x["exam"] for x in expected_exam.values()}
    csvwrite(out/"exam-join.csv",erows);nt(eg,out/"exam-join.nt")
    # Graph-level machine-readable warning: reference projection is unqualified, not all confirmed.
    ref_counts=Counter(str(p) for _,p,_ in ref)
    csvwrite(out/"reference-predicates.csv",[{"predicate":p,"triples":n,"graphStatus":"unqualified-reference-projection","perTripleConfirmation":"not-asserted"} for p,n in sorted(ref_counts.items())])
    catalog={"@context":{"dct":"http://purl.org/dc/terms/","prov":"http://www.w3.org/ns/prov#","v":str(NS),"graphStatus":"v:graphStatus","perTripleConfirmation":"v:perTripleConfirmation","triples":"v:triples"},"@graph":[]}
    for file,graph,st in [("law-amendment-linked.ttl",main,"selected-main-not-causal-certification"),("reference-graph.nt",ref,"unqualified-reference-projection-not-for-fact-inference"),("research-v3/scope-links.nt",scopegraph,"source-specific-assessment-partial"),("research-v3/session222.nt",sg,"source-observation-not-canonical-ledger"),("research-v3/revision-bridge.nt",rvgraph,"official-revision-identity-not-article-effect"),("research-v3/exam-join.nt",eg,"verified-external-identity-candidate-thematic-relationship")]:
        catalog["@graph"].append({"@id":BASE+file,"@type":"dct:Dataset","graphStatus":st,"perTripleConfirmation":"not-asserted" if graph is ref else "see-record-qualification","triples":len(graph)})
    jwrite(out/"graph-catalog.jsonld",catalog);Graph().parse(out/"graph-catalog.jsonld",format="json-ld")
    counts={"reasonLinks":len(scope_rows),"sourceSpecificReviewedLinkRows":len(reviewed),"reviewedChangeSpeechPairs":len(known),"unreviewedLinkRows":len(scope_rows)-len(reviewed),"componentSourceCandidateRows":len(comp),"followupChanges":len(queue),"session222EnactedListed":len(obs),"session222PromulgationConfirmed":sum(bool(x["published"]) for x in obs),"session222NewAmendmentReasonClaims":0,"officialRevisionLinks":len(revrows),"examIdentityJoins":len(erows),"referencePredicates":len(ref_counts),"mainReferenceOverlap":len(set(main)&set(ref))}
    jwrite(out/"results.json",{"edition":VERSION,"baseV2ManifestSha256":V2,"counts":counts,"publicInputTablesAndGraphRebuildEqual":True,"scopeDistribution":dict(Counter(x["linkScope"] for x in scope_rows)),"inputDataSha256":{k:filehash(base/k) for k in data},"externalExamZipSha256":inputs["exam"]["zipSha256"],"externalExamTriplesParsedLocally":len(exam),"sessionScope":ob["scope"],"limitations":["No new legal causal certification","Selected 95 changes only","Source-level review covers only seven change-speech pairs; no inference for the rest","Exam identity join not a legal regrading; metadata conflict is flagged","New 222 ledger observations separate from base 256 canonical ledger","Developer-side reproducibility, no independent reuse or human peer review"]})
    # Landing page and practical reader-facing research studies.
    (out/"scope-study.html").write_text(page("研究1：一つの発言は何を説明するのか",'<p>変更レコード全体の分類と、資料単位の説明範囲を分離しました。既存の213理由リンクを全件機械可読化し、3つの国会発言を再取得して7つの変更×発言の組を個別に確認しました。資料別に判定した'+str(len(reviewed))+'リンク行以外は、未判定として残しています。原文の一致だけを因果関係の証明とは扱いません。</p><section><h2>反例：勤務状況の調査</h2><p>2025年5月14日の発言は採用案に調査を追加することを紹介しています。5月9日の別発言は、国民の理解と継続把握の必要性を説明します。変更全体が個別説明に分類されても、前者単独を採用理由とみなすことはできません。</p>'+table(["変更","変更全体","資料単位","判断の限界","根拠"],[[a(x["changeURI"],hum[x["changeId"]]["title"]),h(SCOPE[x["recordScope"]]),h(LABEL[x["linkScope"]]),h(x["assessment"]),a(x["reviewSource"],"会議録")] for x in reviewed])+'</section><section><h2>再利用</h2><p>'+a("scope-links.csv","213関係のCSV")+' / '+a("scope-links.nt","RDF")+' / '+a("scope-query.rq","SPARQL")+' / '+a("component-source-candidates.csv","構成要素の候補関係")+'</p><p class="note">未判定は「理由なし」ではありません。資料を共有していることは独立した理由の数を表しません。既存95変更全体の分類を一律に書き換えていません。</p></section>'),encoding="utf-8")
    (out/"session-study.html").write_text(page("研究2：第222回国会の観測と法令改正版",'<p>第222回国会提出の議案に限り、衆議院公式一覧の成立表示と個別審議経過を照合しました。23件のうち15件には公布年月日と法律番号があり、8件は観測時点で欄が未記入でした。第222回国会で成立した他会期提出法案を網羅した台帳ではありません。</p><p class="note">旧256成立法案とは別の新規観測データです。採択修正・理由の確認なしに変更や理由を追加していません。すべての対象で両院の表示が可決でしたが、全文の不変更を保証するものではありません。</p><section><h2>観測した法案</h2>'+table(["法案","件名","公布日","法律番号","審議経過"],[[h(x["billId"]),h(x["title"]),h(x["published"] or "未記入"),h(x["lawNumber"] or "—"),a(x["progressUrl"],"公式情報")] for x in newrows])+'</section><section><h2>公布と施行は同じか</h2><p>第222回衆法2号について、公式審議経過の公布日と、e-Govの改正履歴APIの二つの改正版IDを接続しました。既存の民法改正法についても二つの版を確認しています。改正版IDは個別条項の施行日を一律に保証しません。</p>'+table(["法案","公布","改正版の施行日","e-Gov識別子"],[[h(x["billId"]),h(x["promulgated"]),h(x["enforcementDate"]),a(x["revisionURL"],x["lawRevisionId"])] for x in revrows])+'<p>'+a("session222.csv","観測CSV")+' / '+a("session222.nt","RDF")+' / '+a("revision-bridge.csv","改正版対応表")+' / '+a("revision-bridge.nt","RDF")+' / '+a("inputs.json","出典と観測時点・取得ハッシュ")+'</p></section>'),encoding="utf-8")
    (out/"exam-study.html").write_text(page("研究3：司法試験LODと立法資料を横断する",'<p>司法試験問題LOD（西野文人・佐藤健、2026-03-13版）の原配布RDFを匿名取得し、94,840トリプルを標準ライブラリで解析。LawLODの主グラフ・参照候補から設問、正誤小問、ステートメント、変更、一次資料を結ぶクエリを実行しました。2件の候補で識別子の存在と設問・小問の接続を確認しました。</p><p class="note">学習上の関連候補であり、法律の適用や出題時の正答を変えるとの断定ではありません。設問全体の外部論点タグと個別選択肢の主題は異なる場合があります。2017年問32の外部論点タグに親権が含まれないことを記録し、個別問題・原典による追加確認を要します。</p><section><h2>結果</h2>'+table(["出題年・設問","小問","外部論点タグの親権語","個別ステートメントの親権語","国会変更"],[[a(x["officialQuestionSource"],str(x["examYear"])+"年・公式出題資料"),h(x["tfURI"].rsplit("_",1)[-1]),h(x["itemIssueMentionsParentalAuthority"]),h(x["statementLiteralMentionsParentalAuthority"]),a(x["changeURI"],"周知規定の追加")] for x in erows])+'<p>2015年・2017年の出題時と2024年の改正、2026年4月1日の主要施行を区別してください。学習教材に利用する際は'+a("https://www.moj.go.jp/MINJI/minji07_00357.html","法務省の改正法説明")+'と'+a("https://www.moj.go.jp/MINJI/minji07_00348.html","公布・附則の施行条件")+'を確認してください。附則第18条の周知規定の施行は公布日です。民法の改正版とは役割が異なります。</p><p>'+a("exam-join.csv","横断クエリ結果")+' / '+a("exam-join.nt","独自対応RDF")+' / '+a("exam-join.rq","クエリ")+' / '+a(inputs["exam"]["creatorPage"],"外部作品")+' / '+a(inputs["exam"]["folder"],"原データ")+'</p><p>元の設問本文・正答・外部RDF全体は再配布しません。外部作品のVoIDにCC BY 4.0の表示を確認。外部URIの存在確認と個別URIのWeb配信は別です。</p></section>'),encoding="utf-8")
    landing='<p>95変更を収録する既存主グラフを維持したまま、公開データと一次資料・外部LODの実データを使う研究拡張です。</p><div class="grid">'+''.join('<section><div class="stat">'+str(n)+'</div>'+h(label)+'</section>' for n,label in [(213,"資料単位の理由リンク"),(7,"新規の変更×発言確認"),(23,"第222回提出の成立観測"),(2,"外部LOD識別子の横断結合")])+'</div><section><h2>何が新しく分かったか</h2><ol><li>'+a("scope-study.html","変更全体の分類と資料単位の説明範囲")+'：同じ発言へのリンクがあっても個別理由の証明にはなりません。</li><li>'+a("session-study.html","新規会期の観測とe-Gov改正版の接続")+'：成立表示・公布・施行を区別します。</li><li>'+a("exam-study.html","司法試験問題LODとの実データ結合")+'：設問・小問IDを確認し、主題タグの限界を示します。</li></ol></section><section><h2>自分で利用する</h2><p>'+a("QUICKSTART.md","CSV・RDF・Pythonの最短手順")+' ／ '+a("DATA_DICTIONARY.md","データ辞書・関係の意味")+' ／ '+a("METHODOLOGY.md","分類・選定・既存サービスとの違い")+' ／ '+a("followup.csv","31件の追加調査リスト")+' ／ '+a("graph-catalog.jsonld","機械可読グラフ区分")+' ／ '+a("reference-predicates.csv","参照グラフの述語別一覧")+' ／ '+a("results.json","実測集計と入力ハッシュ")+'</p><p class="note">作者側の再利用・照合結果。第三者の利用や独立査読を実績として主張しません。</p></section><section><h2>訂正・研究参加</h2><p>'+a("https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/new","利用結果・誤りを報告する")+'。調べた問い、版、対象変更ID、一次資料、結果を記載してください。個人情報は投稿しないでください。</p></section>'
    (out/"index.html").write_text(page("研究・再利用：立法過程LOD",landing),encoding="utf-8")
    return counts
def finish(base,out,inputs_path,source_dir):
    # Preserve base V2 bytes except for the explicit discoverability/edition overlay.
    m=baseverify(base);assert m["edition"]=="R6.11-public-projection-2"
    assert not out.exists();shutil.copytree(base,out,ignore=shutil.ignore_patterns("LawLOD_PUBLIC.zip","__pycache__"))
    ext=out/"research-v3";inputs=json.loads(inputs_path.read_bytes());counts=generate(base,ext,inputs)
    for n in ("build_v3.py","inputs.json","QUICKSTART.md","DATA_DICTIONARY.md","METHODOLOGY.md","CITATION.md","collect_222.py","source_scope_probe.py"):
        shutil.copyfile(source_dir/n,ext/n)
    # New links are in ordinary entry points, not a separate evaluator-only supplement.
    insert='<section><h2>新しい研究成果と外部データ連携</h2><p>資料単位の理由判定、新規第222回国会の観測、e-Gov改正版、司法試験LODとの実データ結合を公開しました。</p><p><strong><a href="research-v3/index.html">研究成果・外部連携・再利用手順を見る</a></strong></p></section>'
    for n in ("index.html","data.html","quality.html"):
        p=out/n;s=p.read_text();assert s.count("</main>")==1
        if n=="index.html":
            anchor='<section><h2>理由の説明範囲</h2>';assert anchor in s;s=s.replace(anchor,insert+anchor,1)
        else:s=s.replace("</main>",insert+"</main>")
        p.write_text(s,encoding="utf-8")
    p=out/"README.md";p.write_text(p.read_text().replace("R6.11-public-projection-2 /","R6.11-public-projection-3 /")+"\n研究拡張：research-v3/index.html。旧主グラフ・CSV・識別子は不変。新規観測と資料単位判定は別グラフ。旧版・引用は research-v3/CITATION.md。\n",encoding="utf-8")
    p=out/"api/v1/catalog.json";cat=json.loads(p.read_bytes());cat.update(edition=VERSION,researchExtension="research-v3/index.html",graphCatalog="research-v3/graph-catalog.jsonld",extensionCounts=counts);jwrite(p,cat)
    changed={n for n,v in m["files"].items() if filehash(out/n)!=v["sha256"]}
    assert changed=={"index.html","data.html","quality.html","README.md","api/v1/catalog.json"},changed
    manifest={"baseUrl":BASE,"edition":VERSION,"counts":m["counts"],"extensionCounts":counts,"previousManifestSha256":V2,"files":{p.relative_to(out).as_posix():{"bytes":p.stat().st_size,"sha256":filehash(p)} for p in sorted(out.rglob("*")) if p.is_file() and p.name!="publication-manifest.json"}}
    jwrite(out/"publication-manifest.json",manifest)
    target=out/"LawLOD_PUBLIC.zip"
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in sorted(set(manifest["files"])|{"publication-manifest.json"}):
            info=zipfile.ZipInfo(n,(2026,12,14,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,(out/n).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None and set(z.namelist())==set(manifest["files"])|{"publication-manifest.json"}
        assert all(sha(z.read(n))==v["sha256"] for n,v in manifest["files"].items())
    baseverify(out)
    result={"edition":VERSION,"manifestSha256":filehash(out/"publication-manifest.json"),"zipSha256":filehash(target),"zipBytes":target.stat().st_size,"payloadFiles":len(manifest["files"]),"changedPriorFiles":sorted(changed),"allOtherV2FilesPreserved":True,"extension":counts}
    print("V3_RESULT "+json.dumps(result,ensure_ascii=False,separators=(",",":")),flush=True)
    return result
def cli():
    p=argparse.ArgumentParser();p.add_argument("base",type=Path);p.add_argument("out",type=Path);p.add_argument("--inputs",type=Path,default=Path(__file__).with_name("inputs.json"));p.add_argument("--research-only",action="store_true");a=p.parse_args()
    if a.research_only:print(json.dumps(generate(a.base,a.out,json.loads(a.inputs.read_bytes())),ensure_ascii=False))
    else:finish(a.base,a.out,a.inputs,Path(__file__).parent)
if __name__=="__main__":cli()
