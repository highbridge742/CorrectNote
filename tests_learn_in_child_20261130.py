# -*- coding: utf-8 -*-
"""自動学習の形態素解析（janome の解析）を、見ているタブの子に頼む（2026-11-30 取りまとめ 01:32Z・うにさん 11-29 23:45Z カード
「作り替える」＝本体が形態素の表を読まない形・案A・analysis_async.learn_*・CN_LEARN_IN_CHILD）。
・子は learning_tokens.tokenize と同じ janome の解析をして、語ごとの（表記・品詞・基本形・活用形・読み）を返す。本体はそれで
  learn_from_text を呼ぶ（覚える所は本体の1つのまま）。覚える語は前（本体で解析）と同じ
・頼むのは子への頼みが空いている時か、見ているタブの行（打った行でない行）を頼む前。打った行の頼みより後に回す: 学習の頼みが
  出ている時に打った行が来たら、学習の頼みを取り消して打った行を先に頼む（学習は後で頼み直す）
・中（子を分け合う）で裏のタブの頼みが出ている間は出さない
・子が答えられなかった時は、本体で解析する（覚える語を落とさない）
CN_LEARN_IN_CHILD=0 で前の形（本体の別の糸で解析）。作り物の子と本物の解析。"""
import os
import tempfile
import shutil
import unittest
from types import SimpleNamespace as NS
from unittest import mock

TEXT = '\n'.join([
    '会議の資料を確認するために、明日の朝に打ち合わせをします。',
    '新しい道具を使えば、作業はもっと早く終わるはずです。',
    'パソコンで書類を作り、先生に送りました。',
    '入力の打ち間違いを直す仕組みを考えています。',
])


class Recorder:
    """learn_from_text が覚えに行く語を全部書き留める語彙（空の語彙と同じく、知らない語として受ける）。"""
    def __init__(self):
        self.added = []

    def lookup(self, reading):
        return []

    def add(self, reading, surface, category=None):
        self.added.append((reading, surface, category))
        return True


class SameWords(unittest.TestCase):
    def test_child_tokens_learn_the_same_words(self):
        import learning_tokens
        import analysis_worker as AW
        import pickle
        a, b = Recorder(), Recorder()
        n_main = learning_tokens.learn(a, TEXT, learning_tokens.tokenize(TEXT))
        rows = pickle.loads(pickle.dumps(AW._learn_tokens_task(dict(text=TEXT))))     # 子から本体へ渡る形
        n_child = learning_tokens.learn(b, TEXT, learning_tokens.unpack(rows))
        self.assertGreater(n_main, 5)
        self.assertEqual(n_main, n_child)
        self.assertEqual(a.added, b.added)                           # 同じ語・同じ順・同じ種類
        self.assertIsNone(learning_tokens.unpack(None))
        self.assertEqual(AW._learn_tokens_task(dict(text='')), [])


class FakeWorker:
    def __init__(self):
        self.serial = 0
        self.sent = []
        self.answers = {}
        self.closed = False
        self.process = NS(pid=1, is_alive=lambda: True)

    def submit(self, task, data=None):
        self.serial += 1
        self.sent.append((self.serial, task.get('kind')))
        return self.serial

    def poll(self, identifier):
        value = self.answers.pop(identifier, None)
        if isinstance(value, Exception):
            raise value
        return value

    def take_partial(self, identifier):
        return ()


class Schedule(unittest.TestCase):
    def setUp(self):
        import analysis_async as AA
        self.AA = AA
        p = mock.patch.dict(os.environ, {'CN_LEARN_IN_CHILD': '', 'CN_ANALYSIS_TRACE_LOG': '0'})
        p.start()
        self.addCleanup(p.stop)
        self.worker = FakeWorker()
        self.typed = set()
        settings = {'memory_usage': 'mid'}
        self.app = NS(_correction_worker=self.worker, _worker_state='s', _async_request=None,
                      _async_background_request=None, settings=NS(get=settings.get), _closing=False)
        for name, value in (('state_key', lambda app: 's'), ('typed_rows', lambda app: self.typed),
                            ('child_priority', lambda w, b: False)):
            m = mock.patch.object(AA, name, value)
            m.start()
            self.addCleanup(m.stop)
        for name in ('cancel_release', 'queue_release'):
            m = mock.patch.object(AA.memory_usage, name, lambda app, channel, *a: None)
            m.start()
            self.addCleanup(m.stop)

    def test_asked_when_free_and_answered(self):
        AA = self.AA
        AA.learn_offer(self.app, 'あ')
        AA.learn_offer(self.app, 'い')
        self.assertTrue(AA.learn_submit(self.app))
        self.assertEqual(self.worker.sent[-1][1], 'learn_tokens')
        self.assertTrue(AA.learn_waiting(self.app))
        self.assertFalse(AA.learn_submit(self.app))                  # 1つずつ（順番どおり）
        self.assertIsNone(AA.learn_poll(self.app))                    # まだ答えが無い
        self.worker.answers[self.worker.serial] = [('あ', '名詞,一般,*,*', 'あ', '*', 'ア')]
        text, tokens = AA.learn_poll(self.app)
        self.assertEqual(text, 'あ')
        self.assertEqual(tokens[0].surface, 'あ')
        self.assertIsNone(self.app._async_request)
        self.assertTrue(AA.learn_submit(self.app))                    # 次の分
        self.worker.answers[self.worker.serial] = []
        self.assertEqual(AA.learn_poll(self.app), ('い', []))
        self.assertFalse(AA.learn_submit(self.app))                   # もう無い

    def test_waits_for_other_requests(self):
        AA = self.AA
        AA.learn_offer(self.app, 'あ')
        self.app._async_request = (('line', 1, 2, 3, 4, False), 9)
        self.assertFalse(AA.learn_submit(self.app))                   # 子が行を解いている
        self.app._async_request = None
        self.app._async_background_request = (('background',), 8)
        self.assertFalse(AA.learn_submit(self.app))                   # 中: 裏のタブの頼みが出ている
        self.app._async_background_request = None
        self.typed.add(3)
        self.app._typed_order = [3]
        self.assertFalse(AA.learn_submit(self.app, next_row=3))       # 打った行が先
        self.assertTrue(AA.learn_submit(self.app, next_row=5))

    def test_typed_row_takes_the_child_back(self):
        AA = self.AA
        AA.learn_offer(self.app, 'あ')
        self.assertTrue(AA.learn_submit(self.app))
        self.typed.add(3)
        self.assertTrue(AA.learn_give_way(self.app, 3))               # 学習の頼みを取り消す
        self.assertIsNone(self.app._async_request)
        self.assertEqual(self.worker.sent[-1][1], 'cancel')
        self.assertFalse(AA.learn_give_way(self.app, 3))
        self.assertTrue(AA.learn_submit(self.app, next_row=5))        # 後で頼み直す（同じ分）
        self.worker.answers[self.worker.serial] = []
        self.assertEqual(AA.learn_poll(self.app), ('あ', []))

    def test_child_error_falls_back_to_the_main_process(self):
        AA = self.AA
        AA.learn_offer(self.app, 'あ')
        AA.learn_submit(self.app)
        self.worker.answers[self.worker.serial] = RuntimeError('boom')
        text, tokens = AA.learn_poll(self.app)
        self.assertEqual(text, 'あ')
        self.assertIs(tokens, AA.LEARN_IN_MAIN)

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_LEARN_IN_CHILD': '0'}):
            self.assertFalse(self.AA.learn_on())


if __name__ == '__main__':
    unittest.main()
