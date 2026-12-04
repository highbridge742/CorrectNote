# -*- coding: utf-8 -*-
"""タブを離れている間にカーソルより上の行へ品詞のフォントが付いても、戻した時のカーソルの行が同じ高さに見える
（2026-12-03・R-20261203-02・CN_TAB_KEEP_CURSOR_Y）。前は一番上の行だけを合わせたので、離れている間に高さの変わった行の
分だけ（1行 4px）下がって見えた。見えている間に付いた時は前から戻している（CN_POS_PAINT_KEEP_CURSOR_ROW）。
tests_render_paint_before_align_20261123 が時々 16〜20px で落ちたのと同じずれを、解析の進みに頼らずに毎回作る。
・away: 離れている間に上の行のフォントが付く → カーソルの高さが同じ
・same: 何も変わらない → 一番上の行・カーソルの高さが同じ
・hidden: カーソルが見えない所 → 一番上の行が同じ（前と同じ）
・narrow: 離れている間に窓の幅が変わった → 一番上の行が同じ（折り返しが変わるので高さは合わせない・前と同じ）
作った文だけ。run_on_desktop で回す。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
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
    import app, boundary_colors
    from session import new_tab
    words = ['会議', '資料', '確認', '連絡', '予定', '作業', '準備', '報告', '検討', '変更']
    big = chr(10).join('%d行目は%sの%sを%sするための作った文です。' % (i + 1, words[i % 10], words[(i * 3 + 1) % 10],
                       words[(i * 7 + 2) % 10]) for i in range(120))
    small = chr(10).join('別のタブの%d行目です。' % i for i in range(1, 40))
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=big), new_tab(text=small)]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e))[-500:])
    def pump(s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.003)
    blocked = set(big.split(chr(10))[51:57])        # 52〜57行目のフォントは、離れるまで付けない
    plan_for = boundary_colors.plan_for
    plan_missing = boundary_colors.BoundaryColors._plan_missing
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None), \
            patch.object(boundary_colors, 'plan_for', lambda ap, w, row, text: None if text in blocked else plan_for(ap, w, row, text)), \
            patch.object(boundary_colors.BoundaryColors, '_plan_missing',
                         lambda self, row, text: None if text in blocked else plan_missing(self, row, text)):
        a = app.CorrectNoteApp(root)
        root.geometry('1300x900+40+40')
        ed = a.editor
        end = time.monotonic() + 150            # 全行の解析とフォントを待つ（決まった時間ではなく）
        while time.monotonic() < end and not (a.line_results and len(a.line_results) >= 120
                                              and not any(r.get('pending') for r in a.line_results)):
            pump(0.5)
        pump(2)
        def look():
            d = ed.dlineinfo('insert')
            return dict(top=str(ed.index('@0,0')), y=d[1] if d else None)
        ed.mark_set('insert', '60.4'); ed.see('insert'); pump(1.0)
        ed.yview('48.0'); ed.yview_scroll(9, 'pixels'); pump(1.5)
        out['analysed'] = not any(r.get('pending') for r in a.line_results)
        def there_and_back(away=lambda: None):
            before = look()
            a._switch_tab(1); pump(1.0)
            away()
            a._switch_tab(0); pump(2.5)
            return dict(before=before, after=look())
        out['same'] = there_and_back()
        ed.mark_set('insert', '20.0'); ed.yview('70.0'); ed.yview_scroll(9, 'pixels'); pump(1.5)
        out['hidden'] = there_and_back()
        ed.mark_set('insert', '60.4'); ed.yview('48.0'); ed.yview_scroll(9, 'pixels'); pump(1.5)
        # 離れている間に付く: 上の6行のフォントは始めから止めてあり、離れている間に止めを外す
        pump(1.0)
        out['bare'] = [ed.dlineinfo('%d.0' % r)[3] for r in range(50, 58)]
        out['away'] = there_and_back(blocked.clear)
        out['painted'] = [(ed.dlineinfo('%d.0' % r) or [None] * 4)[3] for r in range(50, 58)]
        out['narrow'] = there_and_back(lambda: (root.geometry('1000x900+40+40'), pump(1.0)))
        out['errors'] = errors
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
        os._exit(0)
if __name__ == '__main__':
    try:
        main()
    except Exception:
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps({'error': traceback.format_exc()}))
        os._exit(1)
'''


class KeepCursorY(unittest.TestCase):
    def run_child(self, env_extra=None):
        here = Path(__file__).resolve().parent
        if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
            self.skipTest('写しの中で回す')
        d = Path(tempfile.mkdtemp(prefix='cn-keepy-'))
        for e in here.iterdir():
            if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
                shutil.copy2(e, d / e.name)
        (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
        env = dict(os.environ); env.pop('PYTHONPATH', None); env.update(env_extra or {})
        subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=400,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
        shutil.rmtree(d, ignore_errors=True)
        self.assertNotIn('error', got, got.get('error'))
        self.assertEqual(got['errors'], [], got)
        self.assertTrue(got['analysed'], got)
        self.assertGreater(sum(got['painted']), sum(got['bare']), got)     # 離れている間に高さが変わった形を作れている
        return got

    def test_same_height_when_fonts_came_while_away(self):
        got = self.run_child()
        self.assertLessEqual(abs(got['away']['after']['y'] - got['away']['before']['y']), 2, got)
        self.assertEqual(got['same']['after'], got['same']['before'], got)
        self.assertEqual(got['hidden']['after']['top'], got['hidden']['before']['top'], got)
        self.assertEqual(got['narrow']['after']['top'], got['narrow']['before']['top'], got)

    def test_switch(self):
        # CN_TAB_KEEP_CURSOR_Y=0（前の形）: 付いた行の分だけ下がって見えた
        got = self.run_child({'CN_TAB_KEEP_CURSOR_Y': '0'})
        self.assertGreater(got['away']['after']['y'] - got['away']['before']['y'], 12, got)


if __name__ == '__main__':
    unittest.main()
