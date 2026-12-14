# データ辞書（研究拡張）
主CSVのキー: bills.billId, changes.changeId, sources.sourceId。links は (changeId, role, sourceId)、component-review は (changeId, component)、reason-sources は sourceId。readable-changes.changeId は changes.changeId に1対1。bill_links は (billId, role, sourceURL)。URIは公開base配下の各リソース。空欄は未知・未記録であり不存在ではない。
- scope-links.csv: linkURI（決定的ハッシュ識別子）、changeId/URI、sourceId/URI/URL、recordScope（変更全体）、groupKey（資料集約キー）、sourceIdentityStatus（既存同定結果）、linkScope（資料単位の説明範囲）、assessment（独自判断）、reviewSource（個別確認の一次資料、空欄は未判定）、reviewDate（ISO日付）、causalCertification（not-certified）。
- linkScope: individual-explanation（個別の説明）、package-explanation（修正全体の説明）、context-only（関連背景のみ）、description-only（内容紹介）、not-reviewed-at-link-level（今回資料単位の未判定）。recordScopeの4分類とは別。
- component-source-candidates.csv: changeId、component、sourceId、review、assessment、certainty。既存構成要素台帳から得た対応候補で個別資料を確定したわけではない。
- followup.csv: 変更ID、URI、題、条項、全体分類、不足する問い、既存資料数・URL（| 区切り）、候補検索入口と検索語、検索範囲、状態。未調査の検索候補は確認済みとしない。
- session222.csv: observationURI、法案ID・件名・種別・番号、公布日/法律番号（空欄は進捗ページ未記入）、両院結果、amendmentObservation（可決表示で採択修正結果未観測、全文不変更の証明ではない）、経過/本文一覧URL・取得ハッシュ・観測時刻・一覧URL・状態。旧256成立台帳とは別。
- revision-bridge.csv: relationURI、billId、billOrObservationURI、改正法ID、被改正法ID、公布日、改正版施行日、lawRevisionId、revisionURL、sourceAPI、status。法令改正版と個別条項施行は異なる。
- exam-join.csv: record、changeURI、billURI、recordScope、examURI、tfURI、statementURI、examYear（整数）、officialQuestionSource、itemIssueURIs（| 区切り）、2種類の文字列検出真偽、改正版ID、主な施行日、relationStatus、examAnswerRegraded（false）。文字列検出は主題の法的評価ではない。
- NTはCSVの事実関係・状態を分離した独自RDF。グラフ単位の制約は graph-catalog.jsonld。外部参照グラフでは限定条件が欠落している可能性があるため、全関係を未限定の参照投影と扱い、個別の確定性を主張しない。
- results.json: 各件数、入力SHA-256、照合範囲と限界。inputs.json: 観測の出典とハッシュ。外部原文を含まない。

