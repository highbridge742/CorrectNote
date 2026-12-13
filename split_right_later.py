# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""分割の表示でタブを切り替えた時、右の補正欄は後から描く（2026-11-21 09:56Z うにさん「描く順は、右の補正欄は遅れて
よい。品詞ごとのフォントは遅らせない」）。

切り替えの中で補正欄を作り直す（_render_corrected）と、左のメモ欄が描かれて打てるようになるのは、右の作り直し・
行そろえが済んだ後だった（3,000行のタブで 360〜410ms）。切り替えの時だけ、右の作り直しを次の一瞬へ回す:
・左のメモ欄（字・品詞ごとのフォント・空白の印）は今まで通りその場で描く
・右は after(1) で作り直す。その時にキー・クリックが Windows の列で待っていれば、先に通して少し後に（最長 MAX_WAIT_S）
・右を待っている間の行そろえは測らない（右がまだ前のタブの字なので、測っても捨てるだけ）。右を作り直した時に
  いつもの道（_render_corrected → _paint_whitespace → _align_pane_rows）で1回そろえる＝済んだ後の形は前と同じ
・待っている間に、ほかの道（解析の答え・打鍵）で補正欄を作り直したら、その作り直しが右を描くので予約は取り消す
品詞ごとのフォントは、左はその場で・右は補正欄の字と同じ作り直しで付く（字だけが先に出ることは無い）。
・右を待つ間は、前のタブの字を見せない（10:34Z「待つ間は右を空に。色や背景はそのまま、行番号も空に」）: 補正欄と
  その行番号の上に、それぞれの地の色の無地の板を重ねる（字を消して組み直すより軽い）。作り直した時に外す。
  CN_SPLIT_RIGHT_BLANK=0 で板を重ねない（前のタブの字が一瞬見える）
CN_SPLIT_RIGHT_LATER=0 で前の形（切り替えの中で右も作り直す）
"""
import os
import sys
import time

MAX_WAIT_S = 1.0
RETRY_MS = 30
DRAW_LIMIT_MS = 600      # 左が描かれるのを待つのは長くてもこれだけ（手の空く間が来ない時）


def on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_SPLIT_RIGHT_LATER') != '0'


def input_waiting():
    """キー・マウスのボタンの知らせが Windows の列で待っているか（Tk がまだ取り出していない分）。"""
    if sys.platform != 'win32':
        return False
    try:
        import ctypes
        QS_KEY, QS_MOUSEBUTTON = 0x0001, 0x0004
        return bool((int(ctypes.windll.user32.GetQueueStatus(QS_KEY | QS_MOUSEBUTTON)) >> 16) & (QS_KEY | QS_MOUSEBUTTON))
    except Exception:
        return False


def after_draw_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_RIGHT_AFTER_DRAW') != '0'


def _schedule(app):
    """右の作り直しを予約する。左の画面の描き直しは Tk の手の空いた時（idle）に済むので、その後に回す（2026-12-03・
    CN_RIGHT_AFTER_DRAW=0 で前の形）。前は after(1) だけで、切り替えの呼び出しが終わった時にはもう時刻が来ていて、
    Tk は idle より先に時刻の来た予約を通すので、左が画面に出るのは右を作り直した後だった（写しの中央値 388ms → 274ms）。
    予約は app._right_later_job（取り消しは cancel）、待ちすぎの上限は app._right_later_limit。"""
    root = app.root
    if not after_draw_on():
        return root.after(1, lambda: _run(app))

    def later():
        _drop_limit(app)
        app._right_later_job = root.after(1, lambda: _run(app))

    def limit():
        app._right_later_limit = None
        if pending(app):
            job = app._right_later_job
            try:
                root.after_cancel(job)
            except Exception:
                pass
            _run(app)
    app._right_later_limit = root.after(DRAW_LIMIT_MS, limit)
    return root.after_idle(later)


def _drop_limit(app):
    job = getattr(app, '_right_later_limit', None)
    app._right_later_limit = None
    if job is not None:
        try:
            app.root.after_cancel(job)
        except Exception:
            pass


def arm(app):
    """タブの切り替えの中で呼ぶ: この後の1回の補正欄の作り直しを後へ回す。"""
    try:
        if on() and not app._layout_is_unified():
            app._right_later_arm = True
    except Exception:
        pass


def disarm(app):
    app._right_later_arm = False


def blank_on(environ=None):
    """分割の表示でタブを切り替えた時、右の補正欄を描き直すまで地の色の板で隠すか（前のタブの字を一瞬見せない・CN_SPLIT_RIGHT_BLANK=0 で前の形）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_SPLIT_RIGHT_BLANK') != '0'


