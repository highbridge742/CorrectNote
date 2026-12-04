# -*- coding: utf-8 -*-
"""品詞の区切りの頼み（plans・boundary_colors）は、子が長く解いている本体の行を取り消さない（2026-11-28・
CN_PLANS_KEEP_LONG_ROW）。

区切り5（本体の糸で子を待つ所・子の行を取り消す所を探す）で見つけた: 見えている行の品詞の区切りが無い時の頼み
（analysis_async.plans_ask）は、子が解いている本体の行を取り消して先に出していた（11-28 の記録でも1回）。行が短ければ
すぐ頼み直せるが、1行5〜30秒の重い行は、スクロールのたびに初めからになる（一覧の件 CN_DROPDOWN_ASK_NO_SUPERSEDE と同じ形）。
頼んでから PLANS_KEEP_ROW_S 以上たった本体の行は取り消さず、この回は頼まない（区切りは行の答えと一緒に届くか、解析が
済んでから作る＝boundary_colors の _plans_given_up のいつもの道）。短い行は今までどおり譲る。
作り物の本体と子だけ。窓は作らない。"""
import os
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_async as A


def fake(age):
    app = NS(_async_request=(('line', 'w', 'd', 't', 3, False), 5), _async_request_at=time.monotonic() - age,
             _correction_worker=NS(closed=False, process=NS(is_alive=lambda: True)))
    return app


class PlansKeepRow(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_PLANS_KEEP_LONG_ROW': ''})
        p.start()
        self.addCleanup(p.stop)
        for name, value in (('CHILD_CANDIDATES', True), ('child_alive', lambda a: True),
                            ('_request', lambda a, task, scope: 9)):
            q = mock.patch.object(A, name, value)
            q.start()
            self.addCleanup(q.stop)

    def test_long_row_is_kept(self):
        app = fake(age=5.0)
        with mock.patch.object(A, 'cancel_foreground_request') as cancel:
            self.assertIsNone(A.plans_ask(app, ['x']))
        cancel.assert_not_called()

    def test_short_row_still_gives_way(self):
        app = fake(age=0.1)
        with mock.patch.object(A, 'cancel_foreground_request') as cancel:
            self.assertIsNotNone(A.plans_ask(app, ['x']))
        cancel.assert_called_once()

    def test_switch_off_is_the_old_form(self):
        app = fake(age=5.0)
        with mock.patch.dict(os.environ, {'CN_PLANS_KEEP_LONG_ROW': '0'}), \
                mock.patch.object(A, 'cancel_foreground_request') as cancel:
            self.assertIsNotNone(A.plans_ask(app, ['x']))
        cancel.assert_called_once()


if __name__ == '__main__':
    unittest.main()
