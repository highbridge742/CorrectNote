# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
# -*- coding: utf-8 -*-
"""Colour emoji over a tk.Text on Windows (Notepad-like).

2026-10-13 うにさん「別のところからペーストすると絵文字は入るが、見た目に色が
付いていない。Windowsのメモ帳と同じ見た目にする」. Tk 8.6.9 draws text with
GDI, which has no colour fonts, so emoji come out in black. Each visible emoji
is drawn again with DirectWrite + Direct2D (D2D1_DRAW_TEXT_OPTIONS_ENABLE_COLOR_FONT)
into a GDI memory bitmap through ctypes (no COM apartment on the Tk thread), turned into a PhotoImage and laid over the
glyph as a small label. The text itself is not changed (no embedded images),
so indexes, analysis, undo and copying see the same characters as before.

Prototype and measurements: tools_local/v114_emoji/ (WORK.md)."""
import ctypes
import os
import re
import sys

# Emoji drawn in colour. Characters outside these (e.g. 𠮷 and other CJK
# Extension characters, or ❤ without U+FE0F) keep Tk's own drawing, as in
# Notepad where they stay text-style.
_PRESENTATION_BMP = (
    '\u231a\u231b\u23e9-\u23ec\u23f0\u23f3\u25fd\u25fe\u2614\u2615'
    '\u2648-\u2653\u267f\u2693\u26a1\u26aa\u26ab\u26bd\u26be\u26c4\u26c5'
    '\u26ce\u26d4\u26ea\u26f2\u26f3\u26f5\u26fa\u26fd\u2705\u270a\u270b'
    '\u2728\u274c\u274e\u2753-\u2755\u2757\u2795-\u2797\u27b0\u27bf'
    '\u2b1b\u2b1c\u2b50\u2b55')
_BASE = ('(?:[\U0001F000-\U0001FAFF]|[' + _PRESENTATION_BMP + ']'
         '|[\u00a9\u00ae\u203c-\u3299]\ufe0f)')
_MODS = '[\ufe0f\u20e3\U0001F3FB-\U0001F3FF\U000E0020-\U000E007F]'
EMOJI = re.compile(
    '[\U0001F1E6-\U0001F1FF]{2}'                       # flags
    '|[0-9#*]\ufe0f?\u20e3'                            # keycaps
    '|' + _BASE + _MODS + '*(?:\u200d' + '(?:' + _BASE + '|[\u2000-\u3299])'
    + _MODS + '*)*')

POLL_MS = 90

# 描き直しの回数・高さを減らす（案B・試し・2026-12-02 うにさん「試す」・CN_EMOJI_LESS_REPAINT・試験 tests_emoji_less_repaint_20261202）。
# 既定はオフ（=1 でオン）。コマンドパレットの「絵文字の描き直しを減らす（試し）」で、再起動せずに切り替える（_LESS_OVERRIDE。保存はしない）。
# 2026-12-03 既定オフに戻した（開発版も）: うにさん 07:34Z「絵文字は、1つだけ出もスクロールが変でした。修正が必要です」。オンの間は、
# Tk の手すきの仕事が後回しになる時（解析の最中など）、置き直した重ねが前の位置に残り、動いた後も前の位置の画が描き直されずに残って
# 二重に見えた（写しで右ドラッグ 0.75 秒・スクロールバー 0.9 秒。オフでは 0.35 秒未満）。試験 tests_emoji_scroll_ghost_20261203
_LESS_OVERRIDE = None


def less_repaint_on(environ=None):
    if _LESS_OVERRIDE is not None:
        return _LESS_OVERRIDE
    environ = os.environ if environ is None else environ
    value = environ.get('CN_EMOJI_LESS_REPAINT')
    if value == '0':
        return False
    if value == '1':
        return True
    return False


def toggle_less_repaint():
    """オン・オフを入れ替える。入れ替えた後の値を返す。"""
    global _LESS_OVERRIDE
    _LESS_OVERRIDE = not less_repaint_on()
    return _LESS_OVERRIDE
SAME_VIEW_RETRIES = 5       # 同じ見え方で、置けなかった絵文字を見直す回数（_same_view）
QUIET_POLL_MS = 1000
# Variation selectors drawn as letters of their own. Tk 8.6.9 gives U+FE0F
# (and U+FE0E) a width of its own (18px at 10pt) and draws a BMP base such as
# ❤ with its text glyph, so ❤ + U+FE0F took two characters' room (2026-10-15 うにさん
# 「絵文字が2つ幅でした」). The selector is hidden (elide) and a pictograph
# base is drawn in the emoji font at its own size, so the colour lands in one
# emoji width like 😀. The text is unchanged: copying, analysis, undo and the
# cursor (text_edit's clusters) still see U+FE0F.
VS_TAG = 'correctnote_emoji_vs'
# Tk's own (black and white) glyph of an emoji the colour is laid over is
# drawn in the colour behind it, so the moment before a label is placed shows
# nothing instead of a black and white emoji (2026-10-15 うにさん: rows coming
# in at the top while scrolling). One tag per background colour.
HIDE_TAG = 'correctnote_emoji_hide_'
FONT_TAG = 'correctnote_emoji_font'
EMOJI_FAMILY = 'Segoe UI Emoji'
SYMBOL_FAMILY = 'Segoe UI Symbol'
MAX_LABELS = 240        # a screen full of emoji still stays light


def emoji_spans(text):
    """[(start, end)] of the emoji drawn in colour, in Python indexes."""
    return [m.span() for m in EMOJI.finditer(text or '')]


_PAIR_COLUMNS = {}


def emoji_columns(widget):
    """How many `row.col` columns an emoji outside the BMP takes in this Tk.

    Tk 8.6.9 (Python 3.9) reads `row.col` with an emoji as one column, while
    Tk 8.6.12 and later (Python 3.11, which builds the released EXE) count its
    two UTF-16 halves (CI 2026-10-14: the colour was laid one character off
    per earlier emoji). Measured once per interpreter on a hidden pane."""
    key = id(widget.tk)
    if key not in _PAIR_COLUMNS:
        import tkinter as tk
        # The probe's font (TkFixedFont, ＭＳ ゴシック) must not be the first to
        # ask for 😀: it would take one em for the rest of the process (prime).
        prime(widget, '\U0001F600')
        probe = tk.Text(widget)
        try:
            probe.insert('1.0', 'a\U0001F600b')
            _PAIR_COLUMNS[key] = 1 if probe.get('1.2') == 'b' else 2
        finally:
            probe.destroy()
    return _PAIR_COLUMNS[key]


# Tk 8.6.12+ (Python 3.11: the released EXE and CI) keeps, for the whole
# process and for each emoji outside the BMP, the fallback font that first
# served it, and gives that emoji its width in every font afterwards: 21px at
# 11pt when メイリオ, 游ゴシック or Segoe UI asked first, 19px for Meiryo UI,
# 15px (one em) for ＭＳ ゴシック, BIZ UD ゴシック, 游明朝 or TkFixedFont, even
# in Segoe UI Emoji (2026-10-17, CI tests_emoji_color 218: 😀 was first shown
# in a plain Text by EmojiCursorTests and took 6px less than ❤️ and 👨‍👩‍👧).
# So the emoji font is asked first, once per emoji and process, when the
# emoji comes into a pane (text_edit's observer) or into emoji_columns' probe:
# every emoji then takes the emoji font's room, as in Tk 8.6.9, whatever the
# pane's font. A new emoji costs Tk 12-18ms once (it looks through the
# system's fonts), so they are not all asked at start-up (about 20s). Tk 8.6.9
# has no such memory and is left alone.
_PRIMED = set()
_PRIMES = {}        # id(interpreter) -> whether this Tk keeps the first font


