#!/usr/bin/env python3
"""A separate research application consuming only the public LawLOD files.
Derived counts concern the selected records, not all Japanese legislation.
"""
import argparse,csv,hashlib,html,json
from collections import Counter,defaultdict
from pathlib import Path
from rdflib import Graph,URIRef,Literal
import rebuild_public as r
E='https://ryonakajima421.github.io/lawlod/id/'
X='urn:lawlod:reuse:v1:'
QUERY=f'''PREFIX l: <{E}>
PREFIX ex: <{X}>
SELECT DISTINCT ?change ?group ?scope WHERE {{
 ?change l:reason_evidence ?source ; l:public_scope ?scope .
 ?source ex:group ?group .
}} ORDER BY ?group ?change ?scope
'''
CSS='body{font:16px/1.75 system-ui,sans-serif;color:#183241;background:#f5f7f8;margin:0}main{max-width:980px;margin:auto;padding:26px 20px}h1{font-size:clamp(1.65rem,4vw,2.5rem);line-height:1.4}h2{margin-top:1.6em}section{background:#fff;padding:18px;border:1px solid #cbd7dd;border-radius:8px;margin:14px 0}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:10px}.stat{font-size:1.8rem;font-weight:700}.note{border-left:4px solid #497d89;padding-left:10px}table{width:100%;border-collapse:collapse}th,td{padding:.55em;text-align:left;vertical-align:top;border:1px solid #cbd7dd;overflow-wrap:anywhere}th{background:#edf3f5}.scroll{overflow-x:auto}a{color:#06586c;overflow-wrap:anywhere}a:focus-visible,summary:focus-visible{outline:3px solid #9a5400}details{margin:1em 0}summary{cursor:pointer;font-weight:600}li{margin:.4em 0}code{overflow-wrap:anywhere}'
def h(v):return html.escape(str(v),quote=True)
def a(url,label):return '<a rel="noreferrer" href="'+h(url)+'">'+h(label)+'</a>'
def page(title,body):return '<!doctype html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>'+h(title)+'</title><style>'+CSS+'</style></head><body><main><h1>'+h(title)+'</h1>'+body+'</main></body></html>\n'
def table(headers,rows):return '<div class="scroll"><table><thead><tr>'+''.join('<th scope="col">'+h(v)+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+v+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def groupuri(key):return URIRef(X+'group:'+hashlib.sha256(key.encode()).hexdigest())
def main(base,out):
    digest=r.verify_manifest(base);d=r.load(base);b,c,s,hum,src,reasonids=r.validate(d)
    main=Graph().parse(base/'law-amendment-linked.ttl',format='turtle');_,regenerated=r.graphs(d);assert set(main)==set(regenerated)
    assert not out.exists();out.mkdir(parents=True)
    groups=defaultdict(set);group_sources=defaultdict(set);bychange=defaultdict(list);derived=Graph()
    for sid,x in src.items():
        g=groupuri(x['groupKey']);derived.add((URIRef(s[sid]['sourceURI']),URIRef(X+'group'),g));derived.add((g,URIRef(X+'groupKey'),Literal(x['groupKey'])));derived.add((g,URIRef(X+'kind'),Literal(x['groupKind'])))
    for i,ids in reasonids.items():
        for sid in ids:
            x=src[sid];groups[x['groupKey']].add(i);group_sources[x['groupKey']].add(sid);bychange[i].append(sid)
    qg=main+derived;actual={tuple(map(str,row)) for row in qg.query(QUERY)};expected={(c[i]['changeURI'],str(groupuri(k)),hum[i]['scope']) for k,ids in groups.items() for i in ids};assert actual==expected
    r.nt(derived,out/'source-group-mapping.nt');(out/'group-query.rq').write_text(QUERY,encoding='utf-8')
    results=[];members=[];mixed=[]
    for k,ids in sorted(groups.items(),key=lambda x:(-len(x[1]),x[0])):
        scopes=sorted({hum[i]['scope'] for i in ids});billids={hum[i]['billId'] for i in ids}
        row=dict(groupKey=k,groupKind=k.split(':',1)[0],changes=len(ids),bills=len(billids),scopeCount=len(scopes),scopes='|'.join(scopes),sourceRecords=len(group_sources[k]))
        results.append(row)
        if len(scopes)>1:mixed.append(row)
        for i in sorted(ids):
            refs=sorted(j for j in reasonids[i] if src[j]['groupKey']==k)
            members.append(dict(groupKey=k,changeId=i,changeURI=c[i]['changeURI'],billId=hum[i]['billId'],scope=hum[i]['scope'],title=hum[i]['title'],sourceIds='|'.join(refs),sourceURLs='|'.join(sorted({s[j]['sourceURL'] for j in refs}))))
    r.write(out/'groups.csv',results,list(results[0]));r.write(out/'group-members.csv',members,list(members[0]));r.write(out/'mixed-scope-groups.csv',mixed,list(results[0]))
    queue=[]
    for i,x in sorted(hum.items()):
        if x['scope'] in ('context','unconfirmed'):
            queue.append(dict(changeId=i,changeURI=c[i]['changeURI'],billId=x['billId'],title=x['title'],scope=x['scope'],reasonLimit=x['reasonLimit'],reasonSourceCount=len(reasonids[i]),reasonGroupCount=len({src[j]['groupKey'] for j in reasonids[i]}),reviewOriginal=next(s[t['sourceId']]['sourceURL'] for t in d['links.csv'] if t['changeId']==i and t['role']=='reviewOriginal'),reviewAmendment=next(s[t['sourceId']]['sourceURL'] for t in d['links.csv'] if t['changeId']==i and t['role']=='reviewAmendment'),reviewFinal=next(s[t['sourceId']]['sourceURL'] for t in d['links.csv'] if t['changeId']==i and t['role']=='reviewFinal')))
    r.write(out/'followup-queue.csv',queue,list(queue[0]))
    sc=Counter(x['scope'] for x in hum.values());shared=sum(len(ids)>1 for ids in groups.values());counts=dict(changes=len(c),reasonLinks=sum(map(len,reasonids.values())),sourceRecords=len(src),groups=len(groups),changeGroupPairs=len(actual),sharedGroups=shared,mixedScopeGroups=len(mixed),multiBillGroups=sum(x['bills']>1 for x in results),changesWithCollapsedDuplicateLinks=sum(len(reasonids[i])>len({src[j]['groupKey'] for j in reasonids[i]}) for i in c),contextOrUnconfirmed=len(queue),scopeCounts=dict(sc))
    r.dump(out/'analysis.json',dict(sourceManifestSha256=digest,inputDataSha256={n:r.sha(base/n) for n in [*r.FIELDS,'law-amendment-linked.ttl']},counts=counts,exactRdfCsvJoin=True,scope='Developer-built independent reuse program; no third-party adoption or independently certified legal causes; selected dataset only.'))
    # Materialize a reproducible, targeted education lesson using a real identified speech.
    k='speech:121705124X01320250514_002';ids=sorted(groups[k]);assert len(ids)==5 and {hum[i]['scope'] for i in ids}=={'individual','package-explicit','context'}
    memberrows=[x for x in members if x['groupKey']==k]
    tab=[]
    for x in memberrows:
        i=x['changeId'];v=hum[i];links=[t for t in d['links.csv'] if t['changeId']==i]
        prim=' / '.join(a(t['sourceURL'],{'reviewOriginal':'原案','reviewAmendment':'修正案','reviewFinal':'公布法'}[t['role']]) for t in links if t['role']!='reason')
        # Use actual recorded scope, not a claim every source explains every change.
        tab.append([h(v['title']),h(r.SCOPE[v['scope']]),h(v['reasonLimit'] or '個別の限定欄は空欄。資料・説明範囲を確認。'),prim])
    lesson='<p>対象：第217回国会の教員勤務環境に関する改正。20〜30分の探究教材（開発者作成・授業未実施）。</p><section><h2>問い</h2><p>一つの修正案説明が複数の変更に引用されていたら、すべての採用理由が証明されたと言えるだろうか。</p><ol><li>'+a('https://kokkai.ndl.go.jp/simple/txt/121705124X01320250514/2','2025年5月14日の対象発言')+'を読み、説明されている目的と個別措置を書き分ける。</li><li>下の5変更について、原案・修正案・公布法のうち少なくとも修正案と公布法を照合する。</li><li>各変更の理由分類を予想する。施行日の選択や数値目標の根拠はどこまで確認できるか。</li></ol></section><details><summary>照合用の解答・資料（クリックして展開）</summary>'+table(['変更','データ上の分類','理由の限界','一次資料'],tab)+'<p class="note">5変更に同じ発言が結び付きますが、分類は個別2、一体的2、背景1です。分類は各変更レコードにある根拠全体の説明範囲であり、単一発言だけでその分類を証明したものではありません。例えば勤務状況調査には別発言も使われます。政策の効果が実現したことも意味しません。</p></details><p>'+a('index.html','分析に戻る')+' ／ '+a('group-members.csv','全対応CSV')+'</p>'
    (out/'lesson.html').write_text(page('探究教材：同じ発言は何を説明するか',lesson),encoding='utf-8')
    ranking=[]
    for x in mixed:
        k=x['groupKey'];ids=sorted(groups[k]);details='<details><summary>'+str(len(ids))+'変更</summary><ul>'+''.join('<li>'+h(hum[i]['title'])+' — '+h(r.SCOPE[hum[i]['scope']])+' ／ '+a(c[i]['changeURI'],'識別子')+'</li>' for i in ids)+'</ul></details>'
        refs='<br>'.join(a(s[sid]['sourceURL'],sid) for sid in sorted(group_sources[k]))
        ranking.append([h(k),str(x['changes']),h('・'.join(r.SCOPE[v] for v in x['scopes'].split('|'))),details,refs])
    body='<p class="note">本ページは公開配布物のCSV/RDFだけを入力として実行した別の研究プログラムの出力です。作者自身の再利用実証であり、第三者の採用実績ではありません。</p><section><h2>新しく得られた知見</h2><div class="stats">'+''.join('<div><div class="stat">'+str(counts[x])+'</div>'+h(label)+'</div>' for x,label in [('reasonLinks','理由リンク'),('groups','発言・資料グループ'),('sharedGroups','複数変更で共有'),('mixedScopeGroups','説明範囲が混在')])+'</div><p>同一発言・資料のグループに複数の変更が結び付く'+str(shared)+'例のうち、'+str(len(mixed))+'例では理由分類が混在しました。'+str(counts['reasonLinks'])+'リンクを変更×グループの組に集約すると'+str(len(actual))+'組となり、'+str(counts['changesWithCollapsedDuplicateLinks'])+'変更ではリンク数よりグループ数が少なくなります。複数法案をまたぐグループは'+str(counts['multiBillGroups'])+'件です。</p><p>これは選定した'+str(len(c))+'変更についての構造上の観測です。グループは独立した証拠の数でも、議員の動機の真偽でもありません。</p><p>'+a('lesson.html','実例を探究教材で体験する')+'</p></section><section><h2>報道・研究向けの追加調査リスト</h2><p>背景・未確認の'+str(len(queue))+'変更を抽出し、原案・修正案・公布法と確認限界を一つの表にまとめました。理由が存在しないという判定ではなく、追加調査の入口です。</p><p>'+a('followup-queue.csv',str(len(queue))+'変更の調査リストCSV')+'</p></section><section><h2>分類が混在するグループ</h2>'+table(['グループ','変更数','理由分類','対応する変更','参照先'],ranking)+'</section><section><h2>再現する</h2><p>Python 3.11以上、rdflib 7.5.0。公開データ一式を展開し、ルートから <code>python tools/research_reuse.py . new-analysis</code> を実行すると生成します。公開RDFに出典グループを付与し、SPARQLの結果とCSV結合結果の完全一致を検査します。</p><ul>'+''.join('<li>'+a(f,l)+'</li>' for f,l in [('analysis.json','集計と入力ハッシュ'),('groups.csv',str(len(groups))+'グループ'),('group-members.csv',str(len(actual))+'変更・グループ関係'),('mixed-scope-groups.csv',str(len(mixed))+'混在グループ'),('source-group-mapping.nt','派生RDF'),('group-query.rq','SPARQLクエリ'),('../tools/research_reuse.py','生成コード')])+'</ul></section>'
    (out/'index.html').write_text(page('別の研究への再利用：理由の共有と説明範囲',body),encoding='utf-8')
    print(json.dumps(counts,ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('out',type=Path);args=p.parse_args();main(args.base,args.out)
