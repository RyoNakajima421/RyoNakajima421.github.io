# LODチャレンジ2026 応募用最終原稿（条項連続性・判例LOD連携版）

## 応募作品名・部門
法律のこの一文は、なぜ変わった？ ― 立法過程LOD（LawLOD）
データ作成部門

作品URL: https://ryonakajima421.github.io/lawlod/
公開ZIP: https://ryonakajima421.github.io/lawlod/LawLOD_PUBLIC.zip

## 作品説明（フォーム転記用）
法令や国会会議録は公開されていますが、法律案の個々の変更がどのような理由で説明されたかを調べるには、多数の資料を照合する必要があります。LawLODは257成立法案から選定した95変更と、原案・採択修正案・公布法・理由資料を識別子でつなぐ立法過程のLinked Open Dataです。

独自性は、変更と理由資料を結ぶだけでなく、同じ資料が各変更をどこまで説明できるかを構造化した点です。213理由リンクのうち178リンクは国会発言全文をAI支援で確認し、重複を除いた167発言×変更組を分析した結果、複数変更に対応する24発言のうち5発言で資料単位の説明範囲が混在しました。一つの発言を関連するすべての変更の個別理由として扱うと誤解を招き得ることを示しています。さらに、変更全体の個別説明分類を各発言に引き継ぐ仮定では92組中22組が資料単位判定と一致せず、38組の個別説明を拾えないことを、167組のCSVとSPARQLから再現しました。これはデータモデル間の比較であり、独立した正解や人間の調査精度・時間の測定ではありません。

さらに、法令ID・条項・法令版から変更と理由資料を逆引きできます。同番号を同一規定と扱わず、施行法の新設・移動、国会の原案から採択修正への変更、公布法の文書位置、明示参照を区別しました。例えば食料・農業・農村基本法の旧第30条から第39条への移動と、新第30条の多収化・導入促進に関する国会修正を分離しています。全95変更の原案・採択修正案・公布法84種類を取得し、対応表235行に確認水準を明記。全95変更に少なくとも一つの確認済み成分又は処分があります。公布法内の文書位置は128行・88変更・24法案、厳格な直接改正の照合は24行・17変更・9法案、公布法自身の法令版照合は25行です。原案から削除された2変更には成立法の条項を付与せず、削除指示を記録しました。前版の条項同一性未確定3行を、採択修正の全文再現と法令履歴で解消。235行すべての判定範囲を記録し、位置情報や狭い確認済み成分を全構成要素の確認と混同しません。全構成要素の完全確認ではないことを明示します。初期版14行の同番号差分と同じ確認指標ではありません。

過去の受賞作品「司法試験問題LOD」の94,840トリプルと、2024年度最優秀賞「日本の判例データ」の公開原版（V1.1、CC BY 4.0）を実取得しました。2015年司法試験民法第29問第3ステートメント、2021年2月17日東京地裁判決の判例LOD文書D090204から民法819条2項への実RDF参照、2026年施行の民法819条と同条各項を明示参照する令和6年法律第33号附則18条を接続し、横断SPARQLを実行して1行を確認しました。2015年当時の正確な法令版IDは取得範囲外のため未確認で、取得可能な最古版を旧法比較に用います。判例が国会修正の原因だったとの認定や旧設問の再採点はしません。判例LODの全件厳密パースでは構文エラーが生じたため、対象IDの520ブロックの解析に成功した範囲から3つの条項参照辺のみを限定再利用しました。

現行の理由判定・条項接続はRDF・JSON-LD・CSV・静的JSONで公開し、ブラウザ内SPARQLと探究教材を提供します。選定データの記述統計であって国会全体の推定や政治的因果関係・個々の議員の動機の確定ではありません。条項差の照合は成分単位で、すべての変更の確定条項対応を意味しません。

