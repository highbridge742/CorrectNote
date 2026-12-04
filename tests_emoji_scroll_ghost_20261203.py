# -*- coding: utf-8 -*-
"""絵文字が1つの文をスクロールした時、絵文字が二重に見えない・重ねが遅れて付いてこない（2026-12-03 うにさん 07:34Z「絵文字は、
1つだけ出もスクロールが変でした。修正が必要です」・07:40Z「1つしかないですが、2つに見えます」）。
写しの測り: 試しの CN_EMOJI_LESS_REPAINT（描き直しを減らす・案B）が入ると、Tk の手すきの仕事が後回しになる間（解析の最中など）、
置き直した重ねが前の位置に残り（窓の位置が動くのは手すきの時）、動いた後も前の位置の画が描き直されずに残った
（右ドラッグで 0.8 秒以上・二重に見える）。案B は既定オフに戻した（パレットの切り替えは残す・=1 でオン）。
また、重ねを動かした後で前の場所を欄に描き直させる（CN_EMOJI_CLEAR_OLD・案B がオンでも残らなくなった）。
・既定の形で、ホイール・右ドラッグ・スクロールバー・タッチの惰性の間、二重に見える・重ねが前の位置に残る時間が続けて 0.6 秒未満
・直す前の形（CN_EMOJI_LESS_REPAINT=1・CN_EMOJI_CLEAR_OLD=0）では 0.6 秒以上続く（この試験が見分けられることの確かめ）
画は窓の DC から写す（画面に出る画・PrintWindow は描き直させるので使わない）。作った文だけ。run_on_desktop で回す。"""
import json, os, subprocess, sys, tempfile, shutil, unittest
from pathlib import Path

