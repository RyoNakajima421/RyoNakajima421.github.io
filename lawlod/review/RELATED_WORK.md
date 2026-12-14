# 関連資源・先行研究との比較（2026-12-14）

## 国内の基盤

- [e-Gov法令検索](https://laws.e-gov.go.jp/)・[法令API v2](https://laws.e-gov.go.jp/api/2/swagger-ui/index.html)：法令・法令改正版の特定と本文取得の基盤。
- [日本法令索引](https://hourei.ndl.go.jp/)：法律・法律案・審議経過を探す基盤。
- [国会会議録検索システム](https://kokkai.ndl.go.jp/)：発言・会議録を検索し、一次資料を確認する基盤。
- [衆議院立法情報](https://www.shugiin.go.jp/Internet/index.nsf/html/rippo_top.htm)：原案・修正案・制定法律等の確認先。

LawLODは公式資料の代替ではない。選定した変更単位で原案、採択修正、公布法、理由・背景資料をつなぎ、資料ごとの説明範囲を明示することに重点を置く。

## 国際的な法情報標準・研究データ

| 資源 | 共通点とLawLODの位置付け |
| --- | --- |
| [ELI](https://eur-lex.europa.eu/eli-register/what_is_eli.html) | 法令識別子とメタデータの相互運用。LawLODもURIを使うが、ELI準拠・同等性は未検証。 |
| [ELI-DL / ELI-Impact](https://eur-lex.europa.eu/content/eli-register/implementing_eli.html) | 法案・立法過程や改正による条文への影響を扱う。LawLODは選定変更と説明資料の関係を評価付きで記述する。 |
| [Akoma Ntoso 2.0](https://www.oasis-open.org/2026/10/13/akoma-ntoso-v2-0-approved-as-oasis-standard-for-machine-readable-legal-and-legislative-documents/) | 法令、議会文書、修正、会議録等を構造化するXML標準。文書表現・交換の基盤と、資料の説明範囲の研究評価を区別する。 |
| [BICAM](https://www.nature.com/articles/s41597-025-05737-8) | 米国議会の法案・修正案・審議等の複数データを統合する研究。資料統合の重要性を共有するが、LawLODは日本の個別変更の理由・限定条件の整理を中心とする。 |
| [ParlLawSpeech](https://www.nature.com/articles/s41597-026-08335-4) | 複数議会の法案、法律、発言を大規模に収集する研究。LawLODは大規模コーパスではなく、選定変更と個別資料の意味関係に重点を置く。 |

これらの資源にも改正・立法過程に関する高度なモデルがある。類似研究を否定せず、世界初・日本初や排他的な独創性は主張しない。特定の変更に対する資料単位の説明範囲を公開し、同一発言から複数変更の異なる説明能力を分析する実例が本作品の具体的な貢献である。

## 外部連携

司法試験問題LODとの二件の識別子結合を実行済み。関連性と法的正答の再判定は区別する。e-Gov法令版との接続はrevision-bridge.csvとarticle-versions.csv参照。判例との接続では、判例が改正の契機であることを立法資料が明示した関係、同一条文・論点への関連参照、未確認候補を別に扱う。特定判例の原因関係や同一実体を推測のみで断定しない。本資料は先行研究の体系的レビューではなく、確認した主要資源との比較である。
