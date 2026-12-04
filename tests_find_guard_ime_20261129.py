# -*- coding: utf-8 -*-
"""本文を打った直後の Ctrl+F・Ctrl+H で、検索の窓を遅らせて出すのは、IME が変換中の時だけにする（2026-11-29・
CN_FIND_GUARD_IME）。

11-29 03:19Z うにさん「検索欄を出してすぐに文字を打つと、無変換で確定される。」。写し（作った文）で Ctrl+F の道
（_open_find_dialog_guarded）を記録すると（tests_find_open_ime_20261129）、本文を打ってから 0.35秒以内の Ctrl+F は、
窓を出すのを 0.44秒遅らせ、窓に焦点が移るのは押してから 0.57〜0.6秒後だった。その間に打った字は本文の欄の IME に入り、
窓へ焦点が移る時に IME が変換前のまま確定する（IME は焦点が移ると変換中の字を確定する）。
遅らせる決まりは「IME の確定の操作が Ctrl+F に割り当てられていて、変換中に押すと窓が焦点を奪い字が欠けた」ため
（_FIND_GUARD_SECONDS の注）で、打った時刻を目安にしていた（変換中かを知る手段が無いとしていた）。今は ime_watch で
変換中かが分かる。
・押した時に IME が変換中でなければ、すぐに出す（打った直後でも）
・変換中なら、変換が終わる（確定・取り消し）まで待ってから出す（最長 FIND_IME_WAIT_S 秒。過ぎたら出す）
・変換中かが分からない時（ime_watch が使えない）は前の形（時刻で遅らせる）
CN_FIND_GUARD_IME=0 で前の形。作り物の本体だけ。窓は作らない。"""
import os
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app
import ime_watch


class Root:
    def __init__(self, focus):
        self.focus = focus
        self.later = []

    def focus_get(self):
        return self.focus

    def after(self, ms, fn):
        self.later.append((ms, fn))
        return 'job%d' % len(self.later)


class Editor:
    def winfo_id(self):
        return 1234

    def winfo_toplevel(self):
        return None


def fake():
    editor = Editor()
    opened = []
    a = NS(editor=editor, root=Root(editor), _last_editor_change_at=time.monotonic(),
           _FIND_GUARD_SECONDS=app.CorrectNoteApp._FIND_GUARD_SECONDS,
           FIND_IME_WAIT_S=getattr(app.CorrectNoteApp, 'FIND_IME_WAIT_S', 1.5),
           FIND_IME_POLL_MS=getattr(app.CorrectNoteApp, 'FIND_IME_POLL_MS', 40))
    a._drop_quick_topmost = lambda: None
    a.open_find_dialog = lambda replace=False: opened.append(replace)
    a._find_guard_wait = lambda replace, until: app.CorrectNoteApp._find_guard_wait(a, replace, until)
    return a, opened


class Guard(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_FIND_GUARD_IME': ''})
        p.start()
        self.addCleanup(p.stop)

    def test_not_composing_opens_at_once(self):
        a, opened = fake()
        with mock.patch.object(ime_watch, 'composition_active', lambda hwnd: False), \
                mock.patch.object(ime_watch, 'HAS_SUPPORT', True):
            app.CorrectNoteApp._open_find_dialog_guarded(a, False)
        self.assertEqual(opened, [False])                       # 打った直後でも、その場で出す
        self.assertEqual(a.root.later, [])

    def test_composing_waits_until_the_composition_ends(self):
        a, opened = fake()
        composing = [True]
        with mock.patch.object(ime_watch, 'composition_active', lambda hwnd: composing[0]), \
                mock.patch.object(ime_watch, 'HAS_SUPPORT', True):
            app.CorrectNoteApp._open_find_dialog_guarded(a, True)
            self.assertEqual(opened, [])
            for _ in range(3):                                  # まだ変換中
                ms, fn = a.root.later.pop(0)
                fn()
            self.assertEqual(opened, [])
            composing[0] = False                                # 確定した
            ms, fn = a.root.later.pop(0)
            fn()
        self.assertEqual(opened, [True])
        self.assertEqual(a.root.later, [])

    def test_long_composition_opens_after_the_limit(self):
        a, opened = fake()
        a.FIND_IME_WAIT_S = 0.0
        with mock.patch.object(ime_watch, 'composition_active', lambda hwnd: True), \
                mock.patch.object(ime_watch, 'HAS_SUPPORT', True):
            app.CorrectNoteApp._open_find_dialog_guarded(a, False)
            while a.root.later:
                ms, fn = a.root.later.pop(0)
                fn()
        self.assertEqual(opened, [False])

    def test_switch_off_is_the_old_form(self):
        a, opened = fake()
        with mock.patch.dict(os.environ, {'CN_FIND_GUARD_IME': '0'}), \
                mock.patch.object(ime_watch, 'composition_active', lambda hwnd: False), \
                mock.patch.object(ime_watch, 'HAS_SUPPORT', True):
            app.CorrectNoteApp._open_find_dialog_guarded(a, False)
        self.assertEqual(opened, [])                            # 前の形: 打った直後は時刻で遅らせる
        self.assertEqual(len(a.root.later), 1)


if __name__ == '__main__':
    unittest.main()
