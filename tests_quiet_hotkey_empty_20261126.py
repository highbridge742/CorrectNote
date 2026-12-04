# -*- coding: utf-8 -*-
"""ホットキーの箱が空（queue.Empty）の時は、黙って捨てたエラーとして数えない（2026-11-26 取りまとめ・CN_QUIET_SKIP_EMPTY）。
ほかの種類の例外は今まで通り数える。=0 で前の形（空も数える）。窓は作らない。"""
import os
import queue
import unittest
from unittest import mock

import app
import quiet_errors

KEY = 'app.CorrectNoteApp._poll_hotkey_queue#2'


class FakeRoot:
    def __init__(self):
        self.after_calls = []

    def after(self, ms, fn):
        self.after_calls.append(ms)


class Broken:
    def get_nowait(self):
        raise RuntimeError('broken box')


def make(box):
    a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
    a.root = FakeRoot()
    a._hotkey_queue = box
    return a


def counted(kind):
    return quiet_errors.counts().get((KEY, kind), 0)


class EmptyBox(unittest.TestCase):
    def test_empty_box_is_not_counted(self):
        with mock.patch.dict(os.environ, {'CN_QUIET_SKIP_EMPTY': ''}):
            before = counted('Empty')
            a = make(queue.Queue())
            for _ in range(5):
                a._poll_hotkey_queue()
            self.assertEqual(counted('Empty'), before)
            self.assertEqual(a.root.after_calls, [a.HOTKEY_POLL_MS] * 5)      # 次の見回りは今まで通り

    def test_items_are_still_taken(self):
        box = queue.Queue()
        box.put('wordbook')
        a = make(box)
        seen = []
        a._toggle_word_book_from_hotkey = lambda: seen.append('wordbook')
        a._poll_hotkey_queue()
        self.assertEqual(seen, ['wordbook'])
        self.assertTrue(box.empty())

    def test_other_errors_are_still_counted(self):
        before = counted('RuntimeError')
        a = make(Broken())
        a._poll_hotkey_queue()
        self.assertEqual(counted('RuntimeError'), before + 1)
        self.assertEqual(a.root.after_calls, [a.HOTKEY_POLL_MS])

    def test_switch_off_counts_empty_as_before(self):
        with mock.patch.dict(os.environ, {'CN_QUIET_SKIP_EMPTY': '0'}):
            before = counted('Empty')
            make(queue.Queue())._poll_hotkey_queue()
            self.assertEqual(counted('Empty'), before + 1)


if __name__ == '__main__':
    unittest.main()
