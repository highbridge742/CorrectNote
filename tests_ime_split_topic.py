# -*- coding: utf-8 -*-
import unittest
from tests_analysis_async import initial  # isolation は無くなった（2026-11-26 補正担当）
import app,corrector,contextual_repair

class IMESplitTopicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state=initial()
        cls.tokenize=staticmethod(corrector.make_tokenizer(cls.state.store))

    def test_first_conversion_reopens_marked_word_without_rewriting_controls(self):
        rows=(('画ぞ背う\t','画像\t'),
              ('画ぞ背うを保存します。','画像を保存します。'),
              ('画ぞ背う！','画像！'),
              ('画像を保存します。','画像を保存します。'),
              ('家ぞ背う','家ぞ背う'),
              ('彼ぞ背う','彼ぞ背う'),
              ('入力茶う\t','入力中\t'),
              ('入力茶うを表示します。','入力中を表示します。'))
        for source,expected in rows:
            with self.subTest(source=source):
                row=app.correct_line(source,self.state.store,input_method='kana',
                    dict_index=self.state.dict_index,decisions=self.state.decisions,
                    context_vec=None)
                self.assertEqual(row['corrected'],expected)
                if source.startswith('画ぞ背う'):
                    self.assertEqual(row['odd_spans'],[])
        targets=contextual_repair.targets_for_line('画ぞ背う\t',self.tokenize,
            self.state.store,self.state.dict_index)
        self.assertTrue(any(t.text=='画ぞ背う' and t.require_ime_first_roundtrip for t in targets))

if __name__=='__main__':unittest.main()