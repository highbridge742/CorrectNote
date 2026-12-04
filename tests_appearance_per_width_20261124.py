# -*- coding: utf-8 -*-
"""全角モード（IME が開いていて全角で打つ形）と半角モードで、外見の装飾と濃さを別々にする（2026-11-24 うにさん「全角モードの
時と半角モードの時で、外見の装飾と濃さを別々に設定できるようにする。配色は共通。半角をメニューの上に置く。全角には、
『半角と同じ』という項目も用意する」）。
・今までの設定（decor・decor_strength）は半角の組。全角の組は既定で「半角と同じ」（見た目は今と変わらない）
・全角の組を選ぶと、全角モードの間はその装飾・濃さ、半角に戻れば半角の組。配色は共通
・外見のメニューの装飾・濃さは「半角」が上、「全角」（先頭に「半角と同じ」）が下
CN_APPEARANCE_PER_WIDTH=0 で前の形。アプリを試しの写し（作った例文）で子として起こす。IME は見ず、全角・半角は app._set_ime_wide で替える。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

CHILD = r'''
import json, os, sys, time, traceback
from pathlib import Path
def main():
    here = Path.cwd().resolve()
    assert not (here / 'vocabulary.json').exists()
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    from session import new_tab
    body = chr(10).join('%d行目の作った文です。' % i for i in range(1, 2001))
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                        theme='light', decor='sakura', decor_strength='normal')), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=body)]), ensure_ascii=False), encoding='utf-8')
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
        paper = a.result_view._correctnote_paper
        def look():
            return dict(decor=paper.decor, color=str(paper.color), theme=a.settings.get('theme'))
        menus = {kind: menu for menu, kind in a._look_menus}
        def entries(menu):
            got = []
            for i in range((menu.index('end') or 0) + 1):
                kind = menu.type(i)
                if kind == 'separator':
                    got.append('-')
                elif kind == 'command':
                    got.append('[%s]' % menu.entrycget(i, 'label'))
                else:
                    got.append(str(menu.entrycget(i, 'value')))
            return got
        out['menu_decor'] = entries(menus['decor'])
        out['menu_strength'] = entries(menus['strength'])
        out['half_start'] = look()
        per_width = hasattr(a, 'decor_full_var')
        out['per_width'] = per_width
        if per_width:
            # IME を見る時計は止める（試しの窓では IME が半角と答え、ここで替えた全角を戻してしまう）
            a._ime_width_tick = lambda: None
            if getattr(a, '_ime_width_job', None) is not None:
                root.after_cancel(a._ime_width_job); a._ime_width_job = None
            out['full_default'] = list(a._saved_decor_full())
            a._set_ime_wide(True); pump(0.3)
            out['full_same'] = look()                             # 半角と同じ
            a._set_ime_wide(False); pump(0.2)
            a.decor_full_var.set('hoshizora'); a.decor_strength_full_var.set('strong'); a._choose_decor_full(); pump(0.3)
            out['half_after_choose'] = look()                     # 半角の間は半角の組のまま
            t = time.perf_counter(); a._set_ime_wide(True); out['switch_ms'] = round((time.perf_counter() - t) * 1000, 1)
            pump(0.3)
            out['full'] = look()
            t = time.perf_counter(); a._set_ime_wide(False); out['switch_back_ms'] = round((time.perf_counter() - t) * 1000, 1)
            pump(0.3)
            out['half_again'] = look()
            out['saved'] = [a.settings.get(k) for k in ('decor', 'decor_strength', 'decor_full', 'decor_strength_full')]
            # 半角の組を替えても、全角の組はそのまま
            a._set_ime_wide(True); pump(0.1)
            a.decor_var.set('wamon'); a._choose_decor(); pump(0.2)
            out['full_after_half_change'] = look()
            a._set_ime_wide(False); pump(0.2)
            out['half_after_half_change'] = look()
        out['errors'] = errors[:3]
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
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
    d = Path(tempfile.mkdtemp(prefix='cn-perwidth-'))
    for e in here.iterdir():
        if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
            shutil.copy2(e, d / e.name)
    (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
    env = dict(os.environ); env.pop('PYTHONPATH', None); env.update(env_extra or {})
    subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=240,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
    shutil.rmtree(d, ignore_errors=True)
    case.assertNotIn('error', got, got.get('error'))
    return got


class PerWidth(unittest.TestCase):
    def test_per_width(self):
        got = run_child(self)
        self.assertEqual(got['errors'], [], got)
        # メニュー: 半角が上、全角（先頭に「半角と同じ」）が下
        md = got['menu_decor']
        self.assertEqual(md[0], '[半角]', md)
        self.assertIn('[全角]', md)
        full_at = md.index('[全角]')
        self.assertEqual(md[full_at + 1], 'same', md)
        self.assertLess(md.index('sakura'), full_at, md)
        ms = got['menu_strength']
        self.assertEqual(ms[0], '[半角]', ms)
        self.assertEqual(ms[ms.index('[全角]') + 1], 'same', ms)
        # 前の設定は半角の組へ。全角は「半角と同じ」で始まる
        self.assertEqual(got['half_start']['decor'], 'sakura', got)
        self.assertEqual(got['full_default'], ['same', 'same'], got)
        self.assertEqual(got['full_same'], got['half_start'], got)                # 半角と同じ: 見た目は変わらない
        self.assertEqual(got['half_after_choose'], got['half_start'], got)
        self.assertEqual(got['full']['decor'], 'hoshizora', got)                   # 全角の組
        self.assertNotEqual(got['full']['color'], got['half_start']['color'], got)  # 濃さも別
        self.assertEqual(got['half_again'], got['half_start'], got)                # 半角に戻れば半角の組
        self.assertEqual(got['full']['theme'], got['half_start']['theme'], got)     # 配色は共通
        self.assertEqual(got['saved'], ['sakura', 'normal', 'hoshizora', 'strong'], got)
        self.assertEqual(got['full_after_half_change']['decor'], 'hoshizora', got)  # 半角の組を替えても全角はそのまま
        self.assertEqual(got['half_after_half_change']['decor'], 'wamon', got)
        self.assertLess(got['switch_ms'], 300, got)                                # 替わる時に重くない
        self.assertLess(got['switch_back_ms'], 300, got)

    def test_switch_back(self):
        got = run_child(self, {'CN_APPEARANCE_PER_WIDTH': '0'})
        self.assertNotIn('[半角]', got['menu_decor'], got)
        self.assertNotIn('same', got['menu_decor'], got)
        self.assertEqual(got['half_start']['decor'], 'sakura', got)


if __name__ == '__main__':
    unittest.main()
