# 連続性対応の現行版
旧 Foundation版は固定コミット 4a03192517374402fc50205dd0339f2087d8b3c4。
旧版の同番号差分は同一規定の証明ではない。新版の article-bridge.csv は
before_article/after_article、change_type、continuity_status、amendment_operation、
bill_version_before/bill_version_after を含む。文書位置は document_* 列に分離。
document-position-cross-source-confirmed は公布文書位置のe-Gov本文断片照合であり、
採択修正や被改正法の連続性を保証しない。adopted-operation-and-version-confirmed は
指定成分の採択修正と法令版を照合したもの。参照条項は別の関係。
source-observations.json と continuity-source-receipts.json が現行の来歴。
build.py/probe.py は旧 Foundation 版の再現用。現行の構築コードは continuity-build.py。
作者本人の確認は未記録。独立査読は認定しない。受賞判例LODの利用可否と限定再利用の有無は external-continuity-results.json を参照。

最終版の official-document-position-confirmed は衆議院公布法の文書内位置、又は採択修正・公布法の明示指示の確認。e-Gov版IDと被改正法の連続性の確認ではない。final-refinement.py が最終版構築コード。受賞判例RDFの819条2項への実参照を選択。

第8版: expanded-source-audit.json に原本ハッシュの再照合・文書位置・被改正法成分の追加検査を保存。author-review.html は作者の実際の判断を端末内で記録する支援ページであり、公開版の本人確認済み件数は0のまま。source-audit.rq は95変更の確認範囲の一覧。

第9版: 前版の未確認5変更について原案・採択修正・公布法の実照合。原案からの削除は成立条項と区別。全95変更に少なくとも一つの確認済み成分又は処分。全構成要素の完全確認ではない。final-coverage.py と expanded-source-audit.json を参照。

第10版: 旧番号の占有を理由とした未確定3成分を、改正指示の局所化と採択修正の全文再現で照合。全235行の判定範囲を row-audit-v10.csv に明示。追加成分の未確定は expanded-source-audit.json の v10ContinuityReplay を参照。本人確認0件・全成分完全認定なし。
