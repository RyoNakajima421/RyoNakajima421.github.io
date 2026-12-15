# LODチャレンジ2026 応募用最終原稿（Foundation版）

## 応募作品名・部門
法律のこの一文は、なぜ変わった？ ― 立法過程LOD（LawLOD）
データ作成部門

作品URL: https://ryonakajima421.github.io/lawlod/
公開ZIP: https://ryonakajima421.github.io/lawlod/LawLOD_PUBLIC.zip

## 作品説明（フォーム転記用）
法令や国会会議録は公開されていますが、法律案の個々の変更がどのような理由で説明されたかを調べるには、多数の資料を照合する必要があります。LawLODは257成立法案から選定した95変更と、原案・採択修正案・公布法・理由資料を識別子でつなぐ立法過程のLinked Open Dataです。

独自性は、変更と理由資料を結ぶだけでなく、同じ資料が各変更をどこまで説明できるかを構造化した点です。213理由リンクのうち178リンクは国会発言全文をAI支援で確認し、重複を除いた167発言×変更組を分析した結果、複数変更に対応する24発言のうち5発言で資料単位の説明範囲が混在しました。一つの発言を関連するすべての変更の個別理由として扱うと誤解を招き得ることを示しています。

さらに、法令ID・条項・法令版を介して変更と理由資料を逆引きできるデータ基盤へ拡張しました。全95変更の対応状況を明示し、代表7法案の14直接改正候補行でe-Gov改正版の条項差を実測確認しました。6参照条項行で改正版の差を確認し、直接改正、明示参照、候補、未確認を区別しています。

過去のLODチャレンジ受賞作品「司法試験問題LOD」の実データ94,840トリプルを取得し、離婚時の親権者に関する2015年民法第29問の第3ステートメント、改正前後の民法819条、同条を明示的に参照する令和6年法律第33号附則18条を接続する事例を構築しました。外部RDFとの横断SPARQLを実行して1件の接続を確認しました。旧試験の正答を再認定するものではありません。

現行の理由判定・条項接続はRDF・JSON-LD・CSV・静的JSONで公開し、ブラウザ内SPARQLと探究教材を提供します。選定データの記述統計であって国会全体の推定や政治的因果関係・個々の議員の動機の確定ではありません。条項差の照合は成分単位で、すべての変更の確定条項対応を意味しません。

## 審査時の確認先
- 法令条項の逆引き、外部LOD連携、同一発言の説明範囲の図解、教材: https://ryonakajima421.github.io/lawlod/foundation/index.html
- 代表SPARQL: https://ryonakajima421.github.io/lawlod/foundation/query.html
- 全95件の対応状況: https://ryonakajima421.github.io/lawlod/foundation/all-95-mapping-status.csv
- 101行の条項橋渡し: https://ryonakajima421.github.io/lawlod/foundation/article-bridge.csv
- 機械取得用JSON: https://ryonakajima421.github.io/lawlod/foundation/article-index.json
- 現行213理由リンク: https://ryonakajima421.github.io/lawlod/foundation/current-reason-assessments.csv
- RDF: https://ryonakajima421.github.io/lawlod/foundation/foundation.ttl
- 外部実データ結合・e-Gov照合の記録: https://ryonakajima421.github.io/lawlod/foundation/source-observations.json
- 実測検証結果: https://ryonakajima421.github.io/lawlod/foundation/results.json
- 公開・再現検証実行: https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49440877396

## 再利用・ライセンス
再利用作品: 司法試験問題LOD（西野文人・佐藤健）https://idea.linkdata.org/idea/idea1s4574i
ライセンス CC BY 4.0 https://creativecommons.org/licenses/by/4.0/
元作品の原問題・正答・原RDF全体を配布せず、独自作成の接続関係と出典を配布。元作品のZIPとVoIDのハッシュ照合を実施。
LawLOD独自編集データ CC BY 4.0、独自コード MIT。第三者資料はリンク先の権利条件に従う。
e-Gov法令API・国会会議録等の来歴と検証記録は公開データに記載。

## 本人の貢献・AI利用
作者は研究の企画、改善方針の指示、公開・応募の判断を担当。資料収集・整理・照合・実装・検証にAI支援を利用した。本人が行った資料読解・判断については実際の確認記録に基づいて記載する。全95件の本人最終確認は未記録。独立した人間査読・第三者の利用・教育効果の実証は未確認。
本人確認用: https://ryonakajima421.github.io/lawlod/foundation/author-confirmation-template.csv

## 応募対象の固定
版: R6.11-public-projection-5-foundation
固定コミット: 4a03192517374402fc50205dd0339f2087d8b3c4
manifest SHA-256: 95eb0d282e032397e8679b8efa8e7a80837df55ab3da21b65d28def87331f69a
ZIP SHA-256: 4ad5cb1cda2a08b0f29683c352b2b7d9956af6b20ffdadacf2ef51be972c685f
24,843ファイル、RDF/JSON-LD同値、SHACL適合・負例検知、旧研究再現、新規逆引き・6クエリの実ブラウザ検査が合格。公開先から匿名取得したZIPの全24,843ファイルのハッシュ照合と分析再現も合格（deployジョブの FOUNDATION_LIVE_OK および FINAL_UI_ANONYMOUS_OK）。
旧版は再現用の歴史層であり、現行版はfoundation配下の資料単位判定を参照。

## 応募前の本人による手続き
公式募集要項: https://2026.lodc.jp/entry.html
氏名・連絡先・所属・年齢・応募資格・必要な保護者許可・規定同意は本人が確認し記入する。応募作品の再利用元URLを申告し、本人確認記録を事実に即して記載。正式応募と受付確認は未実施。応募後はこの版を維持し、応募規定の公開期間を守る。
