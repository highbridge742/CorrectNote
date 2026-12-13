# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""語と記号のあいだの中黒（タブ・⇒）を、同じキーの ？ に直した書き換えは採らない（2026-12-09 補正担当）。

なぜ
----
かな入力で ・ と ？ は同じキー。corrector は語の後ろの ・ を ？ の打ち違いと読むことがあり、直後に語が続く ・ は
列挙の中黒として触らないが、直後が記号（⇒ → ／ など）の時は ？ にしていた（正しい文の「タブ・⇒で閉じる」が
「タブ？⇒で閉じる」になる）。記号の前の ・ も列挙の区切りで、？ にする証にならない。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
元の行の ・ が答えで ？ になっていて、元の行でその ・ の直後（空白は飛ばす）が、語の字・英数・閉じ括弧・文の記号
でない記号の時だけ、その ・ を戻す。行の終わりの ・ や、後ろに空白しか無い ・ はそのまま（？ の打ち違いが在る）。
切り替え: CN_MIDDOT_KEEP=0 で前のまま。
"""
import difflib
import functools
import os

_orig = {}
_CLOSE = '）」』】〕］｝〉》)]}'
_SENTENCE = '。、．，！？!?.,'


def _on():
    return os.environ.get('CN_MIDDOT_KEEP') != '0'


def _symbol_after(line, i):
    j = i
    while j < len(line) and line[j] in ' 　\t':
        j += 1
    if j >= len(line):
        return False
    c = line[j]
    if c.isalnum() or c in _CLOSE or c in _SENTENCE or c in '・？':
        return False
    try:
        from corrector import is_japanese_word_char
        if is_japanese_word_char(c):
            return False
    except Exception:
        pass
    return not c.isspace()


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict) or '・' not in line:
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line or '？' not in text:
        return result
    ops = difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes()
    back = [(i1, i2, j1, j2) for tag, i1, i2, j1, j2 in ops
            if tag == 'replace' and line[i1:i2] == '・' and text[j1:j2] == '？' and _symbol_after(line, i2)]
    if not back:
        return result
    new = text
    for i1, i2, j1, j2 in back:
        new = new[:j1] + '・' + new[j2:]
    out = dict(result)
    out['corrected'] = new
    out['changed'] = new != line
    drop_new = {(j1, j2) for _i1, _i2, j1, j2 in back}
    drop_old = {(i1, i2) for i1, i2, _j1, _j2 in back}
    if 'spans' in result:
        out['spans'] = [x for x in result.get('spans') or () if tuple(x[:2]) not in drop_new]
    if 'original_spans' in result:
        out['original_spans'] = [x for x in result.get('original_spans') or () if tuple(x[:2]) not in drop_old]
    if 'details' in result:
        left = len(back)
        det = []
        for d in result.get('details') or ():
            if left and isinstance(d, (list, tuple)) and len(d) >= 2 and d[0] == '・' and d[1] == '？':
                left -= 1
                continue
            det.append(d)
        out['details'] = det
    # 書き換えに付いた紫（理由に「直」が入る: 直した後も不自然 など）は、書き換えが無くなれば要らない
    def far(x):
        return not (len(x) >= 2 and isinstance(x[0], int) and any(x[0] < j2 and x[1] > j1 for _i1, _i2, j1, j2 in back)
                    and (len(x) < 3 or not isinstance(x[2], str) or '直' in x[2]))
    for key in ('odd_spans', 'unsure_spans'):
        if key in result:
            fixed_why = {tuple(x[:2]) for x in result.get('odd_reasons') or ()
                         if len(x) >= 3 and isinstance(x[2], str) and '直' in x[2]}
            out[key] = [x for x in result.get(key) or ()
                        if not (tuple(x[:2]) in fixed_why and not far(list(x[:2]) + ['直']))]
    if 'odd_reasons' in result:
        out['odd_reasons'] = [x for x in result.get('odd_reasons') or () if far(x)]
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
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
    correct_line.__dict__.pop('__wrapped__', None)
