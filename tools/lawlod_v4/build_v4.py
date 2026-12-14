#!/usr/bin/env python3
"""Deterministic research V4 from public V3 + allowlisted author review metadata.
Archived excerpt triage is not full-source review. No quote or private archive required.
"""
import argparse,csv,hashlib,html,json,re,shutil,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlsplit,quote
from rdflib import Graph,URIRef,Literal,Namespace,RDF,DCTERMS
BASE="https://ryonakajima421.github.io/lawlod/"
V3="413a582dedec9ff25d9b36f7ee79572a1d45490db48a132229d8466a9de216d1"
V3ZIP="25ddaf9dae508840ad4774e6dfeabfd5dde31bbe76b18762b710ad7323fb10ca"
EDITION="R6.11-public-projection-4"
INPUT_SHA="3d6c931bfc475d30a3e30456c20301d99df39b6cfdfa46b68c12806feb610da1"
NS=Namespace(BASE+"research-v4/index.html#")
CODE={
"I":("個別説明候補","保存抜粋と既存の出典注記から、特定変更の理由に対応する説明があると整理。発言全文・全構成要素・因果は別途確認。"),
"P":("部分的な説明","一部の構成要素、目的、時期などを説明する候補。他の条件・数値・期限等への一般化はしない。"),
"G":("一体的な説明候補","複数の措置や修正案全体の目的を説明する候補。各選択の独立理由ではない。"),
"B":("関連背景","関連政策・審議の背景。対象変更の採択理由を直接確定しない。"),
"C":("内容・実施説明","規定内容、政府の運用方針、影響、解釈など。追加理由とは区別。"),
"V":("案・手続・合意の確認","採用版、議決、協議、法案要旨等の所在や経緯。独立した個別理由と扱わない。"),
"O":("別案・別立場","撤回前の案、別法案、政府原案等に関する発言。採用案の理由へ自動継承しない。"),
"R":("成立後の回顧説明","提案者が後日、当時の提案理由を説明した候補。同時期の発言とは区別。"),
"L":("成立後の制度説明","成立後の行政解説・後年の実施説明。採択時の理由としない。"),
"K":("関連法令・比較資料","別法令との比較、制度上の接続。立法者の参照・因果を確定しない。"),
"U":("判定に不足","保存抜粋がない、または対応範囲が不十分。資料単位の説明を未確定として残す。"),
"X":("取得制約","過去の直接取得未確認。Web表示と生レスポンス取得は区別。")
}
SCOPE={"individual":"個別説明","package-explicit":"一体的説明","context":"背景","unconfirmed":"未確認"}
CSS="body{margin:0;background:#f4f7f8;color:#183241;font:16px/1.75 system-ui,sans-serif}main,nav{max-width:1060px;margin:auto;padding:18px 20px}nav{display:flex;gap:13px;flex-wrap:wrap}h1{font-size:clamp(1.6rem,4vw,2.6rem);line-height:1.4}section{background:#fff;border:1px solid #ccd7dc;border-radius:9px;padding:16px 18px;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:.92rem}td,th{border:1px solid #c7d5db;padding:.6em;vertical-align:top;text-align:left;overflow-wrap:anywhere}th{background:#edf3f5}a{color:#045c76;overflow-wrap:anywhere}a:focus-visible,summary:focus-visible{outline:3px solid #ad6000}.scroll{overflow-x:auto}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:10px}.stat{font-size:1.8rem;font-weight:700}.note{border-left:4px solid #587d8b;padding-left:12px}code,pre{white-space:pre-wrap;overflow-wrap:anywhere}li{margin:.4em 0}details{margin:.65em 0}"
def sha(b):return hashlib.sha256(b).hexdigest()
def jwrite(p,x):p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
def rows(p):
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))
def csvwrite(p,rr):
    assert rr
    with p.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator="\n");w.writeheader();w.writerows(rr)
def h(v):return html.escape(str(v),quote=True)
def a(u,l):return '<a rel="noreferrer" href="'+h(u)+'">'+h(l)+'</a>'
def table(head,rr):return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+h(x)+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+x+'</td>' for x in row)+'</tr>' for row in rr)+'</tbody></table></div>'
def page(title,body):
    return '<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>'+h(title)+'</title><style>'+CSS+'</style></head><body><nav>'+a("../index.html","LawLODトップ")+" "+a("index.html","研究V4")+" "+a("../research-v3/index.html","研究V3")+" "+a("../data.html","データ")+" "+a("../quality.html","品質")+'</nav><main><h1>'+h(title)+'</h1>'+body+'</main></body></html>\n'
