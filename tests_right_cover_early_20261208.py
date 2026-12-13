# -*- coding: utf-8 -*-
"""分割の表示でタブを替えた時、右の補正欄を隠す板（または行き先のタブの画）は、左の本文を入れ替える前に窓に出して描き終える
（CN_RIGHT_COVER_EARLY・2026-12-08 うにさん「オンにしても、補正欄が空欄になってから、タブ移動前の文字がまず出る。オフの時
よりも1回分点滅は減った」）。
前は左を入れ替えた後で板・画を place していて、窓に出るのは Tk の手の空いた時の左の描き直しの後だった。写しの記録（本物の
session の写し・オン/オフとも）: _switch_tab から戻った時に板・画はまだ窓に出ておらず、出たのは 50〜140ms 後。その間の右は
前のタブの字のまま。画が出たのも10回中2回だけ（条件に右の欄の横の送りを、戻る時のまだ前のタブの欄から読んでいた）。
・_switch_tab から戻った時（手の空いた時を1度も回さない）に、右の上に板か画がもう出ている
・画を見せる試し（CN_RIGHT_SHOT）は外した（2026-12-08 うにさんがカードで「外す」）。前のスイッチを入れても画は出ない
・窓の大きさを変えてから戻った時は画ではなく板
・作り直した後は右が行き先の字で、板も画も外れている
自分の Tk の窓だけ（画面の外）・作った例文。"""
import json
import os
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
    import app, split_right_later as S
    from session import new_tab
    big = chr(10).join('%d行目の本文です。会議の資料を作る' % i for i in range(1, 31))
    small = chr(10).join('小さいタブの%d行目' % i for i in range(1, 6))
    settings = dict(layout='split', input_method='kana', input_method_auto=False)
    if os.environ.get('TEST_DECOR'):           # 装飾（裏の絵）を替える。既定は絵あり＝補正欄は透かす窓
        settings.update(decor=os.environ['TEST_DECOR'], decor_full=os.environ['TEST_DECOR'])
    (here / 'settings.json').write_text(json.dumps(settings), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=big), new_tab(text=small)]), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); out = {}
    def pump(s, until=None):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
            if until is not None and until():
                return True
        return False
    def settled():
        return not a._foreground_analysis_pending() and all(r and not r.get('pending') for r in a.line_results) \
            and not S.pending(a)
    def on_top():
        """右の補正欄の上に今出ている物（手の空いた時を回さずに見る）。"""
        boards = [b.winfo_ismapped() for w, b in (getattr(a, '_right_later_covers', None) or ()) if w is a.result_view]
        picture = (getattr(a, '_right_later_pictures', None) or {}).get('result_view')
        if picture is not None and picture.winfo_ismapped() and picture.cget('image'):
            return 'picture'
        if any(boards):
            return 'board'
        return None
    def paper():
        lay = S.layered(a.result_view)
        return None if lay is None else ('hidden' if lay[2] & 2 and lay[1] == 0 else 'shown')
    def switch(k):
        a._switch_tab(k)
        got = dict(on_top=on_top(), right=a.result_view.get('1.0', '1.end'), left=a.editor.get('1.0', '1.end'),
                   paper=paper())
        pump(10, settled); pump(0.5)
        got.update(after=on_top(), right_after=a.result_view.get('1.0', '1.end'), paper_after=paper())
        return got
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        import offscreen_window; offscreen_window.hold(root)
        a = app.CorrectNoteApp(root)
        import offscreen_window; offscreen_window.hold(root, '1000x600')
        pump(60, settled); pump(1)
        out['first'] = switch(1)            # 初めて行くタブ
        out['back'] = switch(0)             # 解き終えたタブへ戻る
        out['again'] = switch(1)
        root.geometry('1010x600'); pump(1)
        out['resized'] = switch(0)          # 窓の大きさを変えてから戻る
        import offscreen_window; out['on_screen'] = offscreen_window.on_a_screen(root)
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
    d = Path(tempfile.mkdtemp(prefix='cn-rce-'))
    import shutil
    for e in here.iterdir():
        if e.is_file() and e.suffix == '.py':
            shutil.copy2(e, d / e.name)
        elif e.is_file() and e.suffix in ('.json', '.txt', '.tsv', '.gz', '.bin', '.dic', '.csv') and e.name not in (
                'settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
            shutil.copy2(e, d / e.name)
    (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
    env = dict(os.environ); env.pop('PYTHONPATH', None); env.update(env_extra or {})
    subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=300,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
    shutil.rmtree(d, ignore_errors=True)
    case.assertNotIn('error', got, got.get('error'))
    return got


def check_ends(case, got):
    for name in ('first', 'back', 'again', 'resized'):
        step = got[name]
        case.assertIsNone(step['after'], (name, got))                    # 作り直したら外す
        case.assertEqual(step['right_after'][:2], step['left'][:2], (name, got))     # 右は行き先の字
    case.assertFalse(got['on_screen'], got)


class CoverEarly(unittest.TestCase):
    def test_board_is_up_when_the_switch_returns(self):
        got = run_child(self, {'CN_RIGHT_SHOT': '0'})
        for name in ('first', 'back', 'again', 'resized'):
            step = got[name]
            self.assertTrue(step['left'][:2] != step['right'][:2], (name, got))   # 右はまだ前のタブの字…
            self.assertEqual(step['on_top'], 'board', (name, got))              # …なので、もう板の下にある
        check_ends(self, got)

    def test_no_picture_even_with_the_former_switch(self):
        # 画を見せる試しは外した（2026-12-08 うにさんがカードで「外す」・裏に絵のあるテーマでは効かなかった）。前は ふつうの
        # 窓（裏の絵なし）で解き終えたタブへ戻ると画が出た。今は前のスイッチ CN_RIGHT_SHOT=1 を入れても、いつも板
        got = run_child(self, {'CN_RIGHT_SHOT': '1', 'TEST_DECOR': 'none'})     # 裏の絵なし（ふつうの窓）
        for name in ('first', 'back', 'again', 'resized'):
            self.assertEqual(got[name]['on_top'], 'board', (name, got))
        check_ends(self, got)

    def test_paper_theme_hides_the_pane_itself(self):
        # 絵のあるテーマ（既定）: 補正欄は透かす窓で、上に置いた板・画では字が隠れない（2026-12-08 うにさんの画像）。
        # 切り替えから戻った時に欄の窓そのものが透明・画は出さない・作り直した後は元に戻る
        got = run_child(self, {'CN_RIGHT_SHOT': '1'})
        for name in ('first', 'back', 'again', 'resized'):
            step = got[name]
            self.assertEqual(step['paper'], 'hidden', (name, got))
            self.assertNotEqual(step['on_top'], 'picture', (name, got))
            self.assertEqual(step['paper_after'], 'shown', (name, got))
        check_ends(self, got)

    def test_switch_off_is_the_former_order(self):
        got = run_child(self, {'CN_RIGHT_SHOT': '0', 'CN_RIGHT_COVER_EARLY': '0'})
        for name in ('first', 'back'):
            self.assertIsNone(got[name]['on_top'], (name, got))         # 前の形: 戻った時はまだ窓に出ていない
        check_ends(self, got)


if __name__ == '__main__':
    unittest.main()
