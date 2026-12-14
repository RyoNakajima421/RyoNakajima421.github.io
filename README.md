# 法律のこの一文は、なぜ変わった？ — 立法過程LOD（LawLOD）

国会審議で法案のどの規定が変わり、どの資料がその理由を説明するのか。提出原案・採択修正案・公布法・会議録の関係を、変更点単位でたどるための公開データセットです。

## 作品を使う

**[公開サイトを開く](https://ryonakajima421.github.io/lawlod/)**（ログイン不要）

| 利用目的 | リンク |
| --- | --- |
| 変更内容・理由の調査 | [検索・比較](https://ryonakajima421.github.io/lawlod/explorer.html) |
| 具体例から理解する | [調査例](https://ryonakajima421.github.io/lawlod/cases.html) |
| 研究・探究に使う | [横断分析](https://ryonakajima421.github.io/lawlod/reuse-study/index.html)・[探究教材](https://ryonakajima421.github.io/lawlod/reuse-study/lesson.html) |
| RDF・CSV・JSON-LDを取得 | [データ・仕様](https://ryonakajima421.github.io/lawlod/data.html) |
| クエリを実行 | [SPARQL](https://ryonakajima421.github.io/lawlod/sparql.html) |
| データの品質・更新 | [確認範囲・更新方法](https://ryonakajima421.github.io/lawlod/quality.html) |
| 一括取得 | [公開ZIP](https://ryonakajima421.github.io/lawlod/LawLOD_PUBLIC.zip)・[旧V2のGoogle Drive配布](https://drive.google.com/file/d/1d45nAkMiPD4tqzfLvopEq_nTaa4FbYmv/view?usp=sharing) |

公開版：R6.11-public-projection-4。成立法案台帳256件、選定した主要変更95件、出典401件、理由リンク213件、構成要素137件。主グラフ4,645トリプルと追加URI参照グラフ49,002トリプルは重複するため合算できません。収録範囲と理由の証拠範囲を区別しています。法的助言、全変更の網羅、理由の因果関係の確定を目的とするものではありません。

## V4：根拠と収録判断の追跡可能性

- [研究データ一覧](https://ryonakajima421.github.io/lawlod/research-v4/index.html)
- [理由リンクの役割](https://ryonakajima421.github.io/lawlod/research-v4/source-study.html)：全213行を保存済み抜粋・注記から整理。抜粋あり178行、なし35行。V3の一次資料再照合9行とは区別し、残る204行の新規全文査読を主張しません。
- [修正操作と主要変更](https://ryonakajima421.github.io/lawlod/research-v4/operation-study.html)：28法案・記録済み280操作と95主要変更の対応を公開。165の対応辺を保持し、全採択操作の独立再列挙・完全性の証明は行っていません。
- [e-Gov法令版](https://ryonakajima421.github.io/lawlod/research-v4/version-study.html)：第222回衆法2号の被改正法第15条について、3つの実取得版の正規化本文ハッシュを比較。新規採択修正理由の認定ではありません。
- [全文再構成の限界](https://ryonakajima421.github.io/lawlod/research-v4/replay-study.html)：一致9/11、未解決2。再取得した公式HTML・可決修正案PDFの[追加診断記録](tools/lawlod_v4/replay-observation-2026-12-14.json)でも、新たな全文一致は認定できていません。
- [V4再利用手順](https://ryonakajima421.github.io/lawlod/research-v4/QUICKSTART.md)・[方法](https://ryonakajima421.github.io/lawlod/research-v4/METHOD.md)・[データ辞書](https://ryonakajima421.github.io/lawlod/research-v4/DATA_DICTIONARY.md)・[引用と版管理](https://ryonakajima421.github.io/lawlod/research-v4/CITATION.md)

V4の[固定ZIP](https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/3a41e2bc8dd449ab654f3178139c9f16178b36e7/lawlod/LawLOD_PUBLIC.zip)（SHA-256: `a869595ee1fda41273ee3140ff03df317a9cc195e1a9e81e828189826a261d1d`）。[V3固定ZIP](https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/4a2445408b6015f7ff183d262f0784922c7520ae/lawlod/LawLOD_PUBLIC.zip)も引き続き利用できます。

## V3：新しい研究成果と外部データとの接続

- [研究成果と再利用手順](https://ryonakajima421.github.io/lawlod/research-v3/index.html)
- [資料単位の説明範囲](https://ryonakajima421.github.io/lawlod/research-v3/scope-study.html)：213リンクの資料単位判定欄を整え、7つの変更×発言の組（9行）を一次資料と再照合。204行は新規全文判定未了（V4に保存資料による整理を追加）。
- [新規会期の観測と法令改正版](https://ryonakajima421.github.io/lawlod/research-v3/session-study.html)：第222回国会提出の成立表示23件（公布年月日・法律番号確認15件）、e-Gov改正版IDとの4件の接続。既存の成立台帳とは別の観測。
- [外部司法試験LODとの結合](https://ryonakajima421.github.io/lawlod/research-v3/exam-study.html)：公開された94,840トリプルを実際に読み込み、設問・小問の2件の識別子接続を検証。法的正答の再判定ではない。
- [公開データだけで再現する手順](https://ryonakajima421.github.io/lawlod/research-v3/QUICKSTART.md)・[データ辞書](https://ryonakajima421.github.io/lawlod/research-v3/DATA_DICTIONARY.md)・[観測時点と入力資料](https://ryonakajima421.github.io/lawlod/research-v3/inputs.json)

既存95変更・256成立法案と識別子を維持した別グラフの研究拡張です。上記は作者側の検証であり、第三者利用や独立査読の実績とは区別します。旧V2は[固定版](https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/f5b92cab16585bc456610a726b8c865f42625c3a/lawlod/LawLOD_PUBLIC.zip)からも取得できます。

## 再利用・利用条件

独自編集データは CC BY 4.0、独自コードは MIT です。引用原文・外部LODの原トリプルは収録せず、第三者資料の利用条件は各提供元に従います。[利用条件](https://ryonakajima421.github.io/lawlod/LICENSE-DATA.md)・[コードライセンス](https://ryonakajima421.github.io/lawlod/LICENSE-CODE.txt)をご確認ください。

## フィードバック

[独立した再利用・反例の報告募集](https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/1) を公開しています。利用募集は利用実績ではありません。

具体的な利用例や改善点を [GitHub Issues](https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues) で歓迎します。[新規Issue](https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/new?template=lawlod-feedback.md) には、利用した画面またはデータ、調べた問い、確認した結果、期待した結果を記載してください。出典・分類への指摘には変更IDと公式資料のURLがあると確認しやすくなります。個人情報や非公開資料を投稿しないでください。

## 公開版の維持

本リポジトリは公開用ファイルのみを保持します。2026年12月14日、[GitHub Pagesの配信と匿名HTTPS検証](https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49253824655)を完了しました。V3の[配信・検証記録](https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49273186592)。V4の[構築・配信・検証記録](https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/runs/49279059287)。配布物の版を識別する情報は公開サイトのマニフェストにあります。
