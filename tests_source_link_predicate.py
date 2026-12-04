# -*- coding: utf-8 -*-
"""A source connective is valid grammar, not a completed repair candidate."""
import unittest
import reading_segments as R
from tests_analysis_async import initial

class SourceLinkPredicateTests(unittest.TestCase):
    def test_attested_te_and_de_tails_preserve_source(self):
        for text in ('データをほかんして','項目をさくじょして',
                     '機器をてんけんして','靴をはいて','服をきて','豆をにて','資料をよんで'):
            with self.subTest(text=text):self.assertTrue(R.native_source_predicate_ranges(text))

    def test_link_is_not_finite_completion_or_semantic_proof(self):
        self.assertFalse(R.completed_sahen_reading('ほかんして',allow_nonpolite=True,finite_only=True))
        self.assertFalse(R.completed_native_verb_reading('よんで',allow_nonpolite=True,require_roles=False,finite_only=True))
        self.assertFalse(R.native_object_predicate_proof('データをほかんして',4,('データ',)))

    def test_malformed_euphony_unknown_and_cut_auxiliary_do_not_borrow_link(self):
        for text in ('本をよみて','データをほかんすりて','データをほかんまし',
                     'データをほかんしますです','データをほかんしぽね','ぽねをほかんして'):
            with self.subTest(text=text):self.assertFalse(R.native_source_predicate_ranges(text))

    def test_link_source_and_independent_written_error_are_separate(self):
        import app
        # 2026-11-26 補正担当の判断: データをほかんして は うにさん 11-22「かなだけの行も漢字にするべき所は漢字」・漢語は漢字で 保管して。
        # 荷物を起きて は うにさん「間違った書き換えは紫より悪い」で、書き換えずに 起きて に紫（置いて は読みも変わり、かな入力では
        # き と い は離れたキー）
        purple={'荷物を起きて本を読みます。':'起きて'}
        for source,expected in (('データをほかんして','データを保管して'),
                                ('項目をさくじょして','項目をさくじょして'),
                                ('荷物を起きて本を読みます。','荷物を起きて本を読みます。')):
            with self.subTest(source=source):
                a=initial();r=app.correct_line(source,a.store,input_method='kana',dict_index=a.dict_index,decisions=a.decisions)
                self.assertEqual(r['corrected'],expected)
                if source in purple:
                    at=source.index(purple[source])
                    self.assertTrue(any(s<=at<e for s,e in r['odd_spans']),r['odd_spans'])
                else:
                    self.assertEqual(r['odd_spans'],[])
                self.assertEqual(r['analysis_status'],'complete')

if __name__=='__main__':unittest.main()
