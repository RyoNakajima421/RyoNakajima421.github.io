# 研究拡張のクイックスタート
公開用V3ではV2の主データと識別子を維持しています。研究拡張は別の観測・評価グラフです。

## 1. CSVだけで調べる（表計算ソフト）
1. [scope-links.csv](scope-links.csv) をUTF-8で開く。
2. changeIdで 217-kaku-9-work-survey を絞る。
3. recordScope と linkScope を比較する。変更全体が個別説明でも、2025-05-14の発言単独は内容紹介、5月9日の発言は個別説明。
4. reviewSource から一次資料へ進む。未判定は否定ではない。

## 2. RDFで調べる
公開ZIPを展開。Python 3.11以降で pip install rdflib==7.5.0。
python -c "from rdflib import Graph; g=Graph().parse('research-v3/scope-links.nt',format='nt'); print(*g.query(open('research-v3/scope-query.rq',encoding='utf-8').read()),sep='\n')"
候補を含む reference-graph.nt は確定事実として主グラフへ混合しない。graph-catalog.jsonld を参照。

## 3. 実際の外部データを取得して再現
展開したV3のルートで:
python -m pip install rdflib==7.5.0
python -B research-v3/build_v3.py . reproduced --research-only
これは公開主RDFの再構築比較、213リンクと外部LOD実データの結合を行う。新規会期観測はinputs.jsonの日時固定結果を使用。外部ZIPのハッシュが変わったら停止する。
再現結果の CSV/NT/results.json を配布物と照合する。外部サイトの利用規約を尊重し、原文や設問本文を再配布しない。

## 4. 新規会期の観測
pip install beautifulsoup4==4.14.3
python research-v3/collect_222.py
第222回提出の成立表示、審議経過、e-Gov改正版を再取得する。取得結果が変わり得るため旧観測と混同しない。新規変更・理由の自動認定は行わない。

## 5. 報告
https://github.com/RyoNakajima421/RyoNakajima421.github.io/issues/new
利用目的・版・ID・公式資料・結果・指摘を共有してください。個人情報は不要です。

## 最新版からの追試
このV3手順の入力は固定V3 ZIP（https://github.com/RyoNakajima421/RyoNakajima421.github.io/blob/4a2445408b6015f7ff183d262f0784922c7520ae/lawlod/LawLOD_PUBLIC.zip）。V4の研究拡張は ../research-v4/QUICKSTART.md を参照。
