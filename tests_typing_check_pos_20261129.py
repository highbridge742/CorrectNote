# -*- coding: utf-8 -*-
"""タイピング検査の 11-29 06:35Z の追加（うにさん）:
「検査のデフォルトを画像のとおりにする。
入力中の変換前の表示は、上の例題と左端が合わないように、センタリングする。
例題に、品詞ごとのフォントサイズとカラーを適用する。
2問目からは、1問目の決定の待ち時間に品詞判定をはじめて用意しておく。
1問目のときだけ、入力欄にグレー文字で、上の例文をタイピングしてエンターを押してください。と書き、入力をはじめたら消す。」
・既定: 制限時間（かな1字）555ms・入力文を出すまで 1200・「どうぞ」2100・スコアを足すまで 2700・次の例題まで 3000
・変換前の字（ime_self_draw）は入力の場所の幅の中央に描く（_cn_ime_draw の center）
・例題の品詞の大きさ・色は本体の補正欄と同じ設定（pos_font_multipliers・pos_font_colors）。品詞判定は検査の子（kind='plans'）に
  頼み、答えが来るまでは無地。1問目は窓を開いた時に頼み、次の例題は決定した時（待ちの間）に頼む。打った分の灰色は品詞の色より上
・案内は1問目だけ。最初のキー（IME が受けたキーも）で消す
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC

SAMPLES = ['今日は雨が降っています。', '本を読むのが好きです。']


class Settings:
    def __init__(self, values):
        self.values = values

    def get(self, key):
        return self.values.get(key)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcpos-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)

    def open(self):
        settings = Settings({'pos_font_multipliers': {'名詞': 1.5}, 'dark_mode': False,
                             'pos_font_colors_light': {'名詞': '#c0392b'}})
        app = NS(root=self.root, settings=settings, _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            check = TC.TypingCheck(app, log=log, samples=list(SAMPLES))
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


class Defaults(unittest.TestCase):
    def test_new_defaults(self):
        self.assertEqual((TC.TIMER_PER_KANA_MS, TC.SHOW_TYPED_AFTER_MS, TC.PLEASE_MS, TC.SCORE_ADD_DELAY_MS, TC.HOLD2_MS),
                         (555, 1200, 2100, 2700, 3000))


class Pos(Base):
    def test_first_sample_is_asked_at_once_and_painted(self):
        check = self.open()
        first = check.sample
        self.assertEqual(check.plan_jobs[0]['text'], first)                 # 窓を開いた時に頼む（一番先）
        # 14:55Z うにさん「決定しない場合も次の文の判定を進めておく」: 次の例文も出した時に頼む（tests_typing_check_period_prefetch）
        self.assertIn(check.bag.peek(), [j['text'] for j in check.plan_jobs])
        self.assertEqual(check._task(check.plan_jobs[0]), dict(kind='plans', texts=[first]))
        self.assertFalse(check.model.tag_ranges(TC.pos_tag('名詞')))       # 答えまでは無地
        a = first.index('雨') if '雨' in first else first.index('本')
        check._plans_answered({first: ((), (), [('名詞', a, a + 1), ('助詞', a + 1, a + 2)])})
        ranges = [str(i) for i in check.model.tag_ranges(TC.pos_tag('名詞'))]
        self.assertEqual(ranges, ['1.%d' % a, '1.%d' % (a + 1)])
        self.assertEqual(str(check.model.tag_cget(TC.pos_tag('名詞'), 'foreground')).lower(), '#c0392b')
        self.assertIn('21', str(check.model.tag_cget(TC.pos_tag('名詞'), 'font')))    # 14pt×1.5 → 21
        names = check.model.tag_names()
        self.assertGreater(names.index('done'), names.index(TC.pos_tag('名詞')))       # 灰色が上

    def test_next_sample_is_prepared_while_waiting(self):
        check = self.open()
        check.plan_jobs.clear()
        coming = check.bag.peek()
        check._key_down(NS(keysym='a', keycode=65))
        check.text.insert('end', 'きょうはあめがふっています')
        check.decide()
        self.assertEqual([j['text'] for j in check.plan_jobs], [coming])    # 決定した時に次の例題を頼む
        check._plans_answered({coming: ((), (), [('名詞', 0, 1)])})        # 待ちの間に答えが来た
        check._end_hold()
        self.assertEqual(check.sample, coming)
        self.assertTrue(check.model.tag_ranges(TC.pos_tag('名詞')))         # 出した時にもう塗ってある


class Hint(Base):
    def test_hint_only_on_the_first_sample(self):
        check = self.open()
        self.root.update()
        self.assertTrue(check.hint.winfo_ismapped())
        self.assertEqual(check.hint.cget('text'), '上の例文をタイピングしてエンターを押してください。')
        check._key_down(NS(keysym='Process', keycode=229))                # IME が受けたキーでも消す
        self.root.update()
        self.assertFalse(check.hint.winfo_ismapped())
        check.text.insert('end', 'きょうはあめがふっています')
        check.decide()
        check._end_hold()
        self.root.update()
        self.assertFalse(check.hint.winfo_ismapped())                       # 2問目からは出さない


class Center(Base):
    def test_composition_is_centered(self):
        check = self.open()
        self.assertTrue(check.text._cn_ime_draw.get('center'))
        import ime_self_draw
        self.assertEqual(ime_self_draw.centered_start(10, 410, 100), 160)
        self.assertEqual(ime_self_draw.centered_start(10, 410, 500), 10)     # 入らない時は左から


if __name__ == '__main__':
    unittest.main()
