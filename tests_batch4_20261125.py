# -*- coding: utf-8 -*-
"""まとめて4件（2026-11-25 13:19Z うにさん「先ほどの3つと一緒に、まとめて対応して」）。
1. kana_keep_user.json の形の違う項目（words_removed が数など）だけを捨てて読む（kana_keep_guard・CN_KANA_KEEP_GUARD）
2. ローマ字の打鍵から読みを作る: Shift・kan'i の '・, . の付いた打鍵・kya の後の BackSpace（input_record・CN_ROMAJI_KEYS）
3. 重ねて打った時の押しの順（stroke_keys・CN_STROKE_PRESS_KEY）・US 配列の文節の区切り（stroke_split・CN_STROKE_SPLIT_US）
4. 変換中の貼り付けを来た順に（app._on_paste_while_converting・CN_PASTE_IN_ORDER）
一時フォルダの作り物のファイル・作り物の打鍵と変換中の状態だけ（本物の kana_keep_user.json・IME・クリップボードは使わない）。"""
import glob
import json
import os
import shutil
import tempfile
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock


class KanaKeep(unittest.TestCase):
    def setUp(self):
        import kana_keep_list as K
        import json_keep
        self.K = K
        self.dir = tempfile.mkdtemp(prefix='cn-kana-keep-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        saved = K._state.get('user_dir')
        self.addCleanup(lambda: (K.set_user_dir(saved), K.load(force=True)))
        K.set_user_dir(self.dir)
        json_keep._kept.clear()
        self.addCleanup(json_keep._kept.clear)
        import kana_keep_guard
        self.G = kana_keep_guard
        self.addCleanup(kana_keep_guard.uninstall)
        self.path = os.path.join(self.dir, K.USER_NAME)

    def write(self, data):
        with open(self.path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)

    BAD = {'version': 1, 'words_removed': 5, 'words_added': ['あいうえお', 3, None, 'かきく'],
           'rules_off': 'wago_kana', 'words_off': ['かきく'], 'rules_on': []}

    def test_old_form_stops(self):
        self.write(self.BAD)
        with self.assertRaises(Exception):
            self.K.load(force=True)                                                    # 前は例外で止まっていた

    def test_bad_items_are_dropped_and_rest_used(self):
        self.write(self.BAD)
        self.assertTrue(self.G.install())
        words = self.K.load(force=True)
        self.assertIn('あいうえお', words)                                             # 残りは使う（全体を捨てない）
        self.assertNotIn('かきく', words)                                              # words_off も効く
        self.K.rule_on('wago_kana')
        self.K.rules()
        self.K.entries()
        with open(self.path, encoding='utf-8') as f:
            fixed = json.load(f)
        self.assertNotIn('words_removed', fixed)                                       # 解析の子も同じ形を読む
        self.assertEqual(fixed['words_added'], ['あいうえお', 'かきく'])
        copies = glob.glob(os.path.join(self.dir, 'kana_keep_user.broken-*.json'))
        self.assertEqual(len(copies), 1)                                               # 元は別名で残す
        with open(copies[0], encoding='utf-8') as f:
            self.assertEqual(json.load(f), self.BAD)
        self.K.add_word('さしす')                                                      # 窓からの書き込みも続けられる
        self.assertIn('さしす', self.K.load(force=True))

    def test_child_reads_clean_without_writing(self):
        self.write(self.BAD)
        with mock.patch.object(self.G, '_main_process', lambda: False):
            self.G.install()
            self.assertIn('あいうえお', self.K.load(force=True))
        with open(self.path, encoding='utf-8') as f:
            self.assertEqual(json.load(f), self.BAD)                                    # 子は書かない

    def test_broken_json_is_empty_and_kept(self):
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write('{"words_added": ["あ"')
        self.G.install()
        self.K.load(force=True)
        self.assertEqual(len(glob.glob(os.path.join(self.dir, 'kana_keep_user.broken-*.json'))), 1)

    def test_switch_off(self):
        self.write(self.BAD)
        with mock.patch.dict(os.environ, {'CN_KANA_KEEP_GUARD': '0'}):
            self.assertFalse(self.G.install())


class Settings(dict):
    def get(self, key, default=None):
        return dict.get(self, key, default)


class Romaji(unittest.TestCase):
    def setUp(self):
        import input_record as IR
        self.IR = IR
        self.app = NS(settings=Settings(input_method='romaji', keyboard_layout='qwerty_jis'))
        IR.install(self.app)
        self.addCleanup(IR.uninstall)

    def keys(self, letters, start=0):
        return [(c, 10.0 * (i + start)) for i, c in enumerate(letters)]

    def kana(self, keys, shifts=()):
        import typed_kana
        return typed_kana.from_keys(keys, shifts, 'romaji')

    def test_kya_then_backspace(self):
        from stroke_keys import NonChar
        bs = lambda t: (NonChar('BackSpace'), t)
        self.assertEqual(self.kana(self.keys('kya') + [bs(30.0)]), 'き')
        self.assertEqual(self.kana(self.keys('ky') + [bs(20.0), ('o', 30.0)]), 'こ')
        self.assertEqual(self.kana(self.keys('kyo') + [bs(30.0)] + self.keys('ya', 4)), 'きや')
        with mock.patch.dict(os.environ, {'CN_ROMAJI_KEYS': '0'}):
            self.assertIsNone(self.kana(self.keys('kya') + [bs(30.0)]))                 # 前の形: 作れなかった

    def test_shift_letters_fall_back(self):
        self.assertIsNone(self.kana(self.keys('ai'), ((-1.0, 1.0),)))                   # Shift の英字は英字のまま
        import reinput
        import analysis_work
        x = analysis_work.Occurrence(0, 2, '愛', 'あい', tuple(self.keys('ai')), ((-1.0, 1.0),))
        self.assertEqual(reinput.ReInput._typed_reading(NS(app=self.app), x), 'あい')   # IME の読みに戻る
        with mock.patch.dict(os.environ, {'CN_ROMAJI_KEYS': '0'}):
            self.assertEqual(self.kana(self.keys('ai'), ((-1.0, 1.0),)), 'あい')        # 前の形: Shift を見ない

    def test_apostrophe(self):
        keys = self.keys('kan7i')
        self.assertEqual(self.kana(keys, ((29.0, 31.0),)), 'かんい')                    # JIS は Shift+7
        self.assertEqual(self.kana(self.keys('kani')), 'かに')
        self.app.settings['keyboard_layout'] = 'qwerty_us'
        self.assertEqual(self.kana(self.keys('kan^i')), 'かんい')                       # US は ' のキー（0xDE）
        self.assertIsNone(self.kana(keys, ((29.0, 31.0),)))                             # US の Shift+7 は & なので読めない

    def test_punctuation(self):
        self.assertEqual(self.kana(self.keys('desu.')), 'です')                          # 前後の記号は落とす
        self.assertEqual(self.kana(self.keys('ten,')), 'てん')                           # n の後の記号は ん
        self.assertEqual(self.kana(self.keys('a,i')), None)                              # 中の 、 は読みでない

    def test_ime_rules(self):
        for letters, want in (('konnnichiha', 'こんにちは'), ('nyuuryoku', 'にゅうりょく'), ('gakkou', 'がっこう'),
                              ('shinbun', 'しんぶん'), ('onna', 'おんあ'), ('xtu', 'っ'), ('vu', 'ゔ'),
                              ('kky', None)):
            self.assertEqual(self.kana(self.keys(letters)), want, letters)


class PressOrder(unittest.TestCase):
    def strokes(self, env='1'):
        import stroke_keys
        s = stroke_keys.Strokes()
        down = set()
        with mock.patch.dict(os.environ, {'CN_STROKE_PRESS_KEY': env}), \
                mock.patch.object(stroke_keys, '_async_down', lambda: set(down)):
            down.add(0x41); s._press(NS(keycode=229, state=0))                         # a を押す（IME が受けた）
            down.add(0x49); s._press(NS(keycode=229, state=0))                         # i を押す（a を押したまま）
            down.discard(0x49); s._release(NS(keycode=0x49, state=0))                  # 先に i を離す
            down.discard(0x41); s._release(NS(keycode=0x41, state=0))
        keys, _shifts = s.for_commits(1)
        return [k for k, _t in keys]

    def test_overlapped_keys_keep_press_order(self):
        self.assertEqual(self.strokes(), ['a', 'i'])
        self.assertEqual(self.strokes('0'), ['i', 'a'])                                 # 前の形: 入れ替わっていた

    def test_unknown_press_uses_release(self):
        import stroke_keys
        s = stroke_keys.Strokes()
        with mock.patch.object(stroke_keys, '_async_down', lambda: None):
            s._press(NS(keycode=229, state=0))
            s._release(NS(keycode=0x41, state=0))
        self.assertEqual([k for k, _t in s.for_commits(1)[0]], ['a'])


class SplitUS(unittest.TestCase):
    def test_romaji_and_kana_on_us(self):
        import stroke_split
        strokes = [(c, 10.0 * i) for i, c in enumerate('harugakita')]
        us = ('qwerty_us', 'standard', None, 'jis')
        got = stroke_split.split(strokes, (), ['はるが', 'きた'], 'romaji', us)
        self.assertEqual([''.join(k for k, _t in part[0]) for part in got], ['haruga', 'kita'])
        kana = [('-', 0.0), (';', 10.0), (':', 20.0), ('^', 30.0)]                     # US の ほ へ れ け
        got = stroke_split.split(kana, (), ['ほへ', 'れけ'], 'kana', us)
        self.assertEqual([len(part[0]) for part in got], [2, 2])
        self.assertIsNone(stroke_split.split(kana, (), ['ほへ', 'れけ'], 'kana', ('qwerty_jis', 'standard', None, 'jis')))
        with mock.patch.dict(os.environ, {'CN_STROKE_SPLIT_US': '0'}):
            self.assertIsNone(stroke_split.split(strokes, (), ['はるが', 'きた'], 'romaji', us))   # 前の形


class PasteOrder(unittest.TestCase):
    def setUp(self):
        import app as A
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.text = tk.Text(self.root)
        self.order = []
        self.root.bind_class('PasteRecorder', '<<Paste>>', lambda e: self.order.append(self.n.pop(0)))
        self.text.bindtags(('PasteRecorder',))                                         # クリップボードは使わない
        self.text.winfo_id()                                                           # 窓を作る（作る前の窓には仮想の知らせが届かない）
        names = ('_on_paste_while_converting', '_wait_for_landing_commit', '_commit_composition_first',
                 '_complete_bracket_composition', '_composing', '_paste_outstanding_now', '_paste_now',
                 '_schedule_paste_drain', '_drain_pastes', 'PASTE_OUTSTANDING_S', 'PASTE_DRAIN_MS', 'COMMIT_WAIT_S',
                 'LANDING_WAIT_S', 'PASTE_START_MARK')
        Fake = type('Fake', (), {n: A.CorrectNoteApp.__dict__[n] for n in names})
        f = self.f = Fake()
        f.root, f.editor, f._quick_text, f._commit_wait = self.root, self.text, None, []
        f._pending_bracket_composition = None
        f._take_ime_commits = lambda: None
        self.composing = [True]
        patcher = mock.patch('ime_watch.composition_active', lambda hwnd: self.composing[0])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.n = []

        def accept(kind, pair, editor, then=None):                                     # 確定を頼んだ（IME には頼まない）
            if f._pending_bracket_composition is not None:
                return A.CorrectNoteApp._complete_bracket_composition(f, kind, pair, editor, then)
            f._pending_bracket_composition = dict(kind=kind, pair=pair, then=then, widget=editor)
            return True
        f._complete_bracket_composition = accept

    def paste(self, n):
        """n 番目の貼り付け（Ctrl+V）。今貼られたら Tk の貼り付けが続く（ここでは記録する）。"""
        self.n.append(n)
        got = self.f._on_paste_while_converting(str(self.text))
        if got != 'break':
            self.text.event_generate('<<Paste>>')
        else:
            self.n.remove(n)
            self.waiting.append(n)

    def finish(self):
        """確定が欄に入った（_finish_bracket_composition の、括弧なしで then を呼ぶ所と同じ）。"""
        pending = self.f._pending_bracket_composition
        self.f._pending_bracket_composition = None
        if pending and pending.get('then'):
            self.n.append(self.waiting.pop(0))
            pending['then']()

    def pump(self, ms=200):
        end = self.root.tk.call('clock', 'milliseconds') + ms
        while self.root.tk.call('clock', 'milliseconds') < end:
            self.root.update()
            if self.waiting and not self.f._pending_bracket_composition and not self.f._paste_outstanding_now():
                pass

    def run_case(self, env):
        self.order, self.waiting = [], []
        self.root.bind_class('PasteRecorder', '<<Paste>>', lambda e: self.order.append(self.n.pop(0) if self.n else
                                                                                       self.waiting.pop(0)))
        with mock.patch.dict(os.environ, {'CN_PASTE_IN_ORDER': env}):
            self.paste(1)                                                               # 変換中に1回目
            self.composing[0] = False                                                   # 確定した（まだ欄に入れる前）
            self.paste(2)                                                               # 確定の直後に2回目
            self.finish()
            self.pump()
        return self.order

    def test_second_paste_right_after_the_commit(self):
        self.assertEqual(self.run_case('1'), [1, 2])
        self.f._paste_queue = []
        self.f._paste_outstanding = 0
        self.composing[0] = True
        self.assertEqual(self.run_case('0'), [2, 1])                                    # 前の形: 逆になっていた（推測は本当）

    def test_paste_while_f5_waits(self):
        self.order, self.waiting = [], []
        self.root.bind_class('PasteRecorder', '<<Paste>>', lambda e: self.order.append(self.waiting.pop(0)))
        self.f._pending_bracket_composition = dict(kind=0, pair=('「', '」'), then=None, widget=self.text)   # F5 の確定待ち
        self.waiting.append(1)
        self.assertEqual(self.f._on_paste_while_converting(str(self.text)), 'break')
        self.pump(60)
        self.assertEqual(self.order, [])                                                # F5 が済むまで待つ
        self.f._pending_bracket_composition = None                                      # F5 が済んだ
        self.pump()
        self.assertEqual(self.order, [1])                                               # 捨てずに貼る

    def test_f5_wait_old_form_drops(self):
        import app as A
        f = self.f
        f._complete_bracket_composition = lambda *a, **k: A.CorrectNoteApp._complete_bracket_composition(f, *a, **k)
        f._pending_bracket_composition = dict(kind=0, pair=('「', '」'), then=None, widget=self.text)
        with mock.patch.dict(os.environ, {'CN_PASTE_IN_ORDER': '0'}):
            self.assertEqual(f._on_paste_while_converting(str(self.text)), 'break')    # 前の形: 捨てられていた
        self.assertIsNone(f._pending_bracket_composition.get('then'))


if __name__ == '__main__':
    unittest.main()