def prime(widget, text):
    """Ask the emoji font first for the emoji in `text` this process has not
    shown yet (see above)."""
    if sys.platform != 'win32':
        return
    new = {ch for ch in text if '\U0001F000' <= ch <= '\U0001FAFF'} - _PRIMED
    if not new:
        return
    key = id(widget.tk)
    if key not in _PRIMES:
        try:
            level = tuple(int(p) for p in
                          re.findall(r'\d+', str(widget.tk.call('info', 'patchlevel')))[:3])
        except Exception:
            level = ()
        _PRIMES[key] = level >= (8, 6, 10)
    if not _PRIMES[key]:
        return
    _PRIMED.update(new)
    try:
        widget.tk.call('font', 'measure', '{%s} 11' % EMOJI_FAMILY, ''.join(sorted(new)))
    except Exception:
        pass


def _units(text):
    return len(text.encode('utf-16-le')) // 2


if sys.platform == 'win32':
    from ctypes import wintypes as _wt

    class _GUID(ctypes.Structure):
        _fields_ = [('Data1', _wt.DWORD), ('Data2', _wt.WORD), ('Data3', _wt.WORD),
                    ('Data4', ctypes.c_ubyte * 8)]

        def __init__(self, text):
            import uuid
            u = uuid.UUID(text)
            super().__init__(u.time_low, u.time_mid, u.time_hi_version,
                             (ctypes.c_ubyte * 8)(*u.bytes[8:]))

    class _PIXEL_FORMAT(ctypes.Structure):
        _fields_ = [('format', ctypes.c_uint), ('alphaMode', ctypes.c_uint)]

    class _RT_PROPERTIES(ctypes.Structure):
        _fields_ = [('type', ctypes.c_uint), ('pixelFormat', _PIXEL_FORMAT),
                    ('dpiX', ctypes.c_float), ('dpiY', ctypes.c_float),
                    ('usage', ctypes.c_uint), ('minLevel', ctypes.c_uint)]

    class _COLOR_F(ctypes.Structure):
        _fields_ = [('r', ctypes.c_float), ('g', ctypes.c_float),
                    ('b', ctypes.c_float), ('a', ctypes.c_float)]

    class _RECT_F(ctypes.Structure):
        _fields_ = [('left', ctypes.c_float), ('top', ctypes.c_float),
                    ('right', ctypes.c_float), ('bottom', ctypes.c_float)]


def _method(obj, index, *argtypes, restype=ctypes.c_long):
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtbl[index])
    return lambda *args: fn(obj, *args)


def _check(hr, what):
    if hr < 0:
        raise OSError('%s failed: 0x%08x' % (what, hr & 0xffffffff))


def _release(obj):
    if obj:
        _method(obj, 2, restype=ctypes.c_ulong)()


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


