# -*- coding: utf-8 -*-
"""タイピング検査の記録に、行の検査と同じ答えの項目と、確定ごとの打鍵を足す（2026-11-24 補正の担当の形・CN_TYPING_CHECK_DETAIL）。
・result の行: odd_reasons（紫ごとの理由）・details（直しごとの［元の字, 直した字, 理由］）・detail_version
・decide の行: readings[].strokes に確定ごとの打鍵。2文節以上の確定も stroke_split で分ける。分けられない時は先頭の文節に
  確定の全部（whole_commit）
・前の項目は変えない。=0 で前の形
・押した・離した時刻はミリ秒（perf_counter）で、間隔が出せる
作り物の答え・作り物の確定（本物の IME は使わない）。"""
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC
from analysis_work import Document

OLD_RESULT_KEYS = {'id', 'kind', 'time', 'sample', 'typed', 'corrected', 'purple', 'unsure', 'match', 'seconds'}
OLD_DECIDE_KEYS = {'id', 'kind', 'time', 'sample', 'typed', 'keys', 'readings', 'input_method', 'skipped'}


class FakeRanges:
    def __init__(self, taken):
        self.taken = taken

    def take(self, owner, text):
        got, self.taken = self.taken, []
        return got


class FakeClock:
    def __init__(self, keys):
        self.keys = keys

    def take(self):
        got, self.keys = self.keys, []
        return got, []


def make_check(tmp, text):
    c = TC.TypingCheck.__new__(TC.TypingCheck)
    c.app = NS(settings=NS(get=lambda k: {'input_method': 'romaji'}.get(k)))
    c.log = TC.Log(os.path.join(tmp, 'typing_check', 'log.jsonl'))
    c.results = []
    c.closed = True                    # 窓は無い（答えの表示はしない）
    c.session = 'test'
    c.serial = 0
    c.sample = '春が来た'
    c.keys = [[0, 'd', '??', 229], [35, 'u', 'h', 72]]
    c.commit_keys = {}
    c.doc = Document(None, text)
    c.events = NS(take=lambda: (), ranges=None)
    c.strokes = None
    c.typed = lambda: text
    c.text = None                      # 入力欄（作り物の確定は欄を見ない）
    return c


