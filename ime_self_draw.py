# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""IME の変換中の字（未確定の字）を、アプリが自分で欄の上に描く（2026-11-25 うにさん「変換を確定していない時の、白地に
別のフォントで出る文字は、アプリ内だけフォントを変えたりできる？」・CN_IME_SELF_DRAW）。

今の Microsoft IME（TSF）は、アプリが ImmSetCompositionFontW で渡した字を読み戻せる形で受け取るが、変換中の白い窓は
自分の字で描く（2026-11-25 に確かめた・前の comp_font は効かなかった）。そこで変換中の窓を出させず、アプリが描く。

・窓の手続き（最上位の窓＝Tk のキーの入力先）で、WM_IME_SETCONTEXT の lParam から ISC_SHOWUICOMPOSITIONWINDOW を外し、
  WM_IME_STARTCOMPOSITION・確定でない WM_IME_COMPOSITION・WM_IME_ENDCOMPOSITION を IME の窓へ回さない
  （CN_IME_SELF_DRAW_SWALLOW=0 で回す）。確定（GCS_RESULTSTR）はそのまま Tk・ime_burst へ流す（確定の流れ・打鍵の
  記録・補正の読みは変えない）
・窓の手続きの中では Tk を呼ばない（同じ糸で Tcl の鍵を持ったまま呼ばれる）。印（dirty・active）を立てるだけ。描くのは
  Tk の時計（本体の窓が前にある間 30ms・ほかは 300ms）とキーの押し
・変換中の字・文節（GCS_COMPCLAUSE）・注目の文節（GCS_COMPATTR の 1/3）・変換中のカーソル（GCS_CURSORPOS）を IMM で
  読み、焦点の欄のカーソルの所に、欄と同じ字・大きさ・色で重ねて描く（最上位の窓に place した Canvas。本文には入れない）。
  文節ごとに下線（注目の文節は太い下線）。Text で折り返す欄は、欄の右端で次の行の左端へ回す
・候補の窓は ImmSetCandidateWindow（CFS_EXCLUDE）で、描いた注目の文節の下に
・欄に `_cn_ime_draw`（dict: font・fg・bg・area）があればそれで描く（タイピング検査の隠した入力欄＝お手本の下に描く）
・既定はオフ（確かめるまで）。CN_IME_SELF_DRAW=1 か、このファイルの隣の ime_self_draw.enable で入る。=0 で入らない
"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import os
import sys

DEFAULT_ON = False
MARKER = 'ime_self_draw.enable'
FAST_MS = 30
SLOW_MS = 300

WM_IME_SETCONTEXT = 0x0281
WM_IME_STARTCOMPOSITION = 0x010D
WM_IME_ENDCOMPOSITION = 0x010E
WM_IME_COMPOSITION = 0x010F
WM_NCDESTROY = 0x0082
ISC_SHOWUICOMPOSITIONWINDOW = 0x80000000
GCS_COMPSTR = 0x0008
GCS_COMPATTR = 0x0010
GCS_COMPCLAUSE = 0x0020
GCS_CURSORPOS = 0x0080
GCS_RESULTSTR = 0x0800
TARGET_ATTRS = (1, 3)           # ATTR_TARGET_CONVERTED・ATTR_TARGET_NOTCONVERTED
CFS_EXCLUDE = 0x0080
GA_ROOT = 2


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    value = environ.get('CN_IME_SELF_DRAW')
    if value == '0':
        return False
    if value == '1':
        return True
    try:
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), MARKER)):
            return True
    except Exception:
        _quiet('ime_self_draw.enabled#1')
    return DEFAULT_ON


