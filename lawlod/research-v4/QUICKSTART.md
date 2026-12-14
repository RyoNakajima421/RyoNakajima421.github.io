# V4を再利用する
1. CSV：reason-link-triage.csv の recordScope と archivedSupportCode を比較する。operation-map.csv の selectedRecordIds を分割し、changes.csv と結合する。
2. RDF：公開ZIPを展開し、Python 3.11以降で `pip install rdflib==7.5.0`。research-v4/reason-link-triage.nt を scope-crosstab.rq で集計する。operation-map.nt を operation-count.rq で検索する。
3. 公開版から再現：展開したルートで `python -B research-v4/build_v4.py . reproduced --research-only`。reproduced の生成物を research-v4 の同名ファイルと比較する。公開入力メタデータのハッシュを検査し、原文・非公開資料は必要ない。保存済み抜粋の評価自体を再査読したことにはならない。
4. 新規法令版の再取得：`pip install beautifulsoup4==4.14.3`、`python research-v4/version_probe.py`。観測時刻や応答が変われば元ハッシュと区別する。
5. 旧V3の実データ結合は固定版を使う：https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/4a2445408b6015f7ff183d262f0784922c7520ae/lawlod/LawLOD_PUBLIC.zip
研究利用・訂正を報告：https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/new?template=lawlod-feedback.md
