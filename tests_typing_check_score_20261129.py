# -*- coding: utf-8 -*-
"""タイピング検査の 11-29 03:19Z の直し（うにさん）:
「・確定前の文字が出る位置がボタンに重なっている。
・確定時にタイマーは表示を残して、タイマーを止め、タイマーの数字を黄色にする。
・左下に出る一致と不一致の表示を消す。
・一致した時は、残り時間*5＋例題の文字数*3のスコアを得る
・変換の不一致では、残り時間*4＋例題の文字数*2のスコアを得る
文字数は漢字も句読点も1文字とする
スコアは累計で表示して、今回の獲得スコアも分かるように表示する。
・例題の「所」と書かれた文字はところと書く」
・変換中の字（お手本の下に描く）の2行分を、ボタンの帯の上に空けておく
・決定（Enter）でタイマーを止め、その時の残り秒を黄色で出したまま、次の文で満の値に戻る
・答え（一致／不一致）の行は窓に出さない（記録には今まで通り）
・残り秒は表示と同じ小数1桁。一致＝残り×5＋字数×3、変換の不一致＝残り×4＋字数×2、読みも違う不一致・補正できない＝0。
  整数に丸める。字数はお手本の len（漢字・句読点も1字）
・右下に「累計 N（今回 +M）」。累計は窓を閉じるまで。記録（log.jsonl の result の行）に score・score_total、決定の行に
  timer_left を足す（前の項目は変えない）
・お手本の単独の「所」（〜した所）は「ところ」。熟語の中（近所など）はそのまま
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import tkinter.font as tkfont
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC

SAMPLE = '今日は雨が降っています。'


class Base(unittest.TestCase):
    def setUp(self):
        # スコアの出し方は 11-29 15:15Z うにさんの指定で変わった（tests_typing_check_score_layout2_20261130）。この試験は点数の
        # 足し方を見るので、前の出し方（「累計 N（今回 +M）」）で見る
        _layout = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_LAYOUT2': '0'})
        _layout.start()
        self.addCleanup(_layout.stop)
        # 決定後の時間は 11-29 06:35Z うにさんの指定で既定が変わった（入力文まで 1200・次まで 3000・スコアまで 2700）。
        # この試験は流れを見るので、前の既定の時間で見る（新しい既定は tests_typing_check_pos_20261129）
        _times = mock.patch.multiple(TC, SHOW_TYPED_AFTER_MS=300, HOLD2_MS=2000, PLEASE_MS=1200, SCORE_ADD_DELAY_MS=0)
        _times.start()
        self.addCleanup(_times.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcscore-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def png(self, name, color):
        img = tk.PhotoImage(master=self.root, width=40, height=40)
        img.put(color, to=(0, 0, 40, 40))
        img.write(os.path.join(self.dir, 'chara_%s.png' % name), format='png')

    def open(self):
        for i, name in enumerate(('normal', 'surprised', 'please', 'start', 'waiting', 'bind')):
            self.png(name, '#%02x%02x%02x' % (40 * i, 200 - 30 * i, 120))
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: self.dir):
            check = TC.TypingCheck(app, log=log, samples=[SAMPLE, '本を読むのが好きです。'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        self.addCleanup(check.close)
        return check

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def key(self, check, sym='a', code=65):
        return check._key_down(NS(keysym=sym, keycode=code))

    def answer(self, check, verdict, left=2.34):
        sample = check.sample
        job = dict(id='t-%d' % len(check.results), sample=sample, typed='x', asked=time.monotonic(),
                   sample_reading='きょうはあめがふっています', timer_left=left,
                   typed_kana='きょうはあめがふっています' if verdict != 'mismatch' else 'あ')
        corrected = sample if verdict == 'match' else ('今日は飴が降っています。' if verdict == 'conversion_mismatch' else 'あ')
        check._answered(job, dict(corrected=corrected, original='x'))
        return check.results[-1]


class Score(Base):
    def test_formula(self):
        n = len(SAMPLE)                                                     # 12（漢字・句読点も1字）
        self.assertEqual(n, 12)
        self.assertEqual(TC.score_for('match', 2.34, SAMPLE), round(2.3 * 5 + n * 3))
        self.assertEqual(TC.score_for('conversion_mismatch', 2.34, SAMPLE), round(2.3 * 4 + n * 2))
        self.assertEqual(TC.score_for('mismatch', 2.34, SAMPLE), 0)
        self.assertEqual(TC.score_for('match', None, SAMPLE), n * 3)        # タイマーが無い・時間切れ＝残り0
        self.assertEqual(TC.score_for(None, 2.0, SAMPLE), 0)                # 補正できなかった

    def test_total_and_this_time_are_shown(self):
        check = self.open()
        self.assertIn('累計 0', check.score_label.cget('text'))
        rec = self.answer(check, 'match')
        first = TC.score_for('match', 2.34, check.sample)                   # 出ているお手本（混ぜた順）
        self.assertEqual((rec['verdict'], rec['score'], rec['score_total']), ('match', first, first))
        self.assertEqual(check.score_label.cget('text'), '累計 %d（今回 +%d）' % (first, first))
        rec = self.answer(check, 'conversion_mismatch', left=1.0)
        second = TC.score_for('conversion_mismatch', 1.0, check.sample)
        self.assertEqual(rec['score_total'], first + second)
        self.assertEqual(check.score_label.cget('text'), '累計 %d（今回 +%d）' % (first + second, second))
        rec = self.answer(check, 'mismatch')
        self.assertEqual(rec['score'], 0)
        self.assertEqual(check.score_label.cget('text'), '累計 %d（今回 +0）' % (first + second))

    def test_answer_line_is_not_shown(self):
        check = self.open()
        self.answer(check, 'match')
        self.assertEqual(check.answer.winfo_manager(), '')                  # 窓に置かない（左下の一致／不一致）


class TimerOnDecide(Base):
    def test_timer_stops_and_stays_yellow(self):
        check = self.open()
        first = check.sample                                                # 混ぜた順の最初（どちらの文か決まっていない）
        self.key(check)
        self.pump(0.35)
        check.text.insert('end', 'きょうはあめがふっています')
        check.decide()
        shown = check.timer_text
        self.assertRegex(shown, r'^\d+\.\d$')                               # 表示を残す
        c = check.chara.canvas
        self.assertEqual(c.itemcget(check.timer_item, 'fill').lower(), TC.TIMER_DONE_COLOR.lower())
        self.assertEqual(c.itemcget(check.timer_box, 'state'), 'normal')
        rec = [r for r in check.session_records if r['kind'] == 'decide'][-1]
        self.assertEqual(rec['timer_left'], float(shown))                   # 記録にも同じ値
        self.assertEqual(check.jobs[-1]['timer_left'], float(shown))
        self.pump(0.5)
        self.assertEqual(check.timer_text, shown)                           # 止まっている
        self.pump(2.2)
        self.assertNotEqual(check.sample, first)                            # 次の文
        self.assertEqual(check.timer_text, '%.1f' % TC.time_limit(check.sample))
        self.assertNotEqual(c.itemcget(check.timer_item, 'fill').lower(), TC.TIMER_DONE_COLOR.lower())


class Layout(Base):
    def test_composition_has_room_above_the_buttons(self):
        check = self.open()
        self.root.update()
        line = tkfont.Font(root=self.root, font=('Yu Gothic UI', 14)).metrics('linespace')
        foot = check.skip_button.master
        room = foot.winfo_rooty() - check.text.winfo_rooty()
        self.assertGreaterEqual(room, 2 * (line + 3))                       # 変換中の字の2行分


class Samples(unittest.TestCase):
    def test_standalone_tokoro_is_kana(self):
        samples = TC.load_samples()
        # 例文はうにさんが書き換える（11-29 23:53 に書き換えた）: 決まった文ではなく「単独の所が無い」ことを見る
        self.assertFalse([s for s in samples if 'の所' in s])
        self.assertTrue([s for s in samples if 'のところ' in s])
        self.assertTrue([s for s in samples if '近所' in s])               # 熟語の中はそのまま


if __name__ == '__main__':
    unittest.main()
