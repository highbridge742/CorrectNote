# -*- coding: utf-8 -*-
"""解析が進んでいる間は「未解析の行が残っています」を下の帯に出さない（2026-11-28・CN_PENDING_NOTE_PROGRESS）。

うにさん 11-28 01:33 JST「解析の動きがすこしおかしい…進んではいるが、何かのメッセージが一瞬だけ出るのを繰り返している」。
写しで下の帯の字を記録すると、解析中の 9〜27秒の間、1秒ごとに「未解析の行が残っています：解析の答えを待っています」が
出て、30ms 後に「解析中… n/m 行」へ戻るのを繰り返していた（見張り _watch_pending_marks が1秒ごとに知らせを書き、解析の
小分け _analyze_chunk が字が違うので書き戻す）。知らせは止まった時のためのもの（10-19「未解析の行番号が表示され続けて
いた」）なので、解析が進んでいる間（進み具合がこの PENDING_NOTE_S の間に動いた）は出さない。止まった時は出し、進み具合が
同じ間は小分けが書き戻さない（知らせが残る）。作り物の本体だけ・窓は作らない。"""
import os
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app

A = app.CorrectNoteApp
WAIT = '解析の答えを待っています'


class Status:
    def __init__(self, text=''):
        self.text = text
        self.writes = []

    def cget(self, key):
        return self.text

    def config(self, text=None, **kw):
        if text is not None:
            self.text = text
            self.writes.append(text)


class Root:
    def after(self, ms, fn):
        return 'job'


def fake(pos=10, progress='解析中… 10/600 行'):
    a = NS(_closing=False, status=Status(progress), root=Root(), _analyze_pos=pos, _analyze_todo=list(range(600)),
           _pending_marks_since=time.monotonic() - 60, _pending_note_shown=None, NO_ANALYSIS_SCHEDULED='x',
           PENDING_NOTE_S=A.PENDING_NOTE_S, PENDING_WATCH_MS=A.PENDING_WATCH_MS)
    a._visible_rows_pending = lambda: True
    a._analysis_wait_reason = lambda: WAIT
    a._queue_status_visibility = lambda: None
    a._restart_stalled_analysis = lambda: None
    a._watch_pending_marks = lambda: None
    return a


def watch(a):
    A._watch_pending_marks(a)


class PendingNote(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_PENDING_NOTE_PROGRESS': ''})
        p.start()
        self.addCleanup(p.stop)

    def test_no_note_while_the_analysis_moves(self):
        a = fake()
        watch(a)                                 # 1回目: 進み具合を控える
        for pos in range(11, 20):
            a._analyze_pos = pos
            watch(a)
        self.assertEqual(a.status.writes, [])

    def test_note_when_it_stops(self):
        a = fake()
        watch(a)
        a._pending_progress = (a._pending_progress[0], time.monotonic() - 60)    # 60秒動いていない（作り物の時刻）
        watch(a)
        self.assertEqual(a.status.writes, ['未解析の行が残っています：' + WAIT])

    def test_restarting_the_pass_is_not_progress(self):
        # 解析の段取りが始め直しを繰り返す（todo が作り直され、進み具合が 0 に戻る）のは進んでいない（取りまとめ 11-28:
        # 本当に止まった時の知らせを隠さない）
        a = fake()
        watch(a)
        a._pending_progress = (a._pending_progress[0], time.monotonic() - 60)
        for _ in range(3):
            a._analyze_todo = list(range(600))      # 作り直した段取り
            a._analyze_pos = 0
            watch(a)
        self.assertEqual(a.status.writes, ['未解析の行が残っています：' + WAIT])

    def test_chunk_keeps_the_note_while_nothing_moves(self):
        a = fake()
        a.status.text = '未解析の行が残っています：' + WAIT
        a._pending_note_shown = a.status.text
        a._progress_text_set = '解析中… 10/600 行'
        A._set_progress_text(a, '解析中… 10/600 行')                # 進み具合は同じ → 知らせを残す
        self.assertEqual(a.status.writes, [])
        A._set_progress_text(a, '解析中… 11/600 行')                # 進んだ → 解析中に戻す
        self.assertEqual(a.status.writes, ['解析中… 11/600 行'])

    def test_switch_off_is_the_old_flicker(self):
        a = fake()
        with mock.patch.dict(os.environ, {'CN_PENDING_NOTE_PROGRESS': '0'}):
            watch(a)
            a._analyze_pos = 11
            watch(a)
            self.assertEqual(a.status.writes, ['未解析の行が残っています：' + WAIT])
            a._progress_text_set = '解析中… 11/600 行'
            A._set_progress_text(a, '解析中… 11/600 行')            # 前の形: 字が違えば書き戻す
            self.assertEqual(a.status.writes[-1], '解析中… 11/600 行')


if __name__ == '__main__':
    unittest.main()