def put(p,s):p.write_text(s,encoding="utf-8")
def nt(g,p):
    put(p,"".join(sorted(" ".join(x.n3() for x in t)+" .\n" for t in g)))
    assert set(Graph().parse(p,format="nt"))==set(g)
def uri(kind,*vals):return NS[kind+"-"+sha("\0".join(vals).encode())[:32]]
def triple(g,s,p,v):
    g.add((s,NS[p],v if isinstance(v,URIRef) else Literal(v)))
def verify(base):
    raw=(base/"publication-manifest.json").read_bytes();m=json.loads(raw)
    assert m["baseUrl"]==BASE and m["edition"] in ("R6.11-public-projection-3",EDITION)
    if m["edition"]=="R6.11-public-projection-3":assert sha(raw)==V3
    assert m["counts"]["changes"]==95 and m["counts"]["bills"]==256
    for n,v in m["files"].items():
        p=base/n;assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(base.resolve()) and p.stat().st_size==v["bytes"] and sha(p.read_bytes())==v["sha256"],n
    return m
def generate(base,out,inputs,obs):
    m=verify(base);assert not out.exists();out.mkdir(parents=True)
    assert inputs["sourceDataSha256"]=="9a0b98a78a782c3e2f839ef7f2c45a5ef692cb14ec35dac72e77d0888ba9710b"
    hu={x["changeId"]:x for x in rows(base/"readable-changes.csv")};ch={x["changeId"]:x for x in rows(base/"changes.csv")};bi={x["billId"]:x for x in rows(base/"bills.csv")}
    li={(x["changeId"],x["sourceId"]):x for x in rows(base/"links.csv") if x["role"]=="reason"}
    src={x["sourceId"]:x for x in rows(base/"reason-sources.csv")}
    v3={(x["changeId"],x["sourceId"]):x for x in rows(base/"research-v3/scope-links.csv")}
    assert len(li)==len(v3)==len(inputs["reasonLinks"])==213 and set(li)==set(v3)
    assert len(hu)==len(ch)==95 and len(bi)==256 and len(src)==182
    assert set(li)=={(x["changeId"],x["sourceId"]) for x in inputs["reasonLinks"]}
    g=Graph();outrows=[]
    for p in inputs["reasonLinks"]:
        c,s=p["changeId"],p["sourceId"];l=li[c,s];q=v3[c,s];k=p["reviewCode"]
        assert k in CODE and p["reviewBasis"] in ("archived-excerpt-and-record-context","prior-metadata-and-notes-only")
        assert p["archivedExcerptAvailable"] or k not in "IPGR"
        u=uri("triage",c,s);g.add((u,RDF.type,NS.ArchivedRelationTriage))
        row={"reviewURI":str(u),"changeId":c,"changeURI":l["changeURI"],"sourceId":s,"sourceURI":l["sourceURI"],"sourceURL":l["sourceURL"],"recordScope":hu[c]["scope"],"sourceGroup":src[s]["groupKey"],"historicalSourceStatus":src[s]["status"],"archivedExcerptAvailable":str(p["archivedExcerptAvailable"]).lower(),"priorRelationNoteAvailable":str(p["priorRelationNoteAvailable"]).lower(),"reviewBasis":p["reviewBasis"],"archivedSupportCode":k,"archivedSupportLabel":CODE[k][0],"interpretationLimit":CODE[k][1],"v3FullSourceAssessment":q["linkScope"],"v3ReviewSource":q["reviewSource"],"causalCertification":"not-certified"}
        for key,val in row.items():
            if key=="reviewURI" or not val:continue
            triple(g,u,key,URIRef(val) if key.endswith(("URI","URL")) or key=="v3ReviewSource" else val)
        outrows.append(row)
    assert len(outrows)==213
    csvwrite(out/"reason-link-triage.csv",outrows);nt(g,out/"reason-link-triage.nt")
    # Author review categories, not findings from all original full speeches.
    cross=Counter((x["recordScope"],x["archivedSupportCode"]) for x in outrows)
    csvwrite(out/"scope-crosstab.csv",[{"recordScope":s,"archivedSupportCode":k,"linkRows":n} for (s,k),n in sorted(cross.items())])
    q="PREFIX v: <"+str(NS)+">\nSELECT ?scope ?code (COUNT(?r) AS ?n) WHERE { ?r a v:ArchivedRelationTriage; v:recordScope ?scope; v:archivedSupportCode ?code . } GROUP BY ?scope ?code ORDER BY ?scope ?code\n"
    put(out/"scope-crosstab.rq",q);assert {(str(a),str(b)):int(c) for a,b,c in g.query(q)}==dict(cross)
    group_codes=defaultdict(set);group_changes=defaultdict(set)
    for r in outrows:group_codes[r["sourceGroup"]].add(r["archivedSupportCode"]);group_changes[r["sourceGroup"]].add(r["changeId"])
    mixed=[{"sourceGroup":k,"distinctChanges":len(group_changes[k]),"codes":"|".join(sorted(v)),"changeIds":"|".join(sorted(group_changes[k]))} for k,v in sorted(group_codes.items()) if len(group_changes[k])>1 and len(v)>1]
    assert mixed
    csvwrite(out/"mixed-role-source-groups.csv",mixed)
    # All recorded selection operations, not a freshly established complete denominator.
    selection=inputs["selection"];assert {x["changeId"] for x in selection}==set(ch) and len(selection)==95
    csvwrite(out/"selection.csv",selection)
    og=Graph();ops=[];bybill=defaultdict(list);selop=defaultdict(list);pairs=set()
    for x in inputs["operations"]:
        assert x["billId"] in bi and set(x["selectedRecordIds"]+x["relatedRecordIds"])<=set(ch)
        assert all(ch[c]["billId"]==x["billId"] for c in x["selectedRecordIds"])
        assert len(x["sourceUrls"])==3 and all(urlsplit(u).hostname in ("www.shugiin.go.jp","www.sangiin.go.jp","shugiin.go.jp","laws.e-gov.go.jp") and urlsplit(u).scheme=="https" for u in x["sourceUrls"])
        u=uri("operation",x["operationId"]);og.add((u,RDF.type,NS.RecordedAmendmentOperation))
        y={"operationURI":str(u),"operationId":x["operationId"],"billId":x["billId"],"classification":x["resolvedClassification"],"disposition":x["disposition"],"selectedRecordIds":"|".join(x["selectedRecordIds"]),"relatedRecordIds":"|".join(x["relatedRecordIds"]),"verificationScope":x["verificationScope"],"sourceOriginal":x["sourceUrls"][0],"sourceAdopted":x["sourceUrls"][1],"sourceFinal":x["sourceUrls"][2],"originalRawSha256":x["originalRawSha256"],"amendmentRawSha256":x["amendmentRawSha256"],"finalRawSha256":x["finalRawSha256"],"completeLegalEnumeration":"not-certified"}
        ops.append(y);bybill[x["billId"]].append(y)
        for k,val in y.items():
            if k not in ("operationURI","selectedRecordIds","relatedRecordIds") and val:triple(og,u,k,URIRef(val) if k in ("sourceOriginal","sourceAdopted","sourceFinal") else val)
        for c in x["selectedRecordIds"]:
            triple(og,u,"representsChange",URIRef(ch[c]["changeURI"]));pairs.add((str(u),ch[c]["changeURI"]));selop[c].append(x["operationId"])
        for c in x["relatedRecordIds"]:triple(og,u,"relatedChange",URIRef(ch[c]["changeURI"]))
    assert len(ops)==280 and len(bybill)==28 and set(selop)==set(ch)
    assert {(str(s),str(o)) for s,_,o in og.triples((None,NS.representsChange,None))}==pairs
    csvwrite(out/"operation-map.csv",ops);nt(og,out/"operation-map.nt")
    oq="PREFIX v: <"+str(NS)+">\nSELECT ?change (COUNT(DISTINCT ?op) AS ?operations) WHERE { ?op a v:RecordedAmendmentOperation; v:representsChange ?change . } GROUP BY ?change ORDER BY DESC(?operations) ?change\n"
    put(out/"operation-count.rq",oq)
    assert {str(c):int(n) for c,n in og.query(oq)}=={ch[c]["changeURI"]:len(set(op)) for c,op in selop.items()}
    billstats=[]
    for b,ll in sorted(bybill.items()):
        cc=set().union(*(set(x["selectedRecordIds"].split("|"))-{""} for x in ll))
        billstats.append({"billId":b,"billURI":bi[b]["billURI"],"recordedOperations":len(ll),"distinctSelectedChanges":len(cc),"mappedOperations":sum(bool(x["selectedRecordIds"]) for x in ll),"formalExcluded":sum(x["disposition"]=="exclude-formal-as-separate-change" for x in ll),"rawHashTriplesPresent":sum(all(x[k] for k in ("originalRawSha256","amendmentRawSha256","finalRawSha256")) for x in ll),"fullEnumerationCertified":"false"})
    csvwrite(out/"operation-by-bill.csv",billstats)
    # Follow-up list enriched with a reproducible source-route triage.
    ff=[];oldfollow=rows(base/"research-v3/followup.csv")
    for x in oldfollow:
        rr=[r for r in outrows if r["changeId"]==x["changeId"]]
        y={**x,"archivedReviewCodes":"|".join(sorted({r["archivedSupportCode"] for r in rr})),"sourceGroups":"|".join(sorted({r["sourceGroup"] for r in rr})),"directOriginalSourceReviewOutstanding":"true","nextReview":"採択修正の対象条項と出典発言の全文を比較し、個別の理由・期限・他案との区別を確認。情報がない場合は未確認を維持。"}
        if not rr:y["nextReview"]="採択修正の施行期日等について提出者による説明を会議録で追加検索。理由不存在とは扱わない。"
        ff.append(y)
    assert len(ff)==31;csvwrite(out/"followup-enriched.csv",ff)
    # New effective versions, verified actual affected-law text at three identities.
    rv=obs["versionProbe"]["observations"];vrows=[x for x in rv if x["status"]=="retrieved-identity-confirmed"]
    assert len(vrows)==3 and len({x["article15Sha256"] for x in vrows})==3
    vg=Graph();vr=[]
    for x in vrows:
        rid=x["lawRevisionId"];date=rid.split("_")[1];enforcement=date[:4]+"-"+date[4:6]+"-"+date[6:]
        u=uri("article-version",rid,"15");vg.add((u,RDF.type,NS.ObservedArticleVersion))
        z={"versionURI":str(u),"billObservationId":"222-衆法-2","affectedLawId":"402AC1000000049","article":"15","lawRevisionId":rid,"enforcementDate":enforcement,"amendingLawId":rid.rsplit("_",1)[1],"articleNormalizedSha256":x["article15Sha256"],"normalizedChars":x["article15Chars"],"apiURL":x["apiURL"],"responseSha256":x["sourceSha256"],"scope":"version-text-identity-not-adopted-amendment-reason"}
        vr.append(z)
        for k,val in z.items():
            if k!="versionURI":triple(vg,u,k,URIRef(val) if k=="apiURL" else val)
    vr.sort(key=lambda x:x["enforcementDate"]);csvwrite(out/"article-versions.csv",vr);nt(vg,out/"article-versions.nt")
    # The 222 bill was enacted with both chambers marked approved, not amended.
    # This demonstrates a genuine new law-version update, not a new change-reason assertion.
    hist=inputs["historicalReplayDiagnostics"];assert len(hist)==11
    jwrite(out/"historical-replay-diagnostics.json",hist)
    jwrite(out/"official-observations.json",obs)
    count={"linksTriaged":len(outrows),"storedExcerptAvailableLinks":sum(r["archivedExcerptAvailable"]=="true" for r in outrows),"linksWithoutStoredExcerpt":sum(r["archivedExcerptAvailable"]=="false" for r in outrows),"v3FullSourceReviewedLinks":sum(r["v3FullSourceAssessment"]!="not-reviewed-at-link-level" for r in outrows),"v3FullSourceReviewOutstanding":sum(r["v3FullSourceAssessment"]=="not-reviewed-at-link-level" for r in outrows),"mixedRoleSharedGroups":len(mixed),"sourceGroups":len(group_codes),"operations":len(ops),"operationBills":len(bybill),"selectedChangesMapped":len(selop),"operationsWithAllThreeRawHashes":sum(all(x[k] for k in ("originalRawSha256","amendmentRawSha256","finalRawSha256")) for x in ops),"operationToSelectedChangeEdges":len(pairs),"multiChangeOperations":sum(len(x["selectedRecordIds"].split("|"))>1 for x in ops),"changesWithMultipleOperations":sum(len(x)>1 for x in selop.values()),"followupChanges":len(ff),"observedArticleVersions":len(vr),"historicalFullReplayExact":9,"historicalFullReplayUnresolved":2,"newAdoptedReasonClaims":0}
    result={"edition":EDITION,"baseManifestSha256":V3,"counts":count,"triageDistribution":dict(Counter(r["archivedSupportCode"] for r in outrows)),"operationClassification":dict(Counter(x["classification"] for x in ops)),"operationDisposition":dict(Counter(x["disposition"] for x in ops)),"limits":["Retrospective author-side excerpt and metadata triage; no full speech re-adjudication for 204 links.","Recorded operation mapping not independent exhaustive enumeration or legal certification.","Three actual e-Gov versions checked; article-level change fingerprint, not assessment of adoption motives.","Historical replay 9/11 remains; two unresolved, alternate PDFs located.","No third-party reuse or human review claimed."]}
    jwrite(out/"results.json",result)
    cat={"@context":{"v":str(NS),"dct":"http://purl.org/dc/terms/"},"@graph":[{"@id":BASE+"research-v4/"+name,"@type":"dct:Dataset","v:scope":s,"v:triples":len(gg)} for name,s,gg in [("reason-link-triage.nt","archived-excerpt-triage-not-causal-certification",g),("operation-map.nt","historical-recorded-operations-not-complete-enumeration",og),("article-versions.nt","official-law-version-fingerprint-not-adopted-reason",vg)]]}
    jwrite(out/"graph-catalog.jsonld",cat);Graph().parse(out/"graph-catalog.jsonld",format="json-ld")
    # Reader-facing tables: the ordinary site, not hidden evaluation material.
    stats='<div class="grid">'+''.join('<section><div class="stat">'+str(count[k])+'</div>'+h(label)+'</section>' for k,label in [("linksTriaged","保存根拠の関係整理"),("operations","既存修正操作"),("selectedChangesMapped","対応する主要変更"),("observedArticleVersions","実取得の改正版")])+'</div>'
    body='<p>立法理由を読む際、資料の同一性、説明対象、採択版、収録単位を区別するための研究データです。既存の95変更・256法案は変更せず、根拠の読み方と選定の追跡性を拡張します。</p>'+stats+'<section><h2>何を調べられるか</h2><ul><li>'+a("source-study.html","理由リンクの役割を比較する")+'：保存抜粋の見直しと出典の範囲。</li><li>'+a("operation-study.html","採択修正の操作と主要変更の対応を調べる")+'：280操作、95変更、28法案の対応。</li><li>'+a("version-study.html","改正前・公布日・将来の法令版を追う")+'：実際に取得したe-Gov本文。</li><li>'+a("replay-study.html","全文再構成の確認範囲・未解決差異")+'：同じ条件で追試するための資料。</li></ul></section><section><h2>自分で利用する</h2><p>'+a("QUICKSTART.md","再利用手順")+' ／ '+a("METHOD.md","研究方法と限界")+' ／ '+a("DATA_DICTIONARY.md","データ辞書")+' ／ '+a("CITATION.md","引用・版管理")+' ／ '+a("followup-enriched.csv","追加調査リスト")+' ／ '+a("results.json","集計")+' ／ '+a("graph-catalog.jsonld","機械可読グラフ区分")+'</p><p class="note">全213リンクを保存済み抜粋・注記によって整理したのであり、204リンクの新規全文査読を完了したとはしません。独立した第三者による利用・査読は未確認です。</p></section><section><h2>研究参加・訂正</h2><p>'+a("https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/new?template=lawlod-feedback.md","データを使った結果や反例を報告")+'。肯定的な評価に限らず、資料の読み違い・分類の反例・再現の不具合を歓迎します。個人情報は投稿しないでください。</p></section>'
    put(out/"index.html",page("研究と再利用 V4：根拠・選定・法令版",body))
    dist=table(["保存根拠整理","リンク行数","解釈限界"],[[h(CODE[k][0]),str(n),h(CODE[k][1])] for k,n in sorted(result["triageDistribution"].items())])
    sc=table(["変更","全体分類","保存根拠の整理","資料の所在","V3の全文確認"],[[a(x["changeURI"],hu[x["changeId"]]["title"]),h(SCOPE[x["recordScope"]]),h(x["archivedSupportLabel"]),a(x["sourceURL"],x["sourceId"]),h(x["v3FullSourceAssessment"])] for x in outrows])
    put(out/"source-study.html",page("研究4：理由リンクの役割を区別する",'<p>元データに保存されていた抜粋と出典注記を読み直し、213リンク行を資料の役割に応じて整理しました。抜粋がない行は記録・注記に基づく限定的な整理とし、全文を読んだことにしていません。</p><p>同じ発言・資料グループが複数の変更に関係し、保存根拠整理のコードが混在するグループは'+str(len(mixed))+'件です。同じ資料のリンク数を独立した理由の数とみなすことはできません。</p><section><h2>分類結果</h2>'+dist+'<p>'+a("reason-link-triage.csv","全213行CSV")+' ／ '+a("reason-link-triage.nt","RDF")+' ／ '+a("scope-crosstab.rq","集計SPARQL")+' ／ '+a("scope-crosstab.csv","クロス集計")+' ／ '+a("mixed-role-source-groups.csv","異なる役割を含む共有グループ")+'</p></section><section><h2>例：採択案と撤回案</h2><p>公益通報者保護法の見直し期間について、撤回された案の提案理由、政府原案側の意見、最終共同案の内容を区別しています。政治資金規正法の修正でも、旧案の説明を最終案へ自動的に引き継ぎません。</p><p class="note">保存抜粋は原文を再配布せず、個別資料のURLから確認できます。抜粋に含まれない理由が原資料に存在しないとの意味ではありません。</p></section><section><h2>全理由リンク</h2>'+sc+'</section>'))
    billtable=table(["法案","記録操作","対応主要変更","別レコードとして除外","三原本ハッシュあり"],[[a(x["billURI"],x["billId"]),h(x["recordedOperations"]),h(x["distinctSelectedChanges"]),h(x["formalExcluded"]),h(x["rawHashTriplesPresent"])] for x in billstats])
    operationtable=table(["操作ID","区分","扱い","対応する変更","一次資料"],[[h(x["operationId"]),h(x["classification"]),h(x["disposition"]),(" ／ ".join(a(ch[c]["changeURI"],hu[c]["title"]) for c in x["selectedRecordIds"].split("|") if c) or "別レコードなし"),a(x["sourceOriginal"],"原案")+" ／ "+a(x["sourceAdopted"],"修正")+" ／ "+a(x["sourceFinal"],"公布")] for x in ops])
    put(out/"operation-study.html",page("研究5：主要変更の選定を追跡する",'<p>28法案について既存の280修正操作対応表を原文なしで公開しました。記録された操作の数と主要変更レコード数は異なります。形式修正を分離し、複数操作を一変更にまとめる場合と一操作を複数変更に分ける場合を明示します。</p><p>複数の主要変更に対応する操作は'+str(count["multiChangeOperations"])+'件、複数操作に対応する主要変更は'+str(count["changesWithMultipleOperations"])+'件です。原案・採択修正案・公布法の3原本ハッシュが記録されている操作は'+str(count["operationsWithAllThreeRawHashes"])+'件です。残りの操作の原本ハッシュを確認したとは扱いません。</p><section><h2>例：第211回国会の理解増進法案</h2><p>記録した10操作を6主要変更に対応付けています。用語変更の連動操作と学校関係の操作はまとめ、新設規定の一部は異なる法的効果に分けています。全文の再構成確認と修正操作の分類を区別します。</p><p>'+a("selection.csv","95件の選定メタデータ")+' ／ '+a("operation-map.csv","全280操作対応表")+' ／ '+a("operation-map.nt","RDF")+' ／ '+a("operation-count.rq","変更ごとの操作数を得るSPARQL")+' ／ '+a("operation-by-bill.csv","法案別集計")+'</p></section><section><h2>法案別の確認範囲</h2>'+billtable+'<p class="note">対応表は既存調査で記録した操作群であり、法的意味の完全な判定や全操作の独立した再列挙を保証しません。網羅率を主張しません。</p></section><section><h2>操作別対応</h2>'+operationtable+'</section>'))
    put(out/"version-study.html",page("研究6：新規会期の法令版を実データで比較する",'<p>第222回衆法2号の成立・公布日を確認したうえで、e-Gov法令APIから被改正法（国会議員の秘書の給与等に関する法律）の改正前、2026年11月18日施行版、2027年4月1日施行予定版を取得しました。第15条の正規化本文のハッシュと長さは3版すべて異なり、時点の異なる法令を同一視できないことを再現できます。</p><p class="note">議案一覧・両院の可決表示に基づく新規観測で、採択修正の理由を作ったものではありません。衆議院の公布法本文URLと改正法単体のe-Gov APIは取得未確認のため、旧256台帳への確定追加は保留しています。</p><section><h2>取得した3版</h2>'+table(["改正版施行日","改正版ID","第15条の文字数","API"],[[h(x["enforcementDate"]),h(x["lawRevisionId"]),h(x["normalizedChars"]),a(x["apiURL"],"公式API")] for x in vr])+'<p>'+a("article-versions.csv","版比較CSV")+' ／ '+a("article-versions.nt","RDF")+' ／ '+a("official-observations.json","取得記録")+' ／ '+a("../research-v3/session-study.html","第222回国会の観測")+'</p></section>'))
    pdf=[x for x in rv if x.get("role","").endswith("adopted-pdf")]
    put(out/"replay-study.html",page("全文再構成の確認範囲と未解決の差異",'<p>従来の11法案の再構成で9法案が一致（うち1件は表の読み順を補正した一致）、2法案に差異が残りました。今回新たな全文一致を認定していません。</p><section><h2>2法案の差異</h2><p>第217回閣法1号：税表の注記に関する21文字の差異。旧診断では当該差異を除く部分の一致を確認。第218回衆法1号：表・参照関係と制御文字に関する差異。旧診断で収録13変更の公布法側抜粋は双方に存在し、差異と重複しないことを確認しました。これは全文一致や欠落の不存在の証明ではありません。</p><p>衆議院法制局の可決修正案PDFを追加で取得しました。原本の所在は次のとおりです。</p>'+table(["資料","取得","SHA-256"],[[a(x["url"],x["role"]),h(x["status"]),h(x.get("sha256",""))] for x in pdf])+'<p>'+a("historical-replay-diagnostics.json","旧11法案の取得ハッシュ・比較結果")+' ／ '+a("official-observations.json","今回の取得記録")+'</p></section><section><h2>経産省の資料</h2><p>2025年11月7日会見の公式Web表示から、急な価格変動による流通混乱抑制の説明を確認しました。実行環境からの直接取得は403のため、生レスポンスの保存・照合は未達です。12月31日を選んだ独立理由は確認していません。</p><p>'+a(obs["meti"]["url"],"公式会見")+'</p></section>'))
    return count
