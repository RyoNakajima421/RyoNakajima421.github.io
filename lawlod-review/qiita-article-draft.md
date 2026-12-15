# ニュースから法律の一次資料へ — 国会の修正過程をLODでつなぐLawLOD

<!-- Qiita投稿用原稿。Qiitaへの投稿は未実施。タグ候補: オープンデータ, RDF, SPARQL, LOD, 法令 -->

ニュースで法律案の成立や国会での修正について知る中で、具体的にどの条文がどのように変更され、なぜそのような変更が行われたのか、より深く知りたいと思うことがありました。しかし、法案や国会会議録などの資料は公開されているものの、個々の変更とその理由を結び付けて調べることは容易ではありませんでした。

そこで、既に公開されている情報を結び付けることで、法律が形作られていく過程を、自分自身も含め、誰もがより身近に理解できるようにしたいと考え、LawLODの制作に取り組みました。

## 何をデータにしたか

LawLODは、法律案の原案・採択修正案・公布法・国会会議録を変更単位で関連付けるデータセットです。257成立法案の台帳から選定した95変更、213理由リンクを公開しています。法案全体や全変更を網羅しているわけではありません。

[作品概要](https://ryonakajima421.github.io/lawlod/judge/index.html) / [検索](https://ryonakajima421.github.io/lawlod/explorer.html) / [データ一式](https://ryonakajima421.github.io/lawlod/LawLOD_PUBLIC.zip)

## 発言と変更の関係を細かく記録する

例えば教員の働き方改革に関する[2025年5月14日の国会発言](https://kokkai.ndl.go.jp/txt/121705124X01320250514/2)は、学校管理職の業務管理、勤務時間目標、施行日など複数の変更に関連します。しかし、その発言が説明する範囲は一様ではありません。LawLODは個別の説明・修正全体の説明・背景・内容の紹介を区別し、根拠と限界を記録しています。

AI支援で全文を確認した178リンクを重複除去すると167発言×変更組になりました。複数変更に関係する24発言中5発言は、変更ごとに説明範囲が異なると判定されました。変更全体の分類を各資料に一律に適用する仮定では、92組中22組が資料単位の判定と一致せず、逆に38組の個別説明を拾えません。これはデータモデル間の比較であり、人間の調査での誤り率や独立した正解を測った結果ではありません。

## SPARQLで再現する

[ブラウザ内SPARQL](https://ryonakajima421.github.io/lawlod/foundation/query.html)で「同じ発言の説明範囲の混在」を選択し、「例を入力」「実行」を押すと、該当する5発言が得られます。入力クエリを外部サービスに送信しない構成です。

```sparql
PREFIX f: <https://ryonakajima421.github.io/lawlod/foundation/#>
SELECT ?speech
       (COUNT(DISTINCT ?c) AS ?changes)
       (COUNT(DISTINCT ?assessment) AS ?scopes)
WHERE {
  ?a a f:CurrentReasonAssessment ;
     f:speechID ?speech ;
     f:changeURI ?c ;
     f:assessment ?assessment .
}
GROUP BY ?speech
HAVING (COUNT(DISTINCT ?c) > 1 && COUNT(DISTINCT ?assessment) > 1)
ORDER BY ?speech
```

公開ZIPを展開し、ローカルでPythonとRDFLibを使って比較分析を再現することもできます。

```bash
python -m pip install rdflib==7.5.0
python judge/compare.py . reproduced-comparison
```

[集計結果JSON](https://ryonakajima421.github.io/lawlod/judge/comparison.json) と [167組のCSV](https://ryonakajima421.github.io/lawlod/judge/pairs.csv) を照合できます。

## 過去のLOD作品とつなぐ

法令ID・条番号を介して、2024年度最優秀賞の[日本の判例データ](https://idea.linkdata.org/idea/idea1s4030i) と、2025年度プログレス賞の[司法試験問題LOD](https://idea.linkdata.org/idea/idea1s4574i) を再利用しました。民法819条に関する過去の設問、判決の条項参照、国会の修正資料への横断結合を実行しています。

[実結合の記録](https://ryonakajima421.github.io/lawlod/foundation/external-continuity-results.json)

判例の実RDF参照辺を対象限定で再利用したもので、判決が後の立法修正の原因であることを示すわけではありません。司法試験当時の法令版は取得範囲外で、旧法比較用の版を区別しています。

## 再利用・今後について

- データ：CC BY 4.0、独自コード：MIT。第三者資料は各権利条件に従います。
- [探究教材](https://ryonakajima421.github.io/lawlod/reuse-study/lesson.html)：同じ国会発言がどの変更を説明しているかを考える課題です（授業未実施）。
- [品質と限界](https://ryonakajima421.github.io/lawlod/quality.html)：原資料へのリンク、照合範囲、独立査読がないことを明記しています。
- [報告窓口](https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/1)：再利用例、分類の反例、誤りを歓迎します。

制作では企画・改善方針・公開判断を作者が担当し、資料収集・整理・実装・照合・検証にはAIを活用しました。公式資料へさかのぼるための補助データであり、法律解釈や政策効果を確定するものではありません。

ニュースから生まれた疑問を、一次資料とデータを使ってさらに掘り下げる手掛かりになればと思います。