def _covers(app):
    got = getattr(app, '_right_later_covers', None)
    if got is not None:
        return got
    got = []
    import tkinter as tk
    for name in ('result_view', 'result_gutter'):
        w = getattr(app, name, None)
        if w is None:
            continue
        try:
            got.append((w, tk.Frame(w.master, bd=0, highlightthickness=0, takefocus=0)))
        except Exception:
            pass
    app._right_later_covers = got
    return got


def early_on(environ=None):
    """板・画を、左の本文を入れ替える前に置いて描き終えるか（2026-12-08 うにさん「オンにしても、補正欄が空欄になってから、
    タブ移動前の文字がまず出る」）。前は左を入れ替えた後（_render_corrected の頭）で板・画を place していたが、place が窓に
    出るのは Tk の手の空いた時の、左の描き直しの後だった。写しの記録（本物の session の写し）: 切り替えから板が出るまで
    50〜140ms、その間の右は前のタブの字のまま（左は新しいタブ）。今は左を入れ替える前に置いて update_idletasks で描き終え、
    そのまま左を入れ替える。CN_RIGHT_COVER_EARLY=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_RIGHT_COVER_EARLY') != '0'


def leave(app, index):
    """_switch_tab の中、今のタブを控えた後（_capture_session の後）・左を入れ替える前に呼ぶ。板を右の上に置いて（絵の
    あるテーマでは欄の窓を透明にして）、この場で描き終える（early_on）。
    離れるタブの補正欄の画を取って戻った時に見せる試し（CN_RIGHT_SHOT・パレット「タブ移動で補正欄の画を見せる（試し）」）
    は外した（2026-12-08 うにさんがカードで「外す」: 裏に絵のあるテーマでは撮れるのが欄の字だけで後ろの絵が写らず、
    効かなかった）。控え main_before\split_right_later.py.before_drop_rightshot_20261208・widget_shot は tools_local\_unused へ。"""
    app._right_later_early = False
    try:
        if not (early_on() and on() and blank_on()) or app._layout_is_unified():
            return
        tab = app.session.tabs[index]
    except Exception:
        return
    cover(app)
    app._right_later_early = True
    try:
        app.root.update_idletasks()     # 板を窓に出して描く（左はまだ前のタブ: 右だけ先に隠れる）
    except Exception:
        pass


def after_load(app):
    """_switch_tab の左の入れ替えの後: 早めに置いた板を、右の作り直しが後へ回らなかった時は外す（取り残さない）。"""
    early = getattr(app, '_right_later_early', False)
    app._right_later_early = False
    if early and not pending(app):
        uncover(app)


def paper_on(environ=None):
    """絵のあるテーマ（appearance.Paper）で、補正欄を隠す間は欄の窓そのものを透明にするか（2026-12-08 うにさん「オフの時は
    こうです。タブ移動前の文字が見える」「オンにするとこうです。重なった文字は…」・画像）。絵のあるテーマの補正欄は、
    地の色を透かす窓（WS_EX_LAYERED・paper_window.show_through）で、すぐ後ろの絵の Canvas は兄弟の上にも描く
    （WS_CLIPSIBLINGS を外す）。そのため上に置いた板・画は欄の字を隠せず、前のタブの字が見え、画とも重なって2重に見えた。
    今は隠す間だけ欄の窓の不透明度を 0 にして（後ろの絵が見える）、外す時は作り直した字を描き終えてから戻す。
    （画の試しはこれが理由で外した・leave の説明）。CN_RIGHT_COVER_PAPER=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_RIGHT_COVER_PAPER') != '0'


