# -*- coding: utf-8 -*-
"""ローマ字の読み方の型ごとの一致の数（tools_local\reading_match_rate.py の count_profiles）の試験（2026-11-26）。
tools_local の道具を読むので、公開の CI の一覧（release_checks.py）には入れない。この PC の公開前の検査（RELEASE_TESTS）に入れる。
tests_romaji_table_20261126 から分けた（公開の一覧の試験を、飛ばさずに全部回る形にするため）。"""
import unittest


class Tools(unittest.TestCase):
    def test_match_by_profile(self):
        import importlib.util
        import os
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, 'tools_local', 'reading_match_rate.py')
        if not os.path.exists(path):
            path = os.path.join(os.environ.get('CN_DESK_SRC', r'C:\CorrectNote'), 'tools_local', 'reading_match_rate.py')
        spec = importlib.util.spec_from_file_location('reading_match_rate', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        import input_record
        self.addCleanup(input_record.uninstall)
        keys = tuple((c, 10.0 * i) for i, c in enumerate('xka'))
        got = mod.count_profiles([(keys, (), 'ゕ', 'romaji'), (keys, (), 'ゕ', 'kana')])
        self.assertEqual(got['ms_ime'], dict(commits=1, match=1, made=1))
        self.assertEqual(got['google']['match'], 0)                             # ヵ なので IME の読み ゕ と合わない



if __name__ == '__main__':
    unittest.main()
