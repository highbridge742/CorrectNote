"""A user's explicitly collected phrases, separate from correction vocabulary."""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import font as tkfont
import ui_lang

# After giving the window back, wait this long before typing into it.
INSERT_DELAY_MS = 80
INSERT_TRIES = 12


def word_book_position(app_bounds, window_size, work_area, gap=6, number_left=None):
    """Outer-frame coordinates, including negative-coordinate monitors."""
    left, top, right, bottom = app_bounds
    width, height = window_size
    wl, wt, wr, wb = work_area
    x = left - width - gap
    if x < wl:
        # App chrome/empty gutter space may be covered; line numbers may not.
        edge = left if number_left is None else number_left
        x = wl if wl + width + 2 <= edge else min(right, wr) - width
    x = max(wl, min(x, max(wl, wr - width)))
    y = max(wt, min(top + 30, max(wt, wb - height)))
    return int(x), int(y)


def word_book_near_pointer(pointer, window_size, work_area, avoid=()):
    """Outer-frame coordinates just below and right of the mouse pointer, like Quick Input, inside
    the work area of the pointer's monitor; a book too low or too wide moves up or left (2026-10-22
    うにさん「単語帳を呼び出した時に、別のディスプレイに単語帳ウインドウが出ました。簡易入力の
    ようにカーソルの近くに呼ぶ。ただし画面の下に見切れないだけ上には動かす」). Not over Quick
    Input when it is shown (avoid・window_place, 2026-10-23)."""
    import window_place
    return window_place.near_pointer(pointer, window_size, work_area, avoid)


def caption_width(window, hwnd=None):
    """Client width at which the title bar's icon clears its buttons.

    Windows draws the caption buttons over the icon when the window is
    narrower (2026-10-13 うにさん). Measured from the mapped window; None
    elsewhere or when Windows does not report the buttons."""
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes
    try:
        if not hwnd:
            hwnd = ctypes.WinDLL('user32').GetAncestor(window.winfo_id(), 2)
        rect = wintypes.RECT()
        # DWMWA_CAPTION_BUTTON_BOUNDS: the buttons' box in window coordinates.
        if ctypes.WinDLL('dwmapi').DwmGetWindowAttribute(
                wintypes.HWND(hwnd), 5, ctypes.byref(rect), ctypes.sizeof(rect)):
            return None
        icon = ctypes.WinDLL('user32').GetSystemMetrics(49)    # SM_CXSMICON
    except (OSError, AttributeError, ValueError, tk.TclError):
        return None
    buttons = rect.right - rect.left
    if buttons <= 0:
        return None
    # The frame's border sits outside the client width on both sides; the
    # icon has about 8px of margin before it and after it, plus 8px spare.
    return buttons + max(0, icon) + 24


# 単語帳の窓は最大化しない（2026-10-15 うにさん「単語帳をドラッグしてウインドウの最上部に
# 触れても、最大化されないようにする。できれば単語帳ウインドウから最大化ボタンを消す」）。
# 最大化ボタン（WS_MAXIMIZEBOX）の無い窓は、上端へのスナップ・題名バーのダブルクリック・
# Win＋↑でも最大化しない。大きさを変える枠（WS_THICKFRAME）と最小化ボタンは残す。
GWL_STYLE = -16
WS_MAXIMIZEBOX = 0x00010000
WS_MINIMIZEBOX = 0x00020000
WS_THICKFRAME = 0x00040000


def _frame_style(window, clear=0):
    """窓の枠（wm frame）の GWL_STYLE。clear の立っている印は外して反映する。Windows 以外は None。"""
    if os.name != 'nt':
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user = ctypes.WinDLL('user32')
        get, put = user.GetWindowLongPtrW, user.SetWindowLongPtrW
        get.argtypes = [wintypes.HWND, ctypes.c_int]
        get.restype = ctypes.c_ssize_t
        put.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        put.restype = ctypes.c_ssize_t
        hwnd = int(window.wm_frame(), 16)
        style = get(hwnd, GWL_STYLE)
        if clear and style & clear:
            style &= ~clear
            put(hwnd, GWL_STYLE, style)
            user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                          ctypes.c_int, ctypes.c_int, wintypes.UINT]
            # SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED
            user.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
        return style
    except (OSError, AttributeError, ValueError, tk.TclError):
        return None


def no_maximize(window):
    """最大化ボタンを外し、もし最大化されていたら元の大きさに戻す。何度呼んでも同じ。"""
    _frame_style(window, clear=WS_MAXIMIZEBOX)
    try:
        if window.state() == 'zoomed':
            window.state('normal')
    except tk.TclError:
        pass


SWITCHER_CLASSES = frozenset(('XamlExplorerHostIslandWindow', 'MultitaskingViewFrame', 'TaskSwitcherWnd', 'ForegroundStaging',
                              'Shell_TrayWnd', 'Shell_SecondaryTrayWnd', 'Progman', 'WorkerW', 'Windows.UI.Core.CoreWindow'))


NC_BUTTONS = (8, 9, 20, 21)      # HTMINBUTTON, HTMAXBUTTON, HTCLOSE, HTHELP