class Detail(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cn-tcdetail-')
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def lines(self, c):
        return [json.loads(l) for l in Path(c.log.path).read_text(encoding='utf-8').splitlines()]

    def answer(self, c):
        result = dict(corrected='春が来た', original='はるがきた', odd_spans=[(0, 2)], unsure_spans=[],
                      odd_reasons=[(0, 2, '読めない並び', 'はる')], details=[('はるがきた', '春が来た', '変換の続き')])
        c._answered(dict(id='test-1', sample='春が来た', typed='はるがきた', asked=time.monotonic()), result)
        return self.lines(c)[-1]

    def test_result_has_reasons_and_old_keys(self):
        rec = self.answer(make_check(self.tmp, 'はるがきた'))
        self.assertTrue(OLD_RESULT_KEYS <= set(rec), rec)                  # 前の項目はそのまま
        self.assertEqual(rec['purple'], [[0, 2]])
        self.assertEqual(rec['detail_version'], TC.DETAIL_VERSION)
        self.assertEqual(rec['odd_reasons'], [[0, 2, '読めない並び', 'はる']])
        self.assertEqual(rec['details'], [['はるがきた', '春が来た', '変換の続き']])

    def test_strokes_for_a_multi_clause_commit(self):
        c = make_check(self.tmp, '春が来た')
        c.events = NS(take=lambda: (), ranges=FakeRanges([(0, 2, '春が', 'はるが'), (2, 4, '来た', 'きた')]))
        keys = [('h', 1.0), ('a', 2.0), ('r', 3.0), ('u', 4.0), ('g', 5.0), ('a', 6.0), ('k', 7.0), ('i', 8.0), ('t', 9.0),
                ('a', 10.0)]
        c.strokes = NS(clock=FakeClock(list(keys)))
        with mock.patch('stroke_split.split', lambda k, s, readings, im, spec: [(tuple(k[:6]), ()), (tuple(k[6:]), ())]):
            c._drain()
        rec = c._record('decide', '春が来た')
        self.assertTrue(OLD_DECIDE_KEYS <= set(rec), rec)
        got = {r['surface']: r['strokes'] for r in rec['readings']}
        self.assertEqual([k for k, _t in got['春が']], list('haruga'))       # 文節ごとの打鍵
        self.assertEqual([k for k, _t in got['来た']], list('kita'))
        # 補正へも同じ形で渡る（本体のメモ欄と同じ Occurrence の strokes）
        self.assertTrue(all(o.strokes for o in c.doc.occurrences))

    def test_unsplit_commit_keeps_all_keys_on_the_first_clause(self):
        c = make_check(self.tmp, '春が来た')
        c.events = NS(take=lambda: (), ranges=FakeRanges([(0, 2, '春が', 'はるが'), (2, 4, '来た', 'きた')]))
        c.strokes = NS(clock=FakeClock([('x', 1.0), ('y', 2.0)]))
        with mock.patch('stroke_split.split', lambda *a: None):
            c._drain()
        rec = c._record('decide', '春が来た')
        first = rec['readings'][0]
        self.assertEqual([k for k, _t in first['strokes']], ['x', 'y'])
        self.assertTrue(first.get('whole_commit'))
        self.assertEqual(rec['readings'][1]['strokes'], [])
        self.assertFalse(any(o.strokes for o in c.doc.occurrences))         # 補正へは本体と同じく渡さない

    def test_commit_with_digits_is_kept_in_the_log(self):
        # 2026-11-25: 読みに数字が混ざる確定（5分ほどの → 5ふんほどの）は本体の Document が受け取らず
        # （analysis_work.Document.remember の is_kana_reading）、記録から抜けていた。記録には not_in_doc で残す
        # 2026-11-25 補正担当の決定で、数字の所で切って控えに入れる形（commit_digits）が既定になった。ここでは切らない形
        # （CN_COMMIT_SPLIT_DIGITS=0）で not_in_doc を確かめ、切る形は下で確かめる
        text = '歩いて5分ほどの所'
        p0 = mock.patch.dict(os.environ, {'CN_COMMIT_SPLIT_DIGITS': '0'})
        p0.start()
        self.addCleanup(p0.stop)
        c = make_check(self.tmp, text)
        c.loose_commits = {}
        c.events = NS(take=lambda: (), ranges=FakeRanges([(3, 8, '5分ほどの', '5ﾌﾝﾎﾄﾞﾉ')]))
        c.strokes = NS(clock=FakeClock([('5', 1.0), ('f', 2.0), ('u', 3.0), ('n', 4.0)]))
        c._drain()
        self.assertEqual(c.doc.occurrences, ())                              # 本体の形では受け取らない
        rec = c._record('decide', text)
        got = [r for r in rec['readings'] if r['surface'] == '5分ほどの']
        self.assertEqual(len(got), 1, rec['readings'])
        self.assertEqual(got[0]['reading'], '5ふんほどの')
        self.assertTrue(got[0]['not_in_doc'])
        self.assertEqual([k for k, _t in got[0]['strokes']], ['5', 'f', 'u', 'n'])
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_KEEP_COMMITS': '0'}):
            c2 = make_check(self.tmp, text)
            c2.loose_commits = {}
            c2.events = NS(take=lambda: (), ranges=FakeRanges([(3, 8, '5分ほどの', '5ﾌﾝﾎﾄﾞﾉ')]))
            c2.strokes = NS(clock=FakeClock([('5', 1.0)]))
            c2._drain()
            rec2 = c2._record('decide', text)
        self.assertEqual(rec2['readings'], [])                               # 前の形: 抜ける

    def test_commit_with_digits_is_split_into_the_doc(self):
        # 補正担当の決定（CN_COMMIT_SPLIT_DIGITS・既定）: 切って渡せた時は控えに入り、not_in_doc は付けない
        text = '歩いて5分ほどの所'
        c = make_check(self.tmp, text)
        c.loose_commits = {}
        c.events = NS(take=lambda: (), ranges=FakeRanges([(3, 8, '5分ほどの', '5ﾌﾝﾎﾄﾞﾉ')]))
        c.strokes = NS(clock=FakeClock([('5', 1.0), ('f', 2.0), ('u', 3.0), ('n', 4.0)]))
        c._drain()
        self.assertEqual([(o.start, o.end, o.surface, o.reading) for o in c.doc.occurrences],
                         [(4, 8, '分ほどの', 'ふんほどの')])
        rec = c._record('decide', text)
        self.assertEqual([r['surface'] for r in rec['readings']], ['分ほどの'])
        self.assertNotIn('not_in_doc', rec['readings'][0])

    def test_switch_back(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_DETAIL': '0'}):
            rec = self.answer(make_check(self.tmp, 'はるがきた'))
        self.assertNotIn('odd_reasons', rec)
        self.assertNotIn('detail_version', rec)
        self.assertTrue(OLD_RESULT_KEYS <= set(rec), rec)

    def test_key_times_in_milliseconds(self):
        c = make_check(self.tmp, '')
        c.t0 = time.monotonic(); c.t0p = time.perf_counter(); c.keys = []
        ev = NS(keysym='a', keycode=65)
        c._key_down(ev); time.sleep(0.004); c._key_up(ev); time.sleep(0.004); c._key_down(ev)
        times = [k[0] for k in c.keys]
        self.assertEqual([k[1] for k in c.keys], ['d', 'u', 'd'])           # 押しと離しの両方
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertTrue(all(2 <= g <= 40 for g in gaps), gaps)               # 数ミリ秒の間隔が出る（15.6ms 刻みでない）


if __name__ == '__main__':
    unittest.main()
