# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""「打ち違い ⇒ 正しい形」の左（打ち違いの例）の直しが、右（書いた人が示した正しい形）に近づかないなら、左の直しを
戻して左を紫にする（2026-12-10 正しい文の紫の担当、写し比べ 868 の後戻り: おわりのくてんる ⇒ おわりのくてん。 の左を
おわりのくてんね に書き換え、紫も消えていた）。

なぜ
----
literal_examples の矢印の右を守る決まり（CN_LITERAL_ARROW_RIGHT）で右は書き換わらなくなったが、左は今までどおり直す
（うにの試しのタブ: たごんのつながり ⇒ 単語のつながり は左が右と同じ読みになる直し）。左の直しが右と同じ読みにも、
前より右に近い読みにもならないなら、その直しは例の打ち違いの直しとして当たっていない（誤った書き換えは紫より悪い）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
行の矢印の組（literal_examples._ARROW_PAIR）のうち、左と右の読みが違い似ている組（右を守る組と同じ決まり）で、
直しが左に掛かり、直した左の読みが右の読みと同じでなく、右との似かたが直す前より上がらないなら、左に掛かる直しだけを
戻し、左を紫にする。切り替え: CN_ARROW_LEFT_KEEP=0 で前のまま。特定の語や文字列には合わせない。
"""
import difflib
import functools
import os

_orig = {}
REASON = '矢印の左の直しが右の形に近づかないので、書き換えずに残しました。打ち違いかもしれません'


def _hira(t):
    try:
        from morphology import tokenize
        r = ''.join((x.reading if x.has_reading else x.surface) for x in tokenize(t))
    except Exception:
        r = t
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in r)


def _bare(t):
    return ''.join(c for c in t if c.isalnum() or 'ぁ' <= c <= 'ゖ' or c in 'ー')


def _ratio(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def filter_result(line, result):
    if os.environ.get('CN_ARROW_LEFT_KEEP') == '0' or os.environ.get('CN_LITERAL_ARROW_RIGHT') == '0':
        return result
    if not isinstance(result, dict) or not isinstance(line, str) or ('→' not in line and '⇒' not in line):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    try:
        import literal_examples as L
    except Exception:
        return result
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    back = []
    for m in L._ARROW_PAIR.finditer(line):
        a, b = m.group(1), m.group(2)
        if a == b or max(len(a), len(b)) > 16:
            continue
        ra, rb = _hira(a), _hira(b)
        if ra == rb or _ratio(ra, rb) < 0.5:
            continue
        s, e = m.span(1)
        mine = [o for o in ops if s <= o[1] and o[2] <= e and (o[1] < e or o[2] > o[1])]
        if not mine or any(o[1] < e and s < o[2] and not (s <= o[1] and o[2] <= e) for o in ops):
            continue
        # 直した左（元の行の左の所に、左に掛かる直しだけを当てた形）
        new_left = []
        k = s
        for o in sorted(mine, key=lambda x: x[1]):
            new_left.append(line[k:o[1]])
            new_left.append(text[o[3]:o[4]])
            k = o[2]
        new_left.append(line[k:e])
        nl = _hira(''.join(new_left))
        if nl == rb or _ratio(nl, rb) > _ratio(ra, rb):
            continue
        if os.environ.get('CN_ARROW_LEFT_SURFACE_NEAR') != '0':
            # 矢印の組は右の括弧（「かぎかっこ」・(ok)）を外して取るので、左の直しで足した括弧は読みの比べで右に近づかない。
            # 記号を除いた読みで比べる。読みは同じでも字が右に近づく直し（糸を察して → 意図を察して ⇒ 意図をさして）も
            # 当たっている（2026-12-10 補正担当、写し比べ 873 の後戻り）。CN_ARROW_LEFT_SURFACE_NEAR=0 で前のまま
            nw = ''.join(new_left)
            if _bare(nl) == _bare(rb) or _ratio(_bare(nl), _bare(rb)) > _ratio(_bare(ra), _bare(rb)) \
                    or _ratio(nw, b) > _ratio(a, b):
                continue
        back.append((s, e, mine))
    if not back:
        return result
    drop = {id(o) for _s, _e, mine in back for o in mine}
    keep_ops = [o for o in ops if id(o) not in drop]
    new = []
    k = 0
    for o in keep_ops:
        new.append(line[k:o[1]])
        new.append(text[o[3]:o[4]])
        k = o[2]
    new.append(line[k:])
    new = ''.join(new)
    out = dict(result)
    ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    det = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 2
           and isinstance(d[1], str) and d[1] and d[1] in new and ops2]
    marks = [(s, e) for s, e, _m in back]
    out.update({'corrected': new, 'changed': bool(ops2), 'details': det,
                'spans': [[o[3], o[4]] for o in ops2], 'original_spans': [[o[1], o[2]] for o in ops2]})
    if not ops2:
        out['odd_spans'] = sorted(set(tuple(x[:2]) for x in result.get('odd_spans') or ()) | set(marks))
        out['odd_reasons'] = list(result.get('odd_reasons') or ()) + [(s, e, REASON) for s, e in marks]
    else:
        # 位置が元の行とずれる所があるので、紫は左の所が元の行と同じ位置に在る時だけ足す
        shift_ok = all(o[2] <= s or o[1] >= e for o in ops2 for s, e in marks) and \
            all(o[4] - o[3] == o[2] - o[1] for o in ops2 if o[2] <= min(s for s, _e in marks))
        if shift_ok:
            out['odd_spans'] = sorted(set(tuple(x[:2]) for x in result.get('odd_spans') or ()) | set(marks))
            out['odd_reasons'] = list(result.get('odd_reasons') or ()) + [(s, e, REASON) for s, e in marks]
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    try:
        return filter_result(line, result)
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
