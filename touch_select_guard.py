# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""タッチの1本指で上下になぞった時は、範囲選択を始めない・広げない（2026-11-26 06:46Z うにさん「タッチモニター1本指で、
スクロールはしたが、同時に範囲選択してしまう。上下動かすときは選択はしない。」）。

11-16・11-24 の作り（paper_window の窓の手続き）は、指から来たマウスの動き（WM_MOUSEMOVE）を Tk へ渡さずホイールにする。
ところが Tk は Windows で、窓の手続きを通らずに自分でも指先（カーソル）の位置を見に行き（ポインタの見回り）、左ボタンが
押されたままの動きとして <B1-Motion> を作る。それを Text の既定の束縛（tk::TextSelectTo）が受けて、押した所からの選択に
なっていた。窓の手続きでは止められないので、Tk の束縛の側で止める:
・Text の既定の束縛（クラス 'Text'）の前に、この見張りの束縛の印（TAG）を差し込む
・押しが指から来た時（paper_window.press_is_touch）、押した所から MOVE_PX 動いた所で向きを決める。縦の動きが横より
  大きければ、その指の間は <B1-Motion>・<B1-Leave>（選択を広げる・端での自動スクロールの選択）を既定の束縛へ渡さない。
  向きが決まるまでの小さな動きも渡さない
・横に動かした時は今まで通り（既定の束縛へ渡す＝押した所からの選択になる）
・マウスの押し・ドラッグ、指のタップ（動かさずに離す＝カーソルを置く）・ダブルタップは今まで通り
・スクロールは今まで通り（窓の手続きがホイールにする）
CN_TOUCH_SCROLL_NO_SELECT=0 で前の形（差し込まない）。
"""
import os

TAG = 'CnTouchSelectGuard'
MOVE_PX = 6
_state = {}


def on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TOUCH_SCROLL_NO_SELECT') != '0'


def _is_touch(widget):
    try:
        import paper_window
        return paper_window.press_is_touch(widget)
    except Exception:
        return False


def _press(event):
    _state[str(event.widget)] = dict(x=event.x_root, y=event.y_root, touch=_is_touch(event.widget), mode=None)


def _motion(event):
    s = _state.get(str(event.widget))
    if not s or not s['touch']:
        return None
    if s['mode'] is None:
        dx, dy = abs(event.x_root - s['x']), abs(event.y_root - s['y'])
        if max(dx, dy) < MOVE_PX:
            return 'break'                       # 向きが決まるまでの小さな動きは選択にしない
        s['mode'] = 'v' if dy >= dx else 'h'
    return 'break' if s['mode'] == 'v' else None


def _leave(event):
    s = _state.get(str(event.widget))
    if s and s['touch'] and s['mode'] != 'h':
        return 'break'                           # 端での自動スクロールの選択（tk::TextAutoScan）も始めない
    return None


def _release(event):
    _state.pop(str(event.widget), None)


def install(widget):
    """widget（Tk の Text）の既定の束縛の前に見張りを差し込む。差し込んだら True。"""
    if not on():
        return False
    try:
        tags = list(widget.bindtags())
        if TAG in tags:
            return True
        at = tags.index('Text') if 'Text' in tags else 1
        tags.insert(at, TAG)
        widget.bindtags(tuple(tags))
        widget.bind_class(TAG, '<ButtonPress-1>', _press)
        widget.bind_class(TAG, '<B1-Motion>', _motion)
        widget.bind_class(TAG, '<B1-Leave>', _leave)
        widget.bind_class(TAG, '<ButtonRelease-1>', _release)
        return True
    except Exception:
        return False