class _WordBookNative:
    """Remember the preceding foreground window without polling or reading text."""
    def __init__(self, window, previous=None):
        import ctypes as c
        from ctypes import wintypes as W
        self.c = c
        self.user = u = c.WinDLL('user32', use_last_error=True)
        self.comctl = cc = c.WinDLL('comctl32', use_last_error=True)
        self.proc_type = c.WINFUNCTYPE(c.c_ssize_t, W.HWND, W.UINT,
                                      c.c_size_t, c.c_ssize_t, c.c_size_t, c.c_size_t)
        signatures = {
            'GetAncestor': ([W.HWND, W.UINT], W.HWND),
            'GetForegroundWindow': ([], W.HWND), 'GetFocus': ([], W.HWND),
            'ReleaseCapture': ([], W.BOOL),
            'PostMessageW': ([W.HWND, W.UINT, c.c_size_t, c.c_ssize_t], W.BOOL),
            'GetWindowThreadProcessId': ([W.HWND, c.POINTER(W.DWORD)], W.DWORD),
            'IsWindow': ([W.HWND], W.BOOL), 'IsWindowVisible': ([W.HWND], W.BOOL),
            'IsIconic': ([W.HWND], W.BOOL), 'SetForegroundWindow': ([W.HWND], W.BOOL),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(u, name); fn.argtypes = args; fn.restype = result
        for name, args, result in (
            ('SetWindowSubclass', [W.HWND, self.proc_type, c.c_size_t, c.c_size_t], W.BOOL),
            ('RemoveWindowSubclass', [W.HWND, self.proc_type, c.c_size_t], W.BOOL),
            ('DefSubclassProc', [W.HWND, W.UINT, c.c_size_t, c.c_ssize_t], c.c_ssize_t)):
            fn = getattr(cc, name); fn.argtypes = args; fn.restype = result
        self.hwnd = u.GetAncestor(window.winfo_id(), 2)
        self.previous = None
        # (top-level, control) that last had the keyboard focus outside us.
        self.focus = None
        self.return_focus = None
        self.event_hook = None
        self.focus_hook = None
        self.hook_error = None
        self._remember(previous)

        def message(hwnd, msg, wp, lp, uid, ref):
            # Tk child controls need not forward WM_MOUSEACTIVATE here;
            # WM_ACTIVATE can name a same-thread window instead of the app
            # that was in front. Prefer the ordered foreground event stream.
            if msg == 0x0006 and (wp & 0xffff) == 0 and getattr(self, 'took', False):
                self.took = False       # WM_ACTIVATE: left the front: never the active window again
                self._set_noactivate(True)
            if msg == 0x00A1:   # WM_NCLBUTTONDOWN: the title bar or the border (Tk sees no press there)
                self._on_nc_press(wp)
            if msg == 0x0216:   # WM_MOVING
                self.moved = True
            if msg == 0x0232:   # WM_EXITSIZEMOVE
                self._after_move()
            if msg == 0x0021:  # WM_MOUSEACTIVATE precedes a click activation.
                self._remember(u.GetForegroundWindow())
                self._complete_own_composition()
            if not self.event_hook and msg == 0x0006 and (wp & 0xffff) in (1, 2):
                self._remember(lp)
            if msg == 0x0082:
                self._remove_foreground_hook()
            result = cc.DefSubclassProc(hwnd, msg, wp, lp)
            if msg == 0x0082:  # WM_NCDESTROY
                cc.RemoveWindowSubclass(hwnd, self.proc, id(self))
                self.hwnd = None
            return result
        self.proc = self.proc_type(message)
        if not cc.SetWindowSubclass(self.hwnd, self.proc, id(self), 0):
            raise c.WinError(c.get_last_error())
        self._install_foreground_hook()

    def _install_foreground_hook(self):
        from ctypes import wintypes as W
        c, u = self.c, self.user
        self.event_type = c.WINFUNCTYPE(None, W.HANDLE, W.DWORD, W.HWND,
                                       W.LONG, W.LONG, W.DWORD, W.DWORD)
        u.SetWinEventHook.argtypes = [W.DWORD, W.DWORD, W.HMODULE,
                                     self.event_type, W.DWORD, W.DWORD, W.DWORD]
        u.SetWinEventHook.restype = W.HANDLE
        u.UnhookWinEvent.argtypes = [W.HANDLE]
        u.UnhookWinEvent.restype = W.BOOL
        def foreground(hook, event, hwnd, object_id, child_id, thread, tick):
            # Out-of-context events arrive on this UI thread in order. Keep
            # only a handle/PID pair; never enter Tk from a native callback.
            if self.hwnd and self.event_hook and event == 3:
                self._remember(hwnd)
            elif self.hwnd and self.focus_hook and event == 0x8005:
                self._remember_focus(hwnd)
        self.foreground_proc = self.event_type(foreground)
        self.event_hook = u.SetWinEventHook(3, 3, None, self.foreground_proc, 0, 0, 0)
        if not self.event_hook:
            self.hook_error = c.get_last_error()
        # EVENT_OBJECT_FOCUS: the control that had the focus before a click
        # on the word book, so its text can be put back there (2026-10-14).
        self.focus_hook = u.SetWinEventHook(0x8005, 0x8005, None,
                                            self.foreground_proc, 0, 0, 0)

    def _remove_foreground_hook(self):
        for name in ('event_hook', 'focus_hook'):
            hook = getattr(self, name, None)
            if hook:
                setattr(self, name, None)
                self.user.UnhookWinEvent(hook)

    def _complete_own_composition(self):
        """Commit CorrectNote's own unconfirmed IME string as a click on the word book begins.

        2026-10-22 うにさん「変換中に単語帳の登録文字をクリックすると、変換の文字が消えて
        ペーストされる」「単語帳クリックは、変わらず、入力中の文字が消えます」: the IME drops the
        conversion when the word book is clicked. Asking it to commit first (the memo's or quick
        input's own window, this thread's focus; never another app's) keeps the text; the word
        then goes after it (app._insert_word_book_text). Only IMM is called here, never Tk."""
        try:
            focus = self.user.GetFocus()
            if not focus:
                return
            from ctypes import wintypes as W
            pid = W.DWORD()
            self.user.GetWindowThreadProcessId(focus, self.c.byref(pid))
            if pid.value != os.getpid():
                return
            import ime_watch
            if ime_watch.composition_active(focus):
                ime_watch.complete_composition(focus)
        except Exception:
            _quiet('word_book._WordBookNative._complete_own_composition#1')

    def _remember_focus(self, hwnd):
        if not hwnd or not self.user.IsWindow(hwnd):
            return
        top = self.user.GetAncestor(hwnd, 2)
        if top and top != self.hwnd:
            if not self._is_switcher(top):
                self.focus = (top, hwnd)

    def _remember(self, hwnd):
        if not hwnd or not self.user.IsWindow(hwnd):
            return
        hwnd = self.user.GetAncestor(hwnd, 2)
        if hwnd == self.hwnd or self._is_switcher(hwnd):
            return
        from ctypes import wintypes as W
        pid = W.DWORD()
        self.user.GetWindowThreadProcessId(hwnd, self.c.byref(pid))
        self.previous = (hwnd, pid.value)

    def _is_switcher(self, hwnd):
        """Alt+Tab の一覧やタスクバーなど、入力先にならない窓（2026-11-03 うにさん: Alt+Tab で単語帳を前に
        すると、その一覧を送り先と覚えて語が入らなかった）。"""
        try:
            name = self.c.create_unicode_buffer(128)
            self.user.GetClassNameW(hwnd, name, 128)
            if name.value in SWITCHER_CLASSES:
                return True
            # この PC の Alt+Tab の一覧の窓（題名なし）。題名のある XamlWindow はふつうのアプリ
            return name.value == 'XamlWindow' and not self.user.GetWindowTextLengthW(hwnd)
        except (OSError, AttributeError, ValueError, TypeError):
            return False

    def start_move(self):
        if not self.hwnd or not self.user.IsWindow(self.hwnd):
            return False
        self.user.ReleaseCapture()
        # Post, never Send: the native move loop must begin inside Tk's
        # event loop, without ctypes releasing the GIL around callbacks.
        return bool(self.user.PostMessageW(self.hwnd, 0x0112, 0xf012, 0))

    def restore_previous(self):
        u = self.user
        if not self.hwnd or not self.previous:
            return False
        front = u.GetForegroundWindow()
        hwnd, owner = self.previous
        # The word book does not activate (2026-10-19, make_noactivate): the app the user
        # was in usually keeps the front, so there is nothing to give back. A click can also
        # leave no window in front; then the front is given back as from the word book.
        if front and front == hwnd:
            self.return_focus = self.focus if self.focus and self.focus[0] == hwnd else None
            return u.IsWindow(hwnd) and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd)
        if front and front != self.hwnd:
            return False
        if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
            return False
        from ctypes import wintypes as W
        pid = W.DWORD()
        u.GetWindowThreadProcessId(hwnd, self.c.byref(pid))
        # Keep the control as it was before the word book was clicked: the
        # window's own activation may report its frame as focused next.
        self.return_focus = self.focus if self.focus and self.focus[0] == hwnd else None
        return bool(pid.value == owner and u.SetForegroundWindow(hwnd))

    def make_noactivate(self):
        """The word book never becomes the active window, like an on-screen keyboard
        (2026-10-19 うにさん): showing it or clicking a word leaves the front, and the text box
        being typed in, where they are — another app's, or CorrectNote's own text. It stays in
        the taskbar and Alt+Tab (WS_EX_APPWINDOW)."""
        if not self.hwnd:
            return False
        try:
            c, u = self.c, self.user
            from ctypes import wintypes as W
            u.GetWindowLongPtrW.argtypes = [W.HWND, c.c_int]; u.GetWindowLongPtrW.restype = c.c_ssize_t
            u.SetWindowLongPtrW.argtypes = [W.HWND, c.c_int, c.c_ssize_t]; u.SetWindowLongPtrW.restype = c.c_ssize_t
            style = u.GetWindowLongPtrW(self.hwnd, -20)                  # GWL_EXSTYLE
            u.SetWindowLongPtrW(self.hwnd, -20, style | 0x08000000 | 0x00040000)   # NOACTIVATE | APPWINDOW
            return True
        except (OSError, AttributeError, ValueError):
            return False

    def no_ime(self, window):
        """単語帳の窓には IME を掛けない（2026-11-03 うにさん「全角モードだとエンターが要る」: IME がオンだと
        数字が未確定の字になって、キーが窓へ届かなかった）。本文の欄の IME には関わらない。窓の中の部品ごと。"""
        try:
            c = self.c
            from ctypes import wintypes as W
            imm = c.WinDLL('imm32')
            imm.ImmAssociateContext.argtypes = [W.HWND, W.HANDLE]; imm.ImmAssociateContext.restype = W.HANDLE
            def walk(widget):
                yield widget.winfo_id()
                for child in widget.winfo_children():
                    yield from walk(child)
            for hwnd in [self.hwnd] + list(walk(window)):
                if hwnd:
                    imm.ImmAssociateContext(hwnd, None)
            return True
        except (OSError, AttributeError, ValueError, tk.TclError):
            return False

    def own_app_in_front(self):
        """いま前にある窓が、このアプリのものか。"""
        c, u = self.c, self.user
        from ctypes import wintypes as W
        pid = W.DWORD()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), c.byref(pid))
        return pid.value == c.WinDLL('kernel32').GetCurrentProcessId()

    def _set_noactivate(self, on):
        """この窓の WS_EX_NOACTIVATE を付ける／外す。"""
        try:
            c, u = self.c, self.user
            from ctypes import wintypes as W
            u.GetWindowLongPtrW.argtypes = [W.HWND, c.c_int]; u.GetWindowLongPtrW.restype = c.c_ssize_t
            u.SetWindowLongPtrW.argtypes = [W.HWND, c.c_int, c.c_ssize_t]; u.SetWindowLongPtrW.restype = c.c_ssize_t
            style = u.GetWindowLongPtrW(self.hwnd, -20)
            u.SetWindowLongPtrW(self.hwnd, -20, (style | 0x08000000) if on else (style & ~0x08000000))
            return True
        except (OSError, AttributeError, ValueError, TypeError):
            return False

    def take_keys(self):
        """別のアプリが前にある時に単語帳の窓を押した: この窓を前にして、数字キーを受ける（2026-11-03 うにさん）。
        ふだんは前に出ない窓なので、前に出す間だけ NOACTIVATE を外す。語を押して入れる時は通らない。"""
        import focus_trace
        if not self.hwnd or self.own_app_in_front():
            focus_trace.log('word book take keys: own app in front')
            return False
        u = self.user
        front = u.GetForegroundWindow()
        self._remember(front)       # 数字のあと返す先
        self._set_noactivate(False)
        done = bool(u.SetForegroundWindow(self.hwnd))
        how = 'plain'
        if not done:
            # 前面のロックで断られた時: 前の窓の入力の列につないで前に出す
            how = 'attached'
            kernel = self.c.WinDLL('kernel32')
            mine, theirs = kernel.GetCurrentThreadId(), u.GetWindowThreadProcessId(front, None)
            attached = bool(theirs and u.AttachThreadInput(mine, theirs, True))
            try:
                u.BringWindowToTop(self.hwnd)
                done = bool(u.SetForegroundWindow(self.hwnd))
            finally:
                if attached:
                    u.AttachThreadInput(mine, theirs, False)
        self.took = done
        if not done:
            self._set_noactivate(True)
        focus_trace.log('word book take keys: %s done=%s front=%s' % (how, done, focus_trace.foreground()))
        return done

    def _on_nc_press(self, hit):
        """題名バー・枠を押した（2026-11-03 うにさん: 押している題名バーは Tk の押下にならず、NOACTIVATE のまま
        前に出なかった）。閉じる・最小化・最大化のボタンは別。窓の手続きの中なので Tk には触らない。前に出れば
        Windows が焦点を窓へ渡すので、数字はそのまま窓に届く。"""
        self.moved = False
        if hit not in NC_BUTTONS:
            try:
                self.take_keys()
            except (OSError, AttributeError, ValueError, TypeError):
                pass

    def _after_move(self):
        """題名バーを持って動かしただけなら、前面と焦点を元へ返す（動かすたびに入力欄から外れない）。"""
        moved, self.moved = getattr(self, 'moved', False), False
        if moved and getattr(self, 'took', False):
            try:
                if self.give_back():
                    self.refocus_previous()
            except (OSError, AttributeError, ValueError, TypeError):
                pass

    def give_back(self):
        """数字で切り替えた: 押す前の窓へ前面を返す（焦点の部品も返す）。"""
        import focus_trace
        self.took = False
        self._set_noactivate(True)
        if not self.previous:
            return False
        hwnd = self.previous[0]
        self.return_focus = self.focus if self.focus and self.focus[0] == hwnd else None
        done = self.give_front(hwnd)
        focus_trace.log('word book give back after a digit: done=%s front=%s' % (done, focus_trace.foreground()))
        return done

    def refocus_previous(self):
        if self.previous and self.user.GetForegroundWindow() == self.previous[0]:
            self._refocus(self.previous[0], self.user.GetWindowThreadProcessId(self.previous[0], None))

    def give_front(self, hwnd):
        """Give the front back to `hwnd` (another app's window) when nothing else has it."""
        u = self.user
        if not hwnd or not u.IsWindow(hwnd) or u.IsIconic(hwnd):
            return False
        front = u.GetForegroundWindow()
        if front == hwnd:
            return True
        if front and front != self.hwnd:
            return False        # the user went somewhere else meanwhile
        return bool(u.SetForegroundWindow(hwnd))

    def _refocus(self, hwnd, thread):
        """Give the remembered control of that window its focus back.

        Most apps restore it themselves on activation; a plain window with
        an EDIT child does not, so it is set here like quick_return does —
        only once that window is in front, or its own activation would
        move the focus again afterwards."""
        remembered = getattr(self, 'return_focus', None)
        if not remembered or remembered[0] != hwnd:
            return
        control = remembered[1]
        if control == hwnd or not self.user.IsWindow(control):
            return
        if self.user.GetAncestor(control, 2) != hwnd:
            return
        try:
            import quick_return
            u = quick_return._user()
            me = self.c.WinDLL('kernel32').GetCurrentThreadId()
            attached = bool(u.AttachThreadInput(me, thread, True))
            try:
                u.SetFocus(control)
            finally:
                if attached:
                    u.AttachThreadInput(me, thread, False)
        except (OSError, ImportError, AttributeError, ValueError):
            pass

    def focused_text_box(self, hwnd):
        """True when hwnd is in front and its focused control takes text."""
        if not hwnd or self.user.GetForegroundWindow() != hwnd:
            return False
        try:
            import quick_return
            from quick_ime import _api, _GuiInfo
            thread = self.user.GetWindowThreadProcessId(hwnd, None)
            info = _GuiInfo()
            info.cbSize = self.c.sizeof(info)
            if not _api().GetGUIThreadInfo(thread, self.c.byref(info)):
                return False
            if info.hwndCaret:
                return True
            # A browser's page draws its own caret: its content window counts
            # (2026-10-19 うにさん「単語帳の文字をコピーしました と出ます」, quick_return).
            name = quick_return.class_name(info.hwndFocus) if info.hwndFocus else ''
            return bool(info.hwndFocus) and (quick_return.is_text_class(name)
                                             or quick_return.is_web_content(name))
        except (OSError, ImportError, AttributeError, ValueError):
            return False

    def _active(self, hwnd):
        """The thread of hwnd has handled its activation (else None)."""
        try:
            from quick_ime import _api, _GuiInfo
            info = _GuiInfo()
            info.cbSize = self.c.sizeof(info)
            thread = self.user.GetWindowThreadProcessId(hwnd, None)
            if _api().GetGUIThreadInfo(thread, self.c.byref(info)):
                return info.hwndActive == hwnd and bool(info.hwndFocus)
        except (OSError, ImportError, AttributeError, ValueError):
            pass
        return False

    def paste(self, hwnd):
        """Ctrl+V into hwnd's focused text box (no Enter). True if sent.

        None means "not yet": the window is in front but has not finished
        its activation, which may still move the focus (ask again)."""
        if not hwnd or self.user.GetForegroundWindow() != hwnd:
            return False
        if not self._active(hwnd):
            return None
        try:
            import quick_return
            u = quick_return._user()
            self._refocus(hwnd, u.GetWindowThreadProcessId(hwnd, None))
            if not self.focused_text_box(hwnd):
                return False
        except (OSError, ImportError):
            return False
        # 外の窓へ送る道は quick_return の門を通す（試験の中では送らない・2026-10-27）
        return quick_return.send_ctrl_v(u)

    def detach(self):
        self._remove_foreground_hook()
        if self.hwnd:
            self.comctl.RemoveWindowSubclass(self.hwnd, self.proc, id(self))
            self.hwnd = None


