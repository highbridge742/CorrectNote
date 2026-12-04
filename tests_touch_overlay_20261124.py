# -*- coding: utf-8 -*-
"""欄に重ねた細い部品（ルーラーの線・終わりの二重罫線・装飾の余白の帯）の上に置いた指も、1本指のなぞりでスクロールし、
軽く叩けば下の本文へのクリックになる（2026-11-24 うにさん「罫線やルーラーの上からも対応して」）。
部品の窓の手続き（paper_window.overlay_touch）が、タッチの印を見て、位置を本文の欄の中へ直し、後ろの Canvas と同じ決まりで
本文の欄へ渡す。マウス・ペンは何もしない（部品の今の働きはそのまま）。本物のタッチは打てないので、user32 を作り物にする。
後半は、アプリを試しの写しで起こし、ルーラーの線と終わりの二重罫線の窓に手続きが掛かることを見る。CN_TOUCH_SCROLL_OVERLAY=0 で前の形。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

import paper_window as P

TOUCH = 0xFF515780
PEN = 0xFF515700


class FakeUser32:
    def __init__(self, dx=0, dy=0):
        self.posted = []
        self.dx, self.dy = dx, dy

    def PostMessageW(self, hwnd, msg, wparam, lparam):
        self.posted.append((int(hwnd), msg, wparam, lparam))
        return 1

    def ClientToScreen(self, hwnd, pt):
        return 0

    def MapWindowPoints(self, a, b, ppt, n):
        pt = ppt._obj
        pt.x += self.dx
        pt.y += self.dy
        return 1


def lp(x, y):
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


def xy(l):
    return l & 0xFFFF, (l >> 16) & 0xFFFF


class OverlayTouch(unittest.TestCase):
    def setUp(self):
        P._touch_state.clear()
        P._press_touch.clear()
        P._forwarded_touch.clear()
        self.u = FakeUser32(dx=2, dy=400)             # 部品は本文の欄の (2, 400) に置いてある
        self.part, self.text = 777, 4242

    def test_pan_on_a_part_becomes_wheel_to_the_text(self):
        u = self.u
        self.assertTrue(P.overlay_touch(u, self.part, self.text, P.WM_LBUTTONDOWN, 1, lp(50, 1), TOUCH))
        for k in range(1, 40):
            P.overlay_touch(u, self.part, self.text, P.WM_MOUSEMOVE, 1, lp(50, 1 - 6 * k), TOUCH)
        P.overlay_touch(u, self.part, self.text, P.WM_LBUTTONUP, 0, lp(50, -233), TOUCH)
        kinds = [m for _h, m, _w, _l in u.posted]
        self.assertEqual(kinds[0], P.WM_LBUTTONDOWN)
        self.assertNotIn(P.WM_MOUSEMOVE, kinds)                   # 動きは送らない
        self.assertIn(P.WM_MOUSEWHEEL, kinds)                     # なぞりはホイール
        self.assertTrue(all(h == self.text for h, _m, _w, _l in u.posted))   # 本文の欄へ
        self.assertEqual(xy(u.posted[0][3]), (52, 401))           # 位置は本文の欄の中へ直す

    def test_tap_clicks_the_text_below(self):
        u = self.u
        P.overlay_touch(u, self.part, self.text, P.WM_LBUTTONDOWN, 1, lp(30, 1), TOUCH)
        P.overlay_touch(u, self.part, self.text, P.WM_LBUTTONUP, 0, lp(30, 1), TOUCH)
        self.assertEqual([(m, xy(l)) for _h, m, _w, l in u.posted],
                         [(P.WM_LBUTTONDOWN, (32, 401)), (P.WM_LBUTTONUP, (32, 401))])

    def test_mouse_and_pen_unchanged(self):
        for extra in (0, PEN):
            for msg in (P.WM_LBUTTONDOWN, P.WM_MOUSEMOVE, P.WM_LBUTTONUP):
                self.assertFalse(P.overlay_touch(self.u, self.part, self.text, msg, 1, lp(5, 1), extra))
        self.assertFalse(P.overlay_touch(self.u, self.part, self.text, 0x0204, 1, lp(5, 1), TOUCH))   # 右ボタン
        self.assertEqual(self.u.posted, [])

    def test_switch(self):
        self.assertTrue(P.overlay_enabled({}))
        self.assertFalse(P.overlay_enabled({'CN_TOUCH_SCROLL_OVERLAY': '0'}))
        self.assertFalse(P.overlay_enabled({'CN_TOUCH_SCROLL': '0'}))


CHILD = r'''
import json, os, sys, time, traceback
from pathlib import Path
def main():
    here = Path.cwd().resolve()
    assert not (here / 'vocabulary.json').exists()
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app, paper_window
    from session import new_tab
    hooked = []
    real = paper_window.attach_overlay_touch
    def spy(hwnd, target):
        got = real(hwnd, target)
        hooked.append((hwnd, target, got))
        return got
    paper_window.attach_overlay_touch = spy
    body = chr(10).join('%d行目の本文です。' % i for i in range(1, 13))
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=body, ruler_rows=[5])]), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    def pump(s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.004)
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        import offscreen_window; offscreen_window.hold(root)
        a = app.CorrectNoteApp(root)
        offscreen_window.hold(root, '1000x600')
        pump(6)
        ed = a.editor
        g = a._editor_guides
        g.set_ruler_rows({5}); g.enabled = True; g.queue_draw(); pump(1.0)
        ids = {}
        for name, w in (('end_rule', ed._end_rule_line), ('end_rule2', ed._end_rule_second_line)):
            ids[name] = (int(w.winfo_id()), int(ed.winfo_id()))
        line = g.lines.get((ed, 5))
        if line is not None:
            ids['ruler'] = (int(line.winfo_id()), int(ed.winfo_id()))
        out['ids'] = ids
        out['hooked'] = [[h, t, bool(ok)] for h, t, ok in hooked]
        out['errors'] = errors[:3]
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
        a._on_close()                  # 窓を閉じる（部品の窓が消える時に手続きが外れて、落ちないこと）
        os._exit(0)
if __name__ == '__main__':
    try:
        main()
    except Exception:
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps({'error': traceback.format_exc()}))
        os._exit(1)
'''


def run_child(case, env_extra=None):
    here = Path(__file__).resolve().parent
    if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
        case.skipTest('写しの中で回す')
    d = Path(tempfile.mkdtemp(prefix='cn-overlay-'))
    for e in here.iterdir():
        if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
            shutil.copy2(e, d / e.name)
    (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
    env = dict(os.environ); env.pop('PYTHONPATH', None); env.update(env_extra or {})
    r = subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=240,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
    shutil.rmtree(d, ignore_errors=True)
    case.assertNotIn('error', got, got.get('error'))
    got['rc'] = r.returncode
    return got


@unittest.skipUnless(sys.platform == 'win32', 'Windows の窓が要る')
class InTheApp(unittest.TestCase):
    def test_parts_get_the_handler(self):
        got = run_child(self)
        self.assertEqual(got['errors'], [], got)
        self.assertEqual(got['rc'], 0, got)                       # 閉じる時に落ちない（手続きは窓と一緒に外れる）
        hooked = {(h, t): ok for h, t, ok in got['hooked']}
        for name in ('end_rule', 'end_rule2', 'ruler'):
            self.assertIn(name, got['ids'], got)
            self.assertTrue(hooked.get(tuple(got['ids'][name])), (name, got))   # 部品の窓 → 本文の欄

    def test_switch_off(self):
        got = run_child(self, {'CN_TOUCH_SCROLL_OVERLAY': '0'})
        self.assertFalse(any(ok for _h, _t, ok in got['hooked']), got)


if __name__ == '__main__':
    unittest.main()
