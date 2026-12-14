# 公開版の更新・追試（R6.11-public-projection-2）
この版の配布物だけで、公開8表から構造RDF・主RDF・JSON-LD・理由クエリ・個別識別子ページを再生成できます。旧V10のスクリプトへの参照や非公開正本の依存はありません。外部参照グラフ49,002トリプルの作成工程・原典の自動取得・法的判断はこの再生成対象に含みません。

## 1. 再現
Python 3.11以降を使い、展開した公開版のルートで次を実行します。
```
python -m venv .venv
# Windows: .venv\Scripts\python.exe を、Linux/macOS: .venv/bin/python を使用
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

## V3・V4 の新規会期・研究拡張
第222回国会の実際の資料取得とe-Gov改正版本文取得を実施しました。旧台帳と別の観測データであり、新規採択修正理由を認定したものではありません。現在の研究成果・再利用手順は research-v4/index.html と research-v4/QUICKSTART.md を参照。V3の再現は固定したV3版を入力にします。従来の8表の再生成は現行版でも有効です。

## 第222回会期の追加
旧版の記録は固定版に関するものです。現公開版は257法案・95変更。部分収録1法案を追加し、主RDF・構造RDFを再生成。採択修正理由の新規認定はありません。review/append-222-receipt.json を参照。
