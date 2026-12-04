"""明示した引用例・ユーザーが守った語の字を、補正の全部の段の後でも変えない（2026-11-17）。

corrector の _with_literal_examples は corrector の中の直しだけを包む。その外の段（紫の所の読み直し odd_respell など）は
守った所を知らずに書き換え・紫にしていた（「ぽね」という表記です → ホール、守った がぞせう → 画像）。
一番外で、守った所に掛かる書き換えを原文に戻し、守った所の中の紫を外す。守った所の外の直しはそのまま。
CN_LITERAL_GUARD=0 で前のまま。
曜日を1字ずつ並べた略し方（月水金・火木・土日）も守った所として見る。1字の漢字が並んで続けて置けない形に見えて、
読みを繋いで別の語（ひ＋き → 引き）に書き換えていた（2026-11-28 補正担当、正しい文）。CN_WEEKDAY_LIST_KEEP=0 で見ない。
"""
import difflib
import functools
import os

_orig = {}


def _on():
    return os.environ.get('CN_LITERAL_GUARD') != '0'


_WEEKDAYS = '月火水木金土日'
_NUM_BEFORE = '0123456789０１２３４５６７８９〇一二三四五六七八九十百千毎今来先翌前'


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def weekday_runs(line):
    """曜日の字を2つ以上並べた所（間の ・ は可）の [(開始, 終了)]。前が漢字・数（月の数え）なら見ない。
    後ろは漢字でない字か 曜。"""
    if os.environ.get('CN_WEEKDAY_LIST_KEEP') == '0':
        return []
    out = []
    i, n = 0, len(line)
    while i < n:
        if line[i] not in _WEEKDAYS or (i > 0 and (_kanji(line[i - 1]) or line[i - 1] in _NUM_BEFORE)):
            i += 1
            continue
        j, count = i, 0
        while j < n and (line[j] in _WEEKDAYS or (line[j] == '・' and count and j + 1 < n and line[j + 1] in _WEEKDAYS)):
            count += line[j] in _WEEKDAYS
            j += 1
        if count >= 2 and (j >= n or not _kanji(line[j]) or line[j] == '曜'):
            out.append((i, j))
        i = max(j, i + 1)
    return out


def ranges_of(line, decisions=None):
    from literal_examples import protected_ranges
    ranges = list(protected_ranges(line))
    ranges.extend(weekday_runs(line))
    protected = getattr(decisions, 'protected_list', None)
    if callable(protected):
        for entry in protected() or ():
            word = entry.get('word', '') if isinstance(entry, dict) else ''
            if not isinstance(word, str) or len(word) < 2:
                continue
            pos = line.find(word)
            while pos >= 0:
                ranges.append((pos, pos + len(word)))
                pos = line.find(word, pos + 1)
    return sorted(ranges)


def _hits(a, b, ranges):
    if a == b:
        return any(lo < a < hi for lo, hi in ranges)
    return any(a < hi and lo < b for lo, hi in ranges)


def _reverted_source(line, src, hits):
    """直しの元の字 src が、守って戻した所に掛かる（戻した直しの説明）。直し先の字が行の別の所に在っても説明は残さない
    （A → B の例の行で A を B に直して戻した時、B が行に在るので説明だけ残っていた・2026-12-02・CN_LITERAL_GUARD_SRC=0）。"""
    import os
    if os.environ.get('CN_LITERAL_GUARD_SRC') == '0' or not isinstance(src, str) or not src:
        return False
    pos = line.find(src)
    while pos >= 0:
        if any(pos < b and a < pos + len(src) or (a == b and pos <= a <= pos + len(src)) for a, b in hits):
            return True
        pos = line.find(src, pos + 1)
    return False


