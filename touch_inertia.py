# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""タッチの1本指のなぞりの後の惰性（2026-11-30 05:53Z うにさん「タッチスクリーン1本指でスクロールできたが、指を離した瞬間に
スクロールが止まる。慣性でしばらく続ける」・CN_TOUCH_INERTIA）。

なぞりは窓の手続き（paper_window・Tk を呼ばない）がホイールの知らせに変えて本文の欄へ送っている。本体の側は、指でなぞっている
ホイールを受けたら（on_wheel）、指が離れるのを短い間合いで見に行き（after）、離れたら離す直前の約100ms の指の動きから速さを
求め、app._scroll_inertia.fling でその速さから少しずつ遅くして止める（右ドラッグの惰性と同じ道＝本文の欄・補正欄・行番号が
一緒に動く・裏の絵はそのまま）。新しいタッチ・キー・クリック・ホイール・上下の端で止まるのは ScrollInertia の止め方のまま。
試験: tests_touch_inertia_20261130"""
import os

WINDOW_S = 0.10          # 離す直前のこの間の動きから速さを求める
STALE_S = 0.07           # 最後の動きから離すまでがこれより長い（指が止まっていた）なら続けない
MIN_SPEED = 120.0        # 指の速さ（px/秒）がこれより遅ければ続けない
POLL_MS = 30
PAN_PX_PER_LINE = 24     # paper_window.PAN_WHEEL_PX: 指のこの画素で1行


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TOUCH_INERTIA') != '0'


def finger_velocity(samples, released_at):
    """指の縦の速さ（px/秒・下へ正）か None（続けない）。samples は [(時刻, 縦の動き px), ...]。"""
    recent = [(t, d) for t, d in samples or () if released_at - t <= WINDOW_S]
    if len(recent) < 2 or released_at - recent[-1][0] > STALE_S:
        return None
    elapsed = recent[-1][0] - recent[0][0]
    if elapsed <= 0.008:
        return None
    # 最初の動きは、その前の間合いが分からないので数えない（ScrollInertia.release_drag と同じ）
    velocity = sum(d for _t, d in recent[1:]) / elapsed
    if abs(velocity) < MIN_SPEED:
        return None
    return velocity


def release(app, released):
    """指を離した: 速さがあれば惰性を始める。始めたら True。"""
    if not enabled() or not released:
        return False
    at, samples = released
    v = finger_velocity(samples, at)
    if v is None:
        return False
    inertia = getattr(app, '_scroll_inertia', None)
    if inertia is None:
        return False
    try:
        line = float(app._get_line_height()) or float(PAN_PX_PER_LINE)
    except Exception:
        line = float(PAN_PX_PER_LINE)
    # 指を上へ（速さが負）＝本文は下へ送る（正の画素）。指の PAN_PX_PER_LINE 画素で1行（ホイールに変える時と同じ割合）
    inertia.fling(-v * line / PAN_PX_PER_LINE)
    return True


def on_wheel(app, widget):
    """ホイールを受けた: 指でなぞっているホイールなら、指が離れるのを見に行く（1つの見張りだけ）。"""
    if not enabled() or widget is None or getattr(app, '_touch_release_job', None) is not None:
        return
    try:
        import paper_window
        hwnd = int(widget.winfo_id())
        if not paper_window.touch_active(hwnd):
            return
    except Exception:
        return

    def check():
        app._touch_release_job = None
        if getattr(app, '_closing', False):
            return
        try:
            if paper_window.touch_active(hwnd):
                app._touch_release_job = app.root.after(POLL_MS, check)
                return
            release(app, paper_window.take_release(hwnd))
        except Exception:
            pass
    try:
        app._touch_release_job = app.root.after(POLL_MS, check)
    except Exception:
        app._touch_release_job = None
