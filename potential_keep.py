# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""
辞書に無い可能動詞（嗅げる・叩ける など）の形を、打ち違いとして書き換えない（2026-11-25 補正担当、正しい文2000行の
壊した行: においが嗅げなかった → 外科なかった）。

辞書は 嗅げ を 嗅ぐ の仮定形と読む。五段の動詞の仮定形のすぐ後ろは ば だけなので、仮定形のすぐ後ろに ない・ます・
た・ぬ・て・で が続く並びは、仮定形でなく可能動詞（え段の字＋る の下一段）の形。書き換えの所がみなその動詞の上なら
元の行に戻し、その所の紫も外す。答えが元の行のままで、紫がその動詞と後ろの語の上だけなら、その紫も外す。
動詞の連用形のすぐ後ろの接尾の漢字1語（食べ｜方）も同じに扱う（方 → ポア にしていた。CN_POTENTIAL_KEEP_SUFFIX=0 で外す）。
切り替え: CN_POTENTIAL_KEEP=0 で前のまま。
"""
import difflib
import functools
import os

_orig = {}
_NEXT_AUX = ('ない', 'ます', 'た', 'ぬ', 'ん')
_NEXT_PART = ('て', 'で', 'ても', 'たり')


def _on():
    return os.environ.get('CN_POTENTIAL_KEEP') != '0'


def spans(line):
    """[(動詞の始まり, 動詞の終わり, 後ろの語の終わり)]"""
    from morphology import tokenize
    toks = list(tokenize(line))
    out = []
    for i, t in enumerate(toks[:-1]):
        n = toks[i + 1]
        if t.pos != '動詞' or getattr(t, 'infl_form', '') != '仮定形' or not t.surface or t.end != n.start:
            continue
        if not ('一' <= t.surface[0] <= '鿿'):
            continue
        if not ((n.pos == '助動詞' and n.base_form in _NEXT_AUX) or (n.pos == '助詞' and n.surface in _NEXT_PART)):
            continue
        out.append((t.start, t.end, n.end))
    if os.environ.get('CN_POTENTIAL_KEEP_SUFFIX') != '0':
        # 動詞の連用形＋接尾の漢字1語（食べ｜方）: 普通の語の作り。打った漢字を片仮名の別の語（ポア）に替えない
        for i, t in enumerate(toks[1:], 1):
            p = toks[i - 1]
            if (t.pos == '名詞' and str(t.pos_sub or '').startswith('接尾') and t.surface
                    and all('一' <= c <= '鿿' for c in t.surface) and p.pos == '動詞'
                    and getattr(p, 'infl_form', '') == '連用形' and p.end == t.start):
                out.append((t.start, t.end, t.end))
    return out


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    try:
        sp = spans(line)
    except Exception:
        return result
    if not sp:
        return result
    inside = lambda a, b: any(s <= a and b <= e and a < v for s, v, e in sp)
    done = result.get('corrected') or line
    if done != line:
        ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not ops or not all(any(s <= o[1] and o[2] <= v and o[1] < v for s, v, _e in sp) for o in ops):
            return result
        out = dict(result)
        out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': []})
        odd = [x for x in result.get('odd_spans') or () if not any(x[0] < e and s < x[1] for s, _v, e in sp)]
        out['odd_spans'] = odd
        out['odd_reasons'] = [r for r in result.get('odd_reasons') or ()
                              if not any(r[0] < e and s < r[1] for s, _v, e in sp)]
        out.pop('unsure_spans', None)
        return out
    odd = list(result.get('odd_spans') or ())
    if not odd:
        return result
    left = [x for x in odd if not any(s <= x[0] and x[1] <= e for s, _v, e in sp)]
    if len(left) == len(odd):
        return result
    out = dict(result)
    out['odd_spans'] = left
    out['odd_reasons'] = [r for r in result.get('odd_reasons') or ()
                          if not any(s <= r[0] and r[1] <= e for s, _v, e in sp)]
    return out


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        return keep(line, result)
    except Exception:
        return result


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
