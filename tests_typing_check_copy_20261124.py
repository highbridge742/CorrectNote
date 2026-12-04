# -*- coding: utf-8 -*-
"""タイピング検査の記録をコピーする（2026-11-24 うにさん「タイピングの記録をコピーできるようにしてください」・CN_TYPING_CHECK_COPY）。
・「記録をコピー」で、この窓を開いてからの記録を読む形で（番号・お手本・打った文・補正後・一致など・紫と理由・直し・確定の
  読みと打鍵・答えまでの秒）。答えがまだの文は「答え待ち」。押しと離しの全キー（keys）は入れない
・Shift を押しながらで log.jsonl の行のまま（JSON）
・=0 でボタンが無い
自分の窓だけ（アプリは作り物）。本物のクリップボードは触らない（入れる所を作り物にして、入れた字を見る）。"""
import json
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Copy(unittest.TestCase):
    def setUp(self):
        # 2026-11-24 16:15Z うにさんの指定で、決定の後は打った文を1秒止めて出してから次の文へ進む（制限時間・CN_TYPING_CHECK_TIMER）。
        # この試験は止めの無い形で見る（止めは tests_typing_check_timer_20261125）
        _p_timer = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_TIMER': '0'})
        _p_timer.start()
        self.addCleanup(_p_timer.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tccopy-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.clip = []
        self.root.clipboard_clear = lambda **k: self.clip.clear()
        self.root.clipboard_append = lambda text, **k: self.clip.append(text)

    def open(self):
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        log.add(dict(id='before', kind='decide', sample='前に開いた窓の文', typed='x'))   # この窓より前の記録
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'no-art')):
            check = TC.TypingCheck(app, log=log, samples=['今日は雨です', '会議の資料', '本を読む'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None                       # 子には頼まない（答えは下で作る）
        self.root.update()
        self.addCleanup(check.close)
        return check

    def fill(self, check):
        check.text.insert('end', 'きょうはあめです')
        first = check.sample
        check.decide()
        job = check.jobs[0]
        check.doc = None
        check._answered(dict(job, asked=time.monotonic()),
                        dict(corrected=first, original=job['typed'], odd_spans=[(0, 3)],
                             odd_reasons=[(0, 3, '読めない並び')], details=[('きょう', '今日', '変換の続き')]))
        check.text.insert('end', 'かいぎ')
        check.decide()                                  # 答え待ちのまま
        check.skip()

    def test_readable_text(self):
        # 15:30Z うにさんの指定の形（前は番号・お手本・打った文・補正後・紫・直し・確定を全部書いていた）:
        # 「1. [一致] kana/2.06秒」・お手本・一致でない時だけ打った文。文の間は1行空ける
        check = self.open()
        check.keys = [[0, 'd', 'a', 65]]
        self.fill(check)
        n = check.copy_log(as_json=False)
        text = self.clip[-1]
        self.assertEqual(n, 3)
        blocks = text.strip().split(chr(10) * 2)
        self.assertEqual(len(blocks), 3, text)
        first = blocks[0].splitlines()
        self.assertRegex(first[0], r'^1\. \[一致\] kana/\d+\.\d\d秒$')
        self.assertEqual(len(first), 2, first)                          # 一致: 打った文は書かない
        second = blocks[1].splitlines()
        self.assertEqual(second[0], '2. [答え待ち] kana', second)
        self.assertEqual(second[2], 'かいぎ')                           # 一致でない時は打った文
        self.assertTrue(blocks[2].startswith('3. [スキップ] kana'))
        for word in ('補正後', '紫', '直し', '確定'):
            self.assertNotIn(word, text)                                # 補正後・紫・直し・確定は書かない
        self.assertNotIn('前に開いた窓の文', text)                      # この窓を開いてからの分だけ
        self.assertIn('コピー', str(check.count_label.cget('text')))

    def test_conversion_mismatch(self):
        # 15:30Z うにさんの例の2つ目: 打った平仮名がお手本の読みと同じで、変換だけが違う → [変換の不一致]
        check = self.open()
        sample = '新しいノートに、今年の目標を書き出した。'
        typed = 'あたらしいノートに、今年の目標を書き出した。'
        reading = TC.sample_reading(sample)
        job = dict(id='x-1', sample=sample, typed=typed, sample_reading=reading,
                   typed_kana=TC.typed_kana(typed, [dict(start=10, end=12, reading='ことし'),
                                                    dict(start=13, end=15, reading='もくひょう'),
                                                    dict(start=16, end=19, reading='かきだ')]),
                   asked=time.monotonic())
        check._answered(job, dict(corrected=typed, original=typed))
        res = check.session_records[-1]
        self.assertEqual(res['verdict'], 'conversion_mismatch', (res['sample_reading'], res['typed_kana']))
        job2 = dict(job, id='x-2', typed_kana='まったくちがうよみ')
        check._answered(job2, dict(corrected=typed, original=typed))
        self.assertEqual(check.session_records[-1]['verdict'], 'mismatch')       # 平仮名も違う
        job3 = dict(job, id='x-3')
        check._answered(job3, dict(corrected=sample, original=typed))
        self.assertEqual(check.session_records[-1]['verdict'], 'match')

    def test_alternative_readings(self):
        # 2026-11-25 読みが複数ありうる語: 今年を こんねん／ことし と打っても変換の不一致。違う平仮名は不一致のまま
        check = self.open()
        sample = '新しいノートに、今年の目標を書き出した。'
        typed = 'あたらしいノートに、今年の目標を書き出した。'
        got = {}
        for i, kana in enumerate(('あたらしいのーとに、こんねんのもくひょうをかきだした。',
                                  'あたらしいのーとに、ことしのもくひょうをかきだした。',
                                  'あたらしいのーとに、きょねんのもくひょうをかきだした。')):
            job = dict(id='alt-%d' % i, sample=sample, typed=typed, sample_reading=TC.sample_reading(sample),
                       typed_kana=kana, asked=time.monotonic())
            check._answered(job, dict(corrected=typed, original=typed))
            got[kana] = (check.session_records[-1]['verdict'], check.session_records[-1].get('matched_reading'))
        self.assertEqual([v for v, _m in got.values()], ['conversion_mismatch', 'conversion_mismatch', 'mismatch'], got)
        self.assertIn('こんねん', list(got.values())[0][1])                   # 当たった読みを残す
        self.assertIsNone(list(got.values())[2][1])
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_ALT_READINGS': '0'}):
            job = dict(id='alt-off', sample=sample, typed=typed, sample_reading=TC.sample_reading(sample),
                       typed_kana='あたらしいのーとに、こんねんのもくひょうをかきだした。', asked=time.monotonic())
            check._answered(job, dict(corrected=typed, original=typed))
        self.assertEqual(check.session_records[-1]['verdict'], 'mismatch')       # 前の形: 読み1つ

    def test_uncommitted_kanji_and_voicing(self):
        # 2026-11-25 うにさん「上から2つ目は、変換の不一致だと思うが何が違う？」: 5分ほどの の確定が記録に無く、分 が
        # 漢字のまま比べられて不一致になっていた。確定でない漢字は形態素の読みで比べ、5分 は ごふん／5ぷん でも当てる
        sample = '駅から歩いて5分ほどの所に住んでいます。'
        typed = '駅から歩いて5分ほどのところに棲んでいます。'
        readings = [dict(start=0, end=3, reading='えきから'), dict(start=3, end=6, reading='あるいて'),
                    dict(start=11, end=15, reading='ところに'), dict(start=15, end=18, reading='すんで'),
                    dict(start=18, end=21, reading='います')]
        check = self.open()
        job = dict(id='loose-1', sample=sample, typed=typed, sample_reading=TC.sample_reading(sample),
                   typed_kana=TC.typed_kana(typed, readings), asked=time.monotonic())
        check._answered(job, dict(corrected=typed, original=typed))
        self.assertEqual(check.session_records[-1]['verdict'], 'conversion_mismatch', check.session_records[-1])
        self.assertIsNotNone(TC.match_reading('5分待つ', 'ごふんまつ'))      # 数字を読みで打った
        self.assertIsNotNone(TC.match_reading('5分待つ', '5ぷんまつ'))       # 濁音・半濁音の揺れ
        self.assertIsNone(TC.match_reading('5分待つ', 'ろっぷんまつ'))       # 違う平仮名は不一致のまま

    def test_no_bracketed_samples(self):
        # 2026-11-25 うにさん「括弧で括った例題は無しにする」
        brackets = set('「」『』（）()［］[]【】"“”〈〉《》')
        samples = TC.load_samples()
        self.assertFalse([s for s in samples if set(s) & brackets])
        self.assertGreaterEqual(len(samples), 100)

    def test_seconds_and_new_log_fields(self):
        # 15:30Z うにさん: 秒は最初のキーを押してから決定まで（補正の時間ではない）
        check = self.open()
        check.t0p = time.perf_counter() - 3.0
        check.keys = [[1000, 'd', 'a', 65], [1050, 'u', 'a', 65]]           # 最初の押しは 1.0 秒の所
        check.text.insert('end', 'あ')
        check.decide()
        rec = [r for r in check.session_records if r['kind'] == 'decide'][-1]
        self.assertAlmostEqual(rec['typing_seconds'], 2.0, delta=0.2)
        for key in ('sample_reading', 'typed_kana', 'keys', 'readings', 'typed', 'sample'):
            self.assertIn(key, rec)                                          # 記録は詳細のまま・新しい項目を足す

    def test_width_512(self):
        # 15:30Z うにさん「検査ウインドウの横幅を512にする」
        check = self.open()
        self.root.update()
        check.win.update_idletasks()
        self.assertEqual(check.win.winfo_width(), TC.WIN_W)
        self.assertEqual(TC.WIN_W, 512)

    def test_shift_gives_json(self):
        check = self.open()
        self.fill(check)
        check._copy_shift = True
        check.copy_log()
        rows = [json.loads(l) for l in self.clip[-1].splitlines()]
        self.assertEqual([r['kind'] for r in rows], ['decide', 'result', 'decide', 'skip'])
        self.assertNotIn('before', [r['id'] for r in rows])
        self.assertIn('keys', rows[0])                                 # JSON は記録の行のまま

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_COPY': '0'}):
            check = self.open()
        self.assertIsNone(check.copy_button)


if __name__ == '__main__':
    unittest.main()
