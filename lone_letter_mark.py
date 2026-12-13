# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""ローマ字入力で、かな・漢字に挟まれて残った英小文字1字（他b等・スマホのg面・隣のｌ席）に紫を付ける
（2026-12-10 ローマ字の誤字担当。うに 12-09「手分けして進めて」のローマ字入力の誤字の受け持ち）。

なぜ
----
ローマ字入力で母音の1打が抜ける（gamen を gmen）と、子音の英字1字が IME の変換の中に残る（g面）。
前は、英字1字のすぐ後ろが漢字だと入口が「英字＋漢字の語」と読んで紫も付けず、見逃していた
（ローマ字のサンプル1410件の見逃しのうち、英字の残る行が11件）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
ローマ字入力の行だけ。答えに残った英小文字1字（半角・全角。前後が英字・数字でない）で、
  - 左が平仮名か漢字（または行の頭）、右が平仮名か漢字（または行の終わり。ただし両方が端は見ない）
  - n でない（n は ん の打ち方の残りや、数の代わりの n個め で、打ち残しの跡にならない）
  - その字に紫も直しも掛かっていない
の所に紫を足す（理由の文つき）。書き換えはしない（間違った書き換えは紫より悪い）。
片仮名に接する英字（ｘギフトｘ国産・dポイント）、数字の後（100gあたり）、記号に挟まれた英字（「h」・a/b）、
大文字（A社）は、語の一部・区切りとして書く形なので見ない。数の代わりの英字＋助数詞（k番目）は var_count.spots と
同じ見方で除く。ほかの段に紫を外されないよう、STAGES では literal_guard のすぐ内側に置く。
切り替え: CN_LONE_LETTER_MARK=0 で前のまま。
"""
import functools
import os

_orig = {}
REASON = 'かな・漢字に挟まれた英字1字（ローマ字の打ち残しの跡）'


def _on():
    return os.environ.get('CN_LONE_LETTER_MARK') != '0'


def _small(c):
    return ('a' <= c <= 'z') or ('ａ' <= c <= 'ｚ')


def _latin(c):
    return _small(c) or ('A' <= c <= 'Z') or ('Ａ' <= c <= 'Ｚ')


def _digit(c):
    return '0' <= c <= '9' or '０' <= c <= '９'


def _japanese(c):
    return ('ぁ' <= c <= 'ゖ') or ('一' <= c <= '鿿') or c == '々'


def spots(text):
    """紫を足す英字1字の位置の並び。"""
    out = []
    if not isinstance(text, str):
        return out
    for i, c in enumerate(text):
        if not _small(c) or c in 'nｎ':
            continue
        left = text[i - 1] if i > 0 else ''
        right = text[i + 1] if i + 1 < len(text) else ''
        if (left and (_latin(left) or _digit(left))) or (right and (_latin(right) or _digit(right))):
            continue
        if not left and not right:
            continue
        if (left and not _japanese(left)) or (right and not _japanese(right)):
            continue
        out.append(i)
    return out


def _add(line, result):
    if not isinstance(result, dict):
        return result
    got = result.get('corrected')
    got = got if isinstance(got, str) else line
    if got != line:
        # 書き換えた行は、どの字がどこへ移ったかを数えずに済むよう見ない（英字の残る直しは後の段の持ち場）
        return result
    at = spots(line)
    if at:
        try:
            import var_count
            counts = set(var_count.spots(line)) if var_count._on() else set()
        except Exception:
            counts = set()
        at = [i for i in at if i not in counts]
        try:
            import correction_entry as ce
            # 行の別の所にも1字で立つ英字（順位k・kの整数値）は式の変数（入口の _mark_stray_latin と同じ見方）
            at = [i for i in at if not ce._variable_latin(line, i, i + 1)]
        except Exception:
            pass
    if not at:
        return result
    odd = [tuple(x[:2]) for x in (result.get('odd_spans') or ())]
    new = [(i, i + 1) for i in at if not any(a <= i < b for a, b in odd)]
    if not new:
        return result
    out = dict(result)
    out['odd_spans'] = list(result.get('odd_spans') or ()) + new
    out['odd_reasons'] = list(result.get('odd_reasons') or ()) + [(a, b, REASON) for a, b in new]
    return out


def correct_line(line, *args, **kwargs):
    r = _orig['correct_line'](line, *args, **kwargs)
    if not _on():
        return r
    im = kwargs.get('input_method', args[3] if len(args) > 3 else 'kana')
    if im != 'romaji':
        return r
    try:
        return _add(line, r)
    except Exception:
        return r


def install():
    import correction_entry as ce
    if 'correct_line' in _orig:
        return
    _orig['correct_line'] = ce.correct_line
    functools.update_wrapper(correct_line, ce.correct_line)
    ce.correct_line = correct_line


def uninstall():
    import correction_entry as ce
    fn = _orig.pop('correct_line', None)
    if fn is not None and ce.correct_line is correct_line:
        ce.correct_line = fn
    correct_line.__dict__.pop('__wrapped__', None)
