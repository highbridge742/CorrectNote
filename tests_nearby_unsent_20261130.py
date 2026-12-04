# -*- coding: utf-8 -*-
"""補正が上下の行の語を使わない間は（うにさん 11-19・11-21「補正は1行の中だけで決まる」・correction_entry の CN_NEARBY_WORDS_OFF）、
行の頼みに上下の行の語を付けない（2026-11-30 取りまとめ 22:21Z「4. 同じ字の行の答えの分け合いがタブをまたいでも効いているか」・
analysis_async.nearby_unused・CN_NEARBY_SEND）。
写し（作った3タブ・130行・違う字は18）: 子への行の頼みは 34（同じ字なのに上下の語が違うので、分け合いの鍵 analysis_context.signature が
合わなかった）。子は渡された上下の語を捨てて解くので、付けなくても答えは同じ。付けなければ、同じ字の行は同じ鍵になり、分け合える。
・見ているタブの行・裏のタブの行のどちらも、上下の行の語は () にする
・CN_NEARBY_WORDS_OFF=0（補正が上下の語を使う形）の時は今まで通り付ける
CN_NEARBY_SEND=0 で前の形（いつも付ける）。作り物のアプリ。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_async as AA


class Unsent(unittest.TestCase):
    def app(self):
        settings = {'input_method': 'kana'}
        lines = ['会議の資料です。', '明日の予定です。', '会議の資料です。']
        a = NS(_prev_lines=lines, _analyze_ctx={}, settings=NS(get=settings.get), recent_words=None,
               _attested_surfaces={}, _analyze_text='\n'.join(lines))
        a._nearby_words_for = lambda i: (('予定', 'よてい'),) if i != 1 else (('会議', 'かいぎ'),)
        return a

    def task(self, env, i=0):
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(AA.input_work, 'line_readings', lambda app, i, lines: ()), \
                mock.patch.object(AA.input_work, 'line_calculations', lambda app, i, lines: ()), \
                mock.patch.object(AA, 'defer_heavy', lambda app, i: False), \
                mock.patch.object(AA, '_unify_fields', lambda app, i, u, p=None: {}):
            return AA.line_task(self.app(), i, dict(original='x', corrected='x'), False)

    def test_not_sent_while_the_corrector_ignores_them(self):
        self.assertEqual(self.task({'CN_NEARBY_SEND': '', 'CN_NEARBY_WORDS_OFF': ''})['nearby'], ())
        self.assertTrue(AA.nearby_unused())

    def test_sent_when_the_corrector_reads_them(self):
        self.assertEqual(self.task({'CN_NEARBY_SEND': '', 'CN_NEARBY_WORDS_OFF': '0'})['nearby'], (('予定', 'よてい'),))

    def test_switch_off(self):
        self.assertEqual(self.task({'CN_NEARBY_SEND': '0', 'CN_NEARBY_WORDS_OFF': ''})['nearby'], (('予定', 'よてい'),))

    def test_same_text_rows_share_one_key(self):
        from analysis_context import signature
        with mock.patch.dict(os.environ, {'CN_NEARBY_SEND': '', 'CN_NEARBY_WORDS_OFF': ''}):
            a, b = self.task({}, 0), self.task({}, 2)
        self.assertEqual(signature(a['nearby'], a['readings'], a['calculations'], a['previous_line']),
                         signature(b['nearby'], b['readings'], b['calculations'], b['previous_line']))

    def test_between_rows_hooks_still_run(self):
        # 上下の語を作る所（app._nearby_words_for）に、子の合間の合図（待っている F5・オンマウスを開く）も掛かっていた。
        # 付けない時も合図は出す（2026-11-30・tests_f5_async_20261123 の画面の1件が落ちて分かった）
        calls = []
        a = self.app()
        a._between_rows_hooks = lambda: calls.append(1)
        with mock.patch.dict(os.environ, {'CN_NEARBY_SEND': '', 'CN_NEARBY_WORDS_OFF': ''}),                 mock.patch.object(AA.input_work, 'line_readings', lambda app, i, lines: ()),                 mock.patch.object(AA.input_work, 'line_calculations', lambda app, i, lines: ()),                 mock.patch.object(AA, 'defer_heavy', lambda app, i: False),                 mock.patch.object(AA, '_unify_fields', lambda app, i, u, p=None: {}):
            task = AA.line_task(a, 0, dict(original='x', corrected='x'), False)
        self.assertEqual(task['nearby'], ())
        self.assertEqual(calls, [1])

    def test_the_corrector_still_drops_them(self):
        import inspect
        import correction_entry
        src = inspect.getsource(correction_entry.correct_line)
        self.assertIn("CN_NEARBY_WORDS_OFF", src)                          # 子の側で捨てる決まりが残っている


if __name__ == '__main__':
    unittest.main()
