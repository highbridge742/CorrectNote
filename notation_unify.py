# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""表記ゆれを、タブでよく使われた表記にそろえる（2026-11-29 うにの指定）。

なぜ
----
同じ語を同じタブで別の表記（打ち合わせ / 打合せ・出来る / できる）で書くと読みにくい。予測変換が持つ「タブ内の周囲で
よく使われた語」と同じ語で表記だけ違う語は、下線（紫）を付けず、その表記に直す。根拠は「表記ゆれを統一」。

どうやって
----------
既存の段は変えない。install() が correction_entry.correct_line の一番外を包む（functools.update_wrapper あり）。
呼び手（解析の子）は correct_line(..., tab_words=[(表記, 読み), ...]) でよく使われた語を渡す（無ければ何もしない）。
1. 補正の答えの行を解析し、自立語（名詞・動詞・形容詞・副詞）ごとに、渡された語と同じ語か見る:
   同じ品詞・同じ読み（動詞・形容詞は言い切りの形の読み）で、漢字の組の片方がもう片方に含まれる（打合せ ⊂ 打ち合わせ）
   か片方がかなだけ（できる / 出来る）。
2. かなだけの側がある組は、同じ読みに同じ品詞の身近な別の漢字の語（かえる: 帰る・変える）が無いときだけ（同音の別語を
   作らない）。