def _arrow_kana_face(line, result):
    """「A → B」「A ⇒ B」の A がひらがなだけ（かんたん→歓談）なら、A を同じ読みの漢字に替えただけの直し（かんたん → 簡単）は
    戻す。例の中のかなは書いたままの字（読みの替わる打ち違いの直し すきにん → 確認 は戻さない）。2026-12-03 写しの比べ。
    CN_LITERAL_ARROW_KANA_FACE=0 で前のまま"""
    import os
    if os.environ.get('CN_LITERAL_ARROW_KANA_FACE') == '0' or ('→' not in line and '⇒' not in line):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    try:
        from literal_examples import _ARROW_PAIR
        import kana_keep
    except Exception:
        return result
    spans = [m.span(1) for m in _ARROW_PAIR.finditer(line)
             if len(m.group(1)) >= 2 and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in m.group(1))]
    if not spans:
        return result
    ops = difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes()

    def to_text(i):
        # 元の行の位置 i（字の頭）の直した行での位置。替わった所の中なら None
        for tag, i1, i2, j1, j2 in ops:
            if i1 <= i < i2:
                return j1 + (i - i1) if tag == 'equal' else (j1 if i == i1 else None)
        return len(text) if i >= len(line) else None

    def to_text_end(i):
        # 元の行の位置 i（字の終わり）の直した行での位置
        for tag, i1, i2, j1, j2 in ops:
            if i1 < i <= i2:
                return j1 + (i - i1) if tag == 'equal' else (j2 if i == i2 else None)
        return None
    new = text
    for a, b in sorted(spans, reverse=True):
        ja, jb = to_text(a), to_text_end(b)
        if ja is None or jb is None:
            continue
        seg = text[ja:jb]
        if seg == line[a:b] or new[ja:jb] != seg:
            continue
        try:
            rd = kana_keep._reading(seg)
        except Exception:
            rd = None
        if rd and rd == line[a:b]:
            new = new[:ja] + line[a:b] + new[jb:]
    if new == text:
        return result
    out = dict(result)
    ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out.update({'corrected': new, 'changed': bool(ops2), 'spans': [[o[3], o[4]] for o in ops2],
                'original_spans': [[o[1], o[2]] for o in ops2],
                'details': [d for d in result.get('details') or ()
                            if not (isinstance(d, (list, tuple)) and len(d) >= 2 and isinstance(d[1], str)
                                    and d[1] and d[1] not in new)]})
    return out


def guard(line, result, decisions=None):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    try:
        result = _arrow_kana_face(line, result)
    except Exception:
        pass
    ranges = ranges_of(line, decisions)
    if not ranges:
        return result
    text = result.get('corrected')
    out = dict(result)
    if isinstance(text, str) and text != line:
        ops = difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes()
        wk = weekday_runs(line)

        def _hit(tag, i1, i2, j1, j2):
            # 曜日の並びの端に漢字を足す直し（火木金 → 金庫 の 庫）も並びを変える
            return _hits(i1, i2, ranges) or (tag == 'insert' and any(_kanji(c) for c in text[j1:j2])
                                              and any(lo <= i1 <= hi for lo, hi in wk))
        if any(tag != 'equal' and _hit(tag, i1, i2, j1, j2) for tag, i1, i2, j1, j2 in ops):
            hits = [(i1, i2) for tag, i1, i2, j1, j2 in ops if tag != 'equal' and _hit(tag, i1, i2, j1, j2)]
            new = ''.join(line[i1:i2] if (tag == 'equal' or _hit(tag, i1, i2, j1, j2)) else text[j1:j2]
                          for tag, i1, i2, j1, j2 in ops)
            ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
            out.update({'corrected': new, 'changed': bool(ops2), 'spans': [[o[3], o[4]] for o in ops2],
                        'original_spans': [[o[1], o[2]] for o in ops2],
                        'details': [d for d in result.get('details') or ()
                                    if not (isinstance(d, (list, tuple)) and len(d) >= 2 and isinstance(d[1], str)
                                            and d[1] and (d[1] not in new or _reverted_source(line, d[0], hits)))]})
    for key in ('odd_spans', 'unsure_spans', 'odd_reasons'):
        if key in result:
            out[key] = [x for x in result.get(key) or ()
                        if not (len(x) >= 2 and isinstance(x[0], int) and isinstance(x[1], int)
                                and any(lo <= x[0] and x[1] <= hi for lo, hi in ranges))]
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    try:
        decisions = kwargs.get('decisions', args[2] if len(args) > 2 else None)
        return guard(line, result, decisions)
    except Exception:
        return result


def install():
    import correction_entry as ce
    if 'correct_line' in _orig:
        return
    _orig['correct_line'] = ce.correct_line
    functools.update_wrapper(correct_line, ce.correct_line)
    ce.correct_line = correct_line
