# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""
本文の欄を透かして、後ろの絵を見せるための Windows の窓の設定（appearance.Paper・2026-11-05）。

Tk の Text は背景に絵を敷けない。行ごとのタグに切れ端を貼ると、絵は窓に固定なのにスクロールのたびに
全部の行を貼り直すことになる（1コマ 70〜130ms。貼り直さなければ 40ms）。そこで欄の地の色を透過色にして
（WS_EX_LAYERED・LWA_COLORKEY）、すぐ後ろの Canvas に描いた絵を見せる。字・選択の色など、地の色以外の
画素はそのまま出る。子の窓に透過を使えるのは Windows 8 から。

透かした画素のマウスの操作は OS が後ろの窓へ渡すので、後ろの Canvas の窓の手続きで本文の欄へ送り直す。
Tk はメッセージを受けた窓で操作を決めるので、Text の bind・カーソルの形・ドラッグがそのまま働く。
★ 窓の手続きの中から Tk を呼ばないこと（Tk がメッセージを配っている最中）。PostMessage だけにする。
ファイルのドロップは OS が親の窓をたどるので、ここでは何もしない（app._setup_file_drop が本体の窓で受ける）。

どれかが失敗したら False を返す。呼び手（Paper）は行ごとに貼る形のまま動く。
"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import sys

GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_CLIPSIBLINGS = 0x04000000
WS_EX_LAYERED = 0x00080000
LWA_COLORKEY = 1
RDW_INVALIDATE, RDW_ERASE, RDW_ALLCHILDREN, RDW_UPDATENOW = 0x1, 0x4, 0x80, 0x100
WM_NCDESTROY = 0x0082
# WM_MOUSEMOVE から WM_MBUTTONDBLCLK、WM_MOUSEWHEEL、WM_XBUTTON*、WM_MOUSEHWHEEL
MOUSE_MESSAGES = frozenset(range(0x0200, 0x020F))
SUBCLASS_ID = 0x434E    # 'CN'
# タッチの1本指のなぞり（2026-11-13 うにさん「タッチモニター1本指でスクロールができなくなっている。背景イラストの
# 影響と思われる」）。透かした画素のタッチも OS が後ろの Canvas へ渡すので、なぞり（パンのジェスチャー）は Canvas に
# 届き、本文の欄はスクロールしなかった。タッチの元の知らせ（WM_POINTER*）は PostMessage で送り直せない
# （ERROR_INVALID_MESSAGE）ので、Canvas でパンを受けて、指の動いた縦の量をホイールの知らせにして本文の欄へ送る
# （ホイールの知らせは送り直せて、本文の欄のホイールの束縛がそのまま働く）。CN_PAPER_TOUCH=0 で前の形
WM_GESTURE = 0x0119
WM_MOUSEWHEEL = 0x020A
GID_BEGIN, GID_END, GID_PAN = 1, 2, 4
WHEEL_DELTA = 120
# 指がこの画素だけ動くとホイール1目盛り（120）。本体のホイールは1目盛りで1行（app._on_wheel・ceil(delta/120)）
# なので、だいたい1行の高さにして、指と本文が同じくらい動くようにする
PAN_WHEEL_PX = 24


def pan_wheel(previous_y, y, remainder=0.0, px=PAN_WHEEL_PX):
    """パンの1回ぶんの指の縦の動きを、ホイールの量にする。(送る量, 残り)。指を上へ（y が減る）＝下へ送る＝負の量。
    送るのは1目盛り（120）の倍数だけ（本体は 120 未満の量を、下へは1行・上へは0行に丸めてしまう）。
    目盛りに足りない動きは次へ持ち越す（ゆっくりなぞっても止まらない）。"""
    amount = (y - previous_y) * WHEEL_DELTA / float(px) + remainder
    notches = int(amount / WHEEL_DELTA)
    whole = notches * WHEEL_DELTA
    return whole, amount - whole


