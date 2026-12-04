# -*- coding: utf-8 -*-
"""簡易入力で、行頭の F5 の予測を選んで入れた後に続けて出る予測（predict_chain）があっても、字のキーは簡易入力の欄へ
入る（2026-11-28 11:34 JST うにさん「簡易入力で、行頭をF5から選択し挿入したあと、次の予測候補が出ると、キーボードの文字を
打っても入れられない」・CN_PREDICT_CHAIN_QUICK_NO_FOCUS）。

続けて出す一覧は、本文の欄では焦点を取らない形（11-21 14:36Z「予測決定後に出す予測は、候補がフォーカスしていない状態に
する」・CN_PREDICT_CHAIN_NO_FOCUS）にしてあったが、簡易入力の欄（owner='quick'）だけ前の形（焦点を一覧へ移す）のまま
だった。一覧が焦点を取ると、打った字は一覧の上で捨てられて簡易入力の欄へ入らない。
・簡易入力でも焦点を取らない形で出す。字のキーは一覧を閉じて欄へそのまま入る（auto_candidates.on_key が欄より先に見る）
・一覧をクリックして選んだ後の焦点は、簡易入力の欄へ戻す（本体のメモ欄へ移さない）
作り物の本体・作り物の欄だけ。窓は作らない（簡易入力の流れの確かめは写しのアプリで別に見る）。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import auto_candidates as AC
import predict_chain as PC


class Box:
    """作り物の欄（insert・字・bindtags）。"""

    def __init__(self, text='・'):
        self.text = text
        self.tags = ('Text', '.', 'all')

    def winfo_exists(self):
        return 1

    def index(self, i):
        return '1.%d' % len(self.text)

    def get(self, a, b=None):
        return ''

    def bindtags(self, tags=None):
        if tags is None:
            return self.tags
        self.tags = tuple(tags)


def _python_text_position(widget, index):     # predict_chain は本体のモジュールの同じ名前の関数を引く
    return 1, 1


class FakeApp:
    pass


def fake_app(widget):
    seen = []
    app = FakeApp()
    app._closing, app._dropdown, app._auto_scroll_hold = False, None, False
    app.root = NS(focus_get=lambda: widget)
    app._f5_predict_open = lambda w, row, col, owner: (seen.append((owner, app._dropdown_passive)), True)[1]
    return app, seen


class QuickChain(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_PREDICT_CHAIN_QUICK_NO_FOCUS': '', 'CN_PREDICT_CHAIN': '',
                                         'CN_PREDICT_CHAIN_RIGHT_EMPTY': '', 'CN_PREDICT_CHAIN_NO_FOCUS': ''})
        p.start()
        self.addCleanup(p.stop)
        for name, value in (('jump_held', lambda a: False), ('passive', lambda a: None)):
            q = mock.patch.object(AC, name, value)
            q.start()
            self.addCleanup(q.stop)

    def open(self, widget, app):
        return PC._open(app, widget, 'quick', None, widget.index('insert'))

    def test_quick_chain_does_not_take_the_focus(self):
        box = Box()
        app, seen = fake_app(box)
        self.assertTrue(self.open(box, app))
        self.assertEqual(seen, [('quick', 'line_end')])                # 焦点を取らない形
        self.assertEqual(box.bindtags()[0], AC.TAG)                     # 字のキーは欄より先に on_key が見る（閉じて欄へ渡す）

    def test_old_form_takes_the_focus(self):
        box = Box()
        app, seen = fake_app(box)
        with mock.patch.dict(os.environ, {'CN_PREDICT_CHAIN_QUICK_NO_FOCUS': '0'}):
            self.assertTrue(self.open(box, app))
        self.assertEqual(seen, [('quick', None)])

    def test_main_cursor_watch_does_not_close_the_quick_list(self):
        # 写しのアプリで: 続けて出した簡易入力の一覧が、0.4秒ほどで本体のメモ欄のカーソルの見張り（cursor_changed）に
        # 「行末を離れた」と見られて閉じていた（一覧の場所は簡易入力の欄のもの）
        quick, editor = Box(), Box()
        closed = []
        parts = dict(passive='line_end', where=('quick', 1), focus_target=quick)
        app = NS(editor=editor, _dropdown='dd', _dropdown_parts=parts)
        with mock.patch.object(AC, 'passive', lambda a: parts), mock.patch.object(AC, 'close', lambda a: closed.append(1)), \
                mock.patch.object(AC, '_where', lambda w: ('editor', 5)), mock.patch.object(AC, 'line_end_on', lambda a: False), \
                mock.patch.object(AC, 'noun_warm_anywhere', lambda: False):
            AC.cursor_changed(app, editor)
        self.assertEqual(closed, [])

    def test_click_in_the_list_gives_the_focus_back_to_the_quick_box(self):
        focused = []
        box = NS(focus_set=lambda: focused.append('quick'))
        editor = NS(focus_set=lambda: focused.append('editor'))
        binds = {}
        lb = NS(bind=lambda seq, fn, add=None: binds.setdefault(seq, fn))
        dd = NS(bind=lambda *a, **k: None)
        app = NS(editor=editor, result_view=None, root=NS(focus_get=lambda: lb, after_idle=lambda fn: fn()))
        AC.popup_made(app, dd, dict(lb=lb, passive='line_end', focus_target=box))
        binds['<ButtonRelease-1>'](None)
        self.assertEqual(focused, ['quick'])


if __name__ == '__main__':
    unittest.main()
