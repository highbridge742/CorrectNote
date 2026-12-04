# -*- coding: utf-8 -*-
"""タブの見出しの幅合わせ（_fit_tab_labels）で、同じ字の幅を何度も測らない（2026-12-01 取りまとめ 15:10Z「答えを変えずに軽く
できる所」・本体の止まり・CN_TAB_FIT_MEASURE_MEMO）。写しの測り: タブを替えた時の幅合わせが1回最長125ms。収まる幅を1字ずつ
下げて探すたびに、全部のタブの名前をフォントで測り直していた（19タブ×下げる回数）。
・同じ字（印＋名前）の幅は1回の幅合わせの中で1回だけ測る
・決まる上限は前と同じ
CN_TAB_FIT_MEASURE_MEMO=0 で前の形。Tk の窓は作らない（作り物の部品）。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app


class FakeFont:
    calls = []

    def __init__(self, font=None):
        pass

    def measure(self, text):
        FakeFont.calls.append(text)
        return sum(14 if ord(c) > 0x2000 else 7 for c in text)


def widget(**kw):
    return NS(cget=lambda name: kw.get(name, ''), winfo_reqwidth=lambda: kw.get('req', 16),
              winfo_width=lambda: kw.get('width', 0))


class TabFitMemo(unittest.TestCase):
    def run_fit(self, mode):
        names = ['会議の資料と議事録のまとめ%d' % i for i in range(19)]
        tabs = [dict(saved=True) for _ in names]
        cache = [dict(label=widget(font='TkDefaultFont', padx=4), close=widget(req=16)) for _ in names]
        refreshed = []
        fake = NS(_tab_fit_job=None, _tab_widgets=cache, _tab_viewport=widget(width=1200),
                  session=NS(tabs=tabs, active=0), _dirty=False, _tab_plus=widget(req=20),
                  _tab_full_name=lambda tab, active: names[tabs.index(tab)],
                  _refresh_tab_bar=lambda: refreshed.append(1))
        FakeFont.calls = []
        with mock.patch.dict(os.environ, {'CN_TAB_FIT_MEASURE_MEMO': mode, 'CN_TAB_LABEL': ''}), \
                mock.patch('tkinter.font.Font', FakeFont):
            app.CorrectNoteApp._fit_tab_labels(fake)
        return getattr(fake, '_tab_char_limit', None), list(FakeFont.calls)

    def test_each_text_measured_once(self):
        limit_new, calls_new = self.run_fit('')
        limit_old, calls_old = self.run_fit('0')
        self.assertEqual(limit_new, limit_old)                    # 決まる上限は同じ
        self.assertIsNotNone(limit_new)
        self.assertEqual(len(calls_new), len(set(calls_new)))     # 同じ字は1回だけ
        self.assertLess(len(calls_new), len(calls_old))


if __name__ == '__main__':
    unittest.main()
