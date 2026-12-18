# 追試の手順

2026年12月18日 資料別追補。元版は [LawLOD judge-5（固定コミット）](https://github.com/RyoNakajima421/RyoNakajima421.github.io/tree/a9f6c56420afcd23119b6027b83eebceb4facbd7/lawlod) で、利用条件はルートの LICENSE-DATA.md と LICENSE-CODE.txt を参照。今回の追加部分は再構成した分析・画面・独自の論点対応。従来のデータ、固定実験と正規URIは維持した。配布目録の evidenceSupplement に変更箇所を記録した。元版を指す記述や件数は固定実験に関するもの。新しい検証は evidence 以下を参照。

## 手元で再計算する

Python 3.10以降、外部ライブラリ不要。ZIPのままならZIP内の evidence/replay.py を先に展開し、そのファイルにZIPのパスを渡す。展開後は evidence フォルダーで次を実行する。

    python -B replay.py

全ファイルの照合、95変更の逆集計、法案を一つずつ外す集計、5条件の比較を行う。出力順は組数、発言数、複数の変更を持つ発言数、判定の異なる発言数、個別の有無が異なる発言数、変更全体のみ個別、資料のみ個別。fixed は167、123、24、5、5、22、38になる。原文や正しさの独立検証は含まない。

links.csv のキーは changeId と sourceId。167組では speechID と changeId をキーにする。original と duplicate は元の全文分析内で同じ組の最初と残りを示す。順番は優劣を表さない。追加の資料は same（元と同じ判定）、boundary（異なる判定）、additional（集計外の単一発言）、combined（複数発言をまとめた記録）、document（文書等）。元判定と補足の検索には foundation/current-reason-assessments.csv を使う。判定に異議がある場合、資料の場所、対象とした問い、代替判定、残る限界を記録し、元行を保持して別に再集計する。decisions.csv は今回の検討記録。発言本文の照合は国立国会図書館 国会会議録検索システムの [会議単位API](https://kokkai.ndl.go.jp/api.html) が返す speech の値を変換せずUTF-8でSHA-256にかける。文書等18件はこの照合の対象外。

## 司法試験問題から国会資料に進む

1. ローカル版の foundation/query.html で「民法766条」を選び「例を入力」「実行」。2017年と2022年の小問から附則の資料へ進む2行が得られる。既存の判例との結合は819条の別の実例。
2. 外部の実データで試す場合、[司法試験問題LOD](https://idea.linkdata.org/idea/idea1s4574i)（西野文人・佐藤健、2026-03-13版、CC BY 4.0）の入手先とハッシュは foundation/external-continuity-results.json の source.examSource を参照。原配布物は同梱しない。barexam.ttl と foundation/foundation.ttl と foundation/topic766.nt を同じデフォルトグラフに読み、evidence/live.rq を実行する。想定する行は join766.json の results。ローカル表示は外部原本の検査を省いた foundation/topic766.rq を使う。
3. 小問の本文に対象の語句が含まれること、同番号の記述と一致すること、法務省PDFの当該問と肢に対応することを確認。本文比較はUnicode NFKCと空白除去、句読点の統一を使用。照合値は元テキストから計算した。2019年民法問32の小問1は語句に合わない。語句の検索だけでは関連する全小問は発見できない。
4. 民法第766条第1項はe-Gov法令APIの2025年10月と2026年4月の版で語句を確認。追加RDF内の法律IDと条番号はこの分析で割り当てた。出題時点の条文同定、正答判断、判例との対応、立法の原因は扱わない。追加RDFの16トリプルは外部データを参照する独自の対応記録。既存の8例の結果と混同しない。

独自の検証記録はAI支援による。作者本人の確認、第三者の利用実績、授業効果を示すものではない。