class EmojiRenderer:
    """DirectWrite + Direct2D drawing into a GDI memory bitmap (Windows only).

    No COM apartment is set up on the caller's thread: the Direct2D and
    DirectWrite factories are not COM-activated, and a DC render target
    replaces the WIC bitmap that needed CoInitializeEx on the Tk thread
    (CI 2026-10-14: an owned UIA request stopped finishing once the Tk thread
    had been put into a COM apartment).

    Drawn by the CPU, never handed to the graphics card (2026-10-20: a PC running
    CorrectNote crashed in its graphics driver, igdkmdn64.sys). Only small glyph
    images are drawn, so software drawing costs little."""
    FAMILY = 'Segoe UI Emoji'
    # D2D1_RENDER_TARGET_TYPE: 0 DEFAULT (the GPU when there is one), 1 SOFTWARE
    TARGET_TYPE = 1

    def __init__(self, target_type=None):
        d2d1 = ctypes.WinDLL('d2d1')
        dwrite = ctypes.WinDLL('dwrite')
        self.gdi = ctypes.WinDLL('gdi32')
        self.gdi.CreateCompatibleDC.argtypes = [_wt.HDC]
        self.gdi.CreateCompatibleDC.restype = _wt.HDC
        self.gdi.CreateDIBSection.argtypes = [_wt.HDC, ctypes.c_void_p, ctypes.c_uint,
                                              ctypes.POINTER(ctypes.c_void_p), _wt.HANDLE,
                                              _wt.DWORD]
        self.gdi.CreateDIBSection.restype = _wt.HBITMAP
        self.gdi.SelectObject.argtypes = [_wt.HDC, _wt.HGDIOBJ]
        self.gdi.SelectObject.restype = _wt.HGDIOBJ
        self.gdi.DeleteObject.argtypes = [_wt.HGDIOBJ]
        self.gdi.DeleteDC.argtypes = [_wt.HDC]
        self.d2d = ctypes.c_void_p()
        d2d1.D2D1CreateFactory.argtypes = [ctypes.c_uint, ctypes.POINTER(_GUID),
                                           ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        _check(d2d1.D2D1CreateFactory(0, ctypes.byref(_GUID('06152247-6f50-465a-9245-118bfd3b6007')),
                                      None, ctypes.byref(self.d2d)), 'D2D1CreateFactory')
        self.dw = ctypes.c_void_p()
        dwrite.DWriteCreateFactory.argtypes = [ctypes.c_uint, ctypes.POINTER(_GUID),
                                               ctypes.POINTER(ctypes.c_void_p)]
        _check(dwrite.DWriteCreateFactory(0, ctypes.byref(_GUID('b859ee5a-d838-4b5b-a2e8-1adc7d93db48')),
                                          ctypes.byref(self.dw)), 'DWriteCreateFactory')
        # One DC render target, bound to a fresh memory bitmap per glyph.
        self.target = ctypes.c_void_p()
        kind = self.TARGET_TYPE if target_type is None else target_type
        props = _RT_PROPERTIES(kind, _PIXEL_FORMAT(87, 3), 96.0, 96.0, 0, 0)   # B8G8R8A8, IGNORE
        _check(_method(self.d2d, 16, ctypes.POINTER(_RT_PROPERTIES),
                       ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(props), ctypes.byref(self.target)),
               'CreateDCRenderTarget')
        _method(self.target, 34, ctypes.c_uint, restype=None)(2)     # grayscale AA
        self.brush = ctypes.c_void_p()
        black = _COLOR_F(0, 0, 0, 1)
        _check(_method(self.target, 8, ctypes.POINTER(_COLOR_F), ctypes.c_void_p,
                       ctypes.POINTER(ctypes.c_void_p))(
                           ctypes.byref(black), None, ctypes.byref(self.brush)),
               'CreateSolidColorBrush')
        self._formats = {}

    def _format(self, px, family=None, leading=False):
        key = (px, family, leading)
        fmt = self._formats.get(key)
        if fmt is None:
            fmt = ctypes.c_void_p()
            create = _method(self.dw, 15, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint,
                             ctypes.c_uint, ctypes.c_uint, ctypes.c_float, ctypes.c_wchar_p,
                             ctypes.POINTER(ctypes.c_void_p))
            _check(create(family or self.FAMILY, None, 400, 0, 5, float(px), 'ja-jp',
                          ctypes.byref(fmt)), 'CreateTextFormat')
            _method(fmt, 3, ctypes.c_uint)(0 if leading else 2)   # SetTextAlignment(LEADING/CENTER)
            _method(fmt, 4, ctypes.c_uint)(2)       # SetParagraphAlignment(CENTER)
            _method(fmt, 5, ctypes.c_uint)(1)       # SetWordWrapping(NO_WRAP)
            self._formats[key] = fmt
        return fmt

    def render(self, text, px, width, height, bg, fg=None, family=None, leading=False):
        """PPM bytes of `text` drawn in colour, centred on an opaque bg.

        fg/family/leading draw a whole line of text (2026-10-19, the word book): letters in
        `fg` with the `family` font, emoji in colour by DirectWrite's own font fallback, from
        the left edge."""
        if fg is not None:
            ink = _COLOR_F(*_rgb(fg), 1.0)
            _method(self.brush, 8, ctypes.POINTER(_COLOR_F), restype=None)(ctypes.byref(ink))   # SetColor
            try:
                return self._render(text, px, width, height, bg, self._format(px, family, leading))
            finally:
                black = _COLOR_F(0, 0, 0, 1)
                _method(self.brush, 8, ctypes.POINTER(_COLOR_F), restype=None)(ctypes.byref(black))
        return self._render(text, px, width, height, bg, self._format(px))

    def _render(self, text, px, width, height, bg, fmt):
        class _BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [('biSize', _wt.DWORD), ('biWidth', ctypes.c_long),
                        ('biHeight', ctypes.c_long), ('biPlanes', _wt.WORD),
                        ('biBitCount', _wt.WORD), ('biCompression', _wt.DWORD),
                        ('biSizeImage', _wt.DWORD), ('biXPelsPerMeter', ctypes.c_long),
                        ('biYPelsPerMeter', ctypes.c_long), ('biClrUsed', _wt.DWORD),
                        ('biClrImportant', _wt.DWORD)]
        header = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), width, -height, 1, 32, 0,
                                   0, 0, 0, 0, 0)
        bits = ctypes.c_void_p()
        dc = self.gdi.CreateCompatibleDC(None)
        if not dc:
            raise OSError('CreateCompatibleDC failed')
        bitmap = self.gdi.CreateDIBSection(dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
        try:
            if not bitmap or not bits:
                raise OSError('CreateDIBSection failed')
            old = self.gdi.SelectObject(dc, bitmap)
            try:
                rect = _wt.RECT(0, 0, width, height)
                _check(_method(self.target, 57, _wt.HDC, ctypes.POINTER(_wt.RECT))(
                    dc, ctypes.byref(rect)), 'BindDC')
                _method(self.target, 48, restype=None)()                     # BeginDraw
                back = _COLOR_F(*_rgb(bg), 1.0)
                _method(self.target, 47, ctypes.POINTER(_COLOR_F), restype=None)(ctypes.byref(back))
                area = _RECT_F(0, 0, float(width), float(height))
                n = len(text.encode('utf-16-le')) // 2
                _method(self.target, 27, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p,
                        ctypes.POINTER(_RECT_F), ctypes.c_void_p, ctypes.c_uint,
                        ctypes.c_uint, restype=None)(
                            text, n, fmt, ctypes.byref(area), self.brush, 4, 0)
                _check(_method(self.target, 49, ctypes.c_void_p, ctypes.c_void_p)(None, None),
                       'EndDraw')
                ctypes.WinDLL('gdi32').GdiFlush()
                raw = ctypes.string_at(bits, width * height * 4)
            finally:
                self.gdi.SelectObject(dc, old)
        finally:
            if bitmap:
                self.gdi.DeleteObject(bitmap)
            self.gdi.DeleteDC(dc)
        rgb = bytearray(width * height * 3)
        rgb[0::3] = raw[2::4]
        rgb[1::3] = raw[1::4]
        rgb[2::3] = raw[0::4]
        return b'P6 %d %d 255' % (width, height) + bytes([10]) + bytes(rgb)


def line_image(master, text, font, fg, bg, height):
    """A PhotoImage of one line `text` in `font` and `fg` with its emoji in colour, or None
    (no emoji, not Windows, or DirectWrite unavailable). For widgets that are not a tk.Text,
    such as the word book's buttons (2026-10-19 うにさん「単語帳に絵文字を追加すると色がない」)."""
    if not emoji_spans(text) or sys.platform != 'win32':
        return None
    r = renderer()
    if r is None:
        return None
    try:
        import tkinter
        from tkinter import font as tkfont
        f = tkfont.Font(root=master, font=font)
        family = f.actual('family')
        size = int(f.actual('size'))
        px = -size if size < 0 else max(1, round(size * float(master.winfo_fpixels('1p'))))
        # Tk measures emoji with its own fallback width; leave room for the colour glyphs
        width = max(1, f.measure(text) + px * len(emoji_spans(text)) // 2 + 4)
        data = r.render(text, px, width, max(1, int(height)), bg, fg=fg, family=family, leading=True)
        return tkinter.PhotoImage(master=master, data=data)
    except Exception:
        return None


_RENDERER = None
_RENDERER_FAILED = False


def renderer():
    global _RENDERER, _RENDERER_FAILED
    if _RENDERER is None and not _RENDERER_FAILED:
        try:
            _RENDERER = EmojiRenderer()
        except Exception:
            _RENDERER_FAILED = True
    return _RENDERER


# Pointer events on a label go on to the pane under it. Modifiers travel in
# `state`, and double clicks are recognised by Tk from two forwarded presses:
# the press keeps its own `time` (without it event_generate sends a time of
# its own and a press on the pane plus one on a label never make a double).
_FORWARD = ('<ButtonPress>', '<ButtonRelease>', '<Motion>', '<MouseWheel>')


class EmojiOverlay:
    """Keeps colour labels over the emoji visible in one tk.Text."""

    def __init__(self, widget, render):
        self.w = widget
        self.r = render
        self.images = {}
        self._rgb = {}
        self._direct = {}
        self._tags = set()
        self._view = None
        self._repaint_job = None
        self._repaint_cols = None
        self._flush = False
        self._hidden = None         # what _hide_glyphs last tagged
        self._hide_tags = set()
        self._failed = False        # colour drawing failed: hide nothing
        self._skipped = set()       # (row, col) of visible emoji left without a label
        self._emoji_seen = None     # (edit count, any emoji in the pane): _nothing_to_show
        self.labels = []
        self.shown = []
        self.idle = None
        self.poll = None
        self.stopped = False
        for seq in ('<Configure>', '<KeyRelease>', '<ButtonRelease-1>', '<MouseWheel>',
                    '<B1-Motion>', '<FocusIn>', '<FocusOut>', '<<Selection>>'):
            widget.bind(seq, self.schedule, add=True)
        widget.bind('<Destroy>', self._stop, add=True)
        # Follow every edit, cursor move and scroll at once, not only keys:
        # a reflowed (wrapped) row must not show a label over the old place.
        try:
            from analysis_work import observe_text
            observe_text(widget)
            observers = widget._correctnote_observers
            for name in ('moved', 'viewed', 'scrolled', 'tagged'):
                observers.setdefault(name, []).append(self.schedule)
            # Right after the pane's yview/see/tag command, before Tk redraws.
            for name in ('viewed', 'scrolled', 'tagged'):
                observers[name].insert(0, self._before_redraw)
            # A new emoji (typed, pasted, Win+.) and rows a jump brings in are
            # hidden before Tk draws them.
            observers.setdefault('changed', []).insert(0, lambda args=None: self._after_edit(args))
            for name in ('viewed', 'scrolled'):
                observers.setdefault(name, []).insert(0, self._hide_glyphs)
            observers.setdefault('changed', []).append(lambda args=None: self.schedule())
            # 中身・タグ（品詞のフォント・選択・隠し）が変わった印（_same_view・CN_EMOJI_SAME_VIEW_SKIP）
            for name in ('changed', 'tagged'):
                observers.setdefault(name, []).insert(0, self._bump_version)
        except Exception:
            pass
        self._tick()

    def _bump_version(self, *args):
        self._version = getattr(self, '_version', 0) + 1

    def _same_view(self):
        """見えている所が前回の出し直しの時と同じか（2026-12-01 取りまとめ 16:47Z・本体の止まり・CN_EMOJI_SAME_VIEW_SKIP）。
        同じなら、見回り（_tick）と手すき（_idle）の出し直し（位置の問い合わせ・隠しの付け直し・欄の描き直し）を飛ばす（置いた
        重ねはそのまま正しい）。refresh を直に呼ぶ所は今まで通り。ラベルを置けなかった絵文字がある時は、同じ見え方でも SAME_VIEW_RETRIES 回までは見直す。見るのは、
        一番上と一番下の見えている行とその画面の位置・横の送り・欄の大きさ・中身とタグの版・焦点・フォント・折り返し。
        どれか1つでも変われば今まで通り全部やり直す。試験: tests_emoji_same_view_20261201"""
        if os.environ.get('CN_EMOJI_SAME_VIEW_SKIP') == '0':
            self._view_sig = None
            return False
        w = self.w
        try:
            call = self._call
            corner = '@%d,%d' % (w.winfo_width(), w.winfo_height())
            top = w.tk.splitlist(call('dlineinfo', '@0,0'))
            bottom = w.tk.splitlist(call('dlineinfo', corner))
            sig = (str(call('index', '@0,0')), tuple(str(v) for v in top), str(call('index', corner)),
                   tuple(str(v) for v in bottom), str(call('xview')), w.winfo_width(), w.winfo_height(),
                   getattr(self, '_version', 0), w.focus_get() is w, str(call('cget', '-font')), str(call('cget', '-wrap')),
                   len(self.labels), self._failed)
        except Exception:
            self._view_sig = None
            return False
        same = sig == getattr(self, '_view_sig', None)
        self._view_sig = sig
        if same and self._skipped:
            # ラベルを置けなかった絵文字（画面の端で切れている等）がある: 同じ見え方でも数回は見直す（置けるようになるまで）
            self._skip_retries = getattr(self, '_skip_retries', 0) + 1
            return self._skip_retries > SAME_VIEW_RETRIES
        if not same:
            self._skip_retries = 0
        return same

    def _stop(self, event=None):
        """The pane is going away: no timer may outlive it."""
        if event is not None and event.widget is not self.w:
            return
        for job in (self.poll, self.idle, self._repaint_job):
            if job is not None:
                try:
                    self.w.after_cancel(job)
                except Exception:
                    pass
        self.poll = self.idle = self._repaint_job = None
        self.stopped = True

    def _tick(self):
        self.poll = None
        outer = self._flush
        if self.stopped:
            return
        try:
            if not self.w.winfo_exists():
                return
            if not self._nothing_to_show() and not self._same_view():     # 見えている所が同じなら置いた重ねのまま
                self._flush = True
                self.refresh()
        except Exception:
            pass
        finally:
            self._flush = self._flush_outer(outer)
        try:
            # With no emoji in the pane, the edits themselves bring the check (changed -> schedule): a slow look is
            # enough (2026-11-05: two panes woke the idle process 22 times a second for nothing)
            self.poll = self.w.after(QUIET_POLL_MS if self._nothing_to_show() else POLL_MS, self._tick)
        except Exception:
            self.poll = None

    def _after_edit(self, args=None):
        """An edit that brings no emoji into a pane with none has nothing to tag (8 ms a key in a long tab, 2026-11-05)."""
        whole = getattr(self.w, '_correctnote_whole_text', None)
        seen = self._emoji_seen
        if (whole is not None and seen is not None and not seen[1] and seen[0] == whole.get('changes', 0) - 1
                and args and args[0] in ('insert', 'delete', 'replace')
                and not self.shown and not self._skipped and not (self._hidden is not None and self._hidden[2])
                and not EMOJI.search(''.join(str(a) for a in args[2:]))):
            self._emoji_seen = (whole['changes'], False)
            return
        self._hide_glyphs()

    def _nothing_to_show(self):
        """No emoji anywhere in the pane, and none shown or tagged: the poll has nothing to do.

        2026-10-31: the two panes' polls (every 90ms, ~20 Tk calls and three screens of text each)
        were most of the idle main process's CPU. Every edit passes analysis_work.observe_text,
        which counts it and keeps the whole text; the pane is searched again after each change."""
        if self.shown or self._skipped or (self._hidden is not None and self._hidden[2]):
            return False
        whole = getattr(self.w, '_correctnote_whole_text', None)
        if whole is None or whole.get('busy'):
            return False
        changes = whole.get('changes')
        seen = self._emoji_seen
        if seen is None or seen[0] != changes:
            seen = self._emoji_seen = (changes, bool(EMOJI.search(str(self.w.get('1.0', 'end-1c')))))
        return not seen[1]

    def schedule(self, event=None):
        if self.idle is None and not self.stopped:
            try:
                self.idle = self.w.after_idle(self._idle)
            except Exception:
                self.idle = None

    def _idle(self):
        self.idle = None
        outer = self._flush
        try:
            if self.w.winfo_exists() and not self._same_view():
                self._flush = True
                self.refresh()
        except Exception:
            pass
        finally:
            self._flush = self._flush_outer(outer)

    def _flush_outer(self, outer):
        """自分の回（_tick・_idle・_repaint_later）を終える時の _flush。自分の回の中の今すぐの描き直し（update_idletasks）が
        手すきの _idle を回すと、前はその終わりで _flush を外し、外の回（動き出しの一歩の置き直し）の残り（_clear_old）が
        呼んだ側の命令の中の扱いになって、前の場所の描き直しが後回しになった（間に重い仕事が入ると 0.2 秒ほど残った・
        2026-12-03 取りまとめ 12:37Z）。外の回の値に戻す（CN_EMOJI_CLEAR_OLD_NOW=0 で前の形＝外す・試験 tests_emoji_first_step_20261203）"""
        if os.environ.get('CN_EMOJI_CLEAR_OLD_NOW') == '0':
            return False
        return outer

    def _call(self, *args):
        """Read-only text commands straight to Tk. The app wraps the pane's
        command in Python (analysis_work.observe_text); a screen of emoji
        asks for ~5 values each, and the wrapper made that 3x slower."""
        w = self.w
        name = w._w + '_correctnote_work'
        if name not in self._direct:
            self._direct[name] = bool(w.tk.call('info', 'commands', name))
        return w.tk.call(name if self._direct[name] else w._w, *args)

    def _background(self, tags, focused, colors):
        bg = colors['']
        for tag in tags:
            if str(tag).startswith('cn_paper_'):
                continue    # 文字の裏の絵（appearance.Paper）は、絵文字の箱の地にしない
            value = colors.get(tag)
            if value is None:
                if tag == 'sel':
                    value = (str(self._call('tag', 'cget', 'sel', '-background')) if focused
                             else str(self._call('cget', '-inactiveselectbackground')))
                else:
                    value = str(self._call('tag', 'cget', tag, '-background'))
                colors[tag] = value
            if value:
                bg = value
        return bg

    def _hex(self, color):
        value = self._rgb.get(color)
        if value is None:
            r, g, b = self.w.winfo_rgb(color)
            value = self._rgb[color] = '#%02x%02x%02x' % (r >> 8, g >> 8, b >> 8)
        return value

    def _image(self, text, width, height, bg):
        key = (text, width, height, bg)
        img = self.images.get(key)
        if img is None:
            if len(self.images) > 400:
                self.images.clear()
            px = max(8, round(min(width + 2, height) * 0.78))
            img = self.images[key] = __import__('tkinter').PhotoImage(
                master=self.w, data=self.r.render(text, px, width, height, bg))
        return img

    def _narrow(self, text, line0, lead, width_of):
        """Hide the visible variation selectors and the later parts of a joined
        emoji (👨‍👩‍👧: Tk gives each part its own width; the colour draws the
        whole family in the first one's room). A pictograph base before U+FE0F
        is drawn in a font that gives it an emoji's room (see _room_font), and
        an emoji outside the BMP is drawn in the emoji font, which sets its
        height (a skin tone left in the letters' font sat lower). Only the
        screen's rows."""
        astral = any(ord(ch) > 0xffff for ch in text)
        if ('\ufe0f' not in text and '\ufe0e' not in text and '\u200d' not in text
                and not astral):
            return
        call = self._call
        if VS_TAG not in self._tags:
            call('tag', 'configure', VS_TAG, '-elide', 1)
            self._tags.add(VS_TAG)
        for offset, line in enumerate(text.split('\n')):
            if ('\ufe0f' not in line and '\ufe0e' not in line and '\u200d' not in line
                    and not any(ord(ch) > 0xffff for ch in line)):
                continue
            row = line0 + offset
            base = lead if offset == 0 else 0
            hide = {i for i, ch in enumerate(line) if ch in '\ufe0e\ufe0f'}
            bases = {}
            for start, end in emoji_spans(line):
                if '\u200d' in line[start:end]:
                    hide.update(range(start + 1, end))
                if ord(line[start]) > 0xffff:
                    # The whole emoji: a skin tone left in the letters' font sat
                    # at another height and the colour was not placed (👍🏽).
                    bases[start] = end
                elif (line[start + 1:start + 2] == '\ufe0f'
                        and line[start] not in '0123456789#*'):
                    bases[start] = start + 1
            for i in sorted(hide):
                index = '%d.%d' % (row, base + width_of(line[:i]))
                if VS_TAG not in self.w.tk.splitlist(call('tag', 'names', index)):
                    call('tag', 'add', VS_TAG, index)
            for start, end in bases.items():
                # Columns of the whole emoji: an emoji outside the BMP is one
                # column in Tk 8.6.9, two (UTF-16) later.
                self._emoji_font('%d.%d' % (row, base + width_of(line[:start])),
                                 '%d.%d' % (row, base + width_of(line[:end])),
                                 line[start] if ord(line[start]) <= 0xffff else None)

    # The room of an emoji outside the BMP is not always the emoji font's. In
    # Tk 8.6.12+ (Python 3.11: the released EXE and CI) Tk keeps, for the whole
    # process, the fallback font that first served the emoji: when a font like
    # TkFixedFont (ＭＳ ゴシック) asked first, 😀 takes about one em in every
    # font afterwards (15px at 11pt, even in Segoe UI Emoji), while ❤ in Segoe
    # UI Emoji stays 21px. ❤️ took 6px more room than 😀 and was drawn bigger
    # (CI 2026-10-15/17, tests_emoji_color 218, after EmojiCursorTests' plain
    # Text). So a base in the BMP gets the font, at the letters' size, whose
    # width for it is 😀's room now: the emoji font where it already is (Tk
    # 8.6.9, or when Segoe UI Emoji asked first: nothing changes), else Segoe
    # UI Symbol (❤ within 1px, same height), else the emoji font at the pixel
    # size that gives that width (☀ ⭐ are 2-4px narrow in Segoe UI Symbol).
    _ROOM = {}

    def _room_font(self, char, size):
        """(family, size) for the BMP emoji `char` drawn at `size`."""
        call = self.w.tk.call
        target = int(call('font', 'measure', '{%s} %d' % (EMOJI_FAMILY, size), '\U0001F600'))
        key = (char, size, target)
        got = self._ROOM.get(key)
        if got is not None:
            return got

        def width(family, at):
            return int(call('font', 'measure', '{%s} %d' % (family, at), char))
        got = (EMOJI_FAMILY, size)
        own = width(EMOJI_FAMILY, size)
        if own != target:
            if abs(width(SYMBOL_FAMILY, size) - target) <= 1:
                got = (SYMBOL_FAMILY, size)
            else:
                best = abs(own - target)
                for px in range(1, 4 * max(target, 1)):
                    off = abs(width(EMOJI_FAMILY, -px) - target)
                    if off < best:
                        got, best = (EMOJI_FAMILY, -px), off
                    if off == 0:
                        break
        self._ROOM[key] = got
        return got

    def _emoji_font(self, index, end=None, char=None):
        call = self._call
        tags = self.w.tk.splitlist(call('tag', 'names', index))
        have = [str(tag) for tag in tags if str(tag).startswith(FONT_TAG)]
        # The size follows the letters around it: the font the base would have
        # without this tag. It is looked at every time, so the shrunken view
        # (右クリック2回) and back take ❤ along (2026-10-15 うにさん「縮小モードで
        # ❤️ が縮小されません」: the tag kept the size it was first given).
        font = ''
        for tag in reversed(tags):      # highest priority first
            if str(tag).startswith(FONT_TAG):
                continue
            font = str(call('tag', 'cget', tag, '-font'))
            if font:
                break
        if not font:
            font = str(call('cget', '-font'))
        try:
            size = int(self.w.tk.call('font', 'actual', font, '-size'))
        except Exception:
            return
        family, at = (EMOJI_FAMILY, size) if char is None else self._room_font(char, size)
        name = FONT_TAG + str(size).replace('-', 'px')
        if (family, at) != (EMOJI_FAMILY, size):
            # Each width its own tag; the emoji font at the letters' size keeps
            # the plain name (Tk 8.6.9 has only those).
            name += '_' + ('sym' if family == SYMBOL_FAMILY else str(at).replace('-', 'px'))
        if have == [name]:
            return
        span = (index,) if end is None else (index, end)
        for old in have:
            call('tag', 'remove', old, *span)
        if name not in self._tags:
            call('tag', 'configure', name, '-font', '{%s} %d' % (family, at))
            self._tags.add(name)
        # Above the part-of-speech fonts (made earlier and later).
        call('tag', 'raise', name)
        call('tag', 'add', name, *span)

    def _body_from(self, where):
        """An index expression to read the rows from. With the title and TOC inside the pane (title_inline: the
        first rows are the header and body_index shifts every row by them), a point in the header became body row 1
        while `get` from it still returned the header's lines: every emoji was laid that many rows too low, and its
        own row stayed without colour (2026-11-16 うにさん: 1行目の絵文字が白黒・空の5行目に絵文字).
        Such a point starts at the body's first row instead. CN_EMOJI_HEAD_ROWS=0: as before."""
        w = self.w
        raw = getattr(w, '_cn_body_raw', None)
        state = getattr(w, '_cn_body_state', None)
        if not raw or not state or os.environ.get('CN_EMOJI_HEAD_ROWS') == '0':
            return where
        try:
            if int(str(w.tk.call(raw, 'index', where)).split('.')[0]) <= int(state['h']):
                return '1.0'
        except Exception:
            pass
        return where

    def placements(self):
        """[(x, y, w, h, text, bg)] for the emoji visible now."""
        w = self.w
        if not w.winfo_ismapped():
            return []
        call = self._call
        # Only the characters on screen: a pasted row can be tens of
        # thousands of characters long (tests_gui_encoded_paste).
        # Tk 8.6.9 writes the indexes it returns with an emoji counted as two
        # columns, but reads 'row.col' with it counted as one. So the screen
        # corners go to `get` as '@x,y' themselves, never as returned indexes.
        first = self._body_from('@0,0')
        last = '@%d,%d' % (w.winfo_width(), w.winfo_height())
        line0 = int(str(call('index', first)).split('.')[0])
        text = str(call('get', first, last)) + str(call('get', last))
        if not EMOJI.search(text):
            return []
        # Column of a Python offset: Tk 8.6.9 counts an emoji as one column,
        # later Tk as two (emoji_columns).
        width_of = len if emoji_columns(w) == 1 else _units
        # Column of the first visible character within its row.
        lead = width_of(str(call('get', '%d.0' % line0, first)))
        self._narrow(text, line0, lead, width_of)
        focused = w.focus_get() is w
        colors = {'': str(call('cget', '-bg'))}
        out = []
        skipped = self._skipped = set()   # visible emoji without a label
        # 行ごとの控え（2026-12-02 取りまとめ・CN_EMOJI_ROW_CACHE・試験 tests_emoji_row_cache_20261202）: 同じ字の行の重ねの
        # 位置・大きさ・地の色は、行の最初の絵文字の箱（bbox）からの位置で見ると、中身・タグの版・欄の大きさ・横の送り・焦点・フォント・
        # 折り返しが同じなら変わらない。スクロールで行の上下の位置だけが動いた時は、最初の絵文字の箱を1回尋ね（今まで通りの尋ね方）、
        # 横の位置と高さが控えと同じなら、控えた位置をずらして使う（ほかの絵文字の bbox・tag names を尋ね直さない）。
        row_cache = None
        if os.environ.get('CN_EMOJI_ROW_CACHE') != '0':
            try:
                sig = (getattr(self, '_version', 0), w.winfo_width(), w.winfo_height(), str(call('xview')), focused,
                       str(call('cget', '-font')), str(call('cget', '-wrap')), width_of is len)
                if getattr(self, '_row_cache_sig', None) != sig:
                    self._row_cache = {}
                    self._row_cache_sig = sig
                row_cache = self._row_cache
            except Exception:
                row_cache = None
        rows_text = text.split('\n')
        for offset, line in enumerate(rows_text):
            row = line0 + offset
            base = lead if offset == 0 else 0
            anchor = None
            if row_cache is not None and offset > 0:
                spans0 = emoji_spans(line)
                got = row_cache.get(line) if spans0 else None
                if got is not None:
                    first_col0 = base + width_of(line[:spans0[0][0]])
                    a0 = w.tk.splitlist(call('bbox', '%d.%d' % (row, first_col0)))
                    if len(a0) == 4 and (int(a0[0]), int(a0[3])) == got[2]:
                        entries, skipped_cols, _key = got
                        y0 = int(a0[1])
                        for x, dy, width, h, t, bg in entries:
                            out.append((x, y0 + dy, width, h, t, bg))
                            if len(out) >= MAX_LABELS:
                                return out
                        for col in skipped_cols:
                            skipped.add((row, col))
                        continue
                if spans0:
                    anchor = base + width_of(line[:spans0[0][0]])
            row_start = len(out)
            row_skipped = []
            for start, end in emoji_spans(line):
                first_col = base + width_of(line[:start])
                last_col = base + width_of(line[:end - 1])
                a = w.tk.splitlist(call('bbox', '%d.%d' % (row, first_col)))
                b = a if last_col == first_col else w.tk.splitlist(
                    call('bbox', '%d.%d' % (row, last_col)))
                if len(b) != 4 or int(b[2]) == 0:
                    # A hidden selector last (VS_TAG): its empty box sits a
                    # pixel or two off the base's top when the row's fonts
                    # differ (❤ in the emoji font, the letters after it in a
                    # part-of-speech font), and ❤️ was left without colour
                    # while its own glyph was hidden (2026-10-15). Measured by
                    # the base and the next letter instead.
                    b = a
                if len(a) != 4 or int(a[1]) != int(b[1]):
                    skipped.add((row, first_col))
                    row_skipped.append(first_col)
                    continue
                x, y, h = int(a[0]), int(a[1]), int(a[3])
                width = int(b[0]) + int(b[2]) - x
                # The cluster ends where the next character starts. Tk draws a
                # skin tone with no width and reports the box of the letter
                # after it, which laid the colour over that letter and hid the
                # cursor between them (2026-10-15, 👍🏽 then b).
                c = w.tk.splitlist(call('bbox', '%d.%d' % (row, base + width_of(line[:end]))))
                # On the same display line (fonts may put its top elsewhere).
                if (len(c) == 4 and int(c[1]) < y + h and int(c[1]) + int(c[3]) > y
                        and int(c[0]) > x):
                    width = int(c[0]) - x
                if width < 4 or h < 4:
                    skipped.add((row, first_col))
                    row_skipped.append(first_col)
                    continue
                tags = w.tk.splitlist(call('tag', 'names', '%d.%d' % (row, first_col)))
                # Leave the insertion cursor's pixels at both edges visible.
                out.append((x + 1, y, width - 2, h, line[start:end],
                            self._hex(self._background(tags, focused, colors))))
                if len(out) >= MAX_LABELS:
                    return out
            if anchor is not None and row_start < len(out) and not row_skipped:
                a0 = w.tk.splitlist(call('bbox', '%d.%d' % (row, anchor)))
                first = out[row_start]
                if len(a0) == 4 and int(a0[1]) == first[1]:
                    y0 = int(a0[1])
                    row_cache[line] = ([(x, y - y0, width, h, t, bg) for x, y, width, h, t, bg in out[row_start:]],
                                       [], (int(a0[0]), int(a0[3])))
        return out

    def _view_moved(self):
        # Where the first row sits on screen, not yview's fractions: Tk keeps
        # refining those while it measures rows in the background, with
        # nothing moving (each poll then drew the pane again for nothing).
        view = self._view_signature()
        if view is None:
            return False
        moved, self._view = view != self._view, view
        return moved

    def _view_signature(self):
        try:
            line = self.w.tk.splitlist(self._call('dlineinfo', '@0,0'))
            return (str(self._call('index', '@0,0')), str(line[1]) if len(line) > 1 else '',
                    str(self._call('xview')))
        except Exception:
            return None

    def _repaint(self, cols, later=True, band=None, now=True):
        """Draw the pane's text again under the label columns (an Expose).

        Tk moves rows by copying their pixels: when it scrolls, and when a row
        above changes height (part-of-speech fonts, ❤ drawn in the emoji
        font). The copy takes the colour labels' pixels along, and a second
        row of emoji stayed above or below the real one until something drew
        over it (2026-10-15 うにさん「スクロール時に絵文字が変です」; the copy was
        there before 2026-10-15 too). The labels are child windows and stay on
        top. Once more a little later, for a copy Tk makes after this refresh."""
        w = self.w
        x0, x1 = max(0, int(cols[0])), min(w.winfo_width(), int(cols[1]))
        y0, y1 = 0, w.winfo_height()
        if band is not None:
            y0, y1 = max(0, int(band[0])), min(y1, int(band[1]))
        if x1 > x0 and y1 > y0:
            try:
                w.event_generate('<Expose>', x=x0, y=y0, width=x1 - x0, height=y1 - y0)
                if self._flush and now:
                    # Now, in this turn: during a wheel glide the next step
                    # (a timer) came before Tk's own redraw, so a copy was on
                    # screen all along the glide (うにさん「だめでした」). Only
                    # from the overlay's own idle/timer turn, never inside a
                    # caller's command.
                    w.update_idletasks()
            except Exception:
                pass
        if later and not self.stopped:
            pending = self._repaint_cols
            self._repaint_cols = cols if pending is None else (
                min(pending[0], cols[0]), max(pending[1], cols[1]))
            self._repaint_view = self._view_signature() if less_repaint_on() else None
            if self._repaint_job is None:
                try:
                    self._repaint_job = w.after(60, self._repaint_later)
                except Exception:
                    self._repaint_job = None

    def _before_redraw(self, *args):
        """Have Tk draw the label columns again instead of copying them.

        Tk moves rows by copying their pixels (scrolling, a row above
        growing), and the copy took the colour labels along: for an instant at
        every scroll a second row of emoji showed (2026-10-15 うにさん
        「スクロールした瞬間だけです」). Marked before Tk redraws, those rows are
        drawn afresh, so nothing of a label is copied; the labels are laid
        again in the same turn (refresh, _repaint)."""
        if self.stopped or not self.shown:
            return
        cols = self._columns(self.shown)
        w = self.w
        try:
            x0, x1 = max(0, int(cols[0])), min(w.winfo_width(), int(cols[1]))
            if x1 > x0:
                w.event_generate('<Expose>', x=x0, y=0, width=x1 - x0, height=w.winfo_height())
                self._pre_exposed = (x0, x1)       # Tk が写す前に描き直させた列（refresh の今すぐの描き直しを省く）
        except Exception:
            pass

    def _repaint_later(self):
        self._repaint_job = None
        if less_repaint_on() and getattr(self, '_repaint_view', None) is not None \
                and self._view_signature() == self._repaint_view:
            self._repaint_cols = None          # 見えている所が変わっていない: Tk は写していない（60ms 後の描き直しを省く）
            return
        cols, self._repaint_cols = self._repaint_cols, None
        if cols is not None and not self.stopped:
            outer = self._flush
            self._flush = True
            try:
                self._repaint(cols, later=False)
            finally:
                self._flush = self._flush_outer(outer)

    @staticmethod
    def _columns(*groups):
        spans = [(p[0] - 2, p[0] + p[2] + 2) for group in groups for p in group]
        return (min(a for a, _ in spans), max(b for _, b in spans)) if spans else None

    def _hide_glyphs(self):
        """Tag the emoji the colour is laid over, on screen and one screen
        above and below, so Tk draws its own glyph in the background colour
        (HIDE_TAG). Rows that scroll in are tagged already; a jump is tagged
        before Tk draws (called from the pane's yview/see and edits)."""
        if self.stopped or self._failed or self._nothing_to_show():
            return
        w = self.w
        call = self._call
        try:
            # About one screen above and below, counted in characters: as many
            # as are on screen. Not rows (a pasted row can be tens of thousands
            # of characters long, tests_gui_encoded_paste) and not display
            # lines (Tk 8.6.9 took 9 s to count them in such a row).
            height = max(1, w.winfo_height())
            corner = '@%d,%d' % (w.winfo_width(), height)
            span = max(200, len(str(call('get', '@0,0', corner))))
            # Expressions, not the row.col Tk returns (Tk 8.6.9 reads those
            # back one column off after an emoji); only the rows are taken.
            a = self._body_from('@0,0 -%dc' % span)
            b = '%s +%dc' % (corner, span)
            first = int(str(call('index', a)).split('.')[0])
            last = int(str(call('index', b)).split('.')[0])
            text = str(call('get', a, b))
            width_of = len if emoji_columns(w) == 1 else _units
            lead = width_of(str(call('get', '%d.0' % first, a)))
            focused = w.focus_get() is w
            colors = {'': str(call('cget', '-bg'))}
            ranges = []
            if EMOJI.search(text):
                for offset, line in enumerate(text.split('\n')):
                    row = first + offset
                    base = lead if offset == 0 else 0
                    for start, end in emoji_spans(line):
                        c0, c1 = base + width_of(line[:start]), base + width_of(line[:end])
                        if (row, c0) in self._skipped:
                            # No label could be placed: Tk's own glyph stays.
                            continue
                        tags = w.tk.splitlist(call('tag', 'names', '%d.%d' % (row, c0)))
                        tags = [t for t in tags if not str(t).startswith(HIDE_TAG)]
                        ranges.append((row, c0, c1, self._hex(self._background(tags, focused, colors))))
            sel = self._hex(str(call('tag', 'cget', 'sel', '-background')) or colors[''])
            mark = (first, last, tuple(ranges), sel)
            if mark == self._hidden:
                return
            self._hidden = mark
            for tag in self._hide_tags:
                call('tag', 'remove', tag, a, b)
            for row, c0, c1, bg in ranges:
                tag = HIDE_TAG + bg.lstrip('#')
                if tag not in self._hide_tags:
                    self._hide_tags.add(tag)
                call('tag', 'configure', tag, '-foreground', bg, '-selectforeground', sel)
                call('tag', 'add', tag, '%d.%d' % (row, c0), '%d.%d' % (row, c1))
            for tag in self._hide_tags:
                call('tag', 'raise', tag)     # above the part-of-speech colours and sel
        except Exception:
            pass

    def _unhide_all(self):
        for tag in self._hide_tags:
            try:
                self._call('tag', 'remove', tag, '1.0', 'end')
            except Exception:
                pass
        self._hidden = None

    def refresh(self):
        before = set(self._skipped)
        self._hide_glyphs()
        found = self.placements()
        if self._skipped != before:
            # An emoji left without a label keeps Tk's own glyph.
            self._hidden = None
            self._hide_glyphs()
        moved = self._view_moved()
        if found == self.shown:
            if moved and found:
                self._repaint(self._columns(found))
            return
        old = self.shown
        # 前に置いた重ねの場所（動かす・外すもの）。重ねの窓が動くのは Tk の手すきの時で、その時にはもう欄の字は描き終わっていて、
        # 前の場所に重ねの画が残った（次に欄を描くまで二重に見えた・2026-12-03 うにさん「1つしかないですが、2つに見えます」）。
        # 動いた後でその場所を描き直させる（_clear_old・CN_EMOJI_CLEAR_OLD=0 で前の形）
        gone = [(p[0], p[1], p[2], p[3]) for i, p in enumerate(old) if i >= len(found) or found[i][:4] != p[:4]]
        import tkinter as tk
        for i, (x, y, width, h, text, bg) in enumerate(found):
            if i < len(self.labels):
                label = self.labels[i]
            else:
                label = tk.Label(self.w, bd=0, highlightthickness=0, padx=0, pady=0,
                                 cursor=str(self.w.cget('cursor')) or 'xterm',
                                 takefocus=0, anchor='n')      # 下の端で切れた行は画の上の分を見せる（_full_height）
                for seq in _FORWARD:
                    label.bind(seq, lambda e, s=seq: self._forward(e, s))
                self.labels.append(label)
            if i < len(self.shown) and self.shown[i] == found[i]:
                continue
            cut = self._top_cut(y)          # 上の端で切れた行: 欄の内側より上の分（_top_cut）
            try:
                label.configure(image=self._image(text, width, self._full_height(x, y, h), bg),
                                anchor='s' if cut else 'n')
            except Exception:
                # No colour after all: Tk's own glyphs must show.
                self._failed = True
                self._unhide_all()
                raise
            if cut >= h:
                label.place_forget()
                continue
            # bbox is measured from the window's outer edge; place would
            # otherwise start inside the pane's padding.
            label.place(x=x, y=y + cut, width=width, height=h - cut, bordermode='outside')
        for label in self.labels[len(found):]:
            label.place_forget()
        self.shown = found
        cols = self._columns(old, found)
        if cols is not None:
            if less_repaint_on():
                pre = getattr(self, '_pre_exposed', None)
                covered = pre is not None and pre[0] <= max(0, int(cols[0])) and pre[1] >= min(self.w.winfo_width(), int(cols[1]))
                rows = [(p[1], p[1] + p[3]) for group in (old, found) for p in group]
                band = (min(a for a, _ in rows) - 2, max(b for _, b in rows) + 2) if rows else None
                self._pre_exposed = None
                self._repaint(cols, band=band, now=not covered)
            else:
                self._repaint(cols)
        if gone:
            self._clear_old(gone)

    def _top_cut(self, y):
        """上の端で切れた行の、欄の内側（枠と余白の内）より上にはみ出す画素。Tk は上の端で切れた字の本来の箱（上が負）を返し、
        前は重ねの窓を欄の枠と余白の上まで置いた。3px ずつ動かすと、枠の所の 3px が欠けるコマが1つおきに出た（2026-12-03
        取りまとめ 12:37Z「上下半分が欠けて見える」を調べて見つけた・欄の内側の外に置いた子は窓を閉じる時に落ちる率も上がった
        〔2026-11-07〕）。重ねの窓は欄の内側から置き、画の下の分を見せる。CN_EMOJI_EDGE_CROP=0 で前の形・
        試験 tests_emoji_edge_crop_20261203"""
        if os.environ.get('CN_EMOJI_EDGE_CROP') == '0':
            return 0
        w = self.w
        try:
            inset = int(str(w.cget('borderwidth'))) + int(str(w.cget('highlightthickness'))) + int(str(w.cget('pady')))
        except Exception:
            return 0
        return max(0, inset - int(y))

    def _full_height(self, x, y, h):
        """重ねの画の高さ。欄の下の端で切れた行では、Tk の bbox は見えている分の高さしか返さず、その高さに合わせて絵文字を
        小さく描いていた（見えている分が 4〜16px の間、点のような小さい絵文字か何も出ず、行が全部見えた時に急に出た・2026-12-03
        取りまとめ 12:37Z「上下半分が欠けて見える」を調べて見つけた）。その時は行の本来の高さで描き、見えている分だけを見せる
        （重ねの窓は欄の内側のまま・画の上の分を見せる）。CN_EMOJI_EDGE_CROP=0 で前の形・試験 tests_emoji_edge_crop_20261203"""
        if os.environ.get('CN_EMOJI_EDGE_CROP') == '0':
            return h
        w = self.w
        try:
            inset = int(str(w.cget('borderwidth'))) + int(str(w.cget('highlightthickness'))) + int(str(w.cget('pady')))
            if y + h < w.winfo_height() - inset - 1:
                return h                    # 下の端に届いていない: 切れていない
            # dlineinfo も見えている分の高さを返す: 行の本来の高さは次の表示行の上までの画素で数える
            d = w.tk.splitlist(self._call('dlineinfo', '@%d,%d' % (x, y)))
            if len(d) != 5:
                return h
            start = '@%d,%d display linestart' % (x, y)
            n = str(self._call('count', '-ypixels', start, start + ' +1 display lines')).split()
            line_h = int(n[0]) if n else 0
            full = int(d[1]) + line_h - y
            return full if h < full <= line_h else h
        except Exception:
            return h

    def _clear_old(self, rects):
        """動かした・外した重ねの前の場所を、重ねの窓が動いた後で欄に描き直させる（refresh の説明）。自分の手すき・見回りの回は
        今すぐ（重ねの窓を動かしてから描く）、呼んだ側の命令の中ではすぐ後の時刻の予約で（CN_EMOJI_CLEAR_OLD_NOW=0 で前の形＝
        手すきの仕事の後ろに並べる）。"""
        if os.environ.get('CN_EMOJI_CLEAR_OLD') == '0' or self.stopped:
            return
        w = self.w

        def expose():
            try:
                width, height = w.winfo_width(), w.winfo_height()
                for x, y, rw, rh in rects:
                    x0, y0 = max(0, int(x) - 2), max(0, int(y) - 2)
                    x1, y1 = min(width, int(x + rw) + 2), min(height, int(y + rh) + 2)
                    if x1 > x0 and y1 > y0:
                        w.event_generate('<Expose>', x=x0, y=y0, width=x1 - x0, height=y1 - y0)
            except Exception:
                pass
        if self._flush:
            try:
                w.update_idletasks()        # 重ねの窓を今の場所へ（place は手すきの時に動く）
            except Exception:
                pass
            expose()
            try:
                w.update_idletasks()
            except Exception:
                pass
        else:
            # 呼んだ側の命令の中（動き出しの一歩など）: すぐ後の自分の回（時刻の予約）で、重ねの窓を動かしてから知らせて描かせる。
            # 手すきの仕事の後ろに並べて知らせるだけだと、欄の描き直しは手すきの回まで待ち、手すきが後回しになる間（解析の最中・
            # タッチの惰性の間）前の場所に 0.2〜0.45 秒残った（2026-12-03 取りまとめ 12:37Z・CN_EMOJI_CLEAR_OLD_NOW=0 で前の形・
            # 試験 tests_emoji_first_step_20261203）
            if os.environ.get('CN_EMOJI_CLEAR_OLD_NOW') == '0':
                try:
                    w.after_idle(expose)
                except Exception:
                    pass
                return

            def expose_now():
                if self.stopped:
                    return
                try:
                    w.update_idletasks()        # 重ねの窓を今の場所へ
                except Exception:
                    pass
                expose()
                try:
                    w.update_idletasks()
                except Exception:
                    pass
            try:
                w.after(0, expose_now)
            except Exception:
                pass

    def _forward(self, event, seq):
        w = self.w
        options = dict(x=event.x_root - w.winfo_rootx(), y=event.y_root - w.winfo_rooty(),
                       rootx=event.x_root, rooty=event.y_root, state=event.state)
        try:
            options['time'] = int(event.time)
        except Exception:
            pass
        if seq == '<MouseWheel>':
            options['delta'] = event.delta
        elif seq in ('<ButtonPress>', '<ButtonRelease>'):
            seq = '<%s-%s>' % (seq[1:-1], event.num)
            if seq == '<ButtonPress-1>':
                w.focus_set()
        try:
            w.event_generate(seq, **options)
        except Exception:
            pass
        return 'break'


def install(widget):
    """Lay colour emoji over `widget` (a tk.Text). Windows only; quietly
    does nothing where Direct2D is not available."""
    if sys.platform != 'win32':
        return None
    existing = getattr(widget, '_correctnote_emoji_color', None)
    if existing is not None:
        return existing
    render = renderer()
    if render is None:
        return None
    overlay = EmojiOverlay(widget, render)
    widget._correctnote_emoji_color = overlay
    return overlay
