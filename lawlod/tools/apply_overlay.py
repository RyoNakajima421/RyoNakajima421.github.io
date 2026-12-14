#!/usr/bin/env python3
"""Seal R6.11 public projection v2 using only verified public v1 inputs."""
import argparse,hashlib,html,json,shutil,subprocess,sys,zipfile
from pathlib import Path
import rebuild_public as r
V1='870aab2fde5f4f3786ca0e14b00316ddedf06fd21e5125ac62e64e18fd72acd3'
EDITION='R6.11-public-projection-2'
def rep(p,a,b):
    t=p.read_text(encoding='utf-8');assert t.count(a)==1,(p,a);p.write_text(t.replace(a,b,1),encoding='utf-8')
def append(p,body):rep(p,'</main>',body+'</main>')
def main(root,archive,report):
    root=root.resolve();archive=archive.resolve();report=report.resolve();here=Path(__file__).resolve().parent
    assert r.verify_manifest(root)==V1
    manifest=json.loads((root/'publication-manifest.json').read_bytes());old=manifest['files'];assert manifest['edition']=='R6.11-public-projection-1'
    assert set(old)|{'publication-manifest.json'} <= {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()};assert actual-set(old)-{'publication-manifest.json','LawLOD_PUBLIC.zip'}==set()
    (root/'LawLOD_PUBLIC.zip').unlink(missing_ok=True)
    # Both tests independently consume the unchanged v1 manifest-listed data.
    subprocess.run([sys.executable,str(here/'test_rebuild.py'),str(root),str(root/'update-test.json')],check=True)
    subprocess.run([sys.executable,str(here/'research_reuse.py'),str(root),str(root/'reuse-study')],check=True)
    dest=root/'tools';dest.mkdir()
    for n in ('rebuild_public.py','test_rebuild.py','research_reuse.py','apply_overlay.py'):
        shutil.copyfile(here/n,dest/n)
    (dest/'requirements.txt').write_text('rdflib==7.5.0\n',encoding='utf-8')
    templates=dest/'append-template';templates.mkdir()
    for n in r.FIELDS:r.write(templates/n,[],r.FIELDS[n])
    r.dump(templates/'review.json',dict(schemaVersion=1,mode='reviewed-append',baseManifestSha256='REPLACE_WITH_BASE_MANIFEST_SHA256',deltaSha256={n:'REPLACE_WITH_DELTA_SHA256' for n in r.FIELDS},publicationAuthorized=False,sourceIdentityReviewed=False,reasonScopeReviewed=False,privacyAndRightsScreened=False,noRawQuotationFields=False,scopeNote='REPLACE_WITH_REVIEWED_SESSION_AND_SELECTION_SCOPE'))
    (templates/'README.md').write_text('新規会期の候補を手入力する8表です。各法案・変更・出典IDは一意。既存行の修正は上書き不可。原案・採択修正案・公布法への参照、理由分類と限界を入力し、引用原文や秘密情報は入力しないでください。review.json は実際の確認に基づき記入します。テンプレートのままでは追加を拒否します。詳細は ../../UPDATE_GUIDE.md。\n',encoding='utf-8')
    guide='''# 公開版の更新・追試（R6.11-public-projection-2）
この版の配布物だけで、公開8表から構造RDF・主RDF・JSON-LD・理由クエリ・個別識別子ページを再生成できます。旧V10のスクリプトへの参照や非公開正本の依存はありません。外部参照グラフ49,002トリプルの作成工程・原典の自動取得・法的判断はこの再生成対象に含みません。

## 1. 再現
Python 3.11以降を使い、展開した公開版のルートで次を実行します。
```
python -m venv .venv
# Windows: .venv\\Scripts\\python.exe を、Linux/macOS: .venv/bin/python を使用
python -m pip install -r tools/requirements.txt
python verify_release.py
python tools/rebuild_public.py . ../lawlod-rebuilt
python tools/test_rebuild.py . ../replay-recheck.json
python tools/research_reuse.py . ../reuse-study-recheck
```
仮想環境を有効化するか、上の python を仮想環境の実行ファイルに読み替えます。出力先は存在しないフォルダを指定。現行データでは主RDF4,645・構造RDF3,315、理由リンク213の集合一致を検査済み。第221回国会の78法案・10変更を除いて復元する試験で、8表と両RDFに差異0件、11の不正入力拒否試験を実施しました。`update-test.json` は元の公開版を入力とした実行結果です。再検査時は入力マニフェストのハッシュが変わりますが、データ内容は同一です。

## 2. 新規会期の追加（レビュー済みデータの入力が必要）
1. 衆参公式の成立法案一覧と公布法を照合し、収録範囲を決めます。会期全体を確認できない場合は部分収録を指定。法案IDは提出回次-種別-番号とし既存URIを再利用しません。
2. `tools/append-template/` を別フォルダに複製し、8表に新規の事実・独自要約・出典を記入します。引用原文は収録せず、原案・採択修正案・公布法をそれぞれ別の役割で結びます。理由は個別説明・一体的説明・関連背景・未確認を分けます。変更理由の限定条件は新規行で必須です。
3. `review.json` の baseManifestSha256 に入力版の publication-manifest.json のSHA-256、deltaSha256 に8表のSHA-256を記入します（Windows: Get-FileHash -Algorithm SHA256、Linux/macOS: sha256sum/shasum -a 256）。実際に確認した場合のみ各確認フラグを true に変更し、scopeNote に会期、範囲、判断限界を記録します。publicationAuthorized は false のままにします。
4. `python tools/rebuild_public.py . ../lawlod-next-candidate --append ../append-template --review ../append-template/review.json` を実行。新規候補が生成され、元版を変更しません。既存と矛盾するキー、参照欠損、URL異常、CSV数式、誤った理由分類、確認記録の不整合は拒否します。
5. 出力の `rebuild-result.json` と `publication-manifest.json` を確認し、内容・権利・公開範囲を別途点検します。公開版の更新は元のURI配信・外部参照グラフ・画面の回帰検証を経て実施してください。追加候補を自動で公開する機能はありません。

## 3. 8表の役割
- bills.csv / bill_links.csv：法案台帳と公式資料。原資料の所在・会期・成立情報を記録。
- changes.csv / readable-changes.csv：変更の識別子・理由分類・独自要約と限界。
- sources.csv / links.csv：資料と変更の関係。原案・採択修正案・公布法・理由の役割を分離。
- component-review.csv / reason-sources.csv：構成要素単位の範囲と資料・発言の同一性。因果の独立認定ではない。
更新コードは機械的整合性を検査するもので、入力された事実・理由・権利の真実性を自動で保証するものではありません。追加会期の自動収集や新規会期の実証は未実施。外部資料の利用条件は各提供元に従ってください。
'''
    (root/'UPDATE_GUIDE.md').write_text(guide,encoding='utf-8')
    intro='<section><h2>一つの発言は、すべての変更理由を説明できる？</h2><p>教員の働き方改革では、同じ修正案説明が5つの変更に結び付きます。しかし各変更の根拠全体の分類は、個別説明2、一体的説明2、背景1に分かれます。公布日を選んだ理由と制度全体の目的は別です。</p><p><a href="reuse-study/lesson.html">具体例を30分の探究教材で調べる</a> ／ <a href="reuse-study/index.html">全95変更の横断分析を見る</a></p></section>'
    rep(root/'index.html','<section><h2>理由の説明範囲</h2>',intro+'<section><h2>理由の説明範囲</h2>')
    append(root/'cases.html','<section><h2>実際に再利用した研究・探究教材</h2><p>独立した分析プログラムにより、同じ発言・資料が複数の変更に対応する32グループを抽出し、17グループで理由分類が混在することを確認しました。作者側の実証であり第三者利用の実績ではありません。</p><p><a href="reuse-study/index.html">分析・再現クエリ・CSV</a> ／ <a href="reuse-study/lesson.html">教材</a></p></section>')
    append(root/'data.html','<section><h2>独立したデータ活用と再生成</h2><p><a href="reuse-study/index.html">理由グループの横断分析・派生RDF</a> ／ <a href="reuse-study/followup-queue.csv">追加調査31件の一覧</a> ／ <a href="UPDATE_GUIDE.md">再生成・追加手順</a></p></section>')
    rep(root/'quality.html','完全版を自動で再生成する更新パイプラインではありません。新規会期には原資料の収集・判断が必要です。','公開8表から主・構造RDFを完全再生成し、既存の第221回国会78法案・10変更を除いて復元する試験に成功。新規会期の原資料の収集・判断、外部参照グラフの再生成は別途必要です。')
    append(root/'quality.html','<section><h2>再生成・更新の実測結果</h2><p><a href="update-test.json">78法案・10変更の復元、RDF差異0、11不正入力拒否</a> ／ <a href="tools/rebuild_public.py">再生成コード</a> ／ <a href="tools/test_rebuild.py">再現試験</a> ／ <a href="tools/append-template/README.md">追加用テンプレート</a></p><p>経産省の2025年11月7日会見は公式検索結果により段階的な補助金拡充の説明を再確認しましたが、直接取得は未確認のままです。12月31日を選択した独立の理由の証明ではありません。<a rel="noreferrer" href="https://www.meti.go.jp/speeches/kaiken/2025/20251107001.html">公式資料</a></p></section>')
    rep(root/'explorer.html','<a href="index.html">構造データ・RDF・SPARQL</a>','<a href="index.html">トップ</a> ／ <a href="data.html">データ</a> ／ <a href="reuse-study/index.html">横断分析</a>')
    for n in ('README.md','LICENSE-DATA.md'):
        p=root/n;t=p.read_text(encoding='utf-8').replace('R6.11-public-projection-1',EDITION);p.write_text(t,encoding='utf-8')
    with (root/'README.md').open('a',encoding='utf-8') as f:f.write('\n別の分析・教育への再利用は reuse-study/index.html、公開表からの再生成・追加手順は UPDATE_GUIDE.md、検証コードは tools/。外部利用実績や新規会期の自動収集を主張するものではありません。\n')
    cpath=root/'api/v1/catalog.json';catalog=json.loads(cpath.read_bytes());catalog['edition']=EDITION;catalog['reuseStudy']='reuse-study/index.html';catalog['rebuildGuide']='UPDATE_GUIDE.md';r.dump(cpath,catalog)
    st=json.loads((root/'release-verification.json').read_bytes());st.update(edition=EDITION,priorPublicManifestSha256=V1,reuseStudy='reuse-study/analysis.json',updateReproduction='update-test.json');r.dump(root/'release-verification.json',st)
    files={p.relative_to(root).as_posix():{'bytes':p.stat().st_size,'sha256':r.sha(p)} for p in sorted(root.rglob('*')) if p.is_file() and p.name!='publication-manifest.json'}
    # No old payload loss; exact original data and all identifier representations remain unchanged.
    assert set(old)<=set(files);changed={n for n in old if old[n]!=files[n]};assert changed<=set(('README.md','LICENSE-DATA.md','UPDATE_GUIDE.md','index.html','cases.html','data.html','quality.html','explorer.html','api/v1/catalog.json','release-verification.json')),changed
    assert all(old[n]==files[n] for n in old if n.startswith('id/') or n.endswith(('.nt','.ttl','.jsonld','.csv')))
    manifest.update(edition=EDITION,files=files);r.dump(root/'publication-manifest.json',manifest);r.verify_manifest(root)
    archive.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():
                i=zipfile.ZipInfo(p.relative_to(root).as_posix(),(2026,12,14,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16;z.writestr(i,p.read_bytes())
    with zipfile.ZipFile(archive) as z:assert z.testzip() is None and set(z.namelist())==set(files)|{'publication-manifest.json'}
    shutil.copyfile(archive,root/'LawLOD_PUBLIC.zip')
    result={'edition':EDITION,'priorManifestSha256':V1,'manifestSha256':r.sha(root/'publication-manifest.json'),'zipSha256':r.sha(archive),'zipBytes':archive.stat().st_size,'manifestPayloadFiles':len(files),'priorDataAndIdentifierPagesUnchanged':True,'counts':manifest['counts'],'reuseStudy':json.loads((root/'reuse-study/analysis.json').read_bytes())['counts'],'historicalReplay':json.loads((root/'update-test.json').read_bytes()),'publicationVerified':False,'modifiedPriorFiles':sorted(changed),'newFiles':sorted(set(files)-set(old))};r.dump(report,result);print(report.read_text())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('archive',type=Path);p.add_argument('report',type=Path);a=p.parse_args();main(a.root,a.archive,a.report)