_LWA_COLORKEY, _LWA_ALPHA, _WS_EX_LAYERED, _GWL_EXSTYLE = 1, 2, 0x00080000, -20
PAPER_BACK_LIMIT_MS = 2000


def _user32():
    import sys
    if sys.platform != 'win32':
        return None
    import ctypes
    from ctypes import wintypes as wt
    u = ctypes.WinDLL('user32', use_last_error=True)
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.GetWindowLongPtrW.argtypes = (wt.HWND, ctypes.c_int)
    u.GetLayeredWindowAttributes.restype = wt.BOOL
    u.GetLayeredWindowAttributes.argtypes = (wt.HWND, ctypes.POINTER(wt.COLORREF), ctypes.POINTER(ctypes.c_ubyte),
                                             ctypes.POINTER(wt.DWORD))
    u.SetLayeredWindowAttributes.restype = wt.BOOL
    u.SetLayeredWindowAttributes.argtypes = (wt.HWND, wt.COLORREF, ctypes.c_ubyte, wt.DWORD)
    return u


def layered(widget):
    """その欄の窓が地の色を透かす形（絵のあるテーマ）か。透かしの設定 (key, alpha, flags) を返す。違えば None。"""
    try:
        u = _user32()
        if u is None:
            return None
        hwnd = int(widget.winfo_id())
        if not u.GetWindowLongPtrW(hwnd, _GWL_EXSTYLE) & _WS_EX_LAYERED:
            return None
        import ctypes
        from ctypes import wintypes as wt
        key, alpha, flags = wt.COLORREF(), ctypes.c_ubyte(), wt.DWORD()
        if not u.GetLayeredWindowAttributes(hwnd, ctypes.byref(key), ctypes.byref(alpha), ctypes.byref(flags)):
            return None
        return int(key.value), int(alpha.value), int(flags.value)
    except Exception:
        return None


def _hide_paper(app):
    """絵のあるテーマの補正欄を、窓ごと透明にする（後ろの絵が見える）。もう透明にしてあれば何もしない。"""
    app._right_later_paper_gen = getattr(app, '_right_later_paper_gen', 0) + 1      # 待っている戻しを無効に
    if getattr(app, '_right_later_paper', None) is not None or not paper_on():
        return
    view = getattr(app, 'result_view', None)
    got = None if view is None else layered(view)
    if got is None:
        return
    key, alpha, flags = got
    try:
        if _user32().SetLayeredWindowAttributes(int(view.winfo_id()), key, 0, flags | _LWA_ALPHA):
            app._right_later_paper = (int(view.winfo_id()), key, alpha, flags)
    except Exception:
        pass


def _show_paper(app):
    """透明にした補正欄を戻す。作り直した字を Tk が描き終えた後（手の空いた時）に戻す（先に戻すと、窓に残った前のタブの
    字が一瞬見える）。"""
    saved = getattr(app, '_right_later_paper', None)
    if saved is None:
        return
    gen = getattr(app, '_right_later_paper_gen', 0)

    def back():
        if getattr(app, '_right_later_paper_gen', 0) != gen or getattr(app, '_right_later_paper', None) is not saved:
            return          # また隠した（続けてタブを替えた）
        try:
            app.root.update_idletasks()     # 作り直した字を描き終える
        except Exception:
            pass
        if getattr(app, '_right_later_paper_gen', 0) != gen:
            return
        restore_paper(app)
    def surely():           # 手の空く時が来ないままでも、欄を透明のままにしない
        if getattr(app, '_right_later_paper_gen', 0) == gen and getattr(app, '_right_later_paper', None) is saved:
            restore_paper(app)
    try:
        app.root.after_idle(back)
        app.root.after(PAPER_BACK_LIMIT_MS, surely)
    except Exception:
        restore_paper(app)


