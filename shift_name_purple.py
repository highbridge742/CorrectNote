# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""IME が辞書に無い語・固有名詞（人名・地名など）にした所（キツプ・南都田・松田・手島つた）の読みの大きい字
（つ・や・ゆ・よ・あいうえお）を、同じキーの小書き（Shift の押し忘れ）にした読みが、行全体ではっきり軽く読めるなら紫にする。
書き換えはしない。

なぜ
----
かな入力で小書きの字は同じキーの Shift。Shift を押し忘れると、きっぷ → きつぷ・まった → まつた になり、IME はその読みを
辞書に無い片仮名の語や人名・地名の漢字（キツプ・松田・南都田）にする。打った読みは語として切れないが、IME が置いた表記は
ふつうの語に見えるので、補正も紫も出なかった（2026-12-10 かな入力の誤字(2) の束: 本物の IME で変換した Shift の押し忘れ
37 行のうち 16 行が何も出ない）。迷ったら紫（うにの決まり）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（かな入力の行だけ）。
1. 答えの行を解析し、名詞で固有名詞か辞書に無い語（読みの無い語）を候補にする。敬称の前の名前（correction_entry._name_spans）・
   既に紫か直した所に重なる語は見ない。
2. 行の読みは、語ごとに IME の打った読みの記録（kanji_guess.ime_readings_for）があればそれ、無ければ解析の読み。
3. 候補の語の読みの大きい字1字を小書きにした行の読みを格子（reading_lattice.best）で測り、元の読みより GAIN（3300）以上
   軽ければ、その語に紫を付ける。
2026-12-10 正しい文の束 11,759 行（記録の無い行は解析の読み）で 3300 以上は0行（一番大きいのは 3095 の
「にゆうりよくみす」と打ち違いの例を書いた行）。切り替え: CN_SHIFT_NAME_PURPLE=0 で前のまま。特定の語や文字列には合わせない。
"""
import functools
import os

GAIN = 3300
_orig = {}
_KT = {c: c - 0x60 for c in range(0x30A1, 0x30F7)}
_SMALL = dict(zip('つやゆよあいうえお', 'っゃゅょぁぃぅぇぉ'))
_WHY = '小さい字（っ・ゃ など）の Shift の押し忘れかもしれません'


def _hira_only(text):
    return all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in text)


def _cost(text, memo):
    if text not in memo:
        import reading_lattice as lat
        r = lat.best(text)
        memo[text] = None if r is None or not r.words else r.cost
    return memo[text]


def _token_reading(tok):
    rd = (tok.reading if tok.has_reading else tok.surface).translate(_KT)
    if not _hira_only(tok.surface):
        try:
            from kanji_guess import ime_readings_for
            for r in ime_readings_for(tok.surface) or ():
                r = (r or '').translate(_KT)
                if r and _hira_only(r):
                    return r
        except Exception:
            pass
    return rd


def spots(text, skip=()):
    """[(始め, 終わり)] 紫にする語の所"""
    from morphology import tokenize
    toks = list(tokenize(text))
    pos, at = [], 0
    for t in toks:
        pos.append((at, at + len(t.surface)))
        at += len(t.surface)
    if at != len(text):
        return []
    cand = [k for k, t in enumerate(toks)
            if t.pos == '名詞' and (str(t.pos_sub or '').startswith('固有名詞') or not t.has_reading)
            and any(c in _SMALL for c in _token_reading(t))
            and not any(pos[k][0] < y and x < pos[k][1] for x, y in skip)]
    if not cand:
        return []
    try:
        import correction_entry as ce
        names = ce._name_spans(text)
    except Exception:
        names = []
    cand = [k for k in cand if not any(pos[k][0] < y and x < pos[k][1] for x, y in names)]
    if not cand:
        return []
    reads = [_token_reading(t) for t in toks]
    rd = ''.join(reads)
    memo = {}
    c0 = _cost(rd, memo)
    if c0 is None:
        return []
    out = []
    for k in cand:
        p0 = sum(len(r) for r in reads[:k])
        for j, ch in enumerate(reads[k]):
            p = p0 + j
            if ch not in _SMALL or p == 0:
                continue
            ct = _cost(rd[:p] + _SMALL[ch] + rd[p + 1:], memo)
            if ct is not None and c0 - ct >= GAIN:
                out.append(pos[k])
                break
    return out


def guard(line, result):
    if os.environ.get('CN_SHIFT_NAME_PURPLE') == '0' or not isinstance(result, dict):
        return result
    out = result.get('corrected') or line
    try:
        skip = [tuple(x[:2]) for x in (result.get('odd_spans') or ())] + [tuple(x[:2]) for x in (result.get('spans') or ())]
        got = spots(out, skip)
    except Exception:
        return result
    if not got:
        return result
    back = dict(result)
    back['odd_spans'] = sorted(set([tuple(x) for x in (result.get('odd_spans') or ())] + got))
    back['odd_reasons'] = list(result.get('odd_reasons') or ()) + [(s, e, _WHY) for s, e in got]
    return back


def correct_line(line, store, *a, **k):
    r = _orig['correct_line'](line, store, *a, **k)
    if os.environ.get('CN_SHIFT_NAME_PURPLE') == '0' or not isinstance(line, str):
        return r
    im = k.get('input_method', a[2] if len(a) > 2 else 'kana')
    if im != 'kana':
        return r
    return guard(line, r)


def install():
    if _orig or os.environ.get('CN_SHIFT_NAME_PURPLE') == '0':
        return bool(_orig)
    import correction_entry
    _orig['correct_line'] = correction_entry.correct_line
    functools.update_wrapper(correct_line, _orig['correct_line'])
    correction_entry.correct_line = correct_line
    return True


def uninstall():
    if not _orig:
        return
    import correction_entry
    correction_entry.correct_line = _orig.pop('correct_line')
