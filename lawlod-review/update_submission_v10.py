#!/usr/bin/env python3
"""Update current draft only from a locally verified V10 release."""
import json,re,sys
from pathlib import Path
from verify_current_submission import check,sha,draft_check,ROOT
root=ROOT/"lawlod"
m,r=check(root,require_v10=True)
commit,run=sys.argv[1:3]
assert re.fullmatch(r"[0-9a-f]{40}",commit) and run.isdigit()
p=ROOT/"lawlod-review/submission-final-draft-2026-12-15.md"
s=p.read_text(encoding="utf-8")
assert "R6.11-public-projection-9-final-coverage" in s
s=s.replace("18行・14変更・8法案",f'{r["strictDirectRows"]}行・{r["strictDirectChanges"]}変更・{r["strictDirectBills"]}法案')
s=s.replace("条項同一性が未確定の3行やその他の候補は確定扱いしません。","前版の条項同一性未確定3行を、採択修正の全文再現と法令履歴で解消。235行すべての判定範囲を記録し、位置情報や狭い確認済み成分を全構成要素の確認と混同しません。全構成要素の完全確認ではないことを明示します。")
s=s.replace("R6.11-public-projection-9-final-coverage",m["edition"])
s=re.sub(r"固定コミット: [0-9a-f]{40}","固定コミット: "+commit,s)
s=re.sub(r"manifest SHA-256: [0-9a-f]{64}","manifest SHA-256: "+sha(root/"publication-manifest.json"),s)
s=re.sub(r"ZIP SHA-256: [0-9a-f]{64}","ZIP SHA-256: "+sha(root/"LawLOD_PUBLIC.zip"),s)
s=s.replace("24,857ファイル",f'{len(m["files"]):,}ファイル')
s=s.replace("公開先の匿名取得検証も上記Actionsのdeployジョブで成功（FINAL_COVERAGE_LIVE_OK）。","公開先の匿名取得検証は上記Actionsのdeployジョブの実行記録を参照。")
s=s.replace("49453965720",run)
s=s.replace("- 235行の条項橋渡し:","- 235行の判定範囲・関連根拠: https://ryonakajima421.github.io/lawlod/foundation/row-audit-v10.csv\n- 235行の条項橋渡し:")
p.write_text(s,encoding="utf-8");draft_check(root)
