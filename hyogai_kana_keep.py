# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""かなで打った語を、同じ読みのまま常用漢字表の外の字の表記（けんか → 喧嘩・じんましん → 蕁麻疹）に書き換えない
（2026-12-10 正しい文の紫の担当）。

なぜ
----
常用漢字の外の字を使う語は、かなで書くのが普通の書き方（新聞・公用文の表記）。かなで書いた正しい文（弟とけんかして・
じんましんが出ました）を常用外の字に書き換えるのは、打ち違いを直したのではなく書き方を替えただけで、正しい文の
書き換え（間違った書き換えは紫より悪い）になる。読みの替わる直し（打ち違いの直し）は触らない。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
元の行と答えを比べ、元の行のひらがなだけの所が、答えで常用漢字表（kanji_doubt.joyo_table、2136字）の外の字を含む
表記になり、その表記の読みが元のかなと同じなら、元のかなに戻す。その所に付いた直しの印・紫も外す。
切り替え: CN_HYOGAI_KANA_KEEP=0 で前のまま。特定の語や文字列には合わせない。
"""
import difflib
import functools
import os

_orig = {}


def _on():
    return os.environ.get('CN_HYOGAI_KANA_KEEP') != '0'


def _hira(c):
    return 'ぁ' <= c <= 'ゖ' or c == 'ー'


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def _reading(face):
    from morphology import tokenize
    out = []
    for t in tokenize(face):
        rd = getattr(t, 'reading', None)
        if not rd:
            return None
        out.append(''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in rd))
    return ''.join(out)


def _spans(line, text, joyo):
    back = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag != 'replace':
            continue
        src, dst = line[i1:i2], text[j1:j2]
        if not src or not all(_hira(c) for c in src):
            continue
        if not any(_kanji(c) and c not in joyo for c in dst):
            continue
        if _reading(dst) != src:
            continue
        back.append((i1, i2, j1, j2))
    return back


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    try:
        import kanji_doubt
        joyo = kanji_doubt.joyo_table()
    except Exception:
        return result
    if not joyo:
        return result
    back = _spans(line, text, joyo)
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
        gone = {text[j1:j2] for _i1, _i2, j1, j2 in back}
        out['details'] = [d for d in result.get('details') or ()
                          if not (isinstance(d, (list, tuple)) and len(d) >= 2 and d[1] in gone)]
    # 紫は元の行の位置。戻した所に掛かる、直しに付いた紫（理由に「直」）だけ外す
    def hit(x):
        return any(x[0] < i2 and i1 < x[1] for i1, i2, _j1, _j2 in back)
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
