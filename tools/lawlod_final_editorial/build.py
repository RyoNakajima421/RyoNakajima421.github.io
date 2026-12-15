import html,json,shutil,sys
from pathlib import Path
from urllib.parse import urlsplit,unquote
from bs4 import BeautifulSoup
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"lawlod_ui"))
from finalize import verify,pack,sha
BASE=Path("lawlod");OUT=Path(sys.argv[1])
PIN="9958b2b96b34e0246c09d7bef3c7b7bf9924882c624b8b37491b1c64ebbea325";PREV="R6.11-public-projection-10-continuity-replay-judge-1";ED="R6.11-public-projection-10-continuity-replay-judge-2"
assert sha((BASE/"publication-manifest.json").read_bytes())==PIN
m=verify(BASE);assert m["edition"]==PREV
shutil.copytree(BASE,OUT)
p=OUT/"judge/index.html";s=p.read_text(encoding="utf-8")
def insert(anchor,fragment):
    global s
    assert s.count(anchor)==1,anchor
    s=s.replace(anchor,fragment+anchor,1)
# Preserve the compact research-first entry; the author's account comes before reuse/quality.
insert('<section><h2>3. 法律の外へつながる</h2>',"<section id=\"author-motivation\"><h2>制作動機と制作過程で学んだこと</h2><p>ニュースで法律案の成立や国会での修正について知る中で、具体的にどの条文がどのように変更され、なぜそのような変更が行われたのか、より深く知りたいと思うことがありました。しかし、法案や国会会議録などの資料は公開されているものの、個々の変更とその理由を結び付けて調べることは容易ではありませんでした。</p><p>そこで、既に公開されている情報を結び付けることで、法律が形作られていく過程を、自分自身も含め、誰もがより身近に理解できるようにしたいと考え、LawLODの制作に取り組みました。</p><p>制作過程では、変更と理由を単純に結び付けるだけでなく、同じ国会発言でも変更ごとに説明できる範囲が異なること、同じ条番号でも法改正によって別の規定を指す場合があることに着目し、データの構造と検証方法を見直しました。情報のつながりだけでなく、その根拠と限界を表すことも重要だと学びました。企画・改善方針・公開判断は作者が担当し、資料収集・整理・実装・照合・検証にはAIを活用しました。</p></section>")
insert('<section><h2>4. 根拠・再利用・限界</h2>',"<p>再利用元：<a href=\"https://idea.linkdata.org/idea/idea1s4030i\">日本の判例データ（2024年度最優秀賞）</a>、<a href=\"https://idea.linkdata.org/idea/idea1s4574i\">司法試験問題LOD（2025年度プログレス賞）</a>。民法819条を介した対象限定の実データ結合であり、判決が修正の原因であることを示すものではありません。</p><section id=\"public-use\"><h2>市民・学習・研究への活用</h2><p>市民がニュースから一次資料へさかのぼる調査、公民科・探究学習で法律の成立過程を比較する教材、研究者・開発者による法令や国会発言の横断分析に再利用できます。教員の働き方改革を題材とした20〜30分の教材には、公式資料と照合用の解答が付属しています。これらは作者側の利用例であり、授業実施・教育効果・独立した第三者の利用は未確認です。</p><p><a href=\"../reuse-study/lesson.html\">教員の働き方改革の探究教材</a> ／ <a href=\"../review/closure/index.html\">教育・報道・研究の利用例</a></p></section>")
insert('</main>',"<section id=\"continuity-policy\"><h2>公開と更新</h2><p>応募規定の公開期間である2027年3月31日まで公開・ダウンロード可能な状態を維持する方針です。GitHub Pagesでの静的公開、固定版ZIP、SHA-256の照合、週次の匿名取得監査を組み合わせています。既存識別子を保持し、新たな公式資料の追加は根拠・差分・版を記録して行える設計です。第222回国会の成立法案台帳1件の追加は実証済みですが、新規変更理由の追加や全会期自動更新、将来の無停止公開を保証するものではありません。</p><p><a href=\"../UPDATE_GUIDE.md\">更新・再生成の手順</a> ／ <a href=\"../review/append-222-receipt.json\">第222回国会の追加記録</a> ／ <a href=\"https://github.com/RyoNakajima421/RyoNakajima421.github.io/actions/workflows/lawlod-continuity-audit.yml\">公開継続監査の記録</a></p></section>")
p.write_text(s,encoding="utf-8")
for n,v in m["files"].items():
    if n!="judge/index.html":assert sha((OUT/n).read_bytes())==v["sha256"],n
dom=BeautifulSoup(p.read_bytes(),"html.parser")
for selector in ("#author-motivation","#public-use","#continuity-policy"):
    assert len(dom.select(selector))==1,selector
for a in dom.select("a[href],link[href]"):
    u=urlsplit(a["href"])
    if u.scheme or u.netloc or not u.path:continue
    dest=(p.parent/unquote(u.path)).resolve()
    assert dest.is_relative_to(OUT.resolve())
    if dest.is_dir():dest=dest/"index.html"
    assert dest.is_file(),u.path
m.update(edition=ED,previousManifestSha256=PIN,editorialRevision={"authorMotivationConfirmedInConversation":True,"changedPublicFiles":["judge/index.html"],"sourceDataUnchanged":True,"independentHumanReview":False})
m=pack(OUT,m)
assert len(m["files"])==24865
print("FINAL_EDITORIAL_OK",m["edition"],sha((OUT/"publication-manifest.json").read_bytes()),sha((OUT/"LawLOD_PUBLIC.zip").read_bytes()),flush=True)