def bg_on(environ=None):
    """変換中の範囲にグレーの下地（2026-11-25 06:34Z うにさん「入力して変換中の範囲に、グレーの下地を付けてください。
    IMEでは白だった部分」・CN_IME_SELF_DRAW_BG=0 で前の形＝欄の地のまま）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_IME_SELF_DRAW_BG') != '0'


GROUND_MIX = 0.14           # 地から字の色へ寄せる割合（地寄り）
GROUND_MIN_MIX = 0.06       # これより薄いと地と見分けにくい
GROUND_CONTRAST = 4.5       # 字との明るさの比（WCAG）


def luminance(rgb):
    """0〜255 の (r, g, b) の相対輝度（WCAG）。"""
    out = []
    for v in rgb:
        v = v / 255.0
        out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def ground(fg, bg):
    """変換中の下地の色 (r, g, b)。地を字の色へ少し寄せた灰色（ダーク系は地より明るく・ライト系は暗く）。
    字との比が GROUND_CONTRAST を割る時は寄せ方を減らす（GROUND_MIN_MIX まで）。"""
    gray_fg = (sum(fg) / 3.0,) * 3                     # 字の色みは混ぜず、灰色に
    mix = GROUND_MIX
    while True:
        g = tuple(int(round(b + (f - b) * mix)) for f, b in zip(gray_fg, bg))
        if contrast(g, fg) >= GROUND_CONTRAST or mix <= GROUND_MIN_MIX:
            return g
        mix = max(GROUND_MIN_MIX, mix - 0.02)


def _rgb(widget, color):
    r, g, b = widget.winfo_rgb(color)
    return r // 257, g // 257, b // 257


def swallow_on(environ=None):
    """変換の始め・途中・終わりの知らせを IME の窓へ回さないか（CN_IME_SELF_DRAW_SWALLOW=0 で回す）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_IME_SELF_DRAW_SWALLOW') != '0'


_api = None


def _win():
    """(ctypes, imm32, user32, CANDIDATEFORM)。Windows 以外・取れない時は False。"""
    global _api
    if _api is not None:
        return _api
    if sys.platform != 'win32':
        _api = False
        return _api
    try:
        import ctypes
        import ctypes.wintypes as wt

        class CANDIDATEFORM(ctypes.Structure):
            _fields_ = [('dwIndex', wt.DWORD), ('dwStyle', wt.DWORD), ('ptCurrentPos', wt.POINT), ('rcArea', wt.RECT)]
        imm = ctypes.WinDLL('imm32')
        user = ctypes.WinDLL('user32')
        imm.ImmGetContext.argtypes = (wt.HWND,)
        imm.ImmGetContext.restype = ctypes.c_void_p
        imm.ImmReleaseContext.argtypes = (wt.HWND, ctypes.c_void_p)
        imm.ImmReleaseContext.restype = wt.BOOL
        imm.ImmGetCompositionStringW.argtypes = (ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD)
        imm.ImmGetCompositionStringW.restype = wt.LONG
        imm.ImmSetCandidateWindow.argtypes = (ctypes.c_void_p, ctypes.POINTER(CANDIDATEFORM))
        imm.ImmSetCandidateWindow.restype = wt.BOOL
        imm.ImmGetOpenStatus.argtypes = (ctypes.c_void_p,)
        imm.ImmGetOpenStatus.restype = wt.BOOL
        user.GetForegroundWindow.restype = wt.HWND
        user.GetAncestor.argtypes = (wt.HWND, wt.UINT)
        user.GetAncestor.restype = wt.HWND
        _api = (ctypes, imm, user, CANDIDATEFORM)
    except Exception:
        _api = False
    return _api


def _bytes(ctypes, imm, himc, index):
    n = int(imm.ImmGetCompositionStringW(himc, index, None, 0))
    if n <= 0:
        return b''
    buf = (ctypes.c_char * n)()
    got = int(imm.ImmGetCompositionStringW(himc, index, buf, n))
    return bytes(buf.raw[:max(0, got)])


def read(hwnd):
    """変換中の字を読む（読むだけ）。{'text','attrs','clauses','cursor'}。IMM が無い・文脈が無い時は None。"""
    api = _win()
    if not api or not hwnd:
        return None
    ctypes, imm, user, _cf = api
    himc = imm.ImmGetContext(hwnd)
    if not himc:
        return None
    try:
        text = _bytes(ctypes, imm, himc, GCS_COMPSTR).decode('utf-16-le', 'replace')
        if not text:
            return {'text': '', 'attrs': (), 'clauses': (), 'cursor': 0}
        attrs = tuple(_bytes(ctypes, imm, himc, GCS_COMPATTR))
        raw = _bytes(ctypes, imm, himc, GCS_COMPCLAUSE)
        clauses = tuple(int.from_bytes(raw[i:i + 4], 'little') for i in range(0, len(raw) - 3, 4))
        cursor = int(imm.ImmGetCompositionStringW(himc, GCS_CURSORPOS, None, 0))
        return {'text': text, 'attrs': attrs, 'clauses': clauses, 'cursor': cursor}
    finally:
        imm.ImmReleaseContext(hwnd, himc)


