# -*- coding: utf-8 -*-
"""コマンドの窓（パレット）の開発用の項目をリリース（EXE）に出さない（2026-12-13 うにさん「パレットの、試しメニューもリリースには
入らない想定」・R-20261213-release）。「（試し）」の項目と「デバッグ：行の状態」（行の状態のボタンはリリースで出さない・
2026-11-23）は、EXE ではプルダウンにも書き方の読み取りにも出ない。開発版（.py）では今のまま出る。画面は使わない。"""
import unittest

import command_palette as P


class FakeApp:
    _menus = ()
    root = None

    class session:
        tabs = []


class PaletteRelease(unittest.TestCase):
    DEV_KEYS = ('emoji_less_repaint', 'row_state')

    def keys(self, frozen, environ=None):
        return [c['key'] for c in P.shown_commands(environ or {}, frozen)]

    def test_dev_items_hidden_in_exe(self):
        shown = self.keys(frozen=True)
        for key in self.DEV_KEYS:
            self.assertNotIn(key, shown)
        self.assertIn('tab', shown)
        self.assertIn('typing_check', shown)          # タイピング検査はリリースのデバッグメニューにもある

    def test_dev_items_shown_in_development(self):
        shown = self.keys(frozen=False)
        for key in self.DEV_KEYS:
            self.assertIn(key, shown)

    def test_switch(self):
        self.assertIn('emoji_less_repaint', self.keys(True, {'CN_PALETTE_DEV': '1'}))
        self.assertNotIn('emoji_less_repaint', self.keys(False, {'CN_PALETTE_DEV': '0'}))

    def test_rows_and_parse_follow_the_list(self):
        original = P.shown_commands
        try:
            P.shown_commands = lambda environ=None, frozen=None: original({}, True)
            names = [r['key'] for r in P.all_rows(FakeApp())]
            self.assertNotIn('emoji_less_repaint', names)
            self.assertIsNone(P.parse('絵文字の描き直しを減らす（試し）'))
            self.assertIsNone(P.parse('デバッグ：行の状態'))
            self.assertIsNotNone(P.parse('ルーラー'))
        finally:
            P.shown_commands = original


if __name__ == '__main__':
    unittest.main()
