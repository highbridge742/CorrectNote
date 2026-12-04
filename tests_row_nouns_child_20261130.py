# -*- coding: utf-8 -*-
"""本体で形態素を使っていた3か所（F5 の予測の行の名詞・自動候補の名詞の下ごしらえ・表記ゆれの統一の語）を、子の答えに付けた
行の名詞から取る（2026-11-30 うにさん 23:45Z カード「作り替える」＝本体が形態素の表を読まない形・row_nouns・CN_ROW_NOUNS_CHILD）。
突き合わせ: 前の形（本体で形態素に掛ける）と同じ答えになること。
・子は 'line' の答えに row_nouns（行の名詞 [(表記, 読み), ...]）を付ける。数え方は前の f5_predict.row_noun_items と同じ（長い行は頭
  だけ・2字以上・数字だけでない）。子の形態素は本体と同じく「世の中の読み」（dict_index.is_world_reading）を見て数える
・本体は届いた答え（と解析の控えから戻した答え）の row_nouns を行の字で覚え、F5 の予測・自動候補はそこから数える。まだ答えの無い行は
  数えない（答えが届いたら数える）。本体は形態素に掛けない
・表記ゆれの統一の語（打った行の頼みの tab_words）は、補正の答えに関わるので、本体は上下の行を頼みに付け（tab_words_rows）、子が
  同じ数え方で語を作る（前と同じ語・同じ順）
CN_ROW_NOUNS_CHILD=0 で前の形。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

LINES = [
    '会議の資料を確認するための作った文です。',
    '資料の確認は明日の会議で行います。',
    'おてほんを見せてから資料を配ります。',
    '会議室の予約と資料の印刷をお願いします。',
    '3番線の電車で会議に向かいます。',
    '',
    'ここに打った行があります。',
    '資料と会議の予定を連絡します。',
    'パソコンで資料を作り、会議の前に送ります。',
    '会議の議事録は資料と一緒に保存します。',
    '長い行' + '、会議の資料を作ってから確認する' * 40 + '。',
]


def main_items():
    """前の形: 本体の形態素で数える（dict_index を読み込んで世の中の読みを入れた本体と同じ）。"""
    import f5_predict
    from dict_index import DictIndex
    import app
    index = DictIndex(app.DICT_INDEX_FILE)
    index.ensure_built()
    f5_predict._NOUN_MEMO.clear()
    with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': '0'}):
        return {line: f5_predict.row_noun_items(line) for line in LINES}, index


class SameAnswers(unittest.TestCase):
    def test_child_items_match_the_main_process(self):
        import row_nouns
        want, index = main_items()
        import morphology
        saved = morphology._WORLD_READING
        morphology._WORLD_READING = None              # 子と同じ（子は世の中の読みを登録しない）
        try:
            got = {line: row_nouns.child_items(line, index) for line in LINES}
        finally:
            morphology._WORLD_READING = saved
        self.assertEqual(got, {k: list(v) for k, v in want.items()})

    def test_around_nouns_and_unify_words_from_answers(self):
        import f5_predict, spelling_unify, row_nouns, tkinter as tk
        want_items, index = main_items()
        root = tk.Tk(); root.withdraw()
        self.addCleanup(root.destroy)
        text = tk.Text(root)
        text.insert('1.0', '\n'.join(LINES))
        app = NS(_prev_lines=list(LINES))
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': '0'}):
            f5_predict._NOUN_MEMO.clear()
            old_around = f5_predict.around_nouns(text, 7)
            old_words = spelling_unify.words_for(app, 6)
        row_nouns.forget()
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': ''}):
            import morphology
            calls = []
            real = morphology.tokenize
            with mock.patch.object(morphology, 'tokenize', lambda line: calls.append(1) or real(line)):
                self.assertEqual(f5_predict.around_nouns(text, 7), [])     # 答えがまだ無い行は数えない
                for line in LINES:
                    row_nouns.remember(dict(original=line, row_nouns=row_nouns.child_items(line, index)))
                calls.clear()
                self.assertEqual(f5_predict.around_nouns(text, 7), old_around)
                self.assertEqual(calls, [])                                # 本体は形態素に掛けない
            import analysis_async
            with mock.patch.object(analysis_async, 'typed_rows', lambda app: {6}):
                fields = spelling_unify.task_fields(NS(_prev_lines=list(LINES)), 6, False, None)
            self.assertNotIn('tab_words', fields)                         # 語は子が作る
            rows, k = fields['tab_words_rows']
            self.assertEqual(spelling_unify.words_from_rows(rows, k, lambda line: row_nouns.child_items(line, index)),
                             old_words)

    def test_switch_off(self):
        import f5_predict, row_nouns
        row_nouns.forget()
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': '0'}):
            f5_predict._NOUN_MEMO.clear()
            self.assertTrue(f5_predict.known_row_nouns(LINES[0]))           # 前の形: 本体で数える
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': ''}):
            self.assertEqual(f5_predict.known_row_nouns(LINES[0]), [])

    def test_saved_with_the_answer(self):
        import analysis_cache, row_nouns
        row_nouns.forget()
        result = dict(original=LINES[0], corrected=LINES[0], row_nouns=[('会議', 'かいぎ'), ('資料', 'しりょう')])
        back = analysis_cache._unpack(analysis_cache._pack(result))
        self.assertEqual([tuple(x) for x in back['row_nouns']], [('会議', 'かいぎ'), ('資料', 'しりょう')])
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': ''}):
            import f5_predict
            self.assertEqual(f5_predict.known_row_nouns(LINES[0]), [('会議', 'かいぎ'), ('資料', 'しりょう')])


class InTheChild(unittest.TestCase):
    """子の側: tab_words_rows から作った tab_words が、前の形で本体が作った語と同じ（同じ語・同じ順）。"""
    def test_unify_rows(self):
        import spelling_unify, row_nouns
        import analysis_worker as AW
        want_items, index = main_items()
        with mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': '0'}):
            old_words = spelling_unify.words_for(NS(_prev_lines=list(LINES)), 6)
        self.assertTrue(old_words)
        task = dict(kind='line', line=LINES[6], tab_words_rows=(tuple(LINES), 6))
        got = AW._unify_rows(task, lambda line: row_nouns.child_items(line, index))
        self.assertEqual(got['tab_words'], tuple((s, r) for s, r, _c in old_words))
        self.assertNotIn('tab_words_rows', got)
        self.assertEqual(AW._unify_rows(dict(kind='line', line='x'), None), dict(kind='line', line='x'))


if __name__ == '__main__':
    unittest.main()