class WordBook:
    def __init__(self, app, path, colors, initial_width, work_area=None):
        self.app, self.path = app, Path(path)
        self.colors, self.initial_width = colors, initial_width
        self.work_area = work_area
        self.sets = [[], [], [], []]
        self.active_set = 0
        self.visible, self.width = False, None
        self.window = None
        self._save_job = None
        self._native = None
        self._focus_job = None
        self._insert_job = None
        self._pending_text = None
        self._drag_anchor = None
        try:
            # 壊れていたら元のファイルを別名で残す（次の保存で単語が消えないように）・BOM 付きも読む（json_keep・2026-11-25）
            import json_keep
            value, _state = json_keep.read(str(self.path), want=dict)
            if value is None:
                raise ValueError('no word book')
            clean = lambda words: [s for s in words if isinstance(s, str) and s] if isinstance(words, list) else []
            saved_sets = value.get('sets')
            if isinstance(saved_sets, list) and len(saved_sets) == 4:
                self.sets = [clean(words) for words in saved_sets]
                selected = value.get('active_set', 0)
                if isinstance(selected, int) and not isinstance(selected, bool) and 0 <= selected < 4:
                    self.active_set = selected
            else:
                # Migrate the old single book into set 1 without losing words.
                self.sets[0] = clean(value.get('words', []))
            self.visible = value.get('visible') is True
            width = value.get('width')
            if isinstance(width, int) and not isinstance(width, bool) and width >= 80:
                self.width = width
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    @property
    def words(self):
        return self.sets[self.active_set]

    def select_set(self, index):
        if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < 4:
            return
        if getattr(self.app, '_pick_mode', None) == 'wordbook':
            self.app._end_pick_mode(keep_equals=True)
        self.active_set = index
        self.save()
        self.render()
        self.app.status.config(text='単語帳をセット%dに切り替えました' % (index + 1))

    SET_KEYS = (('1', 'KP_1'), ('2', 'KP_2'), ('3', 'KP_3'), ('4', 'KP_4'))

    def _bind_set_keys(self, win):
        """数字キー 1〜4 とテンキーの 1〜4 で、単語帳のセットを切り替える（窓の中のどの部品でも効く）。"""
        for index, keys in enumerate(self.SET_KEYS):
            for key in keys:
                try:
                    win.bind('<KeyPress-%s>' % key, lambda e, i=index: self._set_key(i))
                except tk.TclError:
                    pass       # この Tk に無いキー名は飛ばす

    def _press_on_window(self, event=None):
        """窓を押した: 語や「－」のボタンでなければ数字キーを受けるようにする。"""
        widget = getattr(event, 'widget', None)
        if isinstance(widget, tk.Button) or self._native is None or self.window is None:
            return None
        try:
            self._native.moved = False
            if self._native.take_keys():
                self.window.focus_force()
        except (OSError, AttributeError, tk.TclError):
            pass
        return None

    def _no_ime_here(self):
        native = getattr(self, '_native', None)
        if native is not None and self.window is not None:
            native.no_ime(self.window)

    def _set_key(self, index):
        # 焦点は単語帳に残す（続けて切り替えられる・2026-11-03 うにさん）。語のボタンを押した時に元の入力欄へ返す
        self.select_set(index)
        return 'break'

    def reset_current(self):
        from tkinter import messagebox
        selected = self.active_set
        if not messagebox.askyesno('現在の単語帳をリセットする',
                'セット%dに登録した単語をすべて消しますか？\n\n選択外のセットは消えません。' % (selected + 1),
                parent=self.window or self.app.root):
            return
        if selected != self.active_set:
            return
        if getattr(self.app, '_pick_mode', None) == 'wordbook':
            self.app._end_pick_mode(keep_equals=True)
        self.words.clear()
        self.save()
        self.render()
        self.app.status.config(text='単語帳のセット%dをリセットしました' % (selected + 1))

    def save(self):
        # Persist only explicitly added phrases and the window preferences.
        temporary = self.path.with_suffix('.json.tmp')
        value = dict(version=2, sets=self.sets, active_set=self.active_set, visible=self.visible, width=self.width)
        try:
            text=json.dumps(value, ensure_ascii=False, indent=2)
            import file_same
            if file_same.same(str(self.path), text):return
            temporary.write_text(text, encoding='utf-8')
            os.replace(str(temporary), str(self.path))
        except OSError as exc:
            self.app.status.config(text='単語帳を保存できませんでした：' + str(exc))

    def restore(self):
        if self.visible and not getattr(self.app, '_closing', False):
            self.open()

    def toggle(self, give_back=False, outside=None):
        """give_back: the button was clicked while another app was in front (2026-10-19
        うにさん): once shown, the word book gives the front back to that app. outside: that
        app's window as seen before the click ((hwnd, pid), no_activate.recent_outside)."""
        import focus_trace
        focus_trace.log('word book toggle give_back=%s outside=%s open=%s front=%s' % (
            give_back, '%x' % outside[0] if outside else None, self.window is not None,
            focus_trace.foreground()))
        if give_back and outside and self._native is not None:
            self._native._remember(outside[0])
        # The text being typed in CorrectNote, to give the focus back to after showing the book
        self._pending_give_back = bool(give_back)
        try:
            self._refocus_widget = None if give_back else self.app.root.focus_get()
        except (tk.TclError, KeyError, AttributeError):
            self._refocus_widget = None
        if self.window is not None:
            if self.window.state() == 'iconic':
                self.window.deiconify()
                self.window.lift()
                self.app.root.after(0, self._give_back_after_open)
            else:
                # A shown word book closes, also when clicked from another app (2026-10-19
                # うにさん「単語帳ボタンで単語帳を閉じられなくなりました」)
                self.close()
        else:
            self.open(give_back=give_back, outside=outside, near_pointer=True)

    def _give_back_after_open(self):
        """Give the front back to the other app that was in front (and its text box), so
        CorrectNote does not stay the active app and a click on a word pastes there."""
        import focus_trace
        native = self._native
        previous = getattr(native, 'previous', None)
        focus_trace.log('word book give back: previous=%s ours=%s front=%s book=%s' % (
            '%x' % previous[0] if previous else None, bool(previous and previous[1] == os.getpid()),
            focus_trace.foreground(), '%x' % (getattr(native, 'hwnd', 0) or 0)))
        from_outside = getattr(self, '_pending_give_back', False)
        self._pending_give_back = False
        if native is not None and not from_outside:
            # Opened from CorrectNote itself: Tk's deiconify still makes the word book the
            # active window (うにさんの記録 2026-10-19), so give the focus back to the text
            # that was being typed in. Never hand the front to another app from here.
            widget = getattr(self, '_refocus_widget', None)
            self._refocus_widget = None
            try:
                if widget is not None and widget.winfo_exists() and native.user.GetForegroundWindow() == native.hwnd:
                    widget.focus_force()
                    focus_trace.log('word book refocus %s front=%s' % (widget, focus_trace.foreground()))
            except Exception:
                _quiet('word_book.WordBook._give_back_after_open#1')
            return
        if native is None or not previous:
            return
        try:
            give = getattr(native, 'give_front', None)
            done = give(previous[0]) if give is not None else native.restore_previous()
            focus_trace.log('word book give back done=%s front=%s' % (done, focus_trace.foreground()))
        except Exception:
            _quiet('word_book.WordBook._give_back_after_open#2')

    def open(self, give_back=False, outside=None, near_pointer=False):
        if self.window is not None:
            self.window.lift()
            return
        bg, ink, accent = self.colors()
        previous = None
        if os.name == 'nt':
            import ctypes
            native = ctypes.WinDLL('user32')
            native.GetForegroundWindow.restype = ctypes.c_void_p
            previous = native.GetForegroundWindow()
            if give_back and outside:
                # Clicked from another app: by now Windows may report no window in front
                # (うにさんの記録 2026-10-19); the app seen before the click is the one to return to
                previous = outside[0]
        win = tk.Toplevel(self.app.root)
        win.withdraw()
        self.window = win
        win.title('単語帳 — セット%d' % (self.active_set + 1))
        win.configure(bg=bg)
        # No transient owner: minimizing the editor must not hide this window.
        win.attributes('-topmost', True)
        # A normal unowned toplevel, like Quick Input, is independently
        # eligible for the taskbar and Alt+Tab. A toolwindow is excluded by
        # Windows even when separately registered with the shell.
        win.resizable(True, False)
        win.minsize(80, 1)
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.update_idletasks()
        if os.name == 'nt':
            self._native = _WordBookNative(win, previous)
            # Never the active window (before it is first shown): opening it, or clicking a word,
            # leaves the front and the text being typed where they are (2026-10-19 うにさん)
            self._native.make_noactivate()
        win.bind('<ButtonPress-1>', self._press_on_window, add=True)
        self.app._set_window_icons_win32(win)
        self.width = min(self.width or self.initial_width(), max(80, win.winfo_screenwidth() - 40))
        win.geometry('%dx1' % self.width)
        self.header = tk.Frame(win, bg=bg, cursor='fleur')
        self.header.pack(side='top', fill='x')
        self.header.bind('<ButtonPress-1>', self._start_drag)
        self.header.bind('<B1-Motion>', self._drag)
        self.header.bind('<ButtonRelease-1>', self._end_drag)
        self.minimize_button = tk.Button(self.header, text='－', command=self.minimize,
            bg=bg, fg=ink, relief='flat', bd=0, padx=6, pady=0,
            font=('Yu Gothic UI', 9), cursor='hand2', takefocus=True)
        self.minimize_button.pack(side='right')
        self.minimize_button.bind('<Enter>', lambda e: self.app.status.config(
            text='単語帳を最小化します（タスクバーまたは単語帳ボタンで元に戻せます）'))
        self.canvas = tk.Canvas(win, bg=bg, highlightthickness=0, width=1, height=1)
        self.scroll = tk.Scrollbar(win, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        self.rows = tk.Frame(self.canvas, bg=bg)
        self._rows_id = self.canvas.create_window(0, 0, window=self.rows, anchor='nw')
        self.canvas.bind('<Configure>', self._canvas_size)
        self.canvas.bind('<MouseWheel>', self._wheel)
        win.bind('<Configure>', self._resized, add=True)
        # 単語帳の窓が前にあるとき、数字キー 1〜4（テンキーも）でセットを切り替える（2026-10-30 うにさん）
        self._bind_set_keys(win)
        # 出るたびに（最小化から戻る・Tk が枠を作り直す・配色の切り替えのあとも）最大化させない
        win.bind('<Map>', lambda e: no_maximize(win) if e.widget is win else None, add=True)
        self.visible = True
        self.render()
        import focus_trace
        focus_trace.log('word book open: before deiconify front=%s previous=%s' % (
            focus_trace.foreground(), '%x' % (previous or 0)))
        win.deiconify()
        win.update_idletasks()
        focus_trace.log('word book open: after deiconify front=%s' % focus_trace.foreground())
        no_maximize(win)
        floor = caption_width(win, getattr(self._native, 'hwnd', None))
        if floor:
            win.minsize(floor, 1)
            if self.width < floor:
                self.width = floor
                win.geometry('%dx%d' % (floor, win.winfo_height()))
                win.update_idletasks()
        self._place(near_pointer)
        self.app.word_book_btn.config(relief='sunken', fg=accent)
        self.save()
        self.app.root.after(0, self._give_back_after_open)

    def _place(self, near_pointer=False):
        """Opened by the user (button, hotkey): near the mouse pointer (word_book_near_pointer).
        Shown again at start-up: beside the editor as before (word_book_position)."""
        win, root = self.window, self.app.root
        root.update_idletasks()
        win.update_idletasks()
        border = max(0, win.winfo_rootx() - win.winfo_x())
        title = max(0, win.winfo_rooty() - win.winfo_y())
        if near_pointer:
            try:
                px, py = win.winfo_pointerxy()
            except tk.TclError:
                px = py = None
            if px is not None and px != -1:
                size = (win.winfo_width() + 2 * border, win.winfo_height() + title + border)
                area = self.work_area(px, py) if self.work_area else None
                if area is None:
                    area = (0, 0, win.winfo_screenwidth(), win.winfo_screenheight())
                import window_place
                quick = window_place.outer_rect(getattr(self.app, '_quick_win', None))
                x, y = word_book_near_pointer((px, py), size, area, avoid=(quick,) if quick else ())
                win.geometry('+%d+%d' % (x, y))
                # The first showing settles a moment later (the frame without a maximize
                # button, Tk's map) and puts the book back where Windows first put it (2026-10-22
                # うにさん「最初はカーソルの近くに出るが、すぐに左の離れたほうや、画面の左上に
                # 飛んで行ってしまいます」): hold the place until then.
                self._hold_place(x, y, 6)
                return
        root_border = max(0, root.winfo_rootx() - root.winfo_x())
        left, top = root.winfo_x(), root.winfo_y()
        right = left + root.winfo_width() + 2 * root_border
        bottom = root.winfo_rooty() + root.winfo_height() + root_border
        area = self.work_area((left + right) // 2, (top + bottom) // 2) if self.work_area else None
        if area is None:
            area = (0, 0, win.winfo_screenwidth(), win.winfo_screenheight())
        size = (win.winfo_width() + 2 * border, win.winfo_height() + title + border)
        gutter = self.app.editor_gutter
        gutter.redraw()
        numbers = gutter.bbox('num')
        number_left = gutter.winfo_rootx() + (numbers[0] if numbers else 0)
        x, y = word_book_position((left, top, right, bottom), size, area, number_left=number_left)
        win.geometry('+%d+%d' % (x, y))
        self._hold_place(x, y, 6)

    def _hold_place(self, x, y, tries):
        win = self.window
        if win is None or tries <= 0 or getattr(self, '_drag_anchor', None) is not None:
            return
        try:
            if (win.winfo_x(), win.winfo_y()) != (x, y):
                win.geometry('+%d+%d' % (x, y))
        except tk.TclError:
            return
        self.app.root.after(50, lambda: self._hold_place(x, y, tries - 1))

    def _start_drag(self, event):
        self._drag_anchor = None
        if self.window is None:
            return 'break'
        self._press_on_window(event)      # 見出しの下の余白も題名バーと同じ（動かしただけなら返す）
        if self._native is None or not self._native.start_move():
            self._drag_anchor = (event.x_root, event.y_root,
                                 self.window.winfo_x(), self.window.winfo_y())
        return 'break'

    def _drag(self, event):
        if self.window is not None and self._drag_anchor is not None:
            px, py, x, y = self._drag_anchor
            # Explicit + prefixes preserve negative virtual-screen positions.
            self.window.geometry('+%d+%d' % (x + event.x_root - px,
                                            y + event.y_root - py))
        return 'break'

    def _end_drag(self, event=None):
        self._drag_anchor = None
        return 'break'

    def minimize(self):
        self._end_drag()
        if self.window is not None:
            self.window.iconify()

    def _canvas_size(self, event):
        self.canvas.itemconfigure(self._rows_id, width=event.width)
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _wheel(self, event):
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def _resized(self, event):
        if event.widget is not self.window:
            return
        # Tk が枠の印を作り直したとき（wm resizable など）と、何かの道で最大化されたとき
        style = _frame_style(self.window)
        if style is not None and (style & WS_MAXIMIZEBOX or self.window.state() == 'zoomed'):
            no_maximize(self.window)
            return
        if event.width < 80:
            return
        if self.width == event.width:
            return
        self.width = event.width
        if self._save_job is not None:
            self.app.root.after_cancel(self._save_job)
        self._save_job = self.app.root.after(200, self._save_width)

    def _save_width(self):
        self._save_job = None
        self.save()

    def render(self):
        if self.window is None:
            return
        self.window.title('単語帳 — セット%d' % (self.active_set + 1))
        bg, ink, accent = self.colors()
        background, foreground = map(self.window.winfo_rgb, (bg, ink))
        header_bg = '#' + ''.join('%02x' % round((b * .92 + f * .08) / 257)
                                 for b, f in zip(background, foreground))
        self.header.configure(bg=header_bg)
        self.minimize_button.configure(bg=header_bg, fg=ink,
                                       activebackground=header_bg, activeforeground=ink)
        for child in self.rows.winfo_children():
            child.destroy()
        self.buttons = []
        self._emoji_images = []
        font = self.app._editor_font()
        line_height = tkfont.Font(root=self.window, font=font).metrics('linespace')
        # 複数行の語は改行を入れたまま出し、2行目以降は1行目の半分の字（2026-11-24 うにさん「単語帳に複数行を登録した場合、
        # 今は1行にまとめられた表示だが、改行も入れてひょうじする。ただし、2行目以降のフォントサイズは半分にする」）。
        # 1行目は今までの語のボタン、2行目以降はその下の小さい字の札（押す・並べ替え・右クリックはボタンと同じ）。
        # 入れる・コピーする中身は今までどおり改行込みの全文。CN_WORDBOOK_MULTILINE=0 で前の形（1行にまとめる）
        multiline = os.environ.get('CN_WORDBOOK_MULTILINE') != '0'
        small_font = None
        small_height = 0
        if multiline:
            small_font = self._small_font(font)
            small_height = tkfont.Font(root=self.window, font=small_font).metrics('linespace')
        for index, text in enumerate(self.words):
            row = tk.Frame(self.rows, bg=bg)
            lines = text.replace(chr(13), '').split(chr(10))
            rest = lines[1:] if multiline and len(lines) > 1 else []
            shown = lines[0] if rest else text.replace(chr(13), '').replace(chr(10), ' ')
            # 本人の語なので、英語表示でも訳さない（ui_lang.raw）
            button = tk.Button(row, text=ui_lang.raw(shown),
                command=lambda value=text: self.copy(value), bg=bg, fg=ink,
                relief='flat', anchor='w', font=font, padx=8, pady=3,
                cursor='hand2', takefocus=True)
            # Windows buttons retain native padding even at pady=0. Size
            # the row from the old actual padding, keeping the text size.
            gap = max(1, round((button.winfo_reqheight() - line_height) * .25))
            row.configure(height=line_height + gap + small_height * len(rest) + (2 if rest else 0))
            row.pack(fill='x')
            row.pack_propagate(False)
            button.configure(pady=0, bd=0, highlightthickness=0)
            # Emoji in colour, as in the memo (2026-10-19 うにさん「単語帳に絵文字を追加すると色が
            # ない」): Tk draws button text in black and white, so a word with emoji is shown as
            # an image of the same line (the button keeps its text for copying).
            import emoji_color
            image = emoji_color.line_image(self.window, button.cget('text'), font, ink, bg,
                                           line_height + gap)
            if image is not None:
                self._emoji_images.append(image)
                button.configure(image=image, compound='none')
            if rest:
                button.place(x=0, y=0, relwidth=1, height=line_height + gap)
                note = tk.Label(row, text=ui_lang.raw(chr(10).join(rest)), bg=bg, fg=ink, font=small_font,
                                anchor='nw', justify='left', padx=8, pady=0, cursor='hand2')
                note.place(x=0, y=line_height + gap, relwidth=1, height=small_height * len(rest) + 2)
                note.bind('<Button-3>', lambda e, i=index: self.remove_menu(e, i))
                note.bind('<MouseWheel>', self._wheel)
                note.bind('<ButtonPress-1>', lambda e, i=index: self._order_press(e, i), add='+')
                note.bind('<B1-Motion>', self._order_motion, add='+')
                note.bind('<ButtonRelease-1>',
                          lambda e, value=text: None if self._order_release(e) else self.copy(value))
                button._cn_note = note
            else:
                button.place(x=0, y=0, relwidth=1, relheight=1)
            button.bind('<Button-3>', lambda e, i=index: self.remove_menu(e, i))
            button.bind('<MouseWheel>', self._wheel)
            # 左ドラッグで並べ替え（数ピクセル動かしてから。手前ではクリックのまま）
            button.bind('<ButtonPress-1>', lambda e, i=index: self._order_press(e, i), add='+')
            button.bind('<B1-Motion>', self._order_motion, add='+')
            button.bind('<ButtonRelease-1>', self._order_release)
            self.buttons.append(button)
        self.add_button = tk.Button(self.rows, text='追加（セット%d）' % (self.active_set + 1), command=self.app._start_word_book_add,
            bg=bg, fg=accent, relief='flat', font=self.app._editor_font(), padx=8, pady=3,
            cursor='hand2')
        self.add_button.pack(fill='x')
        self.add_button.bind('<MouseWheel>', self._wheel)
        self.window.update_idletasks()
        header_height = self.header.winfo_reqheight()
        requested = self.rows.winfo_reqheight() + header_height
        maximum = max(100, self.window.winfo_screenheight() - 140)
        if requested > maximum:
            self.scroll.pack(side='right', fill='y')
        else:
            self.scroll.pack_forget()
        self.window.geometry('%dx%d' % (self.width, min(requested, maximum)))
        self.window.update_idletasks()
        self._keep_above_bottom()
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        self.canvas.yview_moveto(1)
        self._no_ime_here()       # 作り直した語のボタンにも

    SMALL_MIN_PT = 7

    def _small_font(self, font):
        """2行目以降の字: 1行目の半分の大きさ（最小 SMALL_MIN_PT）。"""
        try:
            f = tkfont.Font(root=self.window, font=font)
            size = int(f.actual('size'))
            half = -max(self.SMALL_MIN_PT, abs(size) // 2) if size < 0 else max(self.SMALL_MIN_PT, size // 2)
            return (f.actual('family'), half)
        except Exception:
            return ('Yu Gothic UI', self.SMALL_MIN_PT)

    def _keep_above_bottom(self):
        """A book grown by a new word moves up rather than past the bottom of its screen
        (2026-10-22, as Quick Input does)."""
        win = self.window
        if win is None or not self.work_area or not win.winfo_ismapped():
            return
        try:
            x, y = win.winfo_x(), win.winfo_y()
            title = max(0, win.winfo_rooty() - y)
            border = max(0, win.winfo_rootx() - x)
            height = win.winfo_height() + title + border
            area = self.work_area(x + 10, y + 10)
            if not area:
                return
            top = max(area[1], min(y, area[3] - height))
            if top != y:
                win.geometry('+%d+%d' % (x, top))
        except tk.TclError:
            pass

    def add(self, text):
        if not text:
            return
        self.words.append(text)
        self.save()
        self.render()

    def _to_clipboard(self):
        """2026-10-16 うにさん: the option (default on) to put the word on the clipboard."""
        try:
            return bool(self.app.settings.get('word_book_clipboard'))
        except AttributeError:
            return True

    def copy(self, text):
        if self._to_clipboard():
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(text)
            self.app.status.config(text='単語帳の文字をコピーしました')
        else:
            self.app.status.config(text='単語帳の文字を選びました（クリップボードには入れません）')
        self._pending_text = text
        for name in ('_focus_job', '_insert_job'):
            job = getattr(self, name, None)
            if job is not None:
                self.app.root.after_cancel(job)
                setattr(self, name, None)
        self._focus_job = self.app.root.after_idle(self._restore_previous)

    def _restore_previous(self):
        self._focus_job = None
        native = self._native
        if native is None:
            return
        target = native.previous
        if not native.restore_previous() or not target:
            return
        # 2026-10-14 うにさん: also put the word into the text box that had
        # the focus (the memo or another app's box). Insert only, no Enter.
        # Wait for the activation to settle before looking at the focus.
        text = self._pending_text
        self._insert_job = self.app.root.after(
            INSERT_DELAY_MS, lambda: self._insert_into(target, text))

    def _insert_into(self, target, text, tries=INSERT_TRIES):
        self._insert_job = None
        native = self._native
        if native is None or not text:
            return False
        hwnd, owner = target
        # Windows hands the foreground over asynchronously: for a moment
        # nothing (or still the word book) is in front. Wait for it, but
        # never when the user has gone to some third window.
        front = native.user.GetForegroundWindow()
        if front != hwnd and tries > 0 and (
                not front or front == getattr(native, 'hwnd', None)):
            self._insert_job = self.app.root.after(
                INSERT_DELAY_MS // 2, lambda: self._insert_into(target, text, tries - 1))
            return False
        if front != hwnd:
            return False
        if owner == os.getpid():
            done = self._insert_into_app(hwnd, text)
        else:
            lent = None
            if not self._to_clipboard():
                # Another app is reached only with Ctrl+V: lend the clipboard
                # for this paste and put its contents back afterwards.
                import clipboard_keep
                lent = clipboard_keep.lend(text)
                if lent is None:
                    return False
            done = native.paste(hwnd)
            if lent is not None:
                if done:
                    import clipboard_keep
                    self.app.root.after(clipboard_keep.RESTORE_DELAY_MS, lent.restore)
                else:
                    lent.restore()
            if done is None and tries > 0:
                self._insert_job = self.app.root.after(
                    INSERT_DELAY_MS // 2, lambda: self._insert_into(target, text, tries - 1))
                return False
        if done:
            self.app.status.config(text='単語帳の文字を入れました（コピーもしています）'
                                   if self._to_clipboard() else '単語帳の文字を入れました')
        return done

    def _insert_into_app(self, hwnd, text):
        """Insert into CorrectNote's own focused field with Tk's typing path."""
        if self._native.user.GetForegroundWindow() != hwnd:
            return False
        root = self.app.root
        top = None
        for widget in [root] + root.winfo_children():
            if not isinstance(widget, (tk.Tk, tk.Toplevel)) or widget is self.window:
                continue
            try:
                if self._native.user.GetAncestor(widget.winfo_id(), 2) == hwnd:
                    top = widget
                    break
            except tk.TclError:
                continue
        if top is None:
            return False
        try:
            field = top.focus_lastfor()
        except tk.TclError:
            return False
        # While the memo is converting, the word goes after the unconfirmed string (2026-10-22)
        insert = (getattr(self.app, '_insert_word_book_text', None)
                  or getattr(self.app, '_insert_ime_text', None))
        return bool(insert and field is not None and insert(text, field))

    def remove_menu(self, event, index):
        menu = tk.Menu(self.window, tearoff=False)
        menu.add_command(label='消す', command=lambda: self.remove(index))
        # 2026-10-15 うにさん「単語帳の登録した単語を右クリックしたメニューに、「ひとつ上と
        # 入れ替え」を追加し、クリックで上の項目と位置を入れ替える」
        menu.add_command(label='ひとつ上と入れ替え', command=lambda: self.move(index, index - 1),
                         state='normal' if index > 0 else 'disabled')
        self._menu = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return 'break'

    def move(self, index, to):
        """index の項目を to の位置へ移す（並び順は保存に残る）。動いたら True。"""
        words = self.words
        if not (0 <= index < len(words)) or not (0 <= to < len(words)) or index == to:
            return False
        words.insert(to, words.pop(index))
        self.save()
        try:
            top = self.canvas.yview()[0] if self.window is not None else None
        except (AttributeError, tk.TclError):
            top = None
        self.render()
        if top is not None:
            try:
                self.canvas.yview_moveto(top)
            except tk.TclError:
                pass
        return True

    # ---- 左ドラッグで並べ替え（2026-10-15 うにさん「左クリックのドラッグ操作でも位置を
    # 入れ替えられるようにする」）。押して ORDER_DRAG_PX 動かしたら並べ替えに入る。手前では
    # 今までどおりのクリック（コピー・入れる）。入る場所に線を出す。離した所へ移す。
    # Esc か一覧の外で離したら元のまま。
    ORDER_DRAG_PX = 6

    def _order_press(self, event, index):
        self._order = {'index': index, 'y': event.y_root, 'active': False, 'gap': None}

    def _order_gap(self, y_root):
        """指の高さに入る隙間の番号（0..項目数）。一覧の外なら None。"""
        rows = [b.master for b in getattr(self, 'buttons', [])]
        if not rows or self.window is None:
            return None
        try:
            canvas = self.canvas
            top = canvas.winfo_rooty()
            if not (top - 4 <= y_root <= top + canvas.winfo_height() + 4):
                return None
            gap = 0
            for row in rows:
                if y_root >= row.winfo_rooty() + row.winfo_height() / 2:
                    gap += 1
            return gap
        except tk.TclError:
            return None

    def _order_motion(self, event):
        state = getattr(self, '_order', None)
        if state is None:
            return None
        if not state['active']:
            if abs(event.y_root - state['y']) < self.ORDER_DRAG_PX:
                return None
            state['active'] = True
            try:
                # Esc で取りやめ（押している間はこの窓がキーを受ける）
                self.window.bind('<Escape>', self._order_cancel)
            except tk.TclError:
                pass
            try:
                button = self.buttons[state['index']]
                button.configure(relief='flat')
                button.configure(cursor='sb_v_double_arrow')
            except (IndexError, tk.TclError):
                pass
        if state.get('cancelled'):
            return 'break'
        gap = self._order_gap(event.y_root)
        state['gap'] = gap
        self._order_mark(gap)
        return 'break'

    def _order_mark(self, gap):
        """入る場所の線（gap が None なら消す）。"""
        line = getattr(self, '_order_line', None)
        if gap is None:
            if line is not None:
                line.place_forget()
            return
        try:
            if line is None or not line.winfo_exists():
                line = self._order_line = tk.Frame(self.rows, height=2, bg=self.colors()[2])
            rows = [b.master for b in self.buttons]
            if gap < len(rows):
                y = rows[gap].winfo_y()
            else:
                y = rows[-1].winfo_y() + rows[-1].winfo_height()
            line.place(x=0, y=max(0, y - 1), relwidth=1, height=2)
            line.lift()
        except (IndexError, tk.TclError):
            pass

    def _order_release(self, event):
        state = getattr(self, '_order', None)
        self._order = None
        if state is None or not state['active']:
            return None              # ただのクリック: 今までどおり
        self._order_mark(None)
        gap = None if state.get('cancelled') else self._order_gap(event.y_root)
        index = state['index']
        to = None if gap is None else (gap if gap <= index else gap - 1)
        if to is None or not self.move(index, to):
            self.render()            # Esc・一覧の外で離した: 元のまま（押した見た目も戻す）
        return 'break'               # 並べ替えに入ったときはコピーしない

    def _order_cancel(self, event=None):
        state = getattr(self, '_order', None)
        if state is None or not state['active']:
            return None
        state['cancelled'] = True
        self._order_mark(None)
        return 'break'

    def remove(self, index):
        if 0 <= index < len(self.words):
            del self.words[index]
            self.save()
            self.render()

    def close(self):
        if getattr(self.app, '_pick_mode', None) == 'wordbook':
            self.app._end_pick_mode(keep_equals=True)
        self.visible = False
        self.shutdown()
        if self.window is not None:
            self.window.destroy()
        self.window = None
        self.app.word_book_btn.config(relief='flat', fg=self.colors()[1])

    def shutdown(self):
        # Application shutdown retains visibility for the next launch.
        self._end_drag()
        for name in ('_focus_job', '_insert_job'):
            job = getattr(self, name, None)
            if job is not None:
                self.app.root.after_cancel(job)
                setattr(self, name, None)
        if self._native is not None:
            self._native.detach()
            self._native = None
        if self._save_job is not None:
            self.app.root.after_cancel(self._save_job)
            self._save_job = None
        self.save()
