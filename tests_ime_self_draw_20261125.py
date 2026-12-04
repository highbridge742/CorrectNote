# -*- coding: utf-8 -*-
"""IME の変換中の字をアプリが描く（2026-11-25 うにさん・ime_self_draw・CN_IME_SELF_DRAW）。
作り物の知らせ・作り物の変換中の字で見る（本物の IME には当てない・確定しない）。自分の窓だけ。
・手続き: SETCONTEXT の lParam から ISC_SHOWUICOMPOSITIONWINDOW を外す・変換の始め／途中／終わりは IME の窓へ回さない・
  確定（GCS_RESULTSTR）は流す・=0（SWALLOW）で回す
・描き: 欄のカーソルの所に欄と同じ字・色で、文節ごとの下線（注目は太い）・変換中のカーソル、右端で折り返す
・終わりで消える・本文には入れない
・タイピング検査の隠した入力欄は、お手本の字でお手本の下に
・=0 で入らない（前の形）"""
import os
import tkinter as tk
import tkinter.font as tkfont
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import ime_self_draw as SD


def comp(text, attrs=None, clauses=None, cursor=None):
    return {'text': text, 'attrs': tuple(attrs if attrs is not None else [0] * len(text)),
            'clauses': tuple(clauses if clauses is not None else (0, len(text))),
            'cursor': len(text) if cursor is None else cursor}


class Pure(unittest.TestCase):
    def test_clause_runs(self):
        c = comp('今日はいい天気', attrs=[2, 2, 2, 1, 1, 2, 2], clauses=(0, 3, 5, 7))
        self.assertEqual(SD.clause_runs(c), [(0, 3, False), (3, 5, True), (5, 7, False)])
        self.assertEqual(SD.clause_runs(comp('かな', clauses=())), [(0, 2, False)])

    def test_split_lines(self):
        m = lambda s: 10 * len(s)
        self.assertEqual(SD.split_lines('あいうえおかき', m, 30, 50), [(0, 3), (3, 7)])
        self.assertEqual(SD.split_lines('あいう', m, 5, 50), [(0, 0), (0, 3)])        # 右端: 次の行から
        self.assertEqual(SD.split_lines('あいうえお', m, 20, 50, wrap=False), [(0, 5)])

    def test_switch(self):
        self.assertFalse(SD.enabled({'CN_IME_SELF_DRAW': '0'}))
        self.assertTrue(SD.enabled({'CN_IME_SELF_DRAW': '1'}))
        with mock.patch.object(SD.os.path, 'exists', lambda p: False):
            self.assertEqual(SD.enabled({}), SD.DEFAULT_ON)                           # 確かめるまで既定はオフ
        with mock.patch.object(SD.os.path, 'exists', lambda p: p.endswith(SD.MARKER)):
            self.assertTrue(SD.enabled({}))                                           # 開発版の印


