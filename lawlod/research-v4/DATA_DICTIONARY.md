# V4 データ辞書
- reason-link-triage.csv：reviewURI、changeId/URI、sourceId/URI/URL（結合キー）、recordScope（変更全体の4分類）、sourceGroup（同一発言等の集約キー）、historicalSourceStatus（旧取得状況）、archivedExcerptAvailable/priorRelationNoteAvailable（真偽）、reviewBasis（保存抜粋＋記録またはメタデータのみ）、archivedSupportCode/Label（資料の役割の回顧的整理）、interpretationLimit、v3FullSourceAssessment/v3ReviewSource（V3の資料単位判定）、causalCertification（not-certified）。空欄は未記録。意味は METHOD.md。
- scope-crosstab.csv：変更全体の分類×保存根拠コードのリンク行数。独立した発言数ではない。
- mixed-role-source-groups.csv：複数変更に対応するグループのコード混在、変更ID列（| 区切り）。
- selection.csv：変更ID、適用基準版、主条件コード、効果種別、記録単位、構成要素数、旧確認範囲。
- operation-map.csv：operationURI/Id、billId、分類、処置、選定・関連変更ID（| 区切り）、旧確認範囲、原案・採択修正・公布法のURL、各原本SHA-256（未記録は空欄）、completeLegalEnumeration（not-certified）。原文なし。
- operation-by-bill.csv：既存記録操作数、対応する異なる変更数、対応操作数、形式除外数、3原本ハッシュ記録数。網羅性保証なし。
- article-versions.csv：versionURI、法案観測ID、被改正法ID、条番号、改正版ID、施行日、改正法ID、正規化本文ハッシュ・文字数、API・応答ハッシュ・確認範囲。
- followup-enriched.csv：旧追加調査リストの出典・分類・未解決事項と、資料別整理コード・グループ・次の調査の候補。検索実施済みと混同しない。
- NT、SPARQL：上記の独自関係の機械可読化。graph-catalog.jsonld で意味と確認範囲を明示。主・参照グラフと別に扱う。
- projected.json：既存監査から許可した項目だけを抽出した研究入力。原文・個人情報・私的ファイルパスなし。observations.json は一次資料取得の事実、制約、ハッシュ。results.json は集計値と限界。