def finish(base,out,source):
    m=verify(base);assert m["edition"]=="R6.11-public-projection-3" and sha((base/"LawLOD_PUBLIC.zip").read_bytes())==V3ZIP
    assert not out.exists();shutil.copytree(base,out,ignore=shutil.ignore_patterns("LawLOD_PUBLIC.zip","__pycache__"))
    md=source/"projected.json";assert sha(md.read_bytes())==INPUT_SHA
    inputs=json.loads(md.read_bytes());obs=json.loads((source/"observations.json").read_bytes());p=out/"research-v4"
    count=generate(base,p,inputs,obs)
    for n in ("projected.json","observations.json","build_v4.py","QUICKSTART.md","METHOD.md","DATA_DICTIONARY.md","CITATION.md","version_probe.py","replay_diagnostics.py"):
        shutil.copyfile(source/n,p/n)
    insert='<section><h2>根拠と選定を追跡できる研究データ（V4）</h2><p>213理由リンクの保存根拠整理、280修正操作と95主要変更の対応、実取得の法令改正版を公開。未判定・取得制約も区別します。</p><p><strong><a href="research-v4/index.html">根拠・修正操作・法令版を調べる</a></strong></p></section>'
    for n in ("index.html","data.html","quality.html"):
        f=out/n;s=f.read_text();assert s.count("</main>")==1
        if n=="index.html":
            anchor='<section><h2>新しい研究成果と外部データ連携</h2>';assert anchor in s;s=s.replace(anchor,insert+anchor,1)
        else:s=s.replace("</main>",insert+"</main>")
        put(f,s)
    f=out/"README.md";put(f,f.read_text().replace("R6.11-public-projection-3 /",EDITION+" /")+"\nV4の研究拡張：research-v4/index.html。既存主データ・URIは不変。保存根拠の整理は新規全文査読ではなく、旧版の9行の個別資料判定と区別します。\n")
    f=out/"UPDATE_GUIDE.md";put(f,f.read_text()+"\n## V3・V4 の新規会期・研究拡張\n第222回国会の実際の資料取得とe-Gov改正版本文取得を実施しました。旧台帳と別の観測データであり、新規採択修正理由を認定したものではありません。現在の研究成果・再利用手順は research-v4/index.html と research-v4/QUICKSTART.md を参照。V3の再現は固定したV3版を入力にします。従来の8表の再生成は現行版でも有効です。\n")
    f=out/"LICENSE-DATA.md";put(f,f.read_text()+"\nV4の独自の理由リンク整理・選定メタデータ・操作対応・法令版観測・独自RDFは CC BY 4.0、独自コードは MIT。一次資料の原文や外部LODの原トリプル、他者の問題本文・正答は追加配布していません。公開された第三者資料の利用条件は元提供者に従います。\n")
    f=out/"research-v3/QUICKSTART.md";put(f,f.read_text()+"\n## 最新版からの追試\nこのV3手順の入力は固定V3 ZIP（https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/4a2445408b6015f7ff183d262f0784922c7520ae/lawlod/LawLOD_PUBLIC.zip）。V4の研究拡張は ../research-v4/QUICKSTART.md を参照。\n")
    f=out/"api/v1/catalog.json";cat=json.loads(f.read_bytes());cat.update(edition=EDITION,researchV4="research-v4/index.html",researchV4GraphCatalog="research-v4/graph-catalog.jsonld",researchV4Counts=count);jwrite(f,cat)
    changed={n for n,v in m["files"].items() if sha((out/n).read_bytes())!=v["sha256"]}
    assert changed=={"index.html","data.html","quality.html","README.md","UPDATE_GUIDE.md","LICENSE-DATA.md","research-v3/QUICKSTART.md","api/v1/catalog.json"},changed
    new={p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}-set(m["files"])-{"publication-manifest.json"}
    assert new and all(n.startswith("research-v4/") for n in new)
    manifest={"baseUrl":BASE,"edition":EDITION,"counts":m["counts"],"extensionCounts":m["extensionCounts"],"researchV4Counts":count,"previousManifestSha256":V3,"files":{p.relative_to(out).as_posix():{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in sorted(out.rglob("*")) if p.is_file() and p.name!="publication-manifest.json"}}
    jwrite(out/"publication-manifest.json",manifest)
    with zipfile.ZipFile(out/"LawLOD_PUBLIC.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in sorted(set(manifest["files"])|{"publication-manifest.json"}):
            i=zipfile.ZipInfo(n,(2026,12,14,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16
            z.writestr(i,(out/n).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(out/"LawLOD_PUBLIC.zip") as z:
        assert z.testzip() is None and set(z.namelist())==set(manifest["files"])|{"publication-manifest.json"}
        assert all(sha(z.read(n))==v["sha256"] for n,v in manifest["files"].items())
    verify(out)
    # Audit only the newly published artifacts; no original excerpt fields.
    for n in new:
        if n.endswith((".json",".csv",".nt",".html",".md",".jsonld")):
            t=(out/n).read_text(encoding="utf-8")
            assert not re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}|/mnt/data/|[A-Za-z]:\\Users\\",t),n
    print("V4_RESULT "+json.dumps({"edition":EDITION,"manifestSha256":sha((out/"publication-manifest.json").read_bytes()),"zipSha256":sha((out/"LawLOD_PUBLIC.zip").read_bytes()),"zipBytes":(out/"LawLOD_PUBLIC.zip").stat().st_size,"files":len(manifest["files"]),"changedPriorFiles":sorted(changed),"newFiles":len(new),"counts":count},ensure_ascii=False,separators=(",",":")),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("base",type=Path);p.add_argument("out",type=Path);p.add_argument("--research-only",action="store_true");a=p.parse_args();s=Path(__file__).resolve().parent
    if a.research_only:
        assert sha((s/"projected.json").read_bytes())==INPUT_SHA
        print(json.dumps(generate(a.base,a.out,json.loads((s/"projected.json").read_bytes()),json.loads((s/"observations.json").read_bytes())),ensure_ascii=False))
    else:finish(a.base,a.out,s)
if __name__=="__main__":main()
