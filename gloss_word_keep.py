# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""括弧で説明を付けた半角英字の語・括弧の中に1語だけ書いた半角英字の語を、別の綴りに書き換えない
（2026-12-10 正しい文の紫の担当(2)、写しのタブの正しい文: JSL（第二言語としての日本語）→ JAL・
werden（英語のbecomeに相当）→ warden・symspellpy（mammothb）→ mammoth）。

なぜ
----
「語（説明）」の形は、書き手がその語を選んで書き、すぐ後ろで意味を説明している形（略語の定義・外国語の語の訳）。
英語の辞書に無い・少ない語（ほかの言葉の語・略語・人や団体の名前）でも、打ち違いではない。
「名前（作者の名前）」のように括弧の中に英字の語が1つだけある形も、名前・ラベルを書く形で、辞書の語に寄せると
書き手の書いた名前が別の語になる。間違った書き換えは紫より悪い（うに）ので、この形の語は書き換えない。
特定の語や文字列には合わせない。括弧の形だけで決める。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
元の行と答えの違う所のうち、元の行で半角英字の語（前後の英数字まで広げた1語）の中だけが変わった所で、
  (1) 語のすぐ後ろが （ か ( で、閉じ括弧までの中に全角の字（説明）がある、または
  (2) 語が括弧の中の全部（（語）・(語)）で、開き括弧のすぐ前が英数字（名前の後ろの括弧）
なら、元の語に戻す。その所に付いた直しの紫も外す。英字の語の外の直しは触らない。
また「- 見出し語 — 説明」（語の一覧で、ダッシュの後ろに意味を書く形）の見出し語は、書き手が説明のために書いた語
（やばたん・もんはん のような略した言い方を含む）なので、読みの違う語には書き換えない（もんはん → 問診・
やばたん → おじたか をしていた）。かなを同じ読みの漢字・片仮名にする直し（ねてない → 寝てない）は残す。
切り替え: CN_GLOSS_WORD_KEEP=0 で前のまま（見出し語だけ外すのは CN_GLOSS_HEADWORD=0）。
"""
import difflib
import functools
import os
import re

_orig = {}

_OPEN = {'（': '）', '(': ')'}


def _on():
    return os.environ.get('CN_GLOSS_WORD_KEEP') != '0'


def _alnum(c):
    return c.isascii() and c.isalnum()


def _word(line, i1, i2):
    """元の行の [i1, i2) を含む半角英字の語の [a, b)。英数字でない字が混じれば None。"""
    if not all(_alnum(c) for c in line[i1:i2]):
        return None
    a, b = i1, i2
    while a > 0 and _alnum(line[a - 1]):
        a -= 1
    while b < len(line) and _alnum(line[b]):
        b += 1
    if a == b or not any(c.isalpha() for c in line[a:b]):
        return None
    return a, b


def _glossed(line, a, b):
    nxt = line[b:b + 1]
    if nxt in _OPEN:
        close = line.find(_OPEN[nxt], b + 1)
        if close > b + 1 and any(not c.isascii() and not c.isspace() for c in line[b + 1:close]):
            return True
    prev = line[a - 1:a] if a else ''
    if prev in _OPEN and line[b:b + 1] == _OPEN[prev] and a >= 2 and _alnum(line[a - 2]):
        return True
    return False


_HEAD_RE = re.compile(r'^[ \t\u3000]*(?:[-*・•][ \t\u3000]*)?([^\s—―–]+)[ \t\u3000]*[—―–][ \t\u3000]*\S')


def _headword(line):
    """「- 見出し語 — 説明」「見出し語 — 説明」の見出し語の [a, b)。無ければ None。"""
    m = _HEAD_RE.match(line)
    return m.span(1) if m else None


def _hira(c):
    return 'ぁ' <= c <= 'ゖ' or c == 'ー'


def _reading(face):
    from morphology import tokenize
    out = []
    for t in tokenize(face):
        rd = getattr(t, 'reading', None)
        if not rd:
            return None
        out.append(''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in rd))
    return ''.join(out)


def _spans(line, text):
    back = []
    head = _headword(line) if os.environ.get('CN_GLOSS_HEADWORD') != '0' else None
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        src, dst = line[i1:i2], text[j1:j2]
        if head and head[0] <= i1 and i2 <= head[1] and (i1 < i2 or head[0] < i1 < head[1]):
            # 見出し語の中の直し。かなを同じ読みの漢字・片仮名にする表記の直し（ねてない → 寝てない）は残す
            if src and all(_hira(c) for c in src) and _reading(dst) == src:
                continue
            back.append((i1, i2, j1, j2))
            continue
        if not dst.isascii() or not src.isascii():
            continue
        w = _word(line, i1, i2)
        if w is None or not _glossed(line, *w):
            continue
        back.append((i1, i2, j1, j2))
    return back


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    back = _spans(line, text)
    if not back:
        return result
    new = text
    for i1, i2, j1, j2 in sorted(back, key=lambda x: -x[2]):
        new = new[:j1] + line[i1:i2] + new[j2:]
    out = dict(result)
    out['corrected'] = new
    out['changed'] = new != line
    if new == line:
        out['spans'] = []
        out['original_spans'] = []
        out['details'] = []
    else:
        ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
        out['spans'] = [[o[3], o[4]] for o in ops]
        out['original_spans'] = [[o[1], o[2]] for o in ops]
        kept = {new[o[3]:o[4]] for o in ops}
        out['details'] = [d for d in result.get('details') or ()
                          if not (isinstance(d, (list, tuple)) and len(d) >= 2 and isinstance(d[1], str)
                                  and d[1].isascii() and d[1] not in kept)]

    def hit(x):
        return any(x[0] < max(i2, i1 + 1) and i1 < x[1] for i1, i2, _j1, _j2 in back)
    fixed_why = {tuple(x[:2]) for x in result.get('odd_reasons') or ()
                 if len(x) >= 3 and isinstance(x[2], str) and '直' in x[2] and hit(x)}
    for key in ('odd_spans', 'unsure_spans'):
        if key in result:
            out[key] = [x for x in result.get(key) or () if tuple(x[:2]) not in fixed_why]
    if 'odd_reasons' in result:
        out['odd_reasons'] = [x for x in result.get('odd_reasons') or () if tuple(x[:2]) not in fixed_why]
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
