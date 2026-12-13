# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""辞書に読みの無い漢字の語（予熱）を、字から推した一番ありそうな読み（よねつ）の打ち違いでは説明の付かない別の語
（煮沸 しゃふつ: 予 の珍しい読み しゃ ＋ 熱 の あつ から1打違い）に書き換えない（2026-12-10 正しい文の紫の担当(2)、
作ったふだんの正しい文 オーブンを200度に予熱しておきます。）。

なぜ
----
辞書に無い漢字の語は、字ごとの読みを組み合わせて読みを推す（kanji_guess）。推した読みは順位付きの候補で、下の方の
候補（予 を しゃ と読む）は外れていることが多い。その読みから1打違いの語を探して書き換えると、書き手の語を全く別の
語にしてしまう。間違った書き換えは紫より悪い（うに）。一番ありそうな読み（順位が一番上）からの打ち違い・同じ読みで
説明が付く直しだけ残し、ほかは書き換えずに紫にする。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
元の行と答えの違う所のうち、元の行で1つの語（解析で読みの無い、漢字だけの2字以上の語）だけに掛かる所で、
直した後の語の読みが、その語の推した読みの一番上の順位の読みと同じでも、その読みのかな入力の1打違い・ローマ字入力の
1打違いでもないなら、元の語に戻して紫を付ける。
打った読み（IME の記録）が在る語は、その読みも一番上の読みと同じに扱う（CN_GUESS_READING_KEEP_IME）。
切り替え: CN_GUESS_READING_KEEP=0 で前のまま。特定の語には合わせない。
"""
import difflib
import functools
import os

_orig = {}


def _on():
    return os.environ.get('CN_GUESS_READING_KEEP') != '0'


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def _hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s or '')


def _reading(face):
    from morphology import tokenize
    out = []
    for t in tokenize(face):
        if not getattr(t, 'has_reading', True):
            return None
        out.append(_hira(t.reading))
    return ''.join(out)


def _near(reading):
    near = {reading}
    try:
        from contextual_repair import key_repairs
        near.update(k.reading for k in key_repairs(reading))
    except Exception:
        pass
    try:
        import romaji_repair
        import romaji_swap_repair
        for spelled in romaji_swap_repair._spellings(reading, limit=2):
            found = romaji_repair.one_key_readings(spelled)
            near.update(row[0] for row in getattr(found, 'candidates', ()))
    except Exception:
        pass
    return near


def _typed_readings(line, a, b):
    """line[a:b] とちょうど同じ所の、IME の逆変換の読みと打った記録の読み（ime_reconvert）"""
    out = []
    try:
        import ime_reconvert as R
    except Exception:
        return out
    try:
        # PC の IME の逆変換の読み（打った記録の無い行でも、字から推した読みより確か。2026-12-12 写し 884）
        r = R.ime_reverse_reading(line, a, b)
        if r:
            out.append(R._hira(r))
    except Exception:
        pass
    try:
        rw = R.typed_reverse(line)
    except Exception:
        rw = None
    if rw:
        phon, units = rw
        out += [R._hira(phon[u[2]:u[3]]) for u in units if u[0] == a and u[1] == b and u[5] in ('typed', 'ime')]
    return out


def _spans(line, text):
    from morphology import tokenize
    import kanji_guess
    lt = list(tokenize(line))
    back = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag != 'replace':
            continue
        old = [t for t in lt if t.start < i2 and i1 < t.end]
        if len(old) != 1:
            continue
        t = old[0]
        if getattr(t, 'has_reading', True) or len(t.surface) < 2 or not all(_kanji(c) for c in t.surface):
            continue
        a, b = t.start, t.end
        new = text[j1 - (i1 - a):j2 + (b - i2)]
        nr = _reading(new)
        if not nr:
            continue
        ev = kanji_guess.reading_combos_with_evidence(t.surface)
        if not ev:
            continue
        top = min(e['rank'] for e in ev)
        tops = [e['reading'] for e in ev if e['rank'] == top]
        if os.environ.get('CN_GUESS_READING_KEEP_IME') != '0':
            # 打った読み（IME の記録）は推した読みより確か。その読みからの打ち違いも説明が付く（2026-12-12 写し比べ 881 の
            # 記録入り: 打った ばっこう の1打違いの直しを、推した一番上の読み はつみなと から遠いと戻していた。
            # CN_GUESS_READING_KEEP_IME=0 で前のまま）
            tops += [_hira(r) for r in kanji_guess.ime_readings_for(t.surface)]
            tops += _typed_readings(line, a, b)
        if any(nr in _near(r) for r in tops):
            continue
        back.append((a, b, j1 - (i1 - a), j2 + (b - i2)))
    return back


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    try:
        back = _spans(line, text)
    except Exception:
        return result
    if not back:
        return result
    new = text
    for i1, i2, j1, j2 in sorted(back, key=lambda x: -x[2]):
        new = new[:j1] + line[i1:i2] + new[j2:]
    out = dict(result)
    out['corrected'] = new
    out['changed'] = new != line
    gone = {text[j1:j2] for _i1, _i2, j1, j2 in back}
    if new == line:
        out['spans'] = []
        out['original_spans'] = []
        out['details'] = []
    else:
        ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
        out['spans'] = [[o[3], o[4]] for o in ops]
        out['original_spans'] = [[o[1], o[2]] for o in ops]
        out['details'] = [d for d in result.get('details') or ()
                          if not (isinstance(d, (list, tuple)) and len(d) >= 2 and d[1] in gone)]
    add = [(i1, i2) for i1, i2, _j1, _j2 in back]
    out['odd_spans'] = sorted(set(tuple(x[:2]) for x in (result.get('odd_spans') or ())) | set(add))
    out['odd_reasons'] = list(result.get('odd_reasons') or ()) + [
        (i1, i2, f'「{line[i1:i2]}」を直す候補はありますが、字の読みから打ち違いの説明が付かないので、書き換えずに紫だけにしました')
        for i1, i2 in add]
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
