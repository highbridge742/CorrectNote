# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""相手の無い開き括弧の後ろに、同じキーの英数の記号（」の所の } や ]）が在れば、閉じ括弧に直す
（2026-11-25 補正担当、うに タイピング検査: 英字を打った後、かなに戻る前に 」 のキーを押し、} が入っていた）。

なぜ
----
かな入力で英字を挟むと、英数のまま 」 のキーを押して } や ] が入ることがある。行に相手の無い 「 が在り、その後ろの
} が同じキー（kana_layout.same_key_characters）なら、閉じ括弧の打ち違いと読める。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
かな入力で、答えの行に相手の無い開き括弧（「『（【）が在り、その後ろに対の閉じ括弧と同じキーの英数の記号が
ちょうど1つ在り、行に対の英数の開き（{ [ (）が無いときだけ、その記号を閉じ括弧に替える。
切り替え: CN_BRACKET_SAME_KEY=0 で前のまま。
"""
import functools
import os

_orig = {}
PAIRS = {'「': '」', '『': '』', '（': '）', '【': '】'}
ASCII_OPEN = {'}': '{', ']': '[', ')': '('}


def _on():
    return os.environ.get('CN_BRACKET_SAME_KEY') != '0'


def fix(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected') or line
    if not isinstance(text, str) or len(text) != len(line) or not any(c in text for c in ASCII_OPEN):
        return result
    try:
        import kana_layout as kl
    except Exception:
        return result
    for op, cl in PAIRS.items():
        i = text.find(op)
        if i < 0 or text.count(op) != 1 or cl in text:
            continue
        hits = [j for j in range(i + 1, len(text)) if text[j] in ASCII_OPEN
                and cl in (kl.same_key_characters(text[j]) or ()) and ASCII_OPEN[text[j]] not in text]
        if len(hits) != 1:
            continue
        j = hits[0]
        new = text[:j] + cl + text[j + 1:]
        out = dict(result)
        spans = list(result.get('spans') or ()) + [[j, j + 1]]
        ospans = list(result.get('original_spans') or ()) + [[j, j + 1]]
        out.update({'corrected': new, 'changed': True, 'spans': spans, 'original_spans': ospans,
                    'details': list(result.get('details') or ()) + [[text[j], cl, 'かな入力']],
                    'odd_spans': [x for x in result.get('odd_spans') or () if not (x[0] <= j < x[1])],
                    'odd_reasons': [r for r in result.get('odd_reasons') or () if not (r[0] <= j < r[1])]})
        return out
    return result


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        method = kwargs.get('input_method', args[2] if len(args) > 2 else 'kana')
        if method != 'kana':
            return result
        return fix(line, result)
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
    correct_line.__dict__.pop('__wrapped__', None)
