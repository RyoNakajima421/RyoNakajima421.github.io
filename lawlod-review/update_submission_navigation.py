import re,sys
from verify_current_submission import check,sha,draft_check,ROOT
p=ROOT/"lawlod-review/submission-final-draft-2026-12-15.md";root=ROOT/"lawlod"
m,r=check(root);assert m["edition"]=="R6.11-public-projection-10-continuity-replay-judge-4"
commit,run=sys.argv[1:3];assert re.fullmatch(r"[0-9a-f]{40}",commit) and run.isdigit()
s=p.read_text(encoding="utf-8");assert "版: R6.11-public-projection-10-continuity-replay-judge-3" in s
s=s.replace("版: R6.11-public-projection-10-continuity-replay-judge-3","版: "+m["edition"],1)
s=re.sub(r"固定コミット: [0-9a-f]{40}","固定コミット: "+commit,s)
s=re.sub(r"manifest SHA-256: [0-9a-f]{64}","manifest SHA-256: "+sha(root/"publication-manifest.json"),s)
s=re.sub(r"ZIP SHA-256: [0-9a-f]{64}","ZIP SHA-256: "+sha(root/"LawLOD_PUBLIC.zip"),s)
s=s.replace("49470041180",run)
p.write_text(s,encoding="utf-8");draft_check(root)
