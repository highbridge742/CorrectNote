# -*- coding: utf-8 -*-
"""再変換の欄に打ったキーが出ない理由を、本物のアプリで分けて数える（2026-11-28・CN_REINPUT_KEYS_TRACE）。

うにさん 11-28「打ちました」の後の reinput_keys.log（起動 01:06:57 は目印より後）: no_target 5・no_keys 1・no_record 1。
・no_target は、再変換でない一覧（予測の一覧・タブの一覧など）を開いた時にも数えていた（attach は全部の一覧で呼ばれる）。
  再変換の一覧で、キーの的が無い時（補正欄から開いた時）だけ数える
・no_keys（記録はあるが打鍵が無い）は、どこで打鍵が外れたかが分からない。確定の記録を作る所で、通った道と打鍵の有無を
  符号で数える: commit_event_keyed / commit_event_nokeys（IME の知らせの道）・commit_poll（見張りの道＝打鍵を付けない）・
  keys_split_failed（文節が2つ以上で打鍵を分けられなかった）・keys_single_empty（1つの確定に打鍵が見つからなかった）
・符号と回数と時刻だけ。字・打鍵は書かない
作り物の本体だけ・窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import reinput_keys as R
import input_intake as I


class Base(unittest.TestCase):
    def setUp(self):
        R._reasons.clear()
        self.env = mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_TRACE': '', 'CN_REINPUT_KEYS_LOG': '0',
                                                'CN_REINPUT_KEYS_PANEL': ''})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.nolog = mock.patch.object(R, '_log_on', lambda: False)
        self.nolog.start()
        self.addCleanup(self.nolog.stop)


class NoTarget(Base):
    def test_other_lists_are_not_counted(self):
        app = NS(_dropdown_keys_for=None, _dropdown_reconvert=False)
        self.assertFalse(R.attach(app, None, None, ('', '', '')))
        self.assertNotIn('no_target', R.reasons())

    def test_reconvert_without_target_is_counted(self):
        app = NS(_dropdown_keys_for=None, _dropdown_reconvert=True)
        self.assertFalse(R.attach(app, None, None, ('', '', '')))
        self.assertEqual(R.reasons().get('no_target'), 1)

    def test_switch_off_counts_every_list(self):
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_TRACE': '0'}):
            R.attach(NS(_dropdown_keys_for=None, _dropdown_reconvert=False), None, None, ('', '', ''))
        self.assertEqual(R.reasons().get('no_target'), 1)


class Clock:
    def __init__(self, keys):
        self.keys = keys

    def take(self):
        return self.keys, ()


class Strokes:
    def __init__(self, single=((), ()), keys=('a',)):
        self.single = single
        self.clock = Clock(keys)

    def for_commits(self, count, before_ms=None):
        return self.single


def fake_app(strokes):
    app = NS(_strokes=strokes, settings={'input_method': 'kana'}, _composing=lambda w: False, editor=None)
    app._commit_strokes = lambda count: I._commit_strokes(app, count)
    return app


class StrokeReasons(Base):
    def test_split_failure_is_counted(self):
        app = fake_app(Strokes())
        taken = [(0, 1, 'x', 'あ'), (1, 2, 'y', 'い')]
        import stroke_split
        with mock.patch.object(stroke_split, 'split', return_value=None):
            got = I._commit_strokes_for(app, taken)
        self.assertEqual(got, [((), ())] * 2)
        self.assertEqual(R.reasons().get('keys_split_failed'), 1)

    def test_single_without_keys_is_counted(self):
        app = fake_app(Strokes(single=((), ())))
        with mock.patch.object(I, '_commit_time_ms', lambda self: None, create=True):
            got = I._commit_strokes_for(app, [(0, 1, 'x', 'あ')])
        self.assertEqual(got, [((), ())])
        self.assertEqual(R.reasons().get('keys_single_empty'), 1)

    def test_single_with_keys_is_not_a_failure(self):
        app = fake_app(Strokes(single=(('a',), ())))
        with mock.patch.object(I, '_commit_time_ms', lambda self: None, create=True):
            I._commit_strokes_for(app, [(0, 1, 'x', 'あ')])
        self.assertNotIn('keys_single_empty', R.reasons())


class Ranges:
    def __init__(self, taken):
        self.taken = taken

    def take(self, owner, text):
        return list(self.taken)


class Doc:
    owner = 'me'
    text = 'xy'


class RecordPaths(Base):
    def drain(self, keys):
        taken = [(0, 1, 'x', 'あ')]
        app = NS(_ime_result_events=NS(take=lambda: (), ranges=Ranges(taken)), _input_document=Doc(),
                 settings={'input_method': 'kana'}, _commit_strokes_for=lambda t: [keys] * len(t),
                 _remember_ime_pair=lambda *a, **k: None)
        import analysis_work_app, commit_digits
        with mock.patch.object(analysis_work_app, 'owner', lambda a: 'me'), \
                mock.patch.object(commit_digits, 'remember', lambda *a: (True, None)):
            I._drain_ime_result_events(app)

    def test_event_with_keys(self):
        self.drain((('a',), ()))
        self.assertEqual(R.reasons().get('commit_event_keyed'), 1)

    def test_event_without_keys(self):
        self.drain(((), ()))
        self.assertEqual(R.reasons().get('commit_event_nokeys'), 1)

    def test_poll_record_is_counted(self):
        app = NS(_ime_origin_work='w', ime_readings=NS(remember=lambda s, r: False, remember_mixed=None),
                 settings={'input_method': 'kana'})
        import analysis_work_app
        with mock.patch.object(analysis_work_app, 'remember', lambda *a, **k: True):
            I._remember_ime_pair(app, 'x', 'あ')
        self.assertEqual(R.reasons().get('commit_poll'), 1)

    def test_trace_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_TRACE': '0'}):
            self.drain((('a',), ()))
        self.assertNotIn('commit_event_keyed', R.reasons())


if __name__ == '__main__':
    unittest.main()
