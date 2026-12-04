# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""1回の確定の打鍵を、文節ごとに分ける（2026-11-06 補正の担当「文節ごとに分けて入れる」）。

IME は1回の確定を文節（春が／来た）に分けて知らせ、打鍵の記録（stroke_keys）は1回の確定ぶんまとめて取れる。
これまでは文節が2つ以上あると、どの打鍵がどの文節か分からないので、打鍵なしで渡していた。
ぴったり合う時だけ分ける（合わなければ None を返し、呼び手は今までどおり打鍵なしで渡す）:
  かな入力  キー1つがかな1字（シフトの間は小書き）、゛゜のキーは前の字に付く。打鍵から組んだかなが文節の読みを
           つないだものと同じ時だけ、文節の読みの字数で切る。
  ローマ字  打った字の並びをかなに戻し（halfwidth.romaji_to_kana）、文節の切れ目でちょうど読みに一致する切り方が
           ただ1つの時だけ切る。, . - のキーは 、 。 ー に1字ずつ読み替える（2026-11-06 補正の担当）。
打鍵の途中に字でないキー（BackSpace・矢印など）があれば分けない（変換の空白・確定の Enter は後ろに付くだけなので、
最後の文節に付ける）。配列が既定（JIS かな・QWERTY）でない時も分けない。"""
import unicodedata

# JIS かな配列: stroke_keys.key_of_keycode の字 → かな（シフトなし／あり）
_PLAIN = dict(zip('1234567890-^¥', 'ぬふあうえおやゆよわほへー'))
_PLAIN.update(zip('qwertyuiop@[', 'たていすかんなにらせ゛゜'))
_PLAIN.update(zip('asdfghjkl;:]', 'ちとしはきくまのりれけむ'))
_PLAIN.update(zip('zxcvbnm,./\\', 'つさそひこみもねるめろ'))
_SHIFTED = dict(zip('34567890ze', 'ぁぅぇぉゃゅょをっぃ'))
_SHIFTED.update({',': '、', '.': '。', '/': '・', '[': '「', ']': '」', '¥': 'ー'})
# US 配列（2026-11-25 13:19Z うにさん「まとめて対応して」・CN_STROKE_SPLIT_US）。記録の字は仮想キーを JIS の刻印で呼んだ
# 名前（stroke_keys.key_of_keycode）なので、英字・数字・, . / - は同じ。記号のキーは US の位置のかな（Microsoft IME の
# 101 キーボードのかな配列）。表が違っていても、組んだかなが読みと合わなければ分けないだけ（今までどおり打鍵なし）
_PLAIN_US = dict(_PLAIN)
for _k in ('^', '¥', '@', '[', ']', ':', ';', '\\'):
    _PLAIN_US.pop(_k, None)
_PLAIN_US.update({'-': 'ほ', ';': 'へ', '[': '゛', ']': '゜', '¥': 'む', ':': 'れ', '^': 'け'})
_SHIFTED_US = dict(zip('34567890ze', 'ぁぅぇぉゃゅょをっぃ'))
_SHIFTED_US.update({',': '、', '.': '。', '/': '・', '[': '「', ']': '」'})


def us_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_STROKE_SPLIT_US') != '0'


def _hira(text):
    try:
        from ime_readings import reading_to_hiragana
        return reading_to_hiragana(text)
    except Exception:
        return text


def _body(strokes):
    """字のキーの並び（番号つき）と、後ろに付く字でないキー。途中に字でないキーがあれば None。"""
    keys = list(strokes)
    lead = 0
    while lead < len(keys) and not keys[lead][0]:
        lead += 1
    end = len(keys)
    while end > lead and not keys[end - 1][0]:
        end -= 1
    body = keys[lead:end]
    if not body or any(not k for k, _ms in body):
        return None
    return lead, end


def _shifted(ms, shifts):
    return any(down <= ms <= up for down, up in shifts or ())


def _kana_units(strokes, shifts, lead, end, tables=None):
    """[(かな1字, その字の打鍵の番号の並び)]。組めないキーがあれば None。tables: (シフトなし, あり)"""
    plain, shifted = tables or (_PLAIN, _SHIFTED)
    units = []
    for i in range(lead, end):
        key, ms = strokes[i]
        ch = (shifted if _shifted(ms, shifts) else plain).get(key)
        if ch is None:
            return None
        if ch in '゛゜':
            if not units:
                return None
            joined = unicodedata.normalize('NFC', units[-1][0] + ('゙' if ch == '゛' else '゚'))
            if len(joined) != 1:
                return None
            units[-1] = (joined, units[-1][1] + [i])
        else:
            units.append((ch, [i]))
    return units


def _pack(strokes, shifts, index_groups, lead, end):
    out = []
    for n, group in enumerate(index_groups):
        idx = list(group)
        if n == 0:
            idx = list(range(0, lead)) + idx
        if n == len(index_groups) - 1:
            idx = idx + list(range(end, len(strokes)))
        keys = tuple(strokes[i] for i in idx)
        times = [ms for _k, ms in keys]
        lo, hi = (min(times), max(times)) if times else (0, -1)
        out.append((keys, tuple(s for s in (shifts or ()) if s[0] <= hi and s[1] >= lo)))
    return out


def split_kana(strokes, shifts, readings, tables=None):
    span = _body(strokes)
    if span is None:
        return None
    lead, end = span
    units = _kana_units(strokes, shifts, lead, end, tables)
    want = [_hira(r) for r in readings]
    if units is None or ''.join(u for u, _i in units) != ''.join(want):
        return None
    groups, at = [], 0
    for r in want:
        groups.append([i for _u, idx in units[at:at + len(r)] for i in idx])
        at += len(r)
    if any(not g for g in groups):
        return None
    return _pack(strokes, shifts, groups, lead, end)


_ROMAJI_MARKS = {',': '、', '.': '。', '-': 'ー'}


def split_romaji(strokes, shifts, readings):
    span = _body(strokes)
    if span is None:
        return None
    lead, end = span
    letters = ''.join(k for k, _ms in strokes[lead:end])
    if not all((c.isascii() and c.isalpha()) or c in _ROMAJI_MARKS for c in letters):
        return None
    # キー1つが1字のまま（切れ目の番号がキーの番号と同じ）
    letters = ''.join(_ROMAJI_MARKS.get(c, c) for c in letters)
    from halfwidth import romaji_to_kana
    want = [_hira(r) for r in readings]
    if romaji_to_kana(letters)[0] != ''.join(want):
        return None
    cuts, start, done = [], 0, ''
    for n, r in enumerate(want[:-1]):
        done += r
        found = [j for j in range(start + 1, len(letters)) if romaji_to_kana(letters[:j])[0] == done
                 and romaji_to_kana(letters[j:])[0] == ''.join(want[n + 1:])]
        if len(found) != 1:
            return None          # 切れ目が決まらない（ん の n・っ の重ね など）
        cuts.append(found[0]); start = found[0]
    bounds = [0] + cuts + [len(letters)]
    groups = [list(range(lead + bounds[k], lead + bounds[k + 1])) for k in range(len(want))]
    if any(not g for g in groups):
        return None
    return _pack(strokes, shifts, groups, lead, end)


def split(strokes, shifts, readings, input_method, spec=None):
    """[(strokes, shifts)] を文節ごとに。分けられなければ None。"""
    if not readings or not strokes:
        return None
    if middle_on():          # 途中に変換のキーがあっても分ける（2026-11-28・CN_STROKE_SPLIT_MIDDLE=0 で下の前の形）
        return _split_middle(strokes, shifts, readings, input_method, spec)[0]
    tables = None
    if spec is not None:
        try:
            layout, _shape, _custom, kana = (tuple(spec) + (None,) * 4)[:4]
            us = layout == 'qwerty_us' and us_on()
            if (layout not in (None, '', 'qwerty_jis') and not us) or (input_method == 'kana' and kana not in (None, '', 'jis')):
                return None
            if us:
                tables = (_PLAIN_US, _SHIFTED_US)
        except Exception:
            return None
    try:
        if input_method == 'kana':
            return split_kana(strokes, shifts, readings, tables)
        if input_method == 'romaji':
            return split_romaji(strokes, shifts, readings)
    except Exception:
        return None
    return None


# --- 途中に変換のキーがある打鍵（2026-11-28・CN_STROKE_SPLIT_MIDDLE）------------------------------------------------
# 続けて打つ変換（かくにん→変換→して→確定）では、打鍵の途中に変換のキーが入る。前の形は途中に字でないキーがあると
# 分けず、その確定の文節は全部打鍵なしになっていた（うにさん 11-28「出るものと出ないもの」・log: keys_split_failed）。
# 並びを変えないキー（typed_kana.KEEPS: 変換の Space・Enter・変換／無変換・F6〜F10）は途中にあっても前の字に付ける。
# かな入力で変換の前の BackSpace は、打った字を1つ消してから合わせる（消した字のキーと BackSpace は前の字に付ける）。
# 字の位置を動かすキー（矢印など）・Delete・Esc・変換の後の BackSpace が途中にあれば今までどおり分けない。
# 最後の字より後ろのキーは、何であっても最後の文節に付く（前の形と同じ）。

def middle_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_STROKE_SPLIT_MIDDLE') != '0'


def _keeps():
    try:
        import typed_kana
        return typed_kana.KEEPS, typed_kana.CONVERTS
    except Exception:
        return frozenset(('space', 'Return')), frozenset(('space',))


def _steps(strokes):
    """(字のキーの番号の並び, 前に付く番号, 後ろに付く番号, 途中の字でないキー [(番号, 種類)])。字が無ければ None。"""
    chars = [i for i, (k, _ms) in enumerate(strokes) if k]
    if not chars:
        return None
    first, last = chars[0], chars[-1]
    middle = [(i, getattr(strokes[i][0], 'name', None)) for i in range(first, last + 1) if not strokes[i][0]]
    return chars, list(range(0, first)), list(range(last + 1, len(strokes))), middle


def _groups_by_units(units, want):
    groups, at = [], 0
    for r in want:
        groups.append(sorted(i for _u, idx in units[at:at + len(r)] for i in idx))
        at += len(r)
    return groups


def _pack_groups(strokes, shifts, groups, lead, tail):
    if any(not g for g in groups):
        return None
    groups = [list(g) for g in groups]
    groups[0] = sorted(lead + groups[0])
    groups[-1] = sorted(groups[-1] + tail)
    out = []
    for idx in groups:
        keys = tuple(strokes[i] for i in idx)
        times = [ms for _k, ms in keys]
        lo, hi = (min(times), max(times)) if times else (0, -1)
        out.append((keys, tuple(s for s in (shifts or ()) if s[0] <= hi and s[1] >= lo)))
    return out


def _split_kana_middle(strokes, shifts, readings, tables=None):
    """(分けた並び, 分けられない理由)。"""
    plain, shifted = tables or (_PLAIN, _SHIFTED)
    steps = _steps(strokes)
    if steps is None:
        return None, 'no_keys'
    chars, lead, tail, _middle = steps
    keeps, converts = _keeps()
    first, last = chars[0], chars[-1]
    units, loose, converted = [], [], False

    def attach(i):
        if units:
            units[-1] = (units[-1][0], units[-1][1] + [i])
        else:
            loose.append(i)
    for i in range(first, last + 1):
        key, ms = strokes[i]
        if key:
            ch = (shifted if _shifted(ms, shifts) else plain).get(key)
            if ch is None:
                return None, 'unknown_key'
            if ch in '゛゜':
                if not units:
                    return None, 'unknown_key'
                joined = unicodedata.normalize('NFC', units[-1][0] + ('゙' if ch == '゛' else '゚'))
                if len(joined) != 1:
                    return None, 'unknown_key'
                units[-1] = (joined, units[-1][1] + [i])
            else:
                units.append((ch, loose + [i]))
                loose = []
            continue
        name = getattr(key, 'name', None)
        if name in keeps:
            converted = converted or name in converts
            attach(i)
        elif name == 'BackSpace' and not converted and units:
            gone = units.pop()
            loose.extend(gone[1])
            attach(i)
        else:
            return None, 'edit_keys'
    lead = lead + loose
    want = [_hira(r) for r in readings]
    if ''.join(u for u, _i in units) != ''.join(want):
        return None, 'reading_differs'
    got = _pack_groups(strokes, shifts, _groups_by_units(units, want), lead, tail)
    return (got, None) if got is not None else (None, 'reading_differs')


def _split_romaji_middle(strokes, shifts, readings):
    steps = _steps(strokes)
    if steps is None:
        return None, 'no_keys'
    chars, lead, tail, middle = steps
    keeps, _converts = _keeps()
    if any(name not in keeps for _i, name in middle):
        return None, 'edit_keys'
    letters = ''.join(strokes[i][0] for i in chars)
    if not all((c.isascii() and c.isalpha()) or c in _ROMAJI_MARKS for c in letters):
        return None, 'unknown_key'
    letters = ''.join(_ROMAJI_MARKS.get(c, c) for c in letters)
    from halfwidth import romaji_to_kana
    want = [_hira(r) for r in readings]
    if romaji_to_kana(letters)[0] != ''.join(want):
        return None, 'reading_differs'
    cuts, start, done = [], 0, ''
    for n, r in enumerate(want[:-1]):
        done += r
        found = [j for j in range(start + 1, len(letters)) if romaji_to_kana(letters[:j])[0] == done
                 and romaji_to_kana(letters[j:])[0] == ''.join(want[n + 1:])]
        if len(found) != 1:
            return None, 'ambiguous'
        cuts.append(found[0]); start = found[0]
    bounds = [0] + cuts + [len(letters)]
    # 字の番号 → 打鍵の番号。途中の字でないキーは前の字の組に付ける
    owner = {}
    for n, i in enumerate(chars):
        owner[i] = n
    groups = [[] for _ in want]

    def group_of(letter):
        for k in range(len(want)):
            if bounds[k] <= letter < bounds[k + 1]:
                return k
        return len(want) - 1
    prev = 0
    for i in range(chars[0], chars[-1] + 1):
        if i in owner:
            prev = group_of(owner[i])
        groups[prev].append(i)
    got = _pack_groups(strokes, shifts, groups, lead, tail)
    return (got, None) if got is not None else (None, 'ambiguous')


def _tables_for(spec, input_method):
    """(使える, かなの表)。配列が既定でない時は使えない。"""
    if spec is None:
        return True, None
    try:
        layout, _shape, _custom, kana = (tuple(spec) + (None,) * 4)[:4]
        us = layout == 'qwerty_us' and us_on()
        if (layout not in (None, '', 'qwerty_jis') and not us) or (input_method == 'kana' and kana not in (None, '', 'jis')):
            return False, None
        return True, ((_PLAIN_US, _SHIFTED_US) if us else None)
    except Exception:
        return False, None


def _split_middle(strokes, shifts, readings, input_method, spec=None):
    if not readings or not strokes:
        return None, 'no_keys'
    ok, tables = _tables_for(spec, input_method)
    if not ok:
        return None, 'layout'
    try:
        if input_method == 'kana':
            return _split_kana_middle(strokes, shifts, readings, tables)
        if input_method == 'romaji':
            return _split_romaji_middle(strokes, shifts, readings)
    except Exception:
        return None, 'error'
    return None, 'method'


def why(strokes, shifts, readings, input_method, spec=None):
    """分けられない理由の符号（分けられれば None）: no_keys / layout / unknown_key / edit_keys / reading_differs /
    ambiguous / method / error。字・打鍵は返さない。"""
    return _split_middle(strokes, shifts, readings, input_method, spec)[1]
