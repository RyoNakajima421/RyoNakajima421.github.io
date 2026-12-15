import json,re,sys
from verify_current_submission import check,sha,draft_check,ROOT
p=ROOT/"lawlod-review/submission-final-draft-2026-12-15.md";root=ROOT/"lawlod"
m,r=check(root)
assert m["edition"]=="R6.11-public-projection-10-continuity-replay-judge-1"
commit,run=sys.argv[1:3];assert re.fullmatch(r"[0-9a-f]{40}",commit) and run.isdigit()
s=p.read_text(encoding="utf-8")
s=s.replace("版: R6.11-public-projection-10-continuity-replay","版: "+m["edition"]+"\nデータ版: "+r["edition"])
s=re.sub(r"固定コミット: [0-9a-f]{40}","固定コミット: "+commit,s)
s=re.sub(r"manifest SHA-256: [0-9a-f]{64}","manifest SHA-256: "+sha(root/"publication-manifest.json"),s)
s=re.sub(r"ZIP SHA-256: [0-9a-f]{64}","ZIP SHA-256: "+sha(root/"LawLOD_PUBLIC.zip"),s)
s=s.replace("24,859ファイル",f'{len(m["files"]):,}ファイル')
s=s.replace("49456247014",run)
s=s.replace("## 審査時の確認先","## 審査時の確認先\n- 作品概要・研究成果（3分）: https://ryonakajima421.github.io/lawlod/judge/index.html\n- データモデル比較（167組の根拠・再現コード）: https://ryonakajima421.github.io/lawlod/judge/comparison.json")
s=s.replace("一つの発言を関連するすべての変更の個別理由として扱うと誤解を招き得ることを示しています。","一つの発言を関連するすべての変更の個別理由として扱うと誤解を招き得ることを示しています。さらに、変更全体の個別説明分類を各発言に引き継ぐ仮定では92組中22組が資料単位判定と一致せず、38組の個別説明を拾えないことを、167組のCSVとSPARQLから再現しました。これはデータモデル間の比較であり、独立した正解や人間の調査精度・時間の測定ではありません。")
p.write_text(s,encoding="utf-8");draft_check(root)
