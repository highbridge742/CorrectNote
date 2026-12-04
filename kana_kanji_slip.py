# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""かなの語のすぐ後ろの漢字2字の語が、1打違いの読みで、前のかなとつながって身近な1語になる所を直す
（2026-11-24 補正担当、うに タイピング検査: かなの語の続きを打ち違え、IME が後ろを別の漢字の語にした行が、
語の並びとして読めるため直らず、紫も付かなかった）。

なぜ
----
かなで打った語の途中の1打違いは、IME がそこから先を別の語（漢字）にする。表記は「かなの語＋漢字の語」になり、
どちらも辞書の語なので文として読めてしまう。けれど漢字の語の読みを隣のキーで1字替えると、前のかなとつながって
身近な1語にちょうど届き、そう替えた行がそのまま読めるなら、打ち違いの見立ての方が筋が通る。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
かな入力で、答えが元の行のまま、次の並びを探す: 平仮名だけの語（2字以上）＋漢字だけの名詞（2字・副詞可能でない）で、
漢字の語のすぐ後ろが副詞・名詞・連体詞・接頭詞（名詞が格の助詞なしに続く）。前のかな＋漢字の語の読みを
1字だけ隣のキーで替えた読みのうち、辞書（ime_reconvert._dict_faces）の身近な語（順位 SAFE_RANK 以下）に当たる
ものがちょうど1つで、その語に替えた行で語が1語に読め、読めない語が無ければ採る。紫の掛かる所は見ない。
切り替え: CN_KANA_KANJI_SLIP=0 で前のまま。
"""
import difflib
import functools
import os

_orig = {}
SAFE_RANK = 3000


def _on():
    return os.environ.get('CN_KANA_KANJI_SLIP') != '0'


def _hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' for c in s)


def _kanji(s):
    return bool(s) and all('一' <= c <= '鿿' for c in s)


def _spots(line, toks):
    out = []
    for k in range(len(toks) - 1):
        a, b = toks[k], toks[k + 1]
        if a.end != b.start or not _hira(a.surface) or len(a.surface) < 2 or not _kanji(b.surface) or len(b.surface) != 2:
            continue
        if a.pos not in ('名詞', '副詞') or b.pos != '名詞' or str(b.pos_sub or '').startswith(('副詞可能', '固有名詞', '接尾', '数')):
            continue
        if not getattr(b, 'has_reading', True) or not b.reading:
            continue
        nxt = toks[k + 2] if k + 2 < len(toks) else None
        # 名詞が格の助詞なしに副詞・名詞・連体詞・接頭詞へ続く所だけ（する・できる が続く サ変の名詞は普通の書き方）
        if nxt is None or nxt.start != b.end or nxt.pos not in ('副詞', '名詞', '連体詞', '接頭詞'):
            continue
        out.append((a, b))
    return out


MAX_KEY = 1.12     # 隣のキー（濁点の付いた字どうしは 1.1）
_NEIGH = {}


def _one_key(r):
    """r の1字を隣のキーの字に替えた読み"""
    import kana_layout as kl
    out = []
    for i, c in enumerate(r):
        got = _NEIGH.get(c)
        if got is None:
            got = [chr(o) for o in range(ord('ぁ'), ord('ゖ') + 1)
                   if chr(o) != c and kl.kana_key_distance(c, chr(o)) <= MAX_KEY]
            _NEIGH[c] = got
        out += [r[:i] + x + r[i + 1:] for x in got]
    return out


def fix(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line:
        return result
    import re
    if not re.search('[ぁ-ゖ]{2}[一-鿿]{2}', line):
        return result
    try:
        from morphology import tokenize
        import ime_reconvert as RC
        toks = list(tokenize(line))
    except Exception:
        return result
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    for a, b in _spots(line, toks):
        if any(x < b.end and a.start < y for x, y in odd):
            continue
        head = a.surface
        faces = {}
        for v in _one_key(b.reading):
            for f in RC._dict_faces(head + v, 20) or ():
                if f and f != line[a.start:b.end] and RC._rank(f) <= SAFE_RANK:
                    faces.setdefault(head + v, f)
        if len(faces) != 1:
            continue
        face = next(iter(faces.values()))
        new = line[:a.start] + face + line[b.end:]
        try:
            nt = list(tokenize(new))
        except Exception:
            continue
        if not any(t.start == a.start and t.surface == face for t in nt):
            continue
        if any(not getattr(t, 'has_reading', True) for t in nt):
            continue
        ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
        out = dict(result)
        out.update({'corrected': new, 'changed': True, 'spans': [[o[3], o[4]] for o in ops],
                    'original_spans': [[o[1], o[2]] for o in ops],
                    'details': [[line[a.start:b.end], face, 'かな入力']]})
        out.pop('unsure_spans', None)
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