def restore_paper(app):
    """補正欄の透かしの設定を、隠す前に戻す（すぐに）。"""
    saved = getattr(app, '_right_later_paper', None)
    app._right_later_paper = None
    if saved is None:
        return
    hwnd, key, alpha, flags = saved
    try:
        view = getattr(app, 'result_view', None)
        now = None if view is None or int(view.winfo_id()) != hwnd else layered(view)
        if now is None or not (now[2] & _LWA_ALPHA and now[1] == 0):
            return          # その間にテーマが替わって透かしが設定し直された（そちらが正しい）
        _user32().SetLayeredWindowAttributes(hwnd, now[0], alpha, flags)
    except Exception:
        pass


def cover(app):
    if not blank_on():
        return
    _hide_paper(app)        # 絵のあるテーマ: 欄の窓そのものを透明に（上に置いた板では字が隠れない）
    for w, board in _covers(app):
        try:
            board.configure(bg=str(w.cget('bg')))
            board.place(in_=w, x=0, y=0, relwidth=1, relheight=1)
            board.lift(w)
        except Exception:
            pass
    app._right_later_showing = 'board'


def uncover(app):
    app._right_later_showing = None
    _show_paper(app)
    for _w, board in getattr(app, '_right_later_covers', None) or ():
        try:
            board.place_forget()
        except Exception:
            pass


def pending(app):
    return getattr(app, '_right_later_job', None) is not None


def take(app):
    """_render_corrected の頭で呼ぶ。今は描かずに後へ回すなら True。後へ回していた分を別の作り直しが追い越す時は、
    予約を取り消して False（その作り直しが右を描く）。"""
    if getattr(app, '_right_later_arm', False):
        app._right_later_arm = False
        if not pending(app):
            app._right_later_since = time.monotonic()
            try:
                app._right_later_job = _schedule(app)
            except Exception:
                app._right_later_job = None
                return False
            if not getattr(app, '_right_later_early', False):
                cover(app)          # 早めに置いていない時（CN_RIGHT_COVER_EARLY=0 など）
        app._right_later_early = False
        return True
    cancel(app)
    return False


def cancel(app):
    job = getattr(app, '_right_later_job', None)
    app._right_later_job = None
    _drop_limit(app)
    if job is not None:
        try:
            app.root.after_cancel(job)
        except Exception:
            pass
        uncover(app)        # これから作り直す（呼んだ側がこのまま右を描く）


def _run(app):
    app._right_later_job = None
    if getattr(app, '_closing', False):
        return
    since = getattr(app, '_right_later_since', None) or time.monotonic()
    if input_waiting() and time.monotonic() - since < MAX_WAIT_S:
        try:                    # 打った字・押したボタンを先に通す
            app._right_later_job = app.root.after(RETRY_MS, lambda: _run(app))
            return
        except Exception:
            app._right_later_job = None
    # 補正欄の品詞のフォントも、描いて表示の位置を合わせてから見えている行に1回だけ塗る（左と同じ・CN_TAB_PAINT_AFTER_VIEW。
    # 前は字を入れた所で1行目あたりを塗り、位置を合わせた所でまた塗っていた）
    import os
    hold = (getattr(getattr(app, 'result_view', None), '_correctnote_boundary_colors', None)
            if os.environ.get('CN_TAB_PAINT_AFTER_VIEW') != '0' else None)
    if hold is not None:
        hold.hold_visible = time.monotonic() + 1.0
    try:
        app._render_corrected()
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        if hold is not None:
            hold.hold_visible = 0.0
            if os.environ.get('CN_RIGHT_PAINT_AFTER_SYNC') != '0':
                # 補正欄の表示の位置を、メモ欄の今の位置へ先に合わせてから塗る（2026-11-23: 描いた直後の補正欄はまだ1行目に
                # いて、ここで1行目あたりの行を塗ってから位置を合わせていた・tests_tab_paint_after_view の right_far_above）。
                # CN_RIGHT_PAINT_AFTER_SYNC=0 で前の形
                try:
                    if not app._layout_is_unified():
                        app._sync_partner_to_line(app.editor, app.result_view)
                except Exception:
                    pass
            try:
                hold._paint_visible_now()
            except Exception:
                pass
        uncover(app)
