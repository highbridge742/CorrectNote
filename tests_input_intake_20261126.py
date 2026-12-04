# -*- coding: utf-8 -*-
"""キー入力と IME の受け口を画面のクラスから切り出した（input_intake・2026-11-26 うにさん「よいです。進めて。」・
AI分析 11-25 版 第3章の3）。動きは変えない（中身はそのまま移した）。
・画面のクラスの同じ名前は、input_intake の同じ関数へそのまま渡す
・移した関数が使う app.py の名前は、読み込みの最後に写してある
・画面を起こさずに、受け口の関数を作り物のアプリで呼べる"""
import builtins
import unittest
from types import SimpleNamespace as NS

import app as A
import input_intake as I


def names(code):
    out = set(code.co_names)
    for const in code.co_consts:
        if hasattr(const, 'co_names'):
            out |= names(const)
    return out


class Intake(unittest.TestCase):
    def test_methods_delegate(self):
        self.assertEqual(len(I._MOVED), 7)
        for name in I._MOVED:
            method = getattr(A.CorrectNoteApp, name)
            self.assertIn('input_intake', method.__code__.co_names, name)
            self.assertTrue(callable(getattr(I, name)), name)

    def test_app_globals_are_bound(self):
        for name in I._MOVED:
            for n in names(getattr(I, name).__code__):
                if n in vars(A) and not hasattr(builtins, n):
                    self.assertIn(n, vars(I), (name, n))                # app.py の名前が見える

    def test_call_without_the_window(self):
        calls = []
        fake = NS(_strokes=NS(for_commits=lambda count: (calls.append(count) or ((('a', 1.0),), ()))))
        got = A.CorrectNoteApp._commit_strokes(fake, 1)                  # 画面のクラスの名前から
        self.assertEqual(got, I._commit_strokes(fake, 1))                 # 移した関数と同じ答え
        self.assertEqual(calls, [1, 1])


if __name__ == '__main__':
    unittest.main()
