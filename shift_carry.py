# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shift を使う字（を・小書きのかな）のすぐ後ろの、紫の掛かった小書きのかなを、Shift の離し遅れとして清音に戻し、
後ろの語の読みとつないで1語に読み直す（2026-12-06 補正担当、うに タイプミスのタブ: を を打った後 Shift を離すのが
遅れ、次の つ が っ になり、IME が後ろを別の語にしていた。頻度が高いので優先）。

なぜ
----
かな入力では を と小書きのかなは Shift で打つ。Shift を離すのが遅れると次のキーも Shift 付きになり、清音のキー
（つ や ゆ よ あ い う え お）だけ小書きになる（ほかのキーは Shift でも字が変わらないので目に見えない）。
小書きになった字は前の字に付かないので紫になり、IME は後ろの読みを別の語にしている。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
かな入力で、答えが元の行のままで、Shift の字のすぐ後ろの小書きのかなに紫が掛かるときだけ見る。小書きを清音に
戻した字＋すぐ後ろの語（1つか2つ）の読みが、辞書（ime_reconvert._dict_faces）の身近な語（順位 SAFE_RANK 以下）に
当たれば、その語に替えた行を補正に通し直し、書き換えも紫も出なければ採る。
切り替え: CN_SHIFT_CARRY=0 で前のまま。
"""
import functools
import os

_orig = {}
SAFE_RANK = 3000
RANK_GAP = 40
SMALL = {'ぁ': 'あ', 'ぃ': 'い', 'ぅ': 'う', 'ぇ': 'え', 'ぉ': 'お', 'っ': 'つ', 'ゃ': 'や', 'ゅ': 'ゆ', 'ょ': 'よ'}
# かな入力で Shift で打つ字（を・小書き、記号の 、。・「 も Shift＋かなのキー。」って の 」 は引用の終わりなので入れない）。記号の後ろは CN_SHIFT_CARRY_MARKS=0 で見ない
SHIFTED = frozenset('を') | frozenset(SMALL) | (frozenset('、。・「') if os.environ.get('CN_SHIFT_CARRY_MARKS') != '0'
                                                 else frozenset())
_FULL_TO_SMALL = {v: k for k, v in SMALL.items()}
_HEAD_MARKS = frozenset('を、。・「')


def _on():
    return os.environ.get('CN_SHIFT_CARRY') != '0'


def _hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' for c in s)


def _spots(line, odd, unsmalled=False):
    for i in range(1, len(line)):
        c = line[i] if line[i] in SMALL else _FULL_TO_SMALL.get(line[i], '')
        # 小書きのすぐ後ろの っ（ちょっ・きゃっ）は普通の書き方なので見ない（2026-12-06 束: ちょっい → ちょ付い）
        if line[i - 1] in SMALL and c == 'っ':
            continue
        if (line[i] in SMALL or unsmalled) and line[i - 1] in SHIFTED and any(a <= i < b for a, b in odd):
            yield i
        elif (line[i] == 'を' and line[i - 1] in '、。・「' and os.environ.get('CN_SHIFT_CARRY_WO') != '0'
              and any(a <= i < b for a, b in odd)):
            # 記号のすぐ後ろの を は語の頭に来ない（わ のキーの Shift: 、をたし → わたし）
            yield i


def _candidates(line, i, toks):
    """(置き換える終わり, 読み) の並び。小書きを清音に戻した字＋後ろの語0〜2つの読み。"""
    full = 'わ' if line[i] == 'を' else SMALL.get(line[i], line[i])
    try:
        from morphology import tokenize
        rest = list(tokenize(line[i + 1:]))
    except Exception:
        return []

    class _T:
        def __init__(self, t):
            self.start, self.end = t.start + i + 1, t.end + i + 1
            self.surface, self.pos, self.reading = t.surface, t.pos, t.reading
            self.has_reading = getattr(t, 'has_reading', True)
    after = [_T(t) for t in rest]
    out = []
    reading, end = full, i + 1
    for t in after[:2]:
        if t.start != end or t.pos == '記号':
            break
        r = t.surface if _hira(t.surface) else (t.reading or '')
        if not r or not getattr(t, 'has_reading', True) and not _hira(t.surface):
            break
        import unicodedata
        r = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in unicodedata.normalize('NFC', r))
        if not _hira(r):
            break
        reading += r
        end = t.end
        out.append((end, reading))
    return out


def _quote_tte(s, i):
    """記号の後ろの っ＋て・た（。ってことは・、ってか）は話し言葉の引用の頭で、打ち違いではない"""
    return s[i] == 'っ' and s[i + 1:i + 2] in ('て', 'た', 'ち', 'つ')


def _strip_hira_tail(s):
    k = len(s)
    while k > 0 and _hira(s[k - 1]):
        k -= 1
    return s[:k]


def _face(reading, tokenize, RC):
    """読みの書き方: 頭から一番長く辞書の身近な語に当たる所を、その語の一番身近な表記にし、残りのかな（活用の字）を
    そのまま後ろに付ける。かなで書く語（副詞・接続詞・感動詞・連体詞、かなの方が身近な語）はかなのまま。"""
    try:
        rt = list(tokenize(reading))
    except Exception:
        rt = []
    if len(rt) == 1 and rt[0].pos in ('副詞', '接続詞', '感動詞', '連体詞'):
        return reading
    for k in range(len(reading), 1, -1):
        head = reading[:k]
        faces = [f for f in (RC._dict_faces(head, 20) or ()) if RC._rank(f) <= SAFE_RANK]
        if not faces:
            continue
        order = {f: n for n, f in enumerate(faces)}
        faces.sort(key=lambda f: (RC._rank(f), order[f]))
        best = faces[0]
        # 同じ読みの別の語が同じくらい身近なら（よんで: 読んで・呼んで）、決められないので紫のまま
        # （送りがなだけ違う同じ字の表記 付け・付 は別の語に数えない）
        rivals = [f for f in faces[1:] if f[:1] != best[:1]]
        if rivals and RC._rank(rivals[0]) - RC._rank(best) < RANK_GAP:
            return None
        if RC._rank(head) < RC._rank(best):
            return reading
        return best + reading[k:]
    return None


def fix(line, result, rerun):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    done = result.get('corrected') or line
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    if not isinstance(done, str) or not any(c in SMALL or c == 'を' for c in line):
        return result
    base = line
    if done != line:
        # 前の段が Shift の字の後ろの小書きを清音に戻しただけで、後ろの語をかなのままにした答え
        # （りれきをっかいますが → 履歴をつかいますが）は、答えの行のその所から続きを見る
        import difflib
        hits = []
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes():
            if (tag == 'replace' and i2 - i1 == 1 and j2 - j1 == 1 and line[i1] in SMALL
                    and done[j1] == SMALL[line[i1]] and i1 > 0 and line[i1 - 1] in SHIFTED
                    and j1 > 0 and done[j1 - 1] == line[i1 - 1]):
                hits.append(j1)
        if len(hits) != 1 or any(a <= hits[0] < b for a, b in odd):
            return result
        base = done
        odd = [(hits[0], hits[0] + 1)]
    elif os.environ.get('CN_SHIFT_CARRY_MARKS') != '0':
        # 記号（、。・「」）や を のすぐ後ろの小書きは、語の頭に来ない字なので紫が無くても見る（それは、っまり）
        odd = odd + [(i, i + 1) for i in range(1, len(line)) if line[i] in SMALL and line[i - 1] in _HEAD_MARKS
                     and not _quote_tte(line, i)]
        odd = odd + [(i, i + 1) for i in range(1, len(line)) if line[i] == 'を' and line[i - 1] in '、。・「']
    if not odd:
        return result
    try:
        from morphology import tokenize
        import ime_reconvert as RC
        toks = list(tokenize(base))
    except Exception:
        return result
    for i in _spots(base, odd, line is not base):
        cands = _candidates(base, i, toks)
        if base is not line and os.environ.get('CN_SHIFT_CARRY_DONE_TOKEN') != '0':
            # 前の段が清音に戻した行では、その所から始まる解析の1語（動詞・名詞・形容詞のかな）だけを読み直す
            # （そう、ありがとう の感動詞を ありが｜とう と割って 有賀 にしていた）
            head = [t for t in toks if t.start == i]
            if not head or head[0].pos not in ('動詞', '名詞', '形容詞') or not _hira(head[0].surface):
                continue
            cands = [(head[0].end, head[0].surface)]
        for end, reading in reversed(cands):
            face = _face(reading, tokenize, RC)
            if face is None:
                continue
            # 読み直した表記の後ろのかな（送りがな）は、元の所の後ろのかなのまま（打った漢字の語をかなにしない:
            # っまり失敗 → 詰まりしっぱい にしていた）
            tail = len(face) - len(_strip_hira_tail(face))
            if tail and tail < len(face) and not base[i:end].endswith(face[len(face) - tail:]):
                continue
            new = base[:i] + face + base[end:]
            try:
                nt = list(tokenize(new))
            except Exception:
                continue
            if not any(t.start == i for t in nt) or any(t.start < i < t.end for t in nt):
                continue
            if any(not getattr(t, 'has_reading', True) for t in nt):
                continue
            again = rerun(new)
            if not isinstance(again, dict) or (again.get('corrected') or new) != new or again.get('odd_spans'):
                continue
            out = dict(result)
            import difflib
            ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
            out.update({'corrected': new, 'changed': True, 'spans': [[o[3], o[4]] for o in ops],
                        'original_spans': [[o[1], o[2]] for o in ops], 'odd_spans': [], 'odd_reasons': [],
                        'details': [[line[o[1]:o[2]], new[o[3]:o[4]], 'かな入力'] for o in ops]})
            out.pop('unsure_spans', None)
            return out
    return result


_YOON = frozenset('ゃゅょ')


def double_yoon(line, result, rerun):
    """小書きの ゃゅょ が2つ続く所（めいちゅょう）は、Shift を押したまま隣のキーも押した形。どちらか1つを抜いた行を
    補正に通し、紫の出ない形がちょうど1つなら採る（2026-12-06 補正担当、うに タイピング検査）。CN_SHIFT_DOUBLE_YOON=0 で前のまま"""
    if os.environ.get('CN_SHIFT_DOUBLE_YOON') == '0':
        return result
    if (result.get('corrected') or line) != line or not result.get('odd_spans'):
        return result
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    for i in range(1, len(line)):
        if not (line[i] in _YOON and line[i - 1] in _YOON and any(a <= i < b for a, b in odd)):
            continue
        got = {}
        for k in (i - 1, i):
            t = line[:k] + line[k + 1:]
            again = rerun(t)
            if isinstance(again, dict) and not again.get('odd_spans'):
                got[again.get('corrected') or t] = (again, t)
        # 2つとも紫が出ないなら、補正が語に直した形（めいちゅうすいると → 命中すると）を採る。かなのまま通った形
        # （めいちょうすいると）は語として確かめられていない
        if len(got) > 1:
            import difflib

            def _new_kanji(d, t):
                return any('一' <= c <= '鿿' for tag, i1, i2, j1, j2 in
                           difflib.SequenceMatcher(None, t, d, autojunk=False).get_opcodes() if tag != 'equal'
                           for c in d[j1:j2])
            got = {d: v for d, v in got.items() if d != v[1] and _new_kanji(d, v[1])}
        if len(got) != 1:
            continue
        done = next(iter(got))
        import difflib
        ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
        out = dict(result)
        out.update({'corrected': done, 'changed': True, 'spans': [[o[3], o[4]] for o in ops],
                    'original_spans': [[o[1], o[2]] for o in ops], 'odd_spans': [], 'odd_reasons': [],
                    'details': [[line[o[1]:o[2]], done[o[3]:o[4]], 'かな入力'] for o in ops]})
        out.pop('unsure_spans', None)
        return out
    return result


MARK_REASON = '記号や を のすぐ後ろに小さい字があります（Shift の離し遅れかもしれません）'


def mark_unfixed(line, result):
    """記号（、。・「」）や を のすぐ後ろの小書きが答えに残り紫も無いなら、その字に紫を付ける（語の頭に来ない字）。
    CN_SHIFT_CARRY_MARKS=0 で付けない"""
    if os.environ.get('CN_SHIFT_CARRY_MARKS') == '0' or not isinstance(result, dict):
        return result
    done = result.get('corrected') or line
    if not isinstance(done, str):
        return result
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    # 括弧の中は字の並びをそのまま引いた所のことがある（「ょじえかくらん」を名詞として…）ので、紫は 、。・を の後ろだけ
    add = [(i - 1, i + 1) for i in range(1, len(done)) if done[i] in SMALL and done[i - 1] in 'を、。・'
           and not any(a <= i < b for a, b in odd) and not _quote_tte(done, i)
           # 字そのものを書いた所（「ぁ」・、ゃ、）は見ない
           and done[i + 1:i + 2] not in ('」', '』', '）', ')', '、', '・', ',', '/', '／', '')
           and not (i + 1 < len(done) and done[i + 1] in SMALL)]
    if not add:
        return result
    out = dict(result)
    out['odd_spans'] = list(result.get('odd_spans') or ()) + [list(x) for x in add]
    out['odd_reasons'] = list(result.get('odd_reasons') or ()) + [(a, b, MARK_REASON) for a, b in add]
    return out


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        method = kwargs.get('input_method', args[2] if len(args) > 2 else 'kana')
        if method != 'kana':
            return result
        rerun = lambda t: _orig['correct_line'](t, store, *args, **kwargs)
        return mark_unfixed(line, double_yoon(line, fix(line, result, rerun), rerun))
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
