# -*- coding: utf-8 -*-
"""閉じる途中で止まった時に、どこで止まったかを残す（2026-12-01 取りまとめ・CN_CLOSE_WATCH・close_watch）。
・閉じ終わらないまま CLOSE_WATCH_S たつと、全部の糸の呼び出しの並び（関数の名前だけ）を close_hang_log.txt に書く
・閉じ終われば何も書かない
・app._on_close は閉じ始めに見張りを立て、閉じ終わりに外す（止まった所が残る）
・最後の守り（CN_CLOSE_GUARD）: CLOSE_GUARD_S たっても閉じ終わらなければ、子を終わらせてから本体も終わる。書き出しの間は待つ
・閉じる時、学習が済んだら書き出しの前に解析の子を止める（CN_CLOSE_STOP_CHILDREN_EARLY・tests_close_children_early_20261201）
CN_CLOSE_WATCH=0 で前の形（見張らない）。写しのフォルダだけに書く。"""
import os
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

import close_watch as W


class Watch(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-close-watch-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.dict(os.environ, {'CN_CLOSE_WATCH': ''})
        p.start()
        self.addCleanup(p.stop)

    def log(self):
        path = os.path.join(self.dir, W.LOG_NAME)
        return open(path, encoding='utf-8').read() if os.path.exists(path) else ''

    def test_stuck_close_writes_where(self):
        watch = W.Watch(self.dir, after_s=0.2, repeat=1).start()

        def stuck_in_close():
            time.sleep(0.6)
        stuck_in_close()
        watch.thread.join(2)
        text = self.log()
        self.assertIn('close not finished', text)
        self.assertIn('stuck_in_close', text)                 # 止まった所の関数の名前

    def test_finished_close_writes_nothing(self):
        watch = W.Watch(self.dir, after_s=0.3, repeat=2).start()
        watch.finish()
        watch.thread.join(2)
        self.assertEqual(self.log(), '')

    def test_app_on_close_wires_the_watch(self):
        import app
        started = []

        class Fake:
            def finish(self):
                started.append('finish')
        with mock.patch.object(W, 'start', lambda folder, pids=(): started.append('start') or Fake()):
            a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
            # 閉じる処理の中身は作り物にしない: 見張りの始め・終わりだけを見る（_on_close の頭で始め、最後に外す）
            with mock.patch.object(app.CorrectNoteApp, '_on_close_inner', lambda self: started.append('inner'), create=True):
                app.CorrectNoteApp._on_close(a)
        self.assertEqual(started, ['start', 'inner', 'finish'])

    def test_guard_ends_children_then_main(self):
        ended = []
        watch = W.Watch(self.dir, after_s=10, repeat=0, guard_s=0.2, save_wait_s=1.0,
                        exit_fn=lambda: ended.append('exit'), kill_fn=lambda pid: ended.append(pid))
        watch.pids = [111, 222]
        watch.start()
        watch.thread.join(3)
        self.assertEqual(ended, [111, 222, 'exit'])                # 子を終わらせてから本体
        self.assertIn('close guard', self.log())

    def test_guard_waits_while_saving(self):
        ended = []
        watch = W.Watch(self.dir, after_s=10, repeat=0, guard_s=0.2, save_wait_s=5.0,
                        exit_fn=lambda: ended.append('exit'), kill_fn=lambda pid: ended.append(pid))
        watch.phase = 'saving'
        watch.start()
        time.sleep(0.8)
        self.assertEqual(ended, [])                                # 書いている間は切らない
        watch.phase = 'saved'
        watch.thread.join(8)
        self.assertEqual(ended, ['exit'])

    def test_guard_switch_off(self):
        ended = []
        with mock.patch.dict(os.environ, {'CN_CLOSE_GUARD': '0'}):
            watch = W.Watch(self.dir, after_s=0.1, repeat=1, guard_s=0.2, exit_fn=lambda: ended.append('exit'))
            watch.start()
            watch.thread.join(2)
        self.assertEqual(ended, [])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_CLOSE_WATCH': '0'}):
            self.assertIsNone(W.start(self.dir))


if __name__ == '__main__':
    unittest.main()