## 審査時の確認先
- 作品概要・研究成果（3分）: https://ryonakajima421.github.io/lawlod/judge/index.html
- データモデル比較（167組の根拠・再現コード）: https://ryonakajima421.github.io/lawlod/judge/comparison.json
- 法令条項の逆引き、外部LOD連携、同一発言の説明範囲の図解、教材: https://ryonakajima421.github.io/lawlod/foundation/index.html
- 代表SPARQL: https://ryonakajima421.github.io/lawlod/foundation/query.html
- 全95件の対応状況: https://ryonakajima421.github.io/lawlod/foundation/all-95-mapping-status.csv
- 235行の判定範囲・関連根拠: https://ryonakajima421.github.io/lawlod/foundation/row-audit-v10.csv
- 235行の条項橋渡し: https://ryonakajima421.github.io/lawlod/foundation/article-bridge.csv
- 機械取得用JSON: https://ryonakajima421.github.io/lawlod/foundation/article-index.json
- 現行213理由リンク: https://ryonakajima421.github.io/lawlod/foundation/current-reason-assessments.csv
- RDF: https://ryonakajima421.github.io/lawlod/foundation/foundation.ttl
- 外部実データ結合・e-Gov照合の記録: https://ryonakajima421.github.io/lawlod/foundation/source-observations.json
- 実測検証結果: https://ryonakajima421.github.io/lawlod/foundation/results.json
- 公開・再現検証実行: https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49466481665

- 条項履歴・一次資料の照合記録: https://ryonakajima421.github.io/lawlod/foundation/continuity-source-receipts.json
- 判例・司法試験・立法過程の横断実行: https://ryonakajima421.github.io/lawlod/foundation/external-continuity-results.json
- 判例LOD限定抽出: https://ryonakajima421.github.io/lawlod/foundation/award-case-extract.ttl

## 再利用・ライセンス
再利用作品: 司法試験問題LOD（西野文人・佐藤健）https://idea.linkdata.org/idea/idea1s4574i
再利用作品: 日本の判例データ（西野文人・佐藤健）https://idea.linkdata.org/idea/idea1s4030i
両作品のライセンス CC BY 4.0 https://creativecommons.org/licenses/by/4.0/
判例LODは2024年12月12日V1.1の原版VoIDで確認。研究用途限定のNII版は利用せず、対象文書の3本の参照IRI辺のみ再配布。
元作品の原問題・正答・原RDF全体を配布せず、独自作成の接続関係と出典を配布。元作品のZIPとVoIDのハッシュ照合を実施。
LawLOD独自編集データ CC BY 4.0、独自コード MIT。第三者資料はリンク先の権利条件に従う。
e-Gov法令API・国会会議録等の来歴と検証記録は公開データに記載。

## 本人の貢献・AI利用
作者は研究の企画、改善方針の指示、公開・応募の判断を担当。資料収集・整理・照合・実装・検証にAI支援を利用した。本人が行った資料読解・判断については実際の確認記録に基づいて記載する。全95件の本人最終確認は未記録。独立した人間査読・第三者の利用・教育効果の実証は未確認。
本人確認は任意の追加検証であり、現行成果はこれを前提としない。記録済み本人確認0件。AIによる検証を本人確認や独立査読に置き換えない。追加確認用資料（任意）: https://ryonakajima421.github.io/lawlod/foundation/author-confirmation-template.csv
全95件の原本照合と検証限界: https://ryonakajima421.github.io/lawlod/foundation/expanded-source-audit.json

## 応募対象の固定
版: R6.11-public-projection-10-continuity-replay-judge-1
データ版: R6.11-public-projection-10-continuity-replay
固定コミット: 758906cdabbb1d7efc2a19f63a45647dd6821e95
manifest SHA-256: 9958b2b96b34e0246c09d7bef3c7b7bf9924882c624b8b37491b1c64ebbea325
ZIP SHA-256: 595dc708848ecf72effedb29b97ce81c782abc4c4328592ad4f2c13830893ef6
24,865ファイル、RDF/JSON-LD同値、SHACL適合・負例検知、旧研究再現、新規逆引き・8クエリの実ブラウザ検査が合格。公開先の匿名取得検証は上記Actionsのdeployジョブの実行記録を参照。
旧版は再現用の歴史層であり、現行版はfoundation配下の資料単位判定を参照。

## 応募前の本人による手続き
公式募集要項: https://2026.lodc.jp/entry.html
氏名・連絡先・所属・年齢・応募資格・必要な保護者許可・規定同意は本人が確認し記入する。応募作品の再利用元URLを申告し、本人確認記録を事実に即して記載。正式応募と受付確認は未実施。応募後はこの版を維持し、応募規定の公開期間を守る。