def touch_enabled(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_PAPER_TOUCH') != '0'

_api = None
_proc = None


def available(version=None, platform=None):
    """この環境で透かしが使えそうか。"""
    if (platform or sys.platform) != 'win32':
        return False
    version = version or sys.getwindowsversion()
    return tuple(version[:2]) >= (6, 2)


def _load():
    """ctypes の準備。使えなければ None。"""
    global _api, _proc
    if _api is not None:
        return _api
    try:
        import ctypes
        import ctypes.wintypes as wt
        LRESULT = ctypes.c_ssize_t
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        comctl = ctypes.WinDLL('comctl32')
        user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        user32.GetWindowLongPtrW.argtypes = (wt.HWND, ctypes.c_int)
        user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        user32.SetWindowLongPtrW.argtypes = (wt.HWND, ctypes.c_int, ctypes.c_ssize_t)
        user32.SetLayeredWindowAttributes.restype = wt.BOOL
        user32.SetLayeredWindowAttributes.argtypes = (wt.HWND, wt.COLORREF, ctypes.c_ubyte, wt.DWORD)
        user32.RedrawWindow.restype = wt.BOOL
        user32.RedrawWindow.argtypes = (wt.HWND, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint)
        user32.PostMessageW.restype = wt.BOOL
        user32.PostMessageW.argtypes = (wt.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
        SUBCLASSPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t,
                                          ctypes.c_size_t, ctypes.c_size_t)
        comctl.SetWindowSubclass.restype = wt.BOOL
        comctl.SetWindowSubclass.argtypes = (wt.HWND, SUBCLASSPROC, ctypes.c_size_t, ctypes.c_size_t)
        comctl.RemoveWindowSubclass.restype = wt.BOOL
        comctl.RemoveWindowSubclass.argtypes = (wt.HWND, SUBCLASSPROC, ctypes.c_size_t)
        comctl.DefSubclassProc.restype = LRESULT
        comctl.DefSubclassProc.argtypes = (wt.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)

        class GESTUREINFO(ctypes.Structure):
            _fields_ = [('cbSize', wt.UINT), ('dwFlags', wt.DWORD), ('dwID', wt.DWORD), ('hwndTarget', wt.HWND),
                        ('x', ctypes.c_short), ('y', ctypes.c_short), ('dwInstanceID', wt.DWORD),
                        ('dwSequenceID', wt.DWORD), ('ullArguments', ctypes.c_ulonglong), ('cbExtraArgs', wt.UINT)]
        global _GESTUREINFO
        _GESTUREINFO = GESTUREINFO       # GetGestureInfo の argtypes の型（本文の欄の手続きも同じ型で読む・2026-12-02）
        try:
            user32.GetGestureInfo.restype = wt.BOOL
            user32.GetGestureInfo.argtypes = (ctypes.c_void_p, ctypes.POINTER(GESTUREINFO))
            user32.CloseGestureInfoHandle.restype = wt.BOOL
            user32.CloseGestureInfoHandle.argtypes = (ctypes.c_void_p,)
            gestures = touch_enabled()
        except AttributeError:
            gestures = False
        pans = {}          # Canvas の窓 → [前の指の y, ホイールの端数]

        def pan(hwnd, lparam, target):
            """パンを受けたら True（ホイールを送った・始まり・終わり）。ほかのジェスチャーは False。"""
            info = GESTUREINFO()
            info.cbSize = ctypes.sizeof(GESTUREINFO)
            if not user32.GetGestureInfo(ctypes.c_void_p(lparam), ctypes.byref(info)):
                return False
            if info.dwID == GID_BEGIN:
                pans.pop(hwnd, None)
                finger_down()
                return False                     # 始まりは既定の手続きへ（ほかのジェスチャーも決まる）
            if info.dwID == GID_END:
                pans.pop(hwnd, None)
                return False
            if info.dwID != GID_PAN:
                return False
            state = pans.get(hwnd)
            if state is None:
                pans[hwnd] = [info.y, 0.0]
            else:
                delta, state[1] = pan_wheel(state[0], info.y, state[1])
                state[0] = info.y
                if delta:
                    delta = max(-32768, min(32767, delta))
                    user32.PostMessageW(target, WM_MOUSEWHEEL, (delta & 0xFFFF) << 16,
                                        ((info.y & 0xFFFF) << 16) | (info.x & 0xFFFF))
            user32.CloseGestureInfoHandle(ctypes.c_void_p(lparam))
            return True

        def forward(hwnd, msg, wparam, lparam, uid, target):
            # ★ Tk を呼ばない
            if msg == WM_POINTERDOWN:
                finger_down()
            if msg in (WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP) and back_touch_enabled():
                try:
                    if forward_touch(user32, target, msg, wparam, lparam):
                        return 0
                except Exception:
                    _quiet('paper_window._load.forward#1')
            if msg in MOUSE_MESSAGES:
                user32.PostMessageW(target, msg, wparam, lparam)
                return 0
            if msg == WM_GESTURE and gestures:
                try:
                    if pan(hwnd, lparam, target):
                        return 0                 # 受けた（閉じた）パンは既定の手続きへ渡さない
                except Exception:
                    _quiet('paper_window._load.forward#2')
            if msg == WM_NCDESTROY:
                comctl.RemoveWindowSubclass(hwnd, _proc, SUBCLASS_ID)
            return comctl.DefSubclassProc(hwnd, msg, wparam, lparam)

        _proc = SUBCLASSPROC(forward)
        _api = (ctypes, user32, comctl)
    except Exception:
        _api = None
        _proc = None
    return _api


def colorref(rgb16):
    """winfo_rgb の (r, g, b)（0〜65535）を COLORREF に。"""
    r, g, b = rgb16
    return (r >> 8) | ((g >> 8) << 8) | ((b >> 8) << 16)


def show_through(text_hwnd, key):
    """本文の欄の地の色（COLORREF）を透かす。色が変わった時も呼ぶ。"""
    api = _load()
    if api is None or not text_hwnd:
        return False
    _ctypes, user32, _comctl = api
    try:
        style = user32.GetWindowLongPtrW(text_hwnd, GWL_EXSTYLE)
        if not style & WS_EX_LAYERED:
            user32.SetWindowLongPtrW(text_hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
            if not user32.GetWindowLongPtrW(text_hwnd, GWL_EXSTYLE) & WS_EX_LAYERED:
                return False
        if not user32.SetLayeredWindowAttributes(text_hwnd, key, 0, LWA_COLORKEY):
            user32.SetWindowLongPtrW(text_hwnd, GWL_EXSTYLE, style & ~WS_EX_LAYERED)
            return False
        return True
    except Exception:
        return False


def stop_showing_through(text_hwnd):
    """透かしをやめて、ふつうの窓に戻す。"""
    api = _load()
    if api is None or not text_hwnd:
        return
    _ctypes, user32, _comctl = api
    try:
        style = user32.GetWindowLongPtrW(text_hwnd, GWL_EXSTYLE)
        if style & WS_EX_LAYERED:
            user32.SetWindowLongPtrW(text_hwnd, GWL_EXSTYLE, style & ~WS_EX_LAYERED)
        repaint(text_hwnd)
    except Exception:
        _quiet('paper_window.stop_showing_through#1')


def attach_back(back_hwnd, text_hwnd):
    """後ろの Canvas の窓: 本文の欄と重なっていても絵を描ける形にして、マウスの操作を本文の欄へ送る。"""
    api = _load()
    if api is None or not back_hwnd or not text_hwnd:
        return False
    _ctypes, user32, comctl = api
    try:
        if not comctl.SetWindowSubclass(back_hwnd, _proc, SUBCLASS_ID, text_hwnd):
            return False
        # Tk の窓は兄弟と重なる所を描かない（WS_CLIPSIBLINGS）。残すと後ろが塗られず、真っ黒に透けて見える
        style = user32.GetWindowLongPtrW(back_hwnd, GWL_STYLE)
        user32.SetWindowLongPtrW(back_hwnd, GWL_STYLE, style & ~WS_CLIPSIBLINGS)
        return True
    except Exception:
        return False


def detach_back(back_hwnd):
    api = _load()
    if api is None or not back_hwnd:
        return
    _ctypes, _user32, comctl = api
    try:
        comctl.RemoveWindowSubclass(back_hwnd, _proc, SUBCLASS_ID)
    except Exception:
        _quiet('paper_window.detach_back#1')


def repaint(hwnd):
    """窓とその子を描き直させる（透かしを始めた直後は、描き直すまで前の中身が出ない）。"""
    api = _load()
    if api is None or not hwnd:
        return
    try:
        api[1].RedrawWindow(hwnd, None, None, RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW)
    except Exception:
        _quiet('paper_window.repaint#1')


# --- 本文の欄そのもののタッチ（2026-11-16 うにさん「1本指ドラッグでスクロールにならず、範囲選択になりました」） ----
# 透かした画素のタッチは上の Canvas が受けてホイールにする。透かしていない所（字の上・絵のないテーマ）のタッチは本文の
# 欄（Tk の Text の窓）に直に届き、パンのジェスチャーを誰も受けないので、OS がマウスの押し・動きにして渡し、Tk は
# ドラッグの選択にしていた。本文の欄の窓でも、
#   ・パン（WM_GESTURE・GID_PAN）→ 縦の量をホイールの知らせにして自分へ送る（本文の欄のホイールの束縛がそのまま働く）
#   ・タッチから作られたマウスの動き（GetMessageExtraInfo の MI_WP_SIGNATURE）→ 選択を広げない。パンが来ない時は、その
#     動きをホイールにする
#   ・タッチの押し・離し（タップ）はそのまま通す（カーソルを置く）
# CN_TEXT_TOUCH=0 で前の動き（何も掛けない）。
TOUCH_SUBCLASS_ID = 0x434F       # 'CO'
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
MI_WP_SIGNATURE, SIGNATURE_MASK = 0xFF515700, 0xFFFFFF00
_touch_proc = None
_touch_state = {}               # 本文の欄の窓 → dict(y, rem, gesture, down)
# 本文の欄の窓 → 最後の左の押しが指（タッチ・ペン）から来たか（2026-11-20 うにさん「タッチモニター1本指でスクロールに
# ならない」）。11-18 に足した長押しの語選び・範囲の掴み（drag_move）は、押しから 220ms 動かなければ語を選ぶ。指の
# 動きはここで Tk へ渡さない（ホイールにする）ので、drag_move は「動いた」を一度も見ず、指でなぞっている間に長押しが
# 立って語を選び、選んだ範囲の中に指を置くと掴み（'armed'）になっていた。Tk の束縛（drag_move・mouse_words）が
# 押しの出どころを聞けるように残す。CN_TOUCH_NO_DRAG=0 で前の形（聞かれても「指ではない」と答える）
_press_touch = {}


# 後ろの Canvas が受けたタッチのなぞり（2026-11-24 うにさん「タッチモニター1本指でスクロールできない」「分割モードのメモ欄は
# できた。補正欄と統合モードでできない。装飾の対応」）。装飾（背景の絵）のある欄は地を透かしているので、地の画素の指は
# OS が後ろの Canvas へ渡す。Canvas は受けたマウスの知らせを本文の欄へ PostMessage で送り直していたが、送り直した知らせ
# には「タッチから来た」の印（GetMessageExtraInfo）が付かないので、本文の欄の手続き（attach_text_touch）はマウスの
# ドラッグと見て、なぞりがスクロールにならず選択になっていた（装飾の無い分割のメモ欄は、指が本文の欄へ直に届くので効いた）。
# Canvas の手続きで印を見て、本文の欄の手続きと同じ決まり（touch_step・同じ状態）でなぞりをホイールにして送る。押しと離し
# （タップ）は今までどおり本文の欄へ送り、押しが指から来たことは press_is_touch に残す。CN_TOUCH_SCROLL=0 で前の形
_forwarded_touch = {}


def back_touch_enabled(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_TOUCH_SCROLL') != '0'


def forward_touch(user32, target, msg, wparam, lparam, extra=None):
    """後ろの Canvas が受けた左ボタン・動きの知らせが指から来ていたら、本文の欄（target）の状態でなぞりを扱う。扱ったら
    True（呼び手は既定の送り直しをしない）。指でなければ False。★ Tk を呼ばない（窓の手続きの中）。"""
    if extra is None:
        extra = user32.GetMessageExtraInfo()
    if (int(extra) & 0xFFFFFF80) != (MI_WP_SIGNATURE | 0x80):
        return False                    # マウス・ペンは今までどおり（印の 0x80 がタッチ）
    import ctypes
    target = int(target)
    state = _touch_state.setdefault(target, {})
    y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
    x = ctypes.c_short(lparam & 0xFFFF).value
    delta, keep = touch_step_guarded(state, msg, y, True)
    if delta:
        sx, sy = wheel_screen_xy(user32, target, x, y)
        delta = max(-32768, min(32767, int(delta)))
        user32.PostMessageW(target, WM_MOUSEWHEEL, (delta & 0xFFFF) << 16, ((sy & 0xFFFF) << 16) | (sx & 0xFFFF))
    if msg == WM_LBUTTONDOWN and keep:
        _forwarded_touch[target] = True
        _press_touch[target] = True
    if keep:
        user32.PostMessageW(target, msg, wparam, lparam)
    return True


def text_touch_enabled(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_TEXT_TOUCH') != '0'


def from_touch(extra):
    """マウスの知らせが、タッチ・ペンから作られた物か（GetMessageExtraInfo の印）。"""
    return (int(extra) & SIGNATURE_MASK) == MI_WP_SIGNATURE


def press_is_touch(widget, environ=None):
    """widget（Tk の欄）の、いまの左の押しが指から来たか。分からなければ False（マウスと同じ扱い）。"""
    import os
    environ = os.environ if environ is None else environ
    if environ.get('CN_TOUCH_NO_DRAG') == '0':
        return False
    try:
        return bool(_press_touch.get(int(widget.winfo_id())))
    except Exception:
        return False


def wheel_screen_xy(user32, hwnd, x, y, environ=None):
    """欄の中の位置（WM_MOUSEMOVE の lParam）を画面の位置に（WM_MOUSEWHEEL の lParam は画面の位置・2026-11-20）。
    前は欄の中の位置のまま送っていたので、Tk のホイールの知らせの x_root・y_root が画面の左上の辺りを指した
    （欄の上の方をなぞると、タブの帯の上のホイール＝タブを替える、と取られうる）。CN_TOUCH_WHEEL_SCREEN=0 で前の形"""
    import os
    environ = os.environ if environ is None else environ
    if environ.get('CN_TOUCH_WHEEL_SCREEN') == '0':
        return x, y
    try:
        import ctypes
        import ctypes.wintypes as wt
        pt = wt.POINT(int(x), int(y))
        if user32.ClientToScreen(wt.HWND(hwnd), ctypes.byref(pt)):
            return pt.x, pt.y
    except Exception:
        _quiet('paper_window.wheel_screen_xy#1')
    return x, y


# 指を離した後の惰性（2026-11-30・touch_inertia・CN_TOUCH_INERTIA）: なぞりの間、指の縦の動きを時刻と一緒に控え、離した時に
# state['released'] = (時刻, [(時刻, 縦の動き px), ...]) を残す。Tk の側（touch_inertia）が受け取って速さを求める。★ Tk を呼ばない
import time as _time
_now = _time.monotonic
SAMPLE_KEEP_S = 0.15
WM_GESTURE_END = -1


def _sample(state, dy):
    now = _now()
    samples = [s for s in state.get('samples', ()) if now - s[0] <= SAMPLE_KEEP_S]
    samples.append((now, dy))
    state['samples'] = samples


def _released(state):
    samples = list(state.get('samples', ()))
    state.clear()
    if samples:
        state['released'] = (_now(), samples)


def touch_active_state(state):
    return bool(state.get('down') or state.get('gesture'))


def touch_active(hwnd):
    """本文の欄の窓 hwnd を、いま指でなぞっているか。"""
    return touch_active_state(_touch_state.get(int(hwnd), {}))


def take_release(hwnd):
    """指を離した時に残した (時刻, 動き) を受け取る（1回だけ）。無ければ None。"""
    return _touch_state.get(int(hwnd), {}).pop('released', None)


def gesture_end(state):
    """パンのジェスチャーが終わった（GID_END）。"""
    if state.get('gesture'):
        _released(state)
    else:
        state.pop('gesture', None)


def touch_step(state, msg, y, touch, gesture_y=None):
    """本文の欄の窓が受けた知らせ1つの扱い（決まりだけ・試験から呼べる形）。
    戻り: (送るホイールの量 or 0, この知らせを Tk へ渡すか)。state はこの窓の状態（dict）を書き換える。
      gesture_y: パンのジェスチャーの指の y（パンの知らせの時だけ）。"""
    if gesture_y is not None:
        if not state.get('gesture'):
            state.pop('released', None)
            state.update(gesture=True, y=gesture_y, rem=0.0, samples=[])
            return 0, False
        _sample(state, gesture_y - state['y'])
        delta, state['rem'] = pan_wheel(state['y'], gesture_y, state.get('rem', 0.0))
        state['y'] = gesture_y
        return delta, False
    if not touch:
        return 0, True
    if msg == WM_LBUTTONDOWN:
        state.clear()
        state.update(down=True, y=y, rem=0.0, gesture=False)
        return 0, True                   # タップはカーソルを置く
    if msg == WM_MOUSEMOVE:
        if not state.get('down'):
            return 0, True
        if state.get('gesture'):
            return 0, False              # パンが送っている。選択を広げない
        _sample(state, y - state.get('y', y))
        delta, state['rem'] = pan_wheel(state.get('y', y), y, state.get('rem', 0.0))
        state['y'] = y
        return delta, False
    if msg == WM_LBUTTONUP:
        if state.get('down') and not state.get('gesture'):
            _released(state)
        else:
            state.clear()
        return 0, True
    return 0, True


# 惰性の途中で指が触れたら止める（2026-12-02 05:00Z うにさん「タッチスクリーンで指でスクロール中に、再度タッチしたら
# スクロールをとめる」・CN_TOUCH_STOP_ON_DOWN・試験 tests_touch_stop_on_down_20261202）。本物の指の左の押し（WM_LBUTTONDOWN）は
# 触れた時には来ない（タップか長押しかが決まるまで OS が待つ・なぞりになれば来ない）ので、Tk の <ButtonPress-1> で止める形
# （R-20261130-19）では止まらなかった。指が触れた最初の知らせ（WM_POINTERDOWN・GID_BEGIN）を窓の手続きで数え、惰性
# （scroll_inertia）が1コマごとに数を見て、変わっていたら止める。指の惰性（fling）を止めたタップはクリックにしない。
# ★ ここの関数は窓の手続きから呼ぶ（Tk を呼ばない）。
WM_POINTERDOWN = 0x0246
STOP_TAP_SAME_TOUCH_S = 0.3      # 同じ指の POINTERDOWN と GID_BEGIN の間合い（止めたタップの印を消さない）
_GESTUREINFO = None
_finger = [0]
_flinging = [False]
_stop_tap = {}


def stop_on_down_enabled(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_TOUCH_STOP_ON_DOWN') != '0'


def finger_downs():
    """指が触れた回数（惰性が始めた時の数と比べる）。"""
    return _finger[0]


def set_flinging(on):
    """指を離した後の惰性が流れているか（scroll_inertia が知らせる）。"""
    _flinging[0] = bool(on)


def finger_down():
    """指（タッチ・ペン）が画面に触れた最初の知らせ（WM_POINTERDOWN・GID_BEGIN）。"""
    if not stop_on_down_enabled():
        return
    _finger[0] += 1
    now = _now()
    if _flinging[0]:
        _stop_tap['at'] = now
    elif 'at' in _stop_tap and now - _stop_tap['at'] > STOP_TAP_SAME_TOUCH_S:
        _stop_tap.clear()                # 別の指（新しいタップ）: 前の止めたタップの印は使わずに捨てる


def touch_step_guarded(state, msg, y, touch):
    """touch_step に、惰性を止めたタップをクリックにしない決まりを足したもの（戻りは touch_step と同じ）。
    止めた後になぞれば、指でそのままスクロールが続く（touch_step の扱いのまま・Tk へ渡さないだけ）。"""
    was = state.get('stop_tap')
    delta, keep = touch_step(state, msg, y, touch)
    if not touch or not stop_on_down_enabled():
        return delta, keep
    if msg == WM_LBUTTONDOWN:
        if _stop_tap.pop('at', None) is not None:
            state['stop_tap'] = True
            keep = False
    elif msg == WM_LBUTTONUP:
        if was:
            state.pop('stop_tap', None)
            keep = False
    elif msg == WM_MOUSEMOVE and state.get('stop_tap'):
        keep = False
    return delta, keep


def _touch_api():
    """本文の欄のタッチの手続き（_load の ctypes を使う）。使えなければ None。"""
    global _touch_proc
    api = _load()
    if api is None:
        return None
    ctypes, user32, comctl = api
    if _touch_proc is not None:
        return api
    import ctypes.wintypes as wt
    LRESULT = ctypes.c_ssize_t
    SUBCLASSPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t,
                                      ctypes.c_size_t, ctypes.c_size_t)
    user32.GetMessageExtraInfo.restype = ctypes.c_ssize_t
    user32.GetMessageExtraInfo.argtypes = ()

    class GESTUREINFO(ctypes.Structure):
        _fields_ = [('cbSize', wt.UINT), ('dwFlags', wt.DWORD), ('dwID', wt.DWORD), ('hwndTarget', wt.HWND),
                    ('x', ctypes.c_short), ('y', ctypes.c_short), ('dwInstanceID', wt.DWORD),
                    ('dwSequenceID', wt.DWORD), ('ullArguments', ctypes.c_ulonglong), ('cbExtraArgs', wt.UINT)]

    def post_wheel(hwnd, delta, x, y):
        delta = max(-32768, min(32767, int(delta)))
        user32.PostMessageW(hwnd, WM_MOUSEWHEEL, (delta & 0xFFFF) << 16, ((y & 0xFFFF) << 16) | (x & 0xFFFF))

    def proc(hwnd, msg, wparam, lparam, uid, data):
        # ★ Tk を呼ばない（窓の手続きの中）
        try:
            state = _touch_state.setdefault(int(hwnd), {})
            if msg == WM_POINTERDOWN:
                finger_down()
            elif msg == WM_GESTURE:
                # GetGestureInfo の argtypes は _load の型。別の型（この関数の GESTUREINFO）を渡すと毎回 ArgumentError で
                # 読めていなかった（2026-12-02）。GID_BEGIN を読むために同じ型で読む。パン（GID_PAN）は今まで既定の手続きが
                # 扱っていて、それで指のスクロールが動いているので変えない（CN_TEXT_GESTURE_PAN=1 で読んだパンをここで扱う）
                info_type = _GESTUREINFO if (_GESTUREINFO is not None and stop_on_down_enabled()) else GESTUREINFO
                info = info_type()
                info.cbSize = ctypes.sizeof(info_type)
                if user32.GetGestureInfo(ctypes.c_void_p(lparam), ctypes.byref(info)):
                    if info.dwID in (GID_BEGIN, GID_END):
                        if info.dwID == GID_END:
                            gesture_end(state)
                        else:
                            finger_down()
                    elif info.dwID == GID_PAN and (info_type is GESTUREINFO
                                                   or __import__('os').environ.get('CN_TEXT_GESTURE_PAN') == '1'):
                        delta, _pass = touch_step(state, msg, 0, True, gesture_y=info.y)
                        if delta:
                            post_wheel(hwnd, delta, info.x, info.y)
                        user32.CloseGestureInfoHandle(ctypes.c_void_p(lparam))
                        return 0
            elif msg in (WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP):
                touch = from_touch(user32.GetMessageExtraInfo())
                if msg == WM_LBUTTONDOWN:
                    # 後ろの Canvas から送り直した指の押し（印が消えている）も指として覚える（CN_TOUCH_SCROLL）
                    if not touch and _forwarded_touch.pop(int(hwnd), False):
                        _press_touch[int(hwnd)] = True
                        return comctl.DefSubclassProc(hwnd, msg, wparam, lparam)
                    _press_touch[int(hwnd)] = touch      # 離しの後も残す（Tk の束縛は知らせより後に走る）
                y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
                x = ctypes.c_short(lparam & 0xFFFF).value
                delta, keep = touch_step_guarded(state, msg, y, touch)
                if delta:
                    sx, sy = wheel_screen_xy(user32, hwnd, x, y)
                    post_wheel(hwnd, delta, sx, sy)
                if not keep:
                    return 0
            elif msg == WM_NCDESTROY:
                _touch_state.pop(int(hwnd), None)
                _press_touch.pop(int(hwnd), None)
                comctl.RemoveWindowSubclass(hwnd, _touch_proc, TOUCH_SUBCLASS_ID)
        except Exception:
            _quiet('paper_window._touch_api.proc#1')
        return comctl.DefSubclassProc(hwnd, msg, wparam, lparam)

    _touch_proc = SUBCLASSPROC(proc)
    return api


def attach_text_touch(text_hwnd):
    """本文の欄（Tk の Text の窓）に、タッチのなぞりをスクロールにする手続きを掛ける。掛けたら True。"""
    if not text_touch_enabled() or not text_hwnd:
        return False
    api = _touch_api()
    if api is None:
        return False
    try:
        return bool(api[2].SetWindowSubclass(text_hwnd, _touch_proc, TOUCH_SUBCLASS_ID, 0))
    except Exception:
        return False


WATCH_SUBCLASS_ID = 0x4357       # 'CW'
_watch_proc = None


def watch_touch_press(hwnd):
    """押しが指から来たかを覚えるだけの手続きを掛ける（知らせは全部そのまま通す）。簡易入力の欄のように、なぞりを
    スクロールに変えない欄でも press_is_touch を答えられるように（2026-11-20 うにさん「簡易入力でも、長押し選択と
    ドラッグ移動ができるようにする」）。掛けたら True。"""
    global _watch_proc
    if not hwnd:
        return False
    api = _touch_api()
    if api is None:
        return False
    ctypes, user32, comctl = api
    if _watch_proc is None:
        import ctypes.wintypes as wt
        SUBCLASSPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, ctypes.c_uint, ctypes.c_size_t,
                                          ctypes.c_ssize_t, ctypes.c_size_t, ctypes.c_size_t)

        def proc(h, msg, wparam, lparam, uid, data):
            # ★ Tk を呼ばない。左の押し以外は何もせずに通す（打鍵を遅くしない）
            if msg == WM_LBUTTONDOWN:
                try:
                    _press_touch[int(h)] = from_touch(user32.GetMessageExtraInfo())
                except Exception:
                    _quiet('paper_window.watch_touch_press.proc#1')
            elif msg == WM_NCDESTROY:
                _press_touch.pop(int(h), None)
                comctl.RemoveWindowSubclass(h, _watch_proc, WATCH_SUBCLASS_ID)
            return comctl.DefSubclassProc(h, msg, wparam, lparam)
        _watch_proc = SUBCLASSPROC(proc)
    try:
        return bool(comctl.SetWindowSubclass(hwnd, _watch_proc, WATCH_SUBCLASS_ID, 0))
    except Exception:
        return False


def detach_text_touch(text_hwnd):
    api = _touch_api()
    if api is None or not text_hwnd:
        return
    try:
        api[2].RemoveWindowSubclass(text_hwnd, _touch_proc, TOUCH_SUBCLASS_ID)
        _touch_state.pop(int(text_hwnd), None)
    except Exception:
        _quiet('paper_window.detach_text_touch#1')


# 欄の上に重ねた細い部品（ルーラーの線・終わりの二重罫線の Frame・装飾の余白の帯の Canvas など、本文の欄に place した子の
# 窓）の上に置いた指（2026-11-24 うにさん「罫線やルーラーの上からも対応して」）。部品の窓が指の知らせを受けるので、本文の欄の
# 手続きにも後ろの Canvas の送り直しにも乗らず、なぞりがスクロールにならなかった。部品の窓の手続きで「タッチから来た」印を
# 見て、位置を本文の欄の中へ直し、後ろの Canvas と同じ決まり（forward_touch・touch_step・本文の欄の状態）でなぞりをホイールに、
# 押しと離しを本文の欄のクリックにする。マウス・ペンの知らせは何もせずに通す（部品の今の働きはそのまま）。手続きは窓が
# 消える時（WM_NCDESTROY）に外す。CN_TOUCH_SCROLL_OVERLAY=0 で前の形
OVERLAY_SUBCLASS_ID = 0x434C     # 'CL'
_overlay_proc = None


def overlay_enabled(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_TOUCH_SCROLL_OVERLAY') != '0' and back_touch_enabled(environ)


def overlay_touch(user32, hwnd, target, msg, wparam, lparam, extra):
    """部品の窓が受けた知らせ1つ。指の左ボタン・動きなら本文の欄（target）へ扱いを移して True。★ Tk を呼ばない。"""
    if msg not in (WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP):
        return False
    if (int(extra) & 0xFFFFFF80) != (MI_WP_SIGNATURE | 0x80):
        return False
    import ctypes
    import ctypes.wintypes as wt
    pt = wt.POINT(ctypes.c_short(lparam & 0xFFFF).value, ctypes.c_short((lparam >> 16) & 0xFFFF).value)
    user32.MapWindowPoints(wt.HWND(hwnd), wt.HWND(target), ctypes.byref(pt), 1)
    moved = ((pt.y & 0xFFFF) << 16) | (pt.x & 0xFFFF)
    return forward_touch(user32, target, msg, wparam, moved, extra=extra)


def attach_overlay_touch(hwnd, target):
    """部品の窓（hwnd）に、指を本文の欄（target）へ渡す手続きを掛ける。掛けたら True。"""
    global _overlay_proc
    if not hwnd or not target or not overlay_enabled():
        return False
    api = _touch_api()
    if api is None:
        return False
    ctypes, user32, comctl = api
    if _overlay_proc is None:
        import ctypes.wintypes as wt
        SUBCLASSPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, ctypes.c_uint, ctypes.c_size_t,
                                          ctypes.c_ssize_t, ctypes.c_size_t, ctypes.c_size_t)
        try:
            user32.MapWindowPoints.argtypes = (wt.HWND, wt.HWND, ctypes.c_void_p, wt.UINT)
            user32.MapWindowPoints.restype = ctypes.c_int
        except Exception:
            _quiet('paper_window.attach_overlay_touch#1')

        def proc(h, msg, wparam, lparam, uid, data):
            # ★ Tk を呼ばない（窓の手続きの中）
            if msg == WM_POINTERDOWN:
                finger_down()
            elif msg in (WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP):
                try:
                    if overlay_enabled() and overlay_touch(user32, h, data, msg, wparam, lparam,
                                                           user32.GetMessageExtraInfo()):
                        return 0
                except Exception:
                    _quiet('paper_window.attach_overlay_touch.proc#1')
            elif msg == WM_NCDESTROY:
                comctl.RemoveWindowSubclass(h, _overlay_proc, OVERLAY_SUBCLASS_ID)
            return comctl.DefSubclassProc(h, msg, wparam, lparam)
        _overlay_proc = SUBCLASSPROC(proc)
    try:
        return bool(comctl.SetWindowSubclass(hwnd, _overlay_proc, OVERLAY_SUBCLASS_ID, target))
    except Exception:
        return False


def touch_overlay(widget, target=None):
    """Tk の部品（本文の欄に place した子）に attach_overlay_touch を掛ける（Tk の側から呼ぶ）。"""
    if sys.platform != 'win32' or not overlay_enabled():
        return False
    try:
        target = target if target is not None else widget.master
        if getattr(widget, '_cn_overlay_touch', False):
            return True
        done = attach_overlay_touch(int(widget.winfo_id()), int(target.winfo_id()))
        widget._cn_overlay_touch = done
        return done
    except Exception:
        return False