CHILD = r'''
import ctypes, json, os, sys, time, traceback
from pathlib import Path
def main():
    here = Path.cwd().resolve()
    assert not (here / 'vocabulary.json').exists()
    import tkinter as tk, _tkinter
    from unittest.mock import Mock, patch
    from PIL import Image, ImageChops
    import app
    from session import new_tab
    rows = ['%d行目は会議の資料を確認するための作った文です。' % i for i in range(1, 241)]
    rows[59] = '60行目は会議の資料を確認😀するための作った文です。'
    (here / 'settings.json').write_text(json.dumps(dict(layout=os.environ.get('LAYOUT', 'split'), input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=chr(10).join(rows))]), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e))[-400:])
    u = ctypes.windll.user32; g = ctypes.windll.gdi32
    class BIH(ctypes.Structure):
        _fields_ = [('a', ctypes.c_uint32), ('w', ctypes.c_int32), ('h', ctypes.c_int32), ('p', ctypes.c_uint16), ('b', ctypes.c_uint16), ('c', ctypes.c_uint32), ('s', ctypes.c_uint32), ('x', ctypes.c_int32), ('y', ctypes.c_int32), ('u', ctypes.c_uint32), ('i', ctypes.c_uint32)]
    def shot():
        hwnd = u.GetAncestor(root.winfo_id(), 2)
        r = (ctypes.c_long * 4)(); u.GetWindowRect(hwnd, r)
        w, h = r[2] - r[0], r[3] - r[1]
        hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, h)
        old = g.SelectObject(mdc, bmp); g.BitBlt(mdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
        buf = ctypes.create_string_buffer(w * h * 4)
        bi = BIH(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
        g.SelectObject(mdc, old); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
        return Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB'), (r[0], r[1])
    def yellow(img):
        R, G, B = img.split()
        m = ImageChops.multiply(ImageChops.multiply(R.point(lambda v: 255 if v > 215 else 0), G.point(lambda v: 255 if 140 < v < 235 else 0)),
                                B.point(lambda v: 255 if v < 110 else 0))
        return m
    def pump(s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.003)
    out = dict(cases={})
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1100x700+30+30')
        pump(8)
        import emoji_color as _E
        if _E.install(a.editor) is None:
            open('child_out.json', 'w', encoding='utf-8').write(json.dumps({'skip': 'no colour emoji renderer'}))
            os._exit(0)
        panes = [p for p in (a.editor, getattr(a, 'result_view', None)) if p is not None and p.winfo_ismapped()]
        end = time.monotonic() + 60
        while time.monotonic() < end and not (a.line_results and not any(r.get('pending') for r in a.line_results[:120])):
            pump(0.5)
        pump(2)
        T0 = [time.monotonic()]; COUNT = [0]
        import emoji_color as EC
        _ref = EC.EmojiOverlay.refresh
        def _counted(self_, *x):
            COUNT[0] += 1
            return _ref(self_, *x)
        EC.EmojiOverlay.refresh = _counted
        def frame(tag, keep):
            img, origin = shot()
            m = yellow(img)
            panes_out = []
            ghost = lag = partial = 0
            for p in panes:
                px, py = p.winfo_rootx() - origin[0], p.winfo_rooty() - origin[1]
                pw, ph = p.winfo_width(), p.winfo_height()
                crop = m.crop((px, py, px + pw, py + ph))
                prof = list(crop.resize((1, ph), Image.BOX).getdata())
                blobs, y = [], 0
                while y < ph:
                    if prof[y] > 0:
                        y0 = y
                        while y < ph and prof[y] > 0:
                            y += 1
                        n = sum(crop.crop((0, y0, pw, y)).histogram()[255:])
                        if n >= 6:
                            blobs.append((y0, y, n))
                    y += 1
                try:
                    idx = p.search(chr(0x1F600), '1.0', 'end')
                    bb = p.bbox(idx) if idx else None
                except Exception:
                    bb = None
                full = bb is not None and bb[1] >= 0 and bb[1] + bb[3] <= ph
                if len(blobs) > 1:
                    ghost += 1
                if full and not any(abs((b0 + b1) / 2 - (bb[1] + bb[3] / 2)) <= 4 for b0, b1, n in blobs):
                    lag += 1
                if full and any(n < 40 and b0 > 0 and b1 < ph for b0, b1, n in blobs):
                    partial += 1
                panes_out.append(dict(blobs=blobs, glyph=list(bb) if bb else None))
            ov = getattr(a.editor, '_correctnote_emoji_color', None)
            labs = []
            if ov is not None:
                for lab in ov.labels:
                    if lab.winfo_manager():
                        labs.append((int(lab.place_info().get('y', -1)), lab.winfo_y()))
            rec = dict(t=round(time.monotonic() - T0[0], 3), refreshes=COUNT[0], labs=labs, tag=tag, ghost=ghost, lag=lag, partial=partial, panes=panes_out, top=str(a.editor.index('@0,0')))
            if False:
                keep[0] += 1
                img.save(os.path.join(os.environ['SHOT_DIR'], '%s_%s_%d.png' % (os.environ.get('CASE', 'x'), tag, keep[0])))
            return rec
        def run(name, start, steps, settle=1.2):
            a.editor.yview('48.0'); a.editor.mark_set('insert', '50.0'); pump(1.0)
            frames = []; keep = [0]; T0[0] = time.monotonic()
            start()
            t0 = time.monotonic(); k = 0
            while time.monotonic() - t0 < settle:
                if k < len(steps) and time.monotonic() - t0 >= steps[k][0]:
                    steps[k][1](); k += 1
                if not root.dooneevent(_tkinter.DONT_WAIT):
                    time.sleep(0.002)
                frames.append(frame('%s%d' % (name, len(frames)), keep))
            pump(0.5)
            last = frame(name + '_end', keep)
            out['cases'][name] = dict(frames=len(frames), ghost=sum(1 for f in frames if f['ghost']), lag=sum(1 for f in frames if f['lag']),
                                      partial=sum(1 for f in frames if f['partial']), end=last,
                                      worst=[f for f in frames if f['ghost'] or f['partial']][:3], seq=[(f['t'], f['refreshes'], f['labs'], [q['blobs'] for q in f['panes']][0], (f['panes'][0]['glyph'] or [0,0])[1]) for f in frames])
        ex, ey = a.editor.winfo_width() // 2, a.editor.winfo_height() // 2
        wheel = lambda d: (lambda: a.editor.event_generate('<MouseWheel>', delta=d, x=ex, y=ey))
        run('wheel', wheel(-120), [(0.05 * i, wheel(-120)) for i in range(1, 3)], 1.5)
        run('wheel_up', lambda: a.editor.yview('58.0'), [(0.05 * i, wheel(120)) for i in range(0, 3)], 1.5)
        def rdrag(dy_total, n=12):
            def go():
                a.editor.event_generate('<ButtonPress-3>', x=ex, y=ey, rootx=a.editor.winfo_rootx() + ex, rooty=a.editor.winfo_rooty() + ey)
            steps = []
            for i in range(1, n + 1):
                yy = ey + int(dy_total * i / n)
                steps.append((0.03 * i, lambda yy=yy: a.editor.event_generate('<B3-Motion>', x=ex, y=yy, rootx=a.editor.winfo_rootx() + ex,
                                                                               rooty=a.editor.winfo_rooty() + yy)))
            steps.append((0.03 * (n + 1), lambda: a.editor.event_generate('<ButtonRelease-3>', x=ex, y=ey + dy_total,
                                                                        rootx=a.editor.winfo_rootx() + ex, rooty=a.editor.winfo_rooty() + ey + dy_total)))
            return go, steps
        go, steps = rdrag(-90)
        run('rdrag', go, steps, 1.5)
        cmd = str(a.v_scrollbar.cget('command'))
        base = a.editor.yview()[0]
        sb = [(0.03 * i, (lambda f: (lambda: root.tk.eval('%s moveto %f' % (cmd, f))))(base + 0.004 * i)) for i in range(1, 15)]
        run('scrollbar', lambda: None, sb, 1.2)
        inertia = getattr(a, '_scroll_inertia', None)
        if inertia is not None:
            run('touch', lambda: inertia.fling(-400), [], 2.0)
            run('touch_up', lambda: (a.editor.yview('52.0'), inertia.fling(300)), [], 2.0)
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



def longest(seq):
    """ずれの続いた最長の秒数（二重に見える・置いた重ねの窓がまだ前の位置）。"""
    best, start = 0.0, None
    for t, _n, labs, blobs, _gy in seq:
        bad = len(blobs) > 1 or any(p != w for p, w in labs)
        if bad and start is None:
            start = t
        if not bad and start is not None:
            best, start = max(best, t - start), None
    if start is not None:
        best = max(best, seq[-1][0] - start)
    return round(best, 3)


def run_child(case, env_extra):
    here = Path(__file__).resolve().parent
    if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
        case.skipTest('写しの中で回す')
    d = Path(tempfile.mkdtemp(prefix='cn-emojighost-'))
    for e in here.iterdir():
        if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
            shutil.copy2(e, d / e.name)
    (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
    env = dict(os.environ); env.pop('PYTHONPATH', None); env.pop('CN_EMOJI_LESS_REPAINT', None); env.update(env_extra)
    env['SHOT_DIR'] = str(d)
    subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=400,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
    shutil.rmtree(d, ignore_errors=True)
    case.assertNotIn('error', got, got.get('error'))
    if got.get('skip'):
        case.skipTest(got['skip'])
    case.assertEqual(got['errors'], [], got['errors'])
    return {name: longest(v['seq']) for name, v in got['cases'].items()}


class ScrollGhost(unittest.TestCase):
    # 0.6 秒: 直す前（試しの形・前の場所の描き直しなし）は右ドラッグ 0.75・スクロールバー 0.91 秒続いた。直した後も、止まっていた所から
    # 動き出した最初の一歩だけ、次に重ねを置き直すまで（Tk の1回の仕事・0.2〜0.45 秒）前の場所に残ることがある。これは3つの
    # スイッチを全部切った形（12-01 より前の形）でも同じで、直していない（2026-12-03）
    LIMIT = 0.6

    def test_default_has_no_lasting_double(self):
        got = run_child(self, {})
        print('LONGEST default', got, file=sys.stderr)
        self.assertLess(max(got.values()), self.LIMIT, got)

    def test_old_way_shows_it(self):
        # 直す前の形（試しの案B がオン・前の場所の描き直しなし）では、二重が長く続く（この試験が見分けられることの確かめ）
        got = run_child(self, {'CN_EMOJI_LESS_REPAINT': '1', 'CN_EMOJI_CLEAR_OLD': '0'})
        print('LONGEST old', got, file=sys.stderr)
        self.assertGreaterEqual(max(got.values()), self.LIMIT, got)


if __name__ == '__main__':
    unittest.main()
