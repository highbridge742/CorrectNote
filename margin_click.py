# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""行の右の余白（字から離れた所）での右クリックでは、候補（再変換）を開かない（2026-11-26 06:50Z うにさん「行の右の
余白で長押しすると、離れた左の単語が選択される。それはよいが、そこから右クリックすると再変換が始まる。離れたクリックで
再変換しない。」）。

右クリックの位置が、その表示の行の最後の字の右端より、その字の幅の半分を超えて右にある時を「余白」とする（字の上や、
字のすぐ右なら今まで通り）。空の行も余白。メモ欄（分割・統合）・補正欄の右クリックの道で、候補を開く前に聞く。
今の右クリックの道で余白の時にしていたのは候補（選択の範囲・ポインタの下の語の再変換）を開くことだけなので、
余白では何もしない（開いている一覧は今まで通り閉じる・選択はそのまま残す）。CN_RIGHT_MARGIN_NO_REINPUT=0 で前の形。
"""
import os


def on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_RIGHT_MARGIN_NO_REINPUT') != '0'


def in_right_margin(widget, x, y, environ=None):
    """(x, y)（欄の中の位置）が、その行の字から離れた右の余白か。分からない時は False（今まで通り）。"""
    if not on(environ):
        return False
    try:
        idx = widget.index('@%d,%d' % (int(x), int(y)))
        row = int(str(idx).split('.')[0])
        if widget.compare(idx, '==', '%d.end' % row):
            if widget.compare(idx, '==', '%d.0' % row):
                return True                      # 空の行
            last = widget.index('%s -1c' % idx)
        else:
            last = idx
        bb = widget.bbox(last)
        if not bb:
            return False
        return int(x) > bb[0] + bb[2] + bb[2] / 2.0
    except Exception:
        return False
