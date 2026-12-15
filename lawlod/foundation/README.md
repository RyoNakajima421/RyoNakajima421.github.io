# 現行版の法令条項連携と資料単位判定
現行の機械可読入口は article-index.json、article-bridge.csv、current-reason-assessments.csv、foundation.ttl。
元版は固定コミット dc660e362032e8378d2ec0df4ad0c661a4fe8761 の lawlod ディレクトリ。
build.py は作業リポジトリ tools/lawlod_foundation から実行する。probe.py lawlod <observations-dir> は e-Gov と司法試験問題LOD の公開実データを取得し原本文を配布しない。
旧データの選定・説明範囲は固定。条項の正確な位置・新旧版を確認した成分と候補、未確認、明示参照を区別する。
17/32は変更全体の分類、5/24は全文発言の資料単位判定であり別集計。
現行資料単位判定はAI支援。作者本人確認欄は空欄、本人・第三者の確認や教育効果を代行して認定しない。
依存: rdflib==7.5.0, pyshacl==0.31.0, beautifulsoup4==4.14.3.
独自データ CC BY 4.0、コード MIT、外部LODの出典と利用条件は source-observations.json と index.html。
