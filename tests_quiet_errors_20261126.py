# -*- coding: utf-8 -*-
"""黙って捨てていたエラーを、動きを変えずに数える（quiet_errors・2026-11-26 うにさん「よいです。進めて。」・
AI分析 11-25 版 第3章の5・CN_QUIET_ERRORS）。
・捨てる動きは同じ（例外は外へ出ない）。どこで何回・どの種類を捨てたかを数える
・ファイルに書くのは開発版の印か CN_QUIET_ERRORS_LOG=1 の時だけ。書くのは時刻・場所・種類の名前だけ（文は書かない）
・app.py の `except Exception: pass` は全部 `_quiet('場所')` に置き換わっている（中身が pass だけの所は残っていない）
一時フォルダだけ。"""
import ast
import io
import os
import shutil
import tempfile
import unittest
from unittest import mock

import quiet_errors as Q


class Note(unittest.TestCase):
    def setUp(self):
        Q._counts.clear()
        self.addCleanup(Q._counts.clear)

    def test_counts_and_swallows(self):
        for _ in range(3):
            try:
                raise KeyError('本文の字')
            except Exception:
                Q.note('app.f#1')
        self.assertEqual(Q.counts(), {('app.f#1', 'KeyError'): 3})

    def test_log_only_when_enabled_and_no_message(self):
        d = tempfile.mkdtemp(prefix='cn-quiet-')
        self.addCleanup(shutil.rmtree, d, True)
        with mock.patch.object(Q.os.path, 'abspath', lambda p: os.path.join(d, 'quiet_errors.py')), \
                mock.patch.object(Q, '_log_on', None):
            try:
                raise ValueError('本文の字')
            except Exception:
                Q.note('app.g#1')
            self.assertFalse(os.path.exists(os.path.join(d, Q.LOG_NAME)))          # リリース版はログ無し
        with mock.patch.object(Q.os.path, 'abspath', lambda p: os.path.join(d, 'quiet_errors.py')), \
                mock.patch.object(Q, '_log_on', None), mock.patch.dict(os.environ, {'CN_QUIET_ERRORS_LOG': '1'}):
            try:
                raise ValueError('本文の字')
            except Exception:
                Q.note('app.g#1')
            with io.open(os.path.join(d, Q.LOG_NAME), encoding='utf-8') as f:
                text = f.read()
        self.assertIn('app.g#1\tValueError', text)
        self.assertNotIn('本文の字', text)                                            # 文は書かない

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_QUIET_ERRORS': '0'}):
            try:
                raise KeyError('x')
            except Exception:
                Q.note('app.h#1')
        self.assertEqual(Q.counts(), {})


class AppSites(unittest.TestCase):
    def test_no_silent_pass_left_in_app(self):
        here = os.path.dirname(os.path.abspath(__file__))
        src = io.open(os.path.join(here, 'app.py'), encoding='utf-8').read()
        tree = ast.parse(src)
        silent = quiet = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and isinstance(node.type, ast.Name) and node.type.id == 'Exception':
                body = node.body
                if len(body) == 1 and isinstance(body[0], ast.Pass):
                    silent += 1
                if (len(body) == 1 and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Call)
                        and getattr(body[0].value.func, 'id', None) == '_quiet'):
                    quiet += 1
        self.assertEqual(silent, 0)
        self.assertGreaterEqual(quiet, 500)
        import app
        self.assertIs(app._quiet, Q.note)


if __name__ == '__main__':
    unittest.main()