def clause_runs(comp):
    """[(始め, 終わり, 注目か)]。文節が取れなければ全体を1つ。"""
    text = comp.get('text') or ''
    n = len(text)
    marks = sorted(set(c for c in (comp.get('clauses') or ()) if 0 <= c <= n) | {0, n})
    attrs = comp.get('attrs') or ()
    runs = []
    for a, b in zip(marks, marks[1:]):
        if b > a:
            runs.append((a, b, any(attrs[i] in TARGET_ATTRS for i in range(a, min(b, len(attrs))))))
    return runs


def centered_start(left, right, width):
    """幅 width の字を left〜right の中央に置く時の左の端（入らなければ left）。"""
    return left + max(0, (right - left - width) // 2)


def split_lines(text, measure, first_width, full_width, wrap=True):
    """字を行に分ける: [(始め, 終わり)]。1行目は first_width、続きは full_width（折り返さない欄は1行）。"""
    if not wrap or not text:
        return [(0, len(text))]
    out = []
    start = 0
    width = first_width
    while start < len(text):
        end = start + 1
        while end < len(text) and measure(text[start:end + 1]) <= width:
            end += 1
        if measure(text[start:end]) > width and out == [] and width < full_width:
            out.append((start, start))          # カーソルが右端にあって1字も入らない: 次の行から
            width = full_width
            continue
        out.append((start, end))
        start = end
        width = full_width
    return out


class Hook:
    """1つの窓（Tk の最上位の窓）の手続き。Tk は呼ばず、印を立てるだけ。"""

    def __init__(self, hwnd):
        self.hwnd = 0
        self.dirty = False
        self.active = False
        self._proc = None
        if sys.platform != 'win32' or not hwnd:
            return
        import ctypes as C
        from ctypes import wintypes as W
        self._uid = id(self)
        self._type = C.WINFUNCTYPE(C.c_ssize_t, W.HWND, W.UINT, C.c_size_t, C.c_ssize_t, C.c_size_t, C.c_size_t)
        dll = self._dll = C.WinDLL('comctl32')
        dll.SetWindowSubclass.argtypes = [W.HWND, self._type, C.c_size_t, C.c_size_t]
        dll.SetWindowSubclass.restype = W.BOOL
        dll.RemoveWindowSubclass.argtypes = [W.HWND, self._type, C.c_size_t]
        dll.RemoveWindowSubclass.restype = W.BOOL
        dll.DefSubclassProc.argtypes = [W.HWND, W.UINT, C.c_size_t, C.c_ssize_t]
        dll.DefSubclassProc.restype = C.c_ssize_t
        self._proc = self._type(self._message)
        if dll.SetWindowSubclass(hwnd, self._proc, self._uid, 0):
            self.hwnd = hwnd

    def _def(self, hwnd, message, wparam, lparam):
        return self._dll.DefSubclassProc(hwnd, message, wparam, lparam)

    def _message(self, hwnd, message, wparam, lparam, uid, ref):
        try:
            if message == WM_IME_SETCONTEXT and wparam:
                lparam = lparam & ~ISC_SHOWUICOMPOSITIONWINDOW          # IME に変換中の窓を出させない
            elif message == WM_IME_STARTCOMPOSITION:
                self.active = True
                self.dirty = True
                if swallow_on():
                    return 0
            elif message == WM_IME_COMPOSITION:
                self.dirty = True
                if not (lparam & GCS_RESULTSTR) and swallow_on():
                    return 0                                            # 確定は Tk・ime_burst へ流す
            elif message == WM_IME_ENDCOMPOSITION:
                self.active = False
                self.dirty = True
                if swallow_on():
                    return 0
            elif message == WM_NCDESTROY:
                self.close()
        except Exception:
            _quiet('ime_self_draw.Hook._message#1')
        return self._def(hwnd, message, wparam, lparam)

    def close(self):
        if self.hwnd and self._dll.RemoveWindowSubclass(self.hwnd, self._proc, self._uid):
            self.hwnd = 0


_KEEP_ALIVE = []        # 外せなかった手続き（窓が消えるまで呼び先を生かす・0xC000041D）
DRAW_CLASSES = ('Text', 'Entry', 'TEntry')


class Painter:
    """最上位の窓に place した Canvas（1行に1つ）で描く。"""

    def __init__(self, top):
        self.top = top
        self.segments = []
        self.shown = False
        self.last = None
        self.target = None          # 候補の窓の位置（最上位の窓の中の x, 上, 終わりの x, 下）
        self._fonts = {}

    def _font(self, widget, desc):
        import tkinter.font as tkfont
        key = str(desc)
        f = self._fonts.get(key)
        if f is None:
            f = tkfont.Font(root=widget, font=desc)
            self._fonts[key] = f
        return f

    def hide(self):
        for c in self.segments:
            try:
                c.place_forget()
            except Exception:
                _quiet('ime_self_draw.Painter.hide#1')
        self.shown = False
        self.last = None
        self.target = None

    def destroy(self):
        for c in self.segments:
            try:
                c.destroy()
            except Exception:
                _quiet('ime_self_draw.Painter.destroy#1')
        self.segments = []
        self.shown = False

    def _geometry(self, widget):
        """(x, y, 左, 右, 行の送り, 折り返すか, 字, 字の色, 地の色) を最上位の窓の中の座標で。描けない時は None。"""
        spec = getattr(widget, '_cn_ime_draw', None) or {}
        top = self.top
        cls = widget.winfo_class()
        ox = widget.winfo_rootx() - top.winfo_rootx()
        oy = widget.winfo_rooty() - top.winfo_rooty()

        def opt(name, *alts):
            for n in (name,) + alts:
                try:
                    v = widget.cget(n)
                    if str(v):
                        return v
                except Exception:
                    _quiet('ime_self_draw.Painter._geometry.opt#1')
            return None
        desc = spec.get('font') or opt('font') or 'TkTextFont'
        font = self._font(widget, desc)
        fg = spec.get('fg') or opt('foreground', 'fg') or 'black'
        bg = spec.get('bg') or opt('background', 'bg') or 'white'
        line = int(font.metrics('linespace'))
        area = spec.get('area')
        if area is not None:
            ax = area.winfo_rootx() - top.winfo_rootx()
            return ax, oy, ax, ax + area.winfo_width(), line, True, font, fg, bg
        bb = widget.bbox('insert')
        if not bb:
            return None
        inner = 0
        for n in ('borderwidth', 'highlightthickness'):
            try:
                inner += int(float(widget.cget(n)))
            except Exception:
                _quiet('ime_self_draw.Painter._geometry#1')
        wrap = False
        step = line
        pad = 0
        if cls == 'Text':
            try:
                pad = int(float(widget.cget('padx')))
            except Exception:
                pad = 0
            wrap = str(widget.cget('wrap')) != 'none'
            try:
                d = widget.dlineinfo('insert')
                if d:
                    step = max(line, int(d[3]))
            except Exception:
                _quiet('ime_self_draw.Painter._geometry#2')
        left = ox + inner + pad
        right = ox + widget.winfo_width() - inner - pad
        return ox + bb[0], oy + bb[1], left, right, step, wrap, font, fg, bg

    def show(self, widget, comp):
        """変換中の字を描く。描いたら True。"""
        try:
            g = self._geometry(widget)
        except Exception:
            g = None
        text = comp.get('text') or ''
        if g is None or not text:
            self.hide()
            return False
        x, y, left, right, step, wrap, font, fg, bg = g
        key = (text, tuple(comp.get('attrs') or ()), tuple(comp.get('clauses') or ()), comp.get('cursor'),
               x, y, left, right, step, str(font), str(fg), str(bg), bg_on())
        if key == self.last and self.shown:
            return True
        import tkinter as tk
        measure = font.measure
        lines = split_lines(text, measure, max(1, right - x), max(1, right - left), wrap)
        if (getattr(widget, '_cn_ime_draw', None) or {}).get('center') and len(lines) == 1:
            # 欄の幅の中央に描く（タイピング検査・2026-11-29 06:35Z うにさん「入力中の変換前の表示は、上の例題と左端が
            # 合わないように、センタリングする」）。指定のある欄だけ
            x = centered_start(left, right, measure(text) + 2)
        runs = clause_runs(comp)
        cursor = max(0, min(len(text), int(comp.get('cursor') or 0)))
        line = int(font.metrics('linespace'))
        height = line + 3
        ground_color = bg
        if bg_on():
            try:        # 配色は描くたびに欄から読む（配色を替えると次の変換から新しい色）
                ground_color = '#%02x%02x%02x' % ground(_rgb(widget, fg), _rgb(widget, bg))
            except Exception:
                ground_color = bg
        self.ground = ground_color
        while len(self.segments) < len(lines):
            c = tk.Canvas(self.top, highlightthickness=0, bd=0, takefocus=0)
            self.segments.append(c)
        self.target = None
        for i, c in enumerate(self.segments):
            if i >= len(lines):
                c.place_forget()
                continue
            s, e = lines[i]
            sx = x if i == 0 else left
            sy = y + i * step
            part = text[s:e]
            width = measure(part) + 2
            c.delete('all')
            c.configure(bg=ground_color, width=width, height=height)
            if part:
                c.create_text(0, 0, anchor='nw', text=part, font=font, fill=fg)
            for a, b, target in runs:
                a2, b2 = max(a, s), min(b, e)
                if b2 <= a2:
                    continue
                x1 = measure(text[s:a2])
                x2 = measure(text[s:b2]) - (2 if b2 == b else 0)        # 文節の切れ目に隙間
                c.create_line(x1, line + 1, max(x1 + 1, x2), line + 1, fill=fg, width=2 if target else 1)
                if target and self.target is None:
                    self.target = (sx + x1, sy, sx + max(x1 + 1, x2), sy + height)
            last_line = i == len(lines) - 1
            if s <= cursor < e or (last_line and cursor == e):
                cx = measure(text[s:cursor])
                c.create_line(cx, 0, cx, line, fill=fg, width=1)
            if part or i == 0:
                c.place(x=sx, y=sy)
                c.tk.call('raise', c._w)          # Canvas の lift は図形の重ね順なので、窓の重ね順は raise で
            else:
                c.place_forget()
        if self.target is None:
            self.target = (x, y, x + measure(text), y + height)
        self.shown = True
        self.last = key
        return True


class Watch:
    def __init__(self, top, hook):
        self.top = top
        self.hook = hook
        self.painter = Painter(top)
        self.hwnd = int(top.winfo_id())


class Controller:
    def __init__(self, root):
        self.root = root
        self.watches = {}
        self.job = None
        self.closed = False
        self.kick_job = None

    def attach(self, top):
        try:
            hwnd = int(top.winfo_id())
        except Exception:
            return None
        if hwnd in self.watches:
            return self.watches[hwnd]
        hook = Hook(hwnd)
        if not hook.hwnd:
            return None
        w = Watch(top, hook)
        self.watches[hwnd] = w
        return w

    def detach(self, top):
        try:
            hwnd = int(top.winfo_id())
        except Exception:
            return
        w = self.watches.pop(hwnd, None)
        if w is None:
            return
        w.painter.destroy()
        try:
            w.hook.close()
        except Exception:
            _quiet('ime_self_draw.Controller.detach#1')
        if getattr(w.hook, 'hwnd', 0):
            _KEEP_ALIVE.append(w.hook)

    def focus_widget(self, w):
        try:
            f = w.top.focus_get()
        except Exception:
            return None
        try:
            if f is None or f.winfo_toplevel() is not w.top and str(f.winfo_toplevel()) != str(w.top):
                return None
            if f.winfo_class() not in DRAW_CLASSES:
                return None
        except Exception:
            return None
        return f

    def refresh(self, w):
        w.hook.dirty = False
        widget = self.focus_widget(w)
        comp = read(w.hwnd) if widget is not None else None
        if not comp or not comp.get('text'):
            if w.painter.shown:
                w.painter.hide()
            return False
        if w.painter.show(widget, comp):
            self.place_candidates(w)
            return True
        return False

    def place_candidates(self, w):
        api = _win()
        t = w.painter.target
        if not api or t is None:
            return
        ctypes, imm, user, CANDIDATEFORM = api
        himc = imm.ImmGetContext(w.hwnd)
        if not himc:
            return
        try:
            form = CANDIDATEFORM()
            form.dwIndex = 0
            form.dwStyle = CFS_EXCLUDE
            form.ptCurrentPos.x, form.ptCurrentPos.y = int(t[0]), int(t[3])
            form.rcArea.left, form.rcArea.top, form.rcArea.right, form.rcArea.bottom = (int(v) for v in t)
            imm.ImmSetCandidateWindow(himc, ctypes.byref(form))
        finally:
            imm.ImmReleaseContext(w.hwnd, himc)

    def _ours_in_front(self):
        api = _win()
        if not api:
            return False
        user = api[2]
        try:
            front = user.GetForegroundWindow()
            if not front:
                return False
            for hwnd in self.watches:
                if user.GetAncestor(hwnd, GA_ROOT) == front:
                    return True
        except Exception:
            _quiet('ime_self_draw.Controller._ours_in_front#1')
        return False

    def tick(self):
        self.job = None
        if self.closed:
            return
        for hwnd, w in list(self.watches.items()):
            try:
                if not w.top.winfo_exists():
                    self.watches.pop(hwnd, None)
                    continue
                if w.hook.dirty or w.hook.active or w.painter.shown:
                    self.refresh(w)
            except Exception:
                _quiet('ime_self_draw.Controller.tick#1')
        try:
            self.job = self.root.after(FAST_MS if self._ours_in_front() else SLOW_MS, self.tick)
        except Exception:
            self.job = None

    def kick(self, event=None):
        """キーの押し・焦点の出入り: 時計を待たずに見る。"""
        if self.closed or self.kick_job is not None:
            return
        try:
            self.kick_job = self.root.after_idle(self._kicked)
        except Exception:
            self.kick_job = None

    def _kicked(self):
        self.kick_job = None
        for w in list(self.watches.values()):
            try:
                if w.hook.dirty or w.hook.active or w.painter.shown:
                    self.refresh(w)
            except Exception:
                _quiet('ime_self_draw.Controller._kicked#1')

    def close(self):
        self.closed = True
        for name in ('job', 'kick_job'):
            job = getattr(self, name)
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    _quiet('ime_self_draw.Controller.close#1')
                setattr(self, name, None)
        for w in list(self.watches.values()):
            self.detach(w.top)


def install(app):
    """本体の窓に掛ける（一度だけ）。入らない時は None。"""
    if not enabled():
        return None
    ctl = getattr(app, '_ime_self_draw', None)
    if ctl is not None:
        return ctl
    ctl = Controller(app.root)
    if ctl.attach(app.root) is None:
        return None
    app._ime_self_draw = ctl
    try:
        for seq in ('<KeyPress>', '<KeyRelease>', '<FocusIn>', '<FocusOut>'):
            app.root.bind_all(seq, ctl.kick, add='+')
        ctl.job = app.root.after(SLOW_MS, ctl.tick)
    except Exception:
        _quiet('ime_self_draw.install#1')
    return ctl


def attach(app, top):
    """簡易入力・タイピング検査の窓を開いた時。"""
    ctl = getattr(app, '_ime_self_draw', None)
    if ctl is None:
        ctl = install(app)
    if ctl is None:
        return None
    return ctl.attach(top)


def detach(app, top):
    """窓を壊す前に（手続きを外す・0xC000041D）。"""
    ctl = getattr(app, '_ime_self_draw', None)
    if ctl is not None and top is not None:
        ctl.detach(top)