3. 活用する語は、言い切りの形の送りの部分を、行の語の活用の部分に付け替える（できた → 出来た）。
4. 紫の掛かる語・矢印や引用の並び（⇒ → 「」）を含む行は見ない（打ったとおりの形を並べた行を替えない）。
切り替え: CN_NOTATION_UNIFY=0 で何もしない。
"""
import difflib
import functools
import os

REASON = '表記ゆれを統一'
COMMON = 530
_POS = ('名詞', '動詞', '形容詞', '副詞')
_SKIP_MARKS = '⇒→←⇔「」『』'
_orig = {}


def _on():
    return os.environ.get('CN_NOTATION_UNIFY') != '0'


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def _hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in (s or ''))


def _same_word_shape(a, b):
    """a と b が同じ語の書き方の違いの形か（漢字の組の片方がもう片方に含まれる。片方がかなだけでもよい）。"""
    ka, kb = {c for c in a if _kanji(c)}, {c for c in b if _kanji(c)}
    if not ka and not kb:
        return False
    return not ka or not kb or ka <= kb or kb <= ka


def _word(face):
    """face を1語として解析した (品詞, 言い切りの形, 言い切りの読み)。1語にならなければ None。"""
    from morphology import tokenize
    toks = list(tokenize(face))
    if len(toks) != 1 or not toks[0].reading:
        return None
    t = toks[0]
    base = t.base_form if t.base_form and t.base_form != '*' else t.surface
    return t.pos, base, _base_reading(t)


def _base_reading(t):
    """語 t の言い切りの形の読み（ひらがな）。"""
    base = t.base_form if t.base_form and t.base_form != '*' else t.surface
    if base == t.surface:
        return _hira(t.reading)
    rd = _hira(t.reading)
    p = 0
    while p < min(len(base), len(t.surface)) and base[p] == t.surface[p]:
        p += 1
    tail_s, tail_b = t.surface[p:], base[p:]
    if tail_s and not rd.endswith(_hira(tail_s)):
        return None
    return (rd[:len(rd) - len(tail_s)] if tail_s else rd) + _hira(tail_b)


def _rivals(reading, pos, faces):
    """同じ読み・同じ品詞の身近な漢字の語のうち、faces のどれとも同じ語の形でない物（同音の別語）。"""
    try:
        import reading_lattice as lat
        import ime_reconvert as R
        lat.load()
        out = []
        for f, _l, _r, _c, p in lat._table.get(reading, ()):
            if (p == pos and any(_kanji(c) for c in f) and f not in faces
                    and not any(_same_word_shape(f, g) for g in faces if any(_kanji(c) for c in g))
                    and R._rank(f) <= COMMON):
                out.append(f)
        return out
    except Exception:
        return []


def _inflect(tok, face_base):
    """行の語 tok（活用した形）の送りの部分を、face_base（言い切りの形の別の表記）に付け替えた表記。できなければ None。"""
    base = tok.base_form if tok.base_form and tok.base_form != '*' else tok.surface
    if base == tok.surface:
        return face_base
    p = 0
    while p < min(len(base), len(tok.surface)) and base[p] == tok.surface[p]:
        p += 1
    tail_b, tail_s = base[p:], tok.surface[p:]
    if tail_b and not face_base.endswith(tail_b):
        return None
    return (face_base[:len(face_base) - len(tail_b)] if tail_b else face_base) + tail_s


def _norm_words(tab_words):
    out = []
    for w in tab_words or ():
        if isinstance(w, dict):
            face = w.get('surface') or w.get('face') or w.get('text')
        elif isinstance(w, (tuple, list)) and w:
            face = w[0]
        else:
            face = w
        if isinstance(face, str) and face and face not in out:
            out.append(face)
    return out


def unify(line, result, tab_words):
    """result（line の補正の答え）の語を、tab_words の表記にそろえた答え。替える所が無ければ result のまま。"""
    if not _on() or not isinstance(result, dict):
        return result
    faces = _norm_words(tab_words)
    if not faces:
        return result
    text = result.get('corrected') or line
    if any(c in text for c in _SKIP_MARKS):
        return result
    try:
        from morphology import tokenize
        known = {}
        for f in faces:
            w = _word(f)
            if w and w[0] in _POS and w[2]:
                known.setdefault((w[0], w[2]), []).append((f, w[1]))
        if not known:
            return result
        odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
        edits = []
        for t in tokenize(text):
            if t.pos not in _POS or not t.reading:
                continue
            rd = _base_reading(t)
            if not rd:
                continue
            got = known.get((t.pos, rd))
            if not got:
                continue
            base = t.base_form if t.base_form and t.base_form != '*' else t.surface
            picks = [(f, fb) for f, fb in got if fb != base and _same_word_shape(fb, base)]
            if len({fb for _f, fb in picks}) != 1:
                continue
            face, face_base = picks[0]
            if any(a < t.end and t.start < b for a, b in odd):
                continue
            # かなだけの側がある組は、同じ読みに同音の別の漢字の語が在れば替えない（かえる: 帰る・変える）
            if (not any(_kanji(c) for c in base) or not any(_kanji(c) for c in face_base)) \
                    and _rivals(rd, t.pos, (base, face_base)):
                continue
            new = _inflect(t, face_base)
            if not new or new == t.surface:
                continue
            edits.append((t.start, t.end, t.surface, new))
        if not edits:
            return result
        out_text = text
        shift_at = []
        for s, e, _old, new in sorted(edits, reverse=True):
            out_text = out_text[:s] + new + out_text[e:]
        for s, e, _old, new in sorted(edits):
            shift_at.append((e, len(new) - (e - s)))

        def move(x):
            d = sum(dv for at, dv in shift_at if at <= x[0])
            if not d:
                return x
            y = list(x)
            y[0] += d
            y[1] += d
            return tuple(y) if isinstance(x, tuple) else y
        res = dict(result)
        ops = [o for o in difflib.SequenceMatcher(None, line, out_text, autojunk=False).get_opcodes() if o[0] != 'equal']
        res['odd_spans'] = [move(x) for x in result.get('odd_spans') or ()]
        res['odd_reasons'] = [move(x) for x in result.get('odd_reasons') or ()]
        res.update({'corrected': out_text, 'changed': bool(ops), 'spans': [[o[3], o[4]] for o in ops],
                    'original_spans': [[o[1], o[2]] for o in ops]})
        res['details'] = list(result.get('details') or ()) + [(old, new, REASON) for _s, _e, old, new in edits]
        return res
    except Exception:
        return result


def correct_line(line, *args, **kwargs):
    tab_words = kwargs.get('tab_words')
    result = _orig['correct_line'](line, *args, **kwargs)
    if not tab_words:
        return result
    return unify(line, result, tab_words)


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
