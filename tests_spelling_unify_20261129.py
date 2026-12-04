# -*- coding: utf-8 -*-
"""表記ゆれの統一の挙動側（2026-11-29 06:40Z・06:46Z うにさん「予測変換の、タブ内の周囲でよく使われた単語だけ、表記ゆれを
判定します。入力時に、よく使われた語と同一で表記が違うと判定したものは、下線を付けず、候補の表記に自動補正します。根拠を表示して
いれば、表記ゆれを統一と書く。」・spelling_unify.py・CN_SPELLING_UNIFY）。
挙動側は、語を集めて子へ渡し、その行に関わる語を答えに残すところまで（直すのは補正の側 correct_line(tab_words=...)）。
・語は予測変換（F5 の行末の候補・f5_predict.around_nouns）と同じ決まり: その行の上下 AROUND_ROWS 行の名詞（2字以上）を数え、
  数の多い順・同じなら近い順に NOUNS 語まで。打った行そのものは数えない・2回以上使われた語だけ・読みは形態素の読み（平仮名）
・打った行（typed_rows）は今の周りの語。ほかの行は前の答えが使った語（tab_words_used）をもう一度（統一した形が戻らない）
・子は correct_line が tab_words を受ける時だけ渡し、渡した語のうちその行の読みに読みが出る語だけを tab_words_used に残す
  （並びを決めた形・解析の控えに残る）。その行に関わらない語が変わっても、その行の控えは変わらない
・その頼みの答えは、ほかの同じ字の行と分け合わない（shared_rows）
CN_SPELLING_UNIFY=0 で付けない。作り物の本体。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import shared_rows
import spelling_unify as SU

LINES = ['会議の資料を作ります。', '会議の時間です。', '資料を送ります。', 'かいぎをします。', '']


def fake_app(typed=(3,)):
    return NS(_prev_lines=list(LINES), _typed_order=list(typed))


class Words(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_SPELLING_UNIFY': ''})
        p.start()
        self.addCleanup(p.stop)

    def test_words_around_the_typed_row(self):
        words = SU.words_for(fake_app(), 3)
        by = {w[0]: w for w in words}
        self.assertEqual(by['会議'], ('会議', 'かいぎ', 2))
        self.assertEqual(by['資料'], ('資料', 'しりょう', 2))
        self.assertNotIn('時間', by)                                        # 1回だけ
        self.assertLessEqual(len(words), SU.limit())

    def test_the_typed_row_is_not_counted(self):
        app = fake_app()
        app._prev_lines[3] = '会議と会議と会議'
        self.assertEqual({w[0]: w[2] for w in SU.words_for(app, 3)}.get('会議'), 2)

    def test_typed_rows_get_words_others_keep_theirs(self):
        app = fake_app(typed=(3,))
        # 2026-11-30 うにさん 23:45Z カード「作り替える」（本体が形態素の表を読まない形）: 打った行の語は、本体が上下の行を
        # 付け（tab_words_rows）、子が同じ数え方で作る（tests_row_nouns_child_20261130）。前の形（CN_ROW_NOUNS_CHILD=0）は本体が作る
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': '0'}):
            got = SU.task_fields(app, 3, units_only=False)['tab_words']
        import analysis_worker as AW, row_nouns
        rows = SU.task_fields(app, 3, units_only=False)
        self.assertNotIn('tab_words', rows)
        self.assertEqual(AW._unify_rows(dict(kind='line', **rows), row_nouns.items)['tab_words'], got)
        self.assertIn(('会議', 'かいぎ'), got)
        self.assertIn(('資料', 'しりょう'), got)
        self.assertEqual(SU.task_fields(app, 1, units_only=False), {})          # 打った行ではない・前の答えも無い
        before = {'tab_words_used': [['会議', 'かいぎ']]}                      # 控えから戻した形（JSON の並び）
        self.assertEqual(SU.task_fields(app, 1, units_only=False, previous=before), {'tab_words': (('会議', 'かいぎ'),)})
        self.assertEqual(SU.task_fields(app, 3, units_only=True), {})           # 組むだけ
        with mock.patch.dict(os.environ, {'CN_SPELLING_UNIFY': '0'}):
            self.assertEqual(SU.task_fields(app, 3, units_only=False), {})

    def test_only_words_of_that_row_are_kept(self):
        words = (('会議', 'かいぎ'), ('資料', 'しりょう'))
        self.assertEqual(SU.relevant(words, 'かいぎをします。'), (('会議', 'かいぎ'),))
        more = words + (('時間', 'じかん'),)                                 # 関わらない語が増えても
        self.assertEqual(SU.relevant(more, 'かいぎをします。'), (('会議', 'かいぎ'),))
        self.assertEqual(SU.relevant(tuple(reversed(more)), 'かいぎをします。'), (('会議', 'かいぎ'),))   # 並びも同じ


class Pass(unittest.TestCase):
    def test_worker_passes_only_when_correct_line_takes_it(self):
        import analysis_worker as AW

        def old(line, store, unify=None):
            return None

        def new(line, store, tab_words=()):
            return None
        words = (('会議', 'かいぎ'),)
        self.assertFalse(AW._takes_tab_words(old))
        self.assertTrue(AW._takes_tab_words(new))
        self.assertEqual(AW._unify_extra(new, dict(tab_words=words)), dict(tab_words=words))
        self.assertEqual(AW._unify_extra(old, dict(tab_words=words)), {})
        self.assertEqual(AW._unify_extra(new, dict()), {})

    def test_the_real_correct_line_takes_them(self):
        import analysis_worker as AW
        from correction_entry import correct_line
        self.assertTrue(AW._takes_tab_words(correct_line))                 # 補正の側の受け口（batch765）

    def test_worker_keeps_the_words_of_the_row(self):
        import analysis_worker as AW
        tokens = [NS(surface='かいぎ', reading='カイギ', has_reading=True), NS(surface='を', reading='ヲ', has_reading=True),
                  NS(surface='します', reading='シマス', has_reading=True)]
        task = dict(line='かいぎをします', tab_words=(('会議', 'かいぎ'), ('資料', 'しりょう')))
        got = AW._with_used_words(dict(original='かいぎをします'), task, lambda line: tokens)
        self.assertEqual(got['tab_words_used'], (('会議', 'かいぎ'),))
        # 子のトークナイザ（corrector.make_tokenizer）は (表記, 品詞, 読み, 開始, 終了, 確定) の組を返す（写しで見つけた）
        rows = [('かいぎ', '名詞', 'かいぎ', 0, 3, True), ('を', '助詞', 'を', 3, 4, True), ('します', '動詞', 'します', 4, 7, True)]
        got = AW._with_used_words(dict(original='かいぎをします'), task, lambda line: rows)
        self.assertEqual(got['tab_words_used'], (('会議', 'かいぎ'),))

    def test_the_cache_keeps_the_words(self):
        import analysis_cache as C
        result = dict(original='かいぎをします', corrected='会議をします', analysis_status='complete',
                      tab_words_used=(('会議', 'かいぎ'),))
        back = C._unpack(C._pack(result))
        self.assertEqual(SU.kept_words(back), (('会議', 'かいぎ'),))

    def test_rows_with_words_are_not_shared(self):
        seen = []
        app = NS(_shared_rows=NS(rows=[1], has_text=lambda text: seen.append(text) or False))
        task = dict(kind='line', line='かいぎをします。', nearby=(), tab_words=(('会議', 'かいぎ'),))
        with mock.patch.object(shared_rows, 'ENABLED', True):
            self.assertIsNone(shared_rows.take_for(app, task, None, {}))
        self.assertEqual(seen, [])                                          # 分け合う答えを探しもしない


if __name__ == '__main__':
    unittest.main()