class HookMessages(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.root.update()
        self.hook = SD.Hook(int(self.root.winfo_id()))
        if not self.hook.hwnd:
            raise unittest.SkipTest('Windows の窓の手続きが要る')
        self.addCleanup(self.hook.close)
        self.passed = []
        self.hook._def = lambda h, m, w, l: self.passed.append((m, w, l)) or 7

    def send(self, msg, w=0, l=0):
        return self.hook._message(self.hook.hwnd, msg, w, l, 0, 0)

    def test_messages(self):
        self.send(SD.WM_IME_SETCONTEXT, 1, 0xC000000F)
        self.assertEqual(self.passed[-1], (SD.WM_IME_SETCONTEXT, 1, 0x4000000F))       # 変換中の窓を出させない
        n = len(self.passed)
        self.assertEqual(self.send(SD.WM_IME_STARTCOMPOSITION), 0)
        self.assertTrue(self.hook.active)
        self.assertEqual(self.send(SD.WM_IME_COMPOSITION, 0, SD.GCS_COMPSTR | SD.GCS_COMPATTR), 0)
        self.assertEqual(len(self.passed), n)                                           # IME の窓へ回さない
        self.assertEqual(self.send(SD.WM_IME_COMPOSITION, 0, SD.GCS_RESULTSTR), 7)       # 確定は流す
        self.assertEqual(self.passed[-1][0], SD.WM_IME_COMPOSITION)
        self.assertEqual(self.send(SD.WM_IME_ENDCOMPOSITION), 0)
        self.assertFalse(self.hook.active)
        self.assertTrue(self.hook.dirty)

    def test_swallow_off_passes(self):
        with mock.patch.dict(os.environ, {'CN_IME_SELF_DRAW_SWALLOW': '0'}):
            self.assertEqual(self.send(SD.WM_IME_STARTCOMPOSITION), 7)
            self.assertEqual(self.send(SD.WM_IME_COMPOSITION, 0, SD.GCS_COMPSTR), 7)


class Drawing(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry('420x240+10000+100')
        self.addCleanup(self.root.destroy)
        self.text = tk.Text(self.root, font=('Yu Gothic UI', 14), fg='#123456', bg='#fafafa', width=30, height=6)
        self.text.pack()
        self.text.insert('1.0', '前の行\nここに')
        self.text.mark_set('insert', '2.3')
        self.root.update()
        self.ctl = SD.Controller(self.root)
        self.addCleanup(self.ctl.close)
        self.watch = self.ctl.attach(self.root)
        if self.watch is None:
            raise unittest.SkipTest('Windows の窓の手続きが要る')
        self.ctl.focus_widget = lambda w: self.text
        self.placed = []
        self.ctl.place_candidates = lambda w: self.placed.append(w.painter.target)

    def draw(self, c):
        with mock.patch.object(SD, 'read', lambda hwnd: c):
            self.watch.hook.dirty = True
            self.ctl.refresh(self.watch)
        self.root.update()

    def items(self, canvas, kind):
        return [i for i in canvas.find_all() if canvas.type(i) == kind]

    def test_draw_clauses_cursor_and_end(self):
        before = self.text.get('1.0', 'end')
        self.draw(comp('今日は良い天気', attrs=[2, 2, 2, 1, 1, 2, 2], clauses=(0, 3, 5, 7), cursor=5))
        seg = self.watch.painter.segments[0]
        self.assertTrue(seg.winfo_ismapped())
        texts = self.items(seg, 'text')
        self.assertEqual(seg.itemcget(texts[0], 'text'), '今日は良い天気')
        self.assertEqual(seg.itemcget(texts[0], 'fill'), '#123456')                  # 欄の字の色
        self.assertEqual(str(seg.cget('bg')), self.expect_ground())                       # 06:34Z うにさんの指定でグレーの下地（前は欄の地 #fafafa）
        font = tkfont.Font(root=self.root, font=('Yu Gothic UI', 14))
        self.assertEqual(tkfont.Font(root=self.root, font=seg.itemcget(texts[0], 'font')).actual('family'),
                         font.actual('family'))
        lines = self.items(seg, 'line')
        widths = sorted(float(seg.itemcget(i, 'width')) for i in lines)
        self.assertEqual(widths.count(2.0), 1)                                        # 注目の文節は太い下線
        self.assertEqual(len(lines), 4)                                                # 下線3つ＋変換中のカーソル
        bb = self.text.bbox('insert')
        self.assertEqual((seg.winfo_x(), seg.winfo_y()), (self.text.winfo_x() + bb[0], self.text.winfo_y() + bb[1]))
        self.assertEqual(self.placed[-1][0], seg.winfo_x() + font.measure('今日は'))   # 候補の窓は注目の文節の下
        self.assertEqual(self.text.get('1.0', 'end'), before)                          # 本文には入れない
        self.draw(comp(''))                                                            # 変換の終わり
        self.assertFalse(seg.winfo_ismapped())
        self.assertFalse(self.watch.painter.shown)

    def test_wrap_at_right_edge(self):
        self.text.mark_set('insert', '2.end')
        self.root.update()
        self.draw(comp('あいうえおかきくけこさしすせそたちつてとなにぬねの'))
        segs = [s for s in self.watch.painter.segments if s.winfo_ismapped()]
        self.assertGreaterEqual(len(segs), 2)
        left = self.text.winfo_x() + int(self.text.cget('bd')) + int(self.text.cget('highlightthickness')) \
            + int(self.text.cget('padx'))
        self.assertEqual(segs[1].winfo_x(), left)                                     # 次の行の左端から
        self.assertGreater(segs[1].winfo_y(), segs[0].winfo_y())
        right = self.text.winfo_x() + self.text.winfo_width()
        self.assertLessEqual(segs[0].winfo_x() + segs[0].winfo_width(), right + 2)

    def segs(self):
        return [c for c in self.watch.painter.segments if c.winfo_ismapped()]

    def expect_ground(self):
        rgb = lambda c: tuple(v // 257 for v in self.root.winfo_rgb(c))
        return '#%02x%02x%02x' % SD.ground(rgb('#123456'), rgb('#fafafa'))

    def test_ground_covers_the_range(self):
        font = tkfont.Font(root=self.root, font=('Yu Gothic UI', 14))
        self.draw(comp('今日は良い天気', attrs=[2, 2, 2, 1, 1, 2, 2], clauses=(0, 3, 5, 7), cursor=5))
        seg = self.segs()[0]
        self.assertEqual(str(seg.cget('bg')), self.expect_ground())                       # 下地はグレー（注目の文節も同じ）
        self.assertNotEqual(str(seg.cget('bg')), '#fafafa')
        self.assertEqual(int(seg.cget('width')), font.measure('今日は良い天気') + 2)      # 変換中の字の幅だけ
        widths = sorted(float(seg.itemcget(i, 'width')) for i in self.items(seg, 'line'))
        self.assertEqual(widths.count(2.0), 1)                                           # 太い下線はそのまま

    def test_ground_on_wrapped_lines(self):
        self.text.mark_set('insert', '2.end')
        self.root.update()
        self.draw(comp('あいうえおかきくけこさしすせそたちつてとなにぬねの'))
        segs = self.segs()
        self.assertGreaterEqual(len(segs), 2)
        for seg in segs:
            self.assertEqual(str(seg.cget('bg')), self.expect_ground())                   # 折り返した行も

    def test_theme_change_next_composition(self):
        self.draw(comp('かな'))
        self.draw(comp(''))
        self.text.configure(fg='#e0e0e0', bg='#1e1e1e')                                  # 配色を替えた
        self.draw(comp('かな'))
        g = str(self.segs()[0].cget('bg'))
        self.assertEqual(g, '#%02x%02x%02x' % SD.ground((0xe0, 0xe0, 0xe0), (0x1e, 0x1e, 0x1e)))

    def test_ground_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_IME_SELF_DRAW_BG': '0'}):
            self.draw(comp('かな'))
            self.assertEqual(str(self.segs()[0].cget('bg')), '#fafafa')                    # 前の形: 欄の地のまま

    def test_detach(self):
        self.draw(comp('かな'))
        self.ctl.detach(self.root)
        self.assertEqual(self.watch.painter.segments, [])
        self.assertEqual(self.watch.hook.hwnd, 0)


class Ground(unittest.TestCase):
    """変換中の範囲のグレーの下地（2026-11-25 06:34Z うにさん「入力して変換中の範囲に、グレーの下地を付けてください。
    IMEでは白だった部分」・CN_IME_SELF_DRAW_BG）。"""

    def test_colors_per_theme(self):
        for fg, bg, darker in (((0x20, 0x20, 0x20), (0xff, 0xff, 0xff), True),       # ライト: 地より少し暗い
                               ((0x12, 0x34, 0x56), (0xfa, 0xfa, 0xfa), True),
                               ((0xe0, 0xe0, 0xe0), (0x1e, 0x1e, 0x1e), False),      # ダーク: 地より少し明るい
                               ((0xd4, 0xd4, 0xd4), (0x00, 0x2b, 0x36), False),
                               ((0x80, 0x80, 0x80), (0x30, 0x30, 0x30), False)):     # 字と地が近い配色
            g = SD.ground(fg, bg)
            self.assertNotEqual(g, bg)
            lg, lb = SD.luminance(g), SD.luminance(bg)
            self.assertEqual(lg < lb, darker, (fg, bg, g))
            self.assertGreater(abs(lg - lb), 0.004, (fg, bg, g))                        # 地と見分けられる
            self.assertLess(abs(lg - lb), abs(SD.luminance(fg) - lb) / 2, (fg, bg, g))  # 地寄り
            if SD.contrast(fg, bg) >= 6:
                self.assertGreaterEqual(SD.contrast(g, fg), 4.5, (fg, bg, g))          # 字が読める
            self.assertEqual(len(set(g)), 1 if len(set(bg)) == 1 else len(set(g)))       # 灰色（地が灰色なら）


class Install(unittest.TestCase):
    def test_switch_off_installs_nothing(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app = NS(root=root)
        with mock.patch.dict(os.environ, {'CN_IME_SELF_DRAW': '0'}):
            self.assertIsNone(SD.install(app))
            self.assertIsNone(SD.attach(app, root))
        self.assertIsNone(getattr(app, '_ime_self_draw', None))

    def test_typing_check_hidden_input(self):
        import shutil
        import tempfile
        import typing_check as TC
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        d = tempfile.mkdtemp(prefix='cn-selfdraw-')
        self.addCleanup(shutil.rmtree, d, True)
        app = NS(root=root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.dict(os.environ, {'CN_IME_SELF_DRAW': '1'}), \
                mock.patch.object(TC, 'art_dir', lambda: os.path.join(d, 'no-art')):
            check = TC.TypingCheck(app, log=TC.Log(os.path.join(d, 'log.jsonl')), samples=['今日は雨です。'])
            check.win.geometry('+10000+100')
            check._pump = lambda: None
            root.update()
            ctl = app._ime_self_draw
            self.assertIn(int(check.win.winfo_id()), ctl.watches)                     # 検査の窓にも掛かる
            spec = check.text._cn_ime_draw
            self.assertEqual(spec['font'], ('Yu Gothic UI', 14))                       # お手本の字
            self.assertIs(spec['area'], check.model)
            w = ctl.watches[int(check.win.winfo_id())]
            ctl.focus_widget = lambda _w: check.text
            with mock.patch.object(SD, 'read', lambda hwnd: comp('きょうは')):
                ctl.place_candidates = lambda _w: None
                ctl.refresh(w)
            root.update()
            seg = w.painter.segments[0]
            # 11-29 03:39Z うにさん「文字を確定する位置と、決定後に回答が出る位置の縦の位置を合わせる」: お手本の欄の2行目（隠した
            # 入力欄の所）に描く（前はお手本の下）。06:35Z「上の例題と左端が合わないように、センタリングする」: 幅の中央（前は左）
            self.assertGreater(seg.winfo_x(), check.model.winfo_x())
            self.assertLessEqual(abs((seg.winfo_x() + seg.winfo_width() / 2) - (check.model.winfo_x() + check.model.winfo_width() / 2)), 2)
            self.assertEqual(seg.winfo_y(), check.text.winfo_y())
            rgb = lambda c: tuple(v // 257 for v in root.winfo_rgb(c))
            self.assertEqual(str(seg.cget('bg')), '#%02x%02x%02x' % SD.ground(rgb(spec['fg']), rgb(spec['bg'])))  # 窓の地に合わせる
            check.close()
            self.assertNotIn(w.hwnd, ctl.watches)                                      # 閉じる前に外す
            ctl.close()


if __name__ == '__main__':
    unittest.main()
