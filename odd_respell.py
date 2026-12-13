# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""
紫の所の読みに、一般の打ち違いの戻しを当てて、行がはっきり自然になる形を1つ選ぶ段（odd_respell・補正担当・
2026-11-01。うにさん 11-01 00:38Z「理由2に取り掛かって」: 紫は付くが直し先が1つに決まらない行）。

前の段は「おかしい所」は見つけて紫にするが、直し先を探すのが1打の置き換えだけの段や、漢字の語の中の打ち違いを
見ない段が多い。ここでは紫の所（語の区切りまで広げる）の読みを打鍵に開き、contextual_repair.key_repairs の一手
（隣のキーへの置き換え・巻き込みの抜き・抜けの足し・二度押し・入れ替わり）を当てる。戻した読みに漢字を置き
（last_keystroke._place_kanji）、行の並びの費用（morphology.path_cost）の安い順に TOP だけ、行の補正をし直して
（run: 後段を通さない補正）紫も迷いも残らないかを見る。

置くのは次がそろうときだけ:
  - 一番の形は、補正し直しても紫も迷いも残らない。
  - 一番の形は、元の行より GAIN 以上軽い（短い行は元の行の費用の GAIN_SHARE でよい）。
  - 二番の形（紫が残る形も含む）より MARGIN 以上軽い。並べば紫のまま。
かな入力だけ（key_repairs はかなの配列の打鍵）。特定の語や文字列には合わせない。
"""
import difflib
from functools import lru_cache

GAIN = 5000
MARGIN = 2500
TOP = 6
STRAY_TOP = int(__import__('os').environ.get('CN_STRAY_TOP', '3'))   # 浮いた ゛゜ の補正し直しの数（前は TOP）
MAX_READ = 12
SCREEN = GAIN      # 補正し直す前の見送り（重さを減らす・答えの決め手ではない）
COMMON_NEW = 520   # 直した所に出る漢字の名詞は、一般の文章の使われやすさの順位がこれ以下（ime_reconvert._rank）
SECOND_FROM = 6    # 2打の戻しは、1打の戻しの費用の安い順にこれだけから広げる
SECOND_TOP = 3     # 2打の戻しで補正し直して見る数
MAX_READINGS = 4   # 紫の所の読みの候補（打った読み・解析の読みの組み合わせ）
ALIGN_PLACE = 40   # 変わらない語の表記を残した形のうち、漢字を置いてみる数
GAIN_SHARE = 0.25  # 短い行では並びの費用そのものが小さく、GAIN（一定の差）に届かない（作った例で 約9,800→5,500）。
                   # 元の行の費用のこの割合だけ軽くなれば足りる（GAIN を超えては求めない・2026-11-01）
WIDEN = 4          # 付く先の無い ゛゜ の前へ広げて読み直す字数（打った読みの記録で戻せなかったとき）


def _hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s or '')


def _is_hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in s)


def _token_readings(t, dict_index):
    """語の読みの候補（確からしい順）。打った読みの記録（kanji_guess.ime_readings_for・PC の IME で確定した読み）を
    先に、次に解析の読み（解析の読みは打った読みと違うことがある: 1字の漢字の訓読み）。字の読みを総当たりで足すと
    でたらめな読みの並びが候補に混ざって選び違えたので足さない（2026-11-01）。"""
    out = []
    if _is_hira(t.surface):
        return [t.surface]
    try:
        from kanji_guess import ime_readings_for
        out.extend(_hira(r) for r in ime_readings_for(t.surface))
    except Exception:
        pass
    if t.has_reading:
        out.append(_hira(t.reading))
    out.extend(_one_kanji_readings(t.surface))
    seen = []
    for r in out:
        if _is_hira(r) and r not in seen:
            seen.append(r)
    return seen[:3]


ONE_KANJI_ALT = 2   # 1字の漢字の語の、解析の読みのほかに見る読みの数


@lru_cache(maxsize=512)
def _one_kanji_readings(surface):
    """1字の漢字の語の、辞書にその字1字の語として載っている読み（費用の安い順に ONE_KANJI_ALT まで）。解析は1字の漢字を
    前後の語に引かれて別の読みで読むことがある（上 を接頭の かみ と読む形・字の音と訓の取り違え）。字の読みを総当たりで足すとでたらめな
    読みの並びが混ざったので、その字1字の語として辞書に在る読みだけを見る（2026-11-01・短い行）。"""
    if len(surface) != 1 or not _kanji(surface):
        return ()
    try:
        import reading_lattice
        reading_lattice.load()
        table = reading_lattice._table
        onkun = _onkun()
    except Exception:
        return ()
    got = []
    for r in onkun.get(surface, ()):
        costs = [c for s, _l, _r, c, _p in table.get(r, ()) if s == surface]
        if costs:
            got.append((min(costs), r))
    got.sort()
    return tuple(r for _c, r in got[:ONE_KANJI_ALT])


@lru_cache(maxsize=1)
def _onkun():
    import json
    import os
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kanji_onkun.json'), encoding='utf-8') as f:
        d = json.load(f)
    return d.get('readings') or {}


def _with_surface(done, x, y, typed):
    """打った読みの記録 typed に、表記から読み直した読み（_surface_readings）を足す。記録が付く先の無い ゛゜ や記号の
    まじる所（IME が記号まじりに変換した所）の記録は、別の打鍵（打ち直す前の打鍵など）の読みのことがあり、記録の読み
    だけでは書くつもりの読みに届かない（2026-11-01 C・補正担当の調べ）。記録の読みを先に、表記の読みを後ろに並べる。"""
    run = done[x:y]
    if not any(c in '゛゜' or not (c.isalnum() or c.isspace()) for c in run):
        return typed[:MAX_READINGS]
    try:
        sr = [r for r in (_surface_readings(run) or ()) if r not in typed]
    except Exception:
        sr = []
    if not sr:
        return typed[:MAX_READINGS]
    keep = max(1, MAX_READINGS - min(2, len(sr)))
    return typed[:keep] + sr[:MAX_READINGS - min(keep, len(typed))]


def _typed_run(done, a, b):
    """紫の所を含む、平仮名と句読点・空白を含まない並び（IME が1度に変換した所: デ゜ン和番号）に、PC で打った読みの
    記録（kanji_guess.ime_readings_for）が在れば (開始, 終了, [打った読み])。記号を含む所も、打った読みからなら
    戻せる（て゛゜んわ… は ゜ を巻き込んで デ゜ン和 と変換される・うにさん 11-01 03:58Z）。無ければ None。"""
    try:
        from kanji_guess import ime_readings_for
    except Exception:
        return None

    def inside(c):
        return not (_is_hira(c) or c.isspace() or c in '。、，．,.！？!?「」『』')

    def lookup(x, y):
        # 句読点まで1度に確定した記録（〜て。）も引く。読みの終わりの句読点は外す（2026-11-01 B）
        got = list(ime_readings_for(done[x:y]) or ())
        if y < len(done) and done[y] in '。、':
            got += [r[:-1] for r in (ime_readings_for(done[x:y + 1]) or ()) if r and r[-1:] in '。、']
        return got
    s, e = a, b
    while s > 0 and inside(done[s - 1]):
        s -= 1
    while e < len(done) and inside(done[e]):
        e += 1
    if s >= e:
        return None
    out = []
    # 1回の確定は後ろのかな（助詞）まで含むことがある（デ゜ン和番号を）。後ろの平仮名まで広げた形も引く
    tail = e
    while tail < len(done) and _is_hira(done[tail]):
        tail += 1
    # 前の平仮名（平仮名の語＋の＋漢字の語）や前の文節（名詞＋が＋次の語）も1回の確定に入ることがある。打ち違いが前の平仮名に在ると、漢字の所だけの読みでは
    # 戻せない。前の平仮名まで広げた形は、広げない形の後で引く（2026-11-01・短い行）
    head = s
    while head > 0 and (_is_hira(done[head - 1]) or inside(done[head - 1])):
        head -= 1
    end = tail
    while end < len(done) and (_is_hira(done[end]) or inside(done[end])):
        end += 1
    tries = [(s, e)] + [(s, t) for t in range(e + 1, end + 1)]
    tries += [(h, t) for h in range(s - 1, head - 1, -1) for t in range(e, end + 1)]
    tries += [(a, b)]
    for x, y in tries:
        try:
            got = lookup(x, y)
        except Exception:
            got = []
        for r in got:
            r = _hira(r)
            if r and len(r) <= MAX_READ + 2 and all('ぁ' <= c <= 'ゖ' or c in 'ー゛゜' for c in r) and r not in out:
                out.append(r)
        if out:
            return x, y, _with_surface(done, x, y, out)
    # 1回の確定が前の字から始まることもある（かなの付いた語の後ろの漢字だけに紫が付き、打った読みの記録はかなの字からの表記に在る形）。
    # 句読点・空白の手前まで、前へ1字ずつ広げた形も引く（記録に在る表記＝その字から1度に確定した所・2026-11-01 B）
    lead = s
    while lead > 0 and e - lead < MAX_READ and not (done[lead - 1].isspace() or done[lead - 1] in '。、，．,.！？!?「」『』'):
        lead -= 1
    for x in range(s - 1, lead - 1, -1):
        for y in range(e, tail + 1):
            try:
                got = lookup(x, y)
            except Exception:
                got = []
            for r in got:
                r = _hira(r)
                if r and len(r) <= MAX_READ + 2 and all('ぁ' <= c <= 'ゖ' or c in 'ー゛゜' for c in r) and r not in out:
                    out.append(r)
            if out:
                return x, y, _with_surface(done, x, y, out)
    if any(c in '゛゜' for c in done[s:e]):
        got = _surface_readings(done[s:e])
        if got:
            return s, e, got
    return None


# JIS 配列でシフトを押した記号 → 同じキーの字（かな入力では、そのキーのかな・小書きのかな）
_JIS_SHIFT_SYMBOL = {'!': '1', '"': '2', '#': '3', '$': '4', '%': '5', '&': '6', "'": '7', '(': '8', ')': '9',
                     '=': '-', '~': '^', '|': '¥', '`': '@', '{': '[', '+': ';', '*': ':', '}': ']', '<': ',',
                     '>': '.', '?': '/', '_': '\\'}


def _key_kana(ch):
    """記号1字 → 同じ物理キーのかな（シフトの記号ならシフトのかなを先に）。無ければ []。"""
    import unicodedata
    try:
        import keyboard_layout, kana_layout
    except Exception:
        return []
    c = unicodedata.normalize('NFKC', ch)
    key, shifted = (_JIS_SHIFT_SYMBOL[c], True) if c in _JIS_SHIFT_SYMBOL else (c, False)
    pos = keyboard_layout.positions().get(key)
    if pos is None:
        return []
    kana = [k for k, p in kana_layout.KANA_POSITIONS.items() if p == pos and 'ぁ' <= k <= 'ゖ']
    small = [k for k in kana if k in 'ぁぃぅぇぉっゃゅょゎ' or k == 'を']
    big = [k for k in kana if k not in small]
    return (small + big) if shifted else (big + small)


def _surface_readings(run):
    """打った読みの記録が無いとき、付く先の無い ゛゜ を含む IME の1文節（ゲ゜）亜 のような形）を、表記から読み直す。
    かなはそのまま、漢字の語は解析の読み、記号は同じキーのかな（かな入力でシフトや ゜ のあとに記号へ化けた字）。
    ゛゜ は残す（後で key_repairs が抜く形を試す）。"""
    import itertools
    from morphology import tokenize
    opts = []
    for t in tokenize(run):
        sf = t.surface
        if all(c in '゛゜' for c in sf):
            opts.append([sf])
        elif all(_is_hira(c) or c in '゛゜' or 'ァ' <= c <= 'ヶ' for c in sf):
            opts.append([_hira(sf)])
        elif t.pos == '記号' or not any(_kanji(c) for c in sf):
            per = []
            for c in sf:
                if c in '゛゜':
                    per.append([c])
                elif _is_hira(_hira(c)):
                    per.append([_hira(c)])
                else:
                    k = _key_kana(c)
                    if not k:
                        return []
                    per.append(k[:2])
            opts.append([''.join(x) for x in itertools.islice(itertools.product(*per), 4)])
        else:
            rs = _token_readings(t, None)
            if not rs:
                return []
            opts.append(rs)
    out = []
    for combo in itertools.islice(itertools.product(*opts), 16):
        rd = ''.join(combo)
        if rd and len(rd) <= MAX_READ and rd not in out:
            out.append(rd)
        if len(out) >= MAX_READINGS:
            break
    return out


def _span_reading(done, a, b, dict_index=None):
    """紫の所を語の区切りまで広げた (開始, 終了, [読み])。読めない語・記号を含めば None。"""
    import itertools
    from morphology import tokenize
    typed = _typed_run(done, a, b)
    if typed:
        return typed
    toks = [t for t in tokenize(done) if t.end > a and t.start < b]
    if not toks:
        return None
    opts = []
    for t in toks:
        if t.pos == '記号':
            return None
        rs = _token_readings(t, dict_index)
        if not rs:
            return None
        opts.append(rs)
    rds = []
    # 紫の所まるごとに打った読みの記録が在れば、それを先に（IME の1文節を打った読み）
    try:
        from kanji_guess import ime_readings_for
        whole = done[toks[0].start:toks[-1].end]
        for r in ime_readings_for(whole):
            r = _hira(r)
            if _is_hira(r) and len(r) <= MAX_READ and r not in rds:
                rds.append(r)
    except Exception:
        pass
    recorded = False
    # 紫の所の中の、漢字を含む語から始まる並び（IME で1度に確定した文節）に打った読みの記録が在れば、その並びは記録の
    # 読みに、ほかの語は解析の読みにした形も先に（紫が欄全体に付き、記録は中の文節だけに在る形・手分けA）
    try:
        from kanji_guess import ime_readings_for
        for i, t in enumerate(toks):
            if not any(_kanji(c) for c in t.surface):
                continue
            for j in range(len(toks) - 1, i - 1, -1):
                if i == 0 and j == len(toks) - 1:
                    continue
                got = [_hira(r) for r in ime_readings_for(done[t.start:toks[j].end])]
                got = [r for r in got if _is_hira(r)]
                if not got:
                    continue
                for r in got[:2]:
                    head = ''.join(o[0] for o in opts[:i])
                    tail = ''.join(o[0] for o in opts[j + 1:])
                    rd = head + r + tail
                    if len(rd) <= MAX_READ and rd not in rds:
                        rds.append(rd)
                        recorded = True
                break
    except Exception:
        pass
    if not recorded and not rds and os.environ.get('CN_RESPELL_IME_REVERSE') != '0':
        # 打った記録の無い行は、紫の所の IME の逆変換の読み（IME がこの表記を出した読み: 二言 を ふたこと）が在れば、
        # それを記録の読みの代わりにする（解析の読み に＋こと からの 伝えのことで が並ばない）。PC の IME が在るときだけ
        # （ime_reconvert が覚えた読み）。2026-11-09 手分けA。CN_RESPELL_IME_REVERSE=0 で前のまま
        try:
            import ime_reconvert as _ir
            r = _ir.ime_reverse_reading(done, toks[0].start, toks[-1].end)
        except Exception:
            r = None
        if r and len(r) <= MAX_READ:
            rds.append(r)
            recorded = True
    if recorded:
        # 打った読みの記録は打った事実なので、記録の在る文節を解析の読みで読んだ形（打っていない読み）は並べない
        return toks[0].start, toks[-1].end, rds[:MAX_READINGS]
    for combo in itertools.islice(itertools.product(*opts), 16):
        rd = ''.join(combo)
        if rd and len(rd) <= MAX_READ and rd not in rds:
            rds.append(rd)
        if len(rds) >= MAX_READINGS:
            break
    if not rds:
        return None
    return toks[0].start, toks[-1].end, rds


def _widened_mark_spans(done, i):
    """付く先の無い ゛゜（done[i]）を含む所を、左へ1字ずつ広げて表記から読み直した [(開始, 終了, [読み])]（短い順）。
    ゛゜ の前の字と並べ違えると（し・へ・ら・゛・る と打つ: ら を へ と ゛ の間に打った）、IME は ゛ を前の字に付けられず、
    ゛゜ と後ろの字だけの所の読みでは元の打鍵に届かない。前のかな・漢字まで読みに入れて key_repairs の入れ替わりを
    当てる（2026-11-01）。句読点・空白・漢字の並びの途中では切らない。"""
    stop = '。、，．,.！？!?「」『』（）()・'
    e = i + 1
    while e < len(done) and not (_is_hira(done[e]) or done[e].isspace() or done[e] in stop):
        e += 1
    out = []
    s = i
    while s > 0 and i - s < WIDEN:
        s -= 1
        c = done[s]
        if c.isspace() or c in stop or c in '゛゜':
            break
        if s > 0 and _kanji(done[s - 1]) and _kanji(c):
            continue
        try:
            rds = _surface_readings(done[s:e])
        except Exception:
            rds = []
        if rds:
            out.append((s, e, rds))
    return out


def _merge_region(line, done0, fixed, s, e):
    """line[s:e] を直した形 fixed（line 全体の直し）の所に、前の段の答え done0 のうち、その所に触れない直し
    （所の外で、端にも接しない）だけを重ねる。所に触れる前の段の直し（゛ の後ろの字を ね に替えた等）は捨てる。"""
    tail = len(line) - e
    if tail < 0 or len(fixed) < s + tail or fixed[:s] != line[:s] or fixed[len(fixed) - tail:] != line[e:]:
        return None
    mid = fixed[s:len(fixed) - tail]
    pieces = []
    pos = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, done0, autojunk=False).get_opcodes():
        if tag == 'equal' or (i1 <= e and i2 >= s):
            continue
        pieces.append((i1, i2, done0[j1:j2]))
    out = []
    for i1, i2, rep in sorted(pieces):
        if i1 < pos:
            return None
        if pos <= s <= i1:
            out.append(line[pos:s] + mid)
            pos = e
        out.append(line[pos:i1] + rep)
        pos = i2
    if pos <= s:
        out.append(line[pos:s] + mid)
        pos = e
    out.append(line[pos:])
    return ''.join(out)


def _voice_mark(line, i):
    """line[i] の ゛゜ が声の表記（あ゛ー・え゛っ: 濁れない字に付けて、後ろが ー・っ・記号・行の終わり）なら True。
    濁れない字でも後ろにかなが続く所（ら゛る）は打ち違いとして見る（2026-11-01 補正担当）。"""
    import unicodedata
    if i == 0:
        return False
    prev = line[i - 1]
    if not ('ぁ' <= prev <= 'ゖ' or 'ァ' <= prev <= 'ヺ'):
        return False
    if len(unicodedata.normalize('NFD', prev)) != 1:
        return False      # ギ゜ のように、もう印の付いた字の後ろは打ち違い
    comb = '\u3099' if line[i] == '゛' else '\u309a'
    if len(unicodedata.normalize('NFC', prev + comb)) == 1:
        return False      # 付けられる字（か゛）は声の表記ではない
    j = i + 1
    while j < len(line) and line[j] in '゛゜':
        j += 1
    return j >= len(line) or line[j] in 'ーっッ〜～…' or not (line[j].isalnum())


def _bare_reading(text):
    """行の読みから ゛゜ と濁点・半濁点を除いた形（印の付け違いを数えずに、打った字が残っているかを比べる）。"""
    import unicodedata
    r = _line_reading(text)
    if r is None:
        return None
    r = unicodedata.normalize('NFD', r)
    return ''.join(c for c in r if c not in '\u3099\u309a゛゜')


def _edit_count(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _base_keeps_more(line, base, new_text, i, out):
    """前の段がもう ゛゜ を片付けて（紫を残さず）、打った字をより多く残した形なら True。
    （印だけを除けば読める行を、印の後ろの字まで替えた別の語にしない・手分けB）"""
    if base == line:
        return False
    m = _to_done(line, base, max(0, i - 2), min(len(line), i + 3))
    if any(c in '゛゜' for c in base):
        return False
    for sp in (out.get('odd_spans') or ()):
        if m is None or (sp[0] < m[1] + 2 and m[0] - 2 < sp[1]):
            return False
    r0, rb, rn = _bare_reading(line), _bare_reading(base), _bare_reading(new_text)
    if None in (r0, rb, rn):
        return False
    return _edit_count(r0, rb) < _edit_count(r0, rn)


def _stray_mark_repair(line, result, run, store, dict_index, context_vec, decided):
    """付く先の無い ゛゜ の所を、元の行（前の段が ゛゜ を別の字に直していても、その前の打った形）から左へ広げて
    読み直し、はっきり自然になる形を1つ選ぶ。前の段の答えより MARGIN 以上軽いときだけ替える。"""
    import morphology
    done0 = result.get('corrected') or line
    marks = [i for i, c in enumerate(line) if c in '゛゜' and not _voice_mark(line, i)]
    if not marks:
        return result
    cur_cost = morphology.path_cost(done0)
    out = result
    for i in reversed(marks):
        # 広げ方ごとに一番の形を出し、いちばん軽い形を採る（゛ と後ろの字だけの短い所の直しより、
        # 前の字まで入れた入れ替わりの直し（しへら゛る → 調べる）が軽いことがある）
        import morphology as _m
        from contextual_repair import key_repairs
        base_line = _m.path_cost(line)
        if base_line is None:
            continue
        # 広げ方ごとの戻しに漢字を置き、全部の中で安い順に TOP だけ補正し直す（広げ方ごとに補正し直すと遅い）
        pool = {}
        for s, e, rds in _widened_mark_spans(line, i):
            if any(x < e and s < y for x, y in (decided or ())):
                break
            tried = set(rds)
            reps = []
            for rd in rds:
                for r in key_repairs(rd, line[:s][-1:], line[e:][:1]):
                    r = getattr(r, 'reading', r)
                    if r and r not in tried:
                        tried.add(r)
                        reps.append(r)
            if os.environ.get('CN_HAND_SHIFT') != '0' and os.environ.get('CN_STRAY_SHIFT') != '0':
                # ゛ を1打に数えた手の位置のずれ（いん゛み → てがみ: 左手が右へ1列、゛ と み はそのまま）も
                # 同じ場で比べる（2026-11-10 全体評価・うに 08:09Z）。CN_STRAY_SHIFT=0 で前のまま
                try:
                    import hand_shift
                    for rd in rds:
                        if rd and len(rd) <= MAX_READ:
                            for r in hand_shift.kana_repairs(rd):
                                if r and r not in tried:
                                    tried.add(r)
                                    reps.append(r)
                except Exception:
                    pass
            try:
                placed = _placed(line, s, e, reps, store, dict_index, context_vec)
            except Exception:
                placed = []
            for c, text, _r in placed:
                if text not in pool or c < pool[text][0]:
                    pool[text] = (c, s, e)
        ranked = sorted(pool.items(), key=lambda x: x[1][0])
        if not ranked or base_line - ranked[0][1][0] < SCREEN:
            continue
        seen = {}
        where = {}
        # 補正し直しは1回ずつ行全体を通す（PC では IME も呼ぶので1行に数分: 2026-11-06 挙動関連担当の測り）。
        # 浮いた ゛゜ の所は、並びの費用で最も軽い STRAY_TOP 個だけ、さらに先頭より SCREEN 以上重いものは見ない
        top = [x for x in ranked[:STRAY_TOP] if x[1][0] - ranked[0][1][0] < SCREEN]
        if os.environ.get('CN_STRAY_TOP_NEAR') != '0':
            # 先頭から MARGIN の内に並ぶ形は、STRAY_TOP を越えても補正し直して比べる（2026-11-17 補正担当: 浮いた ゛ の
            # 所で け・せ・へ が並び、広げ方の違う形が上を埋めて へ の形を見ないまま け の形を採っていた）。並ぶ形を見ずに
            # 決めると打ち違いの数が同じ別の語を選ぶ。数は STRAY_TOP の2倍まで
            for x in ranked[STRAY_TOP:STRAY_TOP * 2]:
                if x[1][0] - ranked[0][1][0] < MARGIN:
                    top.append(x)
        for text, (c, s, e) in top:
            for fx, v in _judge(line, s, e, [text], run, (), True).items():
                if fx not in seen or v[0] < seen[fx][0]:
                    seen[fx] = v
                    where[fx] = (s, e)
        got = _pick(seen)
        if got is None or base_line - got[1] < GAIN:
            continue
        fixed = got[0]
        if _mark_replaced(line, fixed) or _latin_dropped(line, fixed):
            continue
        s, e = where[fixed]
        base = out.get('corrected') or line
        new_text = _merge_region(line, base, fixed, s, e)
        if new_text is None or new_text == base:
            continue
        c_new = morphology.path_cost(new_text)
        c_old = morphology.path_cost(base) if base != done0 else cur_cost
        if c_new is None or (c_old is not None and c_new + MARGIN > c_old):
            continue
        if _base_keeps_more(line, base, new_text, i, out):
            continue
        ops = [o for o in difflib.SequenceMatcher(None, line, new_text, autojunk=False).get_opcodes()
               if o[0] != 'equal']
        new = dict(out)
        gone = line[s:e]
        new.update({'original': line, 'corrected': new_text, 'changed': True,
                    'details': [d for d in (out.get('details') or [])
                                if not (d and isinstance(d[0], str) and d[0] and d[0] in gone)]
                    + [_detail(base, new_text)],
                    'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops]})
        # 前の段の紫・迷いは done の位置。広げた所に掛かるものは消す（位置は直した形の側で見る）
        for key in ('odd_spans', 'unsure_spans'):
            keep = []
            for sp in (out.get(key) or ()):
                if (base == line and sp[0] < max(e, i + 2) and s < sp[1]
                        and os.environ.get('CN_STRAY_MARK_DROP_WIDENED') != '0'):
                    # 広げて読み直した所（しへら゛ → 調べ）と ゛ のすぐ後ろの字に掛かる前の段の紫は、読み直しで済んだので消す（_to_done が
                    # 直した語の途中に写していた: 2026-11-26 補正担当・試験 tests_split_c の 辞書でしへら゛る）
                    continue
                m = _to_done(base, new_text, sp[0], sp[1])
                if m is None:
                    continue
                keep.append(type(sp)((m[0], m[1]) + tuple(sp[2:])) if isinstance(sp, tuple) else [m[0], m[1]] + list(sp[2:]))
            new[key] = keep
        if 'odd_reasons' in out:
            new['odd_reasons'] = [r for r in (out.get('odd_reasons') or ())
                                  if _to_done(base, new_text, r[0], r[1]) is not None]
        out = new
    return out


def _undo_overlap(line, done, a, b):
    """done のうち、元の行の [a, b) に掛かる書き換えだけを元の字に戻した文。戻しても写せなければ None。"""
    parts = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes():
        hit = tag != 'equal' and (i1 < b and a < i2 or (i1 == i2 and a < i1 < b))
        parts.append(line[i1:i2] if hit else done[j1:j2])
    out = ''.join(parts)
    if out == done or _to_done(line, out, a, b) is None:
        return None
    return out


def _to_done(line, done, a, b):
    if line == done:
        return a, b
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes():
        if tag == 'equal' and i1 <= a and b <= i2:
            return a - i1 + j1, b - i1 + j1
    return None


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def _splits_kanji_run(done, fixed, a=None, b=None):
    """漢字の並び（IME が1つの読みから変換した所）の一部の漢字だけを別の漢字に替え、残りの漢字をそのまま残す形か。
    その並びはそのまま打った読み（誤変換 は ごへんかん）から出たもので、1打違いの読み（こへんかん）からなら IME は
    並びごと別の表記にしていた。一部だけ替える戻しは採らない（誤変換→小変換 の形・2026-11-01）。"""
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        if not any(_kanji(c) for c in fixed[j1:j2]) or not any(_kanji(c) for c in done[i1:i2]):
            continue
        left = i1 > 0 and _kanji(done[i1 - 1]) and _kanji(done[i1]) if i1 < len(done) else False
        right = i2 < len(done) and i2 > 0 and _kanji(done[i2]) and _kanji(done[i2 - 1])
        if a is not None:
            # 打った読みの記録から1文節ごと戻すとき（デ゜ン和番号）は、その文節の中に残る漢字も読み直した形
            left = left and not (a <= i1 - 1 < b)
            right = right and not (a <= i2 < b)
        if left or right:
            return True
    return False


def _lattice(alt, a, e, store, dict_index):
    """_place_kanji が置けなかった読み（ぎょうばんごう）に、読みの格子の置き方（kana_lattice_place）で漢字を置く。"""
    memo = getattr(_LINE_MEMO, 'lattice', None)
    key = (alt, id(store), id(dict_index))
    places = memo.get(key) if memo is not None else None
    if places is None:
        try:
            import kana_lattice_place
            places, _ = kana_lattice_place.propose(alt, store, dict_index)
        except Exception:
            return alt
        if memo is not None:
            memo[key] = list(places)
    for s0, e0, f in sorted(places, reverse=True):
        if a <= s0 and e0 <= e:
            alt = alt[:s0] + f + alt[e0:]
    return alt


_JOIN_TEXTS = set()


def _lattice_join(alt, a, e, store, dict_index):
    """読み alt[a:e] を、すぐ後ろの漢字の名詞の読みとつないで身近な1語になれば（しゅうがく＋旅行 → 修学旅行）、
    その1語に置いた行。表記が1つに決まり、後ろの漢字の表記を変えない形だけ。無ければ alt。"""
    try:
        import kana_lattice_place as K
        import last_keystroke as LK
        from morphology import tokenize
    except Exception:
        return alt
    nxt = list(tokenize(alt[e:]))
    if not nxt or nxt[0].pos != '名詞' or not all(_kanji(c) for c in nxt[0].surface) or not nxt[0].reading:
        return alt
    t = nxt[0]
    t_end = e + len(t.surface)
    tail_rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in t.reading)
    rd = alt[a:e]
    if not rd or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in rd):
        return alt
    try:
        faces, _own = K._everyday_faces(rd + tail_rd, store, dict_index, LK)
    except Exception:
        return alt
    faces = [f for f in faces if all(_kanji(c) for c in f) and f.endswith(t.surface) and len(f) > len(t.surface)]
    if len(faces) != 1:
        return alt
    return alt[:a] + faces[0] + alt[t_end:]


@lru_cache(maxsize=64)
def _surface_tokens(done, a=0, b=None):
    """done[a:b] の (語の並び, 語ごとの読み or None)。区切りは行全体の解析で見る（所だけを解析すると がせ＋るい の
    ように区切りが変わる）。行の区切りが a・b に合わなければ所だけで解析する。区切れなければ None。"""
    from morphology import tokenize
    b = len(done) if b is None else b
    face = done[a:b]
    toks = tuple(t for t in tokenize(done) if a <= t.start and t.end <= b)
    if not toks or ''.join(t.surface for t in toks) != face:
        toks = tuple(tokenize(face))
    if not toks or ''.join(t.surface for t in toks) != face:
        return None
    rds = []
    for t in toks:
        if _is_hira(t.surface):
            rds.append(t.surface)
        elif t.has_reading and _is_hira(_hira(t.reading)):
            rds.append(_hira(t.reading))
        else:
            rds.append(None)
    return toks, tuple(rds)


def _kept_edges(done, a, b, typed, r):
    """done[a:b] の語のうち、打った読み typed と戻した読み r の前と後ろで読みの合う語の表記 (前, 後ろ)。"""
    got = _surface_tokens(done, a, b)
    if not got:
        return '', ''
    toks, rds = got
    # 接尾・非自立の1語（ーい｜時 の 時）は、前の語の打ち違いで区切られただけの語。読みが合っても残す表記にしない
    # （残すと、読み全体に置いた漢字の語が「時が替わった形」として外れていた・2026-11-01 B）
    weak = lambda t: (getattr(t, 'pos_sub', '') or '').startswith(('接尾', '非自立'))
    i, at = 0, 0
    while (i < len(toks) and rds[i] and not weak(toks[i]) and typed.startswith(rds[i], at)
           and r.startswith(rds[i], at)):
        at += len(rds[i])
        i += 1
    j, back = len(toks), 0
    while (j > i and rds[j - 1] and not weak(toks[j - 1]) and typed.endswith(rds[j - 1], 0, len(typed) - back)
           and r.endswith(rds[j - 1], 0, len(r) - back) and len(typed) - back - len(rds[j - 1]) >= at
           and len(r) - back - len(rds[j - 1]) >= at):
        back += len(rds[j - 1])
        j -= 1
    return ''.join(t.surface for t in toks[:i]), ''.join(t.surface for t in toks[j:])


def _aligned(done, a, b, typed, r):
    """IME で変換した所（done[a:b]・打った読み typed）の読みを r に戻したとき、読みの変わらない前後の語は変換した表記の
    まま残し、変わった所（とその隣の語まで広げた形）だけかなにした [(行, 置き直す所の開始, 終了, 読み)]。読み全体に漢字を
    置き直すと、長い読みでは置けずにかなのまま残っていた（ほかのしたばあい → ほかにしたばあい・2026-11-01）。"""
    got = _surface_tokens(done, a, b)
    if not got:
        return []
    toks, rds = got
    # 前から読みの合う語・後ろから読みの合う語（打った読みとも戻した読みとも合う所）
    i, at = 0, 0
    while i < len(toks) and rds[i] and typed.startswith(rds[i], at) and r.startswith(rds[i], at):
        at += len(rds[i])
        i += 1
    j, back = len(toks), 0
    while (j > i and rds[j - 1] and typed.endswith(rds[j - 1], 0, len(typed) - back)
           and r.endswith(rds[j - 1], 0, len(r) - back) and len(typed) - back - len(rds[j - 1]) >= at
           and len(r) - back - len(rds[j - 1]) >= at):
        back += len(rds[j - 1])
        j -= 1
    out = []
    wjs = (0, 1)
    if (os.environ.get('CN_RESPELL_ALIGN_VERB') != '0' and j + 1 < len(toks) and toks[j + 1].pos == '動詞'
            and any(_kanji(c) for c in toks[j + 1].surface)):
        # 1つ後ろの語が漢字の動詞（で｜来ました の 来）なら、その動詞まで広げた形も（打ち違いで前の語が崩れると、IME は
        # 続く読み でき を で｜来 と切って変換する・2026-11-26 補正担当）。CN_RESPELL_ALIGN_VERB=0 で前のまま
        wjs = (0, 1, 2)
    for wi in (0, 1):
        for wj in wjs:
            x, y = max(0, i - wi), min(len(toks), j + wj)
            if x >= y:
                continue
            pa = sum(len(rds[k]) for k in range(x)) if all(rds[k] for k in range(x)) else None
            pb = sum(len(rds[k]) for k in range(y, len(toks))) if all(rds[k] for k in range(y, len(toks))) else None
            if pa is None or pb is None or pa + pb > len(r):
                continue
            mid = r[pa:len(r) - pb]
            if not mid:
                continue
            left = done[:a] + ''.join(t.surface for t in toks[:x])
            right = ''.join(t.surface for t in toks[y:]) + done[b:]
            out.append((left + mid + right, len(left), len(left) + len(mid), mid))
    return list(dict.fromkeys(out))


_MISREAD = set()   # 読みの違う漢字が置かれた行（_placed が足し、_judge が further に入れる）
_PARTICLE_KANA = ('で', 'に', 'を', 'は', 'が', 'と', 'へ', 'も', 'の')


def _place_trim(LK, alt, x, y, mid, store, dict_index, context_vec):
    """_place_kanji で [x, y) に漢字を置く。置けなければ、頭の助詞のかな1字（打った読みの記録が助詞から始まる確定:
    で＋でかけた）を外した所に置く（2026-11-01 B）。"""
    for k in range(0, 2 if len(mid) > 2 else 1):
        if k and mid[:k] not in _PARTICLE_KANA:
            continue
        try:
            got = LK._place_kanji(alt, x + k, y, mid[k:], mid[k:], store, dict_index, context_vec, ())
        except Exception:
            got = None
        if got and not (len(got) > 2 and got[2]) and got[0] != alt:
            return got
    return None


def _line_reading(text):
    from morphology import tokenize
    # 行の IME の逆変換の読み（IME がこの行を出した読み: 的買い を まとがい）が在ればそれを先に。解析の読み（てきかい）
    # で測ると、打ち違いの戻しを「行の読みを大きく替える直し」と見誤る（2026-11-09 手分けA）。CN_RESPELL_IME_REVERSE=0
    # 浮いた ゛゜ はかな入力では1打（そのキー）。IME の逆変換はこれを語（まる・てんてん）として読むので、交じる行は
    # 解析の読み（字のまま）で測る（2026-12-02 PC の IME の記録: 浮いた ゜ の行の直しを3打以上の替えと見て戻していた・
    # CN_RESPELL_IME_REVERSE_MARK=0 で前のまま）
    mark = ('\u309b' in text or '\u309c' in text) and os.environ.get('CN_RESPELL_IME_REVERSE_MARK') != '0'
    if mark and os.environ.get('CN_RESPELL_IME_REVERSE') != '0':
        # 逆変換の語ごとに、浮いた ゛゜ だけの語はその字のまま、ほかは IME の読み（名へら゛手 → なへら゛て）
        try:
            import ime_reconvert as _ir
            rw = _ir._IME_REVERSE.get(text)
        except Exception:
            rw = None
        if rw:
            phon, words = rw
            ws = sorted(words, key=lambda w: w[0])
            if ws and ws[0][0] == 0 and ws[-1][1] == len(text) and all(ws[k][1] == ws[k + 1][0] for k in range(len(ws) - 1)):
                parts = []
                for w in ws:
                    src = text[w[0]:w[1]]
                    if src and all(c in '\u309b\u309c' for c in src):
                        parts.append(src)
                    elif any(c in '\u309b\u309c' for c in src):
                        parts = None
                        break
                    else:
                        parts.append(_hira(phon[w[2]:w[3]]))
                if parts:
                    r = ''.join(parts)
                    if all('ぁ' <= c <= 'ゖ' or c in 'ー\u309b\u309c' for c in r):
                        return r
    if os.environ.get('CN_RESPELL_IME_REVERSE') != '0' and text and not mark:
        try:
            import ime_reconvert as _ir
            r = _ir.ime_reverse_reading(text, 0, len(text))
        except Exception:
            r = None
        if r:
            return r
    out = []
    for t in tokenize(text):
        if _is_hira(_hira(t.surface)) or not any(_kanji(c) for c in t.surface):
            out.append(_hira(t.surface))
        elif t.has_reading:
            out.append(_hira(t.reading))
        else:
            return None
    return ''.join(out)


def _stray_mark_extra(field):
    """欄に付く先の無い ゛゜ が在れば 1（その印を抜くのは打ち違いの戻しの1打目で、もう1打の戻しと合わせて2打になる:
    2026-11-03 うに 優先の行・挙動関連担当の切り分け）。無ければ 0。"""
    import os
    if os.environ.get('CN_TYPED_STRAY_MARK') == '0':
        return 0
    try:
        return 1 if _drop_stray_marks(field) != field else 0
    except Exception:
        return 0


def _drop_stray_marks(text):
    """付く先の無い ゛゜（前の字と合わせて1字にならない）を抜いた形。"""
    import unicodedata
    out = []
    for c in text:
        if c in '゛゜':
            prev = out[-1] if out else ''
            comb = unicodedata.normalize('NFC', prev + ('\u3099' if c == '゛' else '\u309a')) if prev else ''
            if len(comb) == 1 and comb != prev:
                out.append(c)
            continue
        out.append(c)
    return ''.join(out)


def _line_reading_alts(text, cap=32):
    """_line_reading の読みの候補。1字の漢字の語は、解析の読み（行 → くだり）のほかにその字の読み（ぎょう・こう）も
    候補にする（2026-11-03 うに 優先の行: 直した 行番号 を くだりばんごう と読んで、打った読みから遠いとして捨てていた）。"""
    from morphology import tokenize
    outs = ['']
    for t in tokenize(text):
        if _is_hira(_hira(t.surface)) or not any(_kanji(c) for c in t.surface):
            opts = [_hira(t.surface)]
        elif t.has_reading:
            opts = [_hira(t.reading)]
            if os.environ.get('CN_FIXED_TYPED_READ') != '0':
                # その表記を打った読みの記録（手数 → てすう）も候補にする。解析の読み（てかず）だけだと、直していない語で
                # 打った読みから離れたと数えていた（2026-11-10 手のずれ 襟数と → 折り返し）。CN_FIXED_TYPED_READ=0 で前のまま
                try:
                    from kanji_guess import ime_readings_for
                    opts += [r for r in (_hira(x) for x in (ime_readings_for(t.surface) or ()))
                             if r and _is_hira(r) and r not in opts]
                except Exception:
                    pass
            if len(t.surface) == 1:
                try:
                    from kanji_onkun import readings_of
                    opts += [r for r in readings_of(t.surface) if r and r not in opts]
                except Exception:
                    pass
        else:
            return []
        outs = [o + r for o in outs for r in opts][:cap]
    return outs


def _reads_as(seg, r, allowed=()):
    """漢字を置いた所が、戻した読み（か、ほかの戻しの読み）のとおりに読めるか（戻した読みと違う読みの漢字が置かれると
    （読みの一部が別の読みの漢字に置かれる形）、読みの違う候補が並んで、正しい直しが二番と離れずに紫のまま残っていた・
    2026-11-01 B）。置き方が二度押しの字を1つにまとめた形（同じかなが3つ続く読みから1つ落とした語）は通す。
    読めない字が在れば確かめられないので通す。"""
    try:
        got = _line_reading(seg)
    except Exception:
        return True
    if got is None:
        return True
    if got == r or got in allowed:
        return True
    if any(r[i] == r[i + 1] and r[:i] + r[i + 1:] == got for i in range(len(r) - 1)):
        return True
    # 解析が読み違える置き方（まが に置いた 曲が を 曲＋が と切って きょくが と読む）: 読みの表にその読みの表記として
    # そのまま在れば通す（読みの違う候補を外すと、並ぶはずの形が消えて、決められない行を決めてしまった・2026-11-01 B）
    try:
        import reading_lattice
        reading_lattice.load()
        return any(row[0] == seg for row in reading_lattice._table.get(r, ()))
    except Exception:
        return False


def _lattice_misread(text, done, a, b, r, allowed=()):
    """ローマ字の道で、格子が置いた所（text の、done[a:b] を読み r に置いた所）が r に読めないか。格子は読みと違う表記を
    置くことがあり（じかくへんか に 時間変化）、正しい行 比較変化 を 時間変化 に書き換えていた（2026-12-10 ローマ字の
    誤字担当・写しのタブの正しい行をローマ字の行として通した時）。解析が1字の漢字を別の音で読む置き方は、字の読み
    （_line_reading_alts）で読めれば通す。かなの道は今まで通り確かめない。CN_ROMAJI_LATTICE_READ=0 で前のまま"""
    if not ROMAJI_PLACING.get() or os.environ.get('CN_ROMAJI_LATTICE_READ') == '0' or not _is_hira(r):
        return False
    seg = text[a:len(text) - (len(done) - b)]
    if not seg or _reads_as(seg, r, allowed):
        return False
    try:
        alts = _line_reading_alts(seg)
    except Exception:
        return False
    return bool(alts) and r not in alts


def _placed(done, a, b, readings, store, dict_index, context_vec, src=None, allowed=()):
    """[(並びの費用, 漢字を置いた行, 読み)]（安い順）。src: 戻した読み → 元の読み（打った読み・解析の読み）。在れば、
    読みの変わらない語の表記を残した形も比べる。"""
    import morphology
    import last_keystroke as LK
    if len(_MISREAD) > 2000:
        _MISREAD.clear()
    pre = []
    kana = []
    for r in readings:
        alt = done[:a] + r + done[b:]
        got = _place_trim(LK, alt, a, a + len(r), r, store, dict_index, context_vec)
        text = got[0] if got and not (len(got) > 2 and got[2]) else alt
        from_lattice = False
        if text == alt:
            text = _lattice(alt, a, a + len(r), store, dict_index)
            from_lattice = text != alt
        # 読みの違う漢字が置かれた形は採らない（下の、読みの変わらない語を残して置き直す形は見る・2026-11-01 B）。
        # 格子の置き方は読みの区切りごとにその読みの表記を置くので確かめない（解析は1字の漢字を別の音で
        # 読むことがあり、格子が正しい読みの区切りに置いた形まで外していた・2026-11-01 C）
        bad = text != alt and not from_lattice and not _reads_as(text[a:len(text) - (len(done) - b)], r, allowed)
        if from_lattice and _lattice_misread(text, done, a, b, r, allowed):
            bad = True
        # 読みの変わらない前後の語の表記を、読み全体に置き直した形が別の漢字に替えていれば（見せ→魅せ）、その形は採らず
        # 表記を残した形で比べる（手分けA）
        moved = False
        # ゛゜・記号まじりの1文節（IME が付く先の無い印や記号のまま変換した所）は、中の漢字も読み違えて置かれたもので、
        # 格子で読み全体に置き直した形を、前後の漢字を替えたとして外さない（2026-11-01 C）
        garbled = from_lattice and any(ch in '゛゜' or not ch.isalnum() for ch in done[a:b])
        if text != alt and not bad and not garbled and src and r in src:
            left, right = _kept_edges(done, a, b, src[r], r)
            moved = ((any(_kanji(c) for c in left) and text[a:a + len(left)] != left)
                     or (any(_kanji(c) for c in right) and not text.endswith(right + done[b:])))
        # 漢字を置いた形でも、元の変換した所より漢字が増えない（頭の語にだけ置けて後ろがかなのまま: 見て＋へんしんを）ときも、
        # 読みの変わらない語を残して変わった所に置き直す形を比べる（2026-11-01 B）
        lost = (text != alt and not bad and not moved
                and sum(1 for c in text if _kanji(c)) <= sum(1 for c in done if _kanji(c)))
        if not moved and not bad:
            c = morphology.path_cost(text)
            if c is not None:
                pre.append((c, text, r))
        # 置けたのが読みの一部だけで、かなが残った（頭のかなの語が置けず後ろの語だけ漢字になった形）ときは、
        # 読みの格子の置き方（読み全体の区切りで置く）も競わせる（2026-11-01 C）
        if text != alt and any(_is_hira(ch) for ch in text[a:len(text) - (len(done) - b)]):
            lat = _lattice(alt, a, a + len(r), store, dict_index)
            # 格子は読みの区切りごとにその読みの表記を置くので、読みの確かめ（解析の読み: 行＝こう）は掛けない
            if lat not in (alt, text) and not _lattice_misread(lat, done, a, b, r, allowed):
                c = morphology.path_cost(lat)
                if c is not None:
                    pre.append((c, lat, r))
            # 読みのすぐ後ろが閉じ括弧・句読点（「さいだいか」は）だと、格子は読みの終わりを文の終わりとして切る（最大＋か
            # の終助詞）。文は括弧の後ろへ続くので、助詞を仮に続けた並びでも切って比べる（さいだいかは → 最大化）。
            # CN_RESPELL_NOT_END=0 で見ない
            nxt = done[b:b + 1]
            if nxt and nxt in '」』）)】、，,' and os.environ.get('CN_RESPELL_NOT_END') != '0':
                probe = _lattice(alt[:a + len(r)] + 'は', a, a + len(r), store, dict_index)
                if probe.endswith('は') and probe[:-1] != alt[:a + len(r)]:
                    lat2 = probe[:-1] + alt[a + len(r):]
                    if lat2 not in (alt, text, lat) and not _lattice_misread(lat2, done, a, b, r, allowed):
                        c = morphology.path_cost(lat2)
                        if c is not None:
                            pre.append((c, lat2, r))
        nxt = done[b:b + 1]
        # 後ろの漢字の語とつないで1語になる置き方（しゅうがく｜旅行 → 修学旅行）も比べる。読みだけでは表記が
        # 決まらない語（修学・就学）も、続く語とつなぐと決まる。CN_RESPELL_JOIN_NEXT=0 で見ない
        if nxt and _kanji(nxt) and os.environ.get('CN_RESPELL_JOIN_NEXT') != '0':
            lat3 = _lattice_join(alt, a, a + len(r), store, dict_index)
            if lat3 not in (alt, text):
                if len(_JOIN_TEXTS) > 500:
                    _JOIN_TEXTS.clear()
                _JOIN_TEXTS.add(lat3)
                c = morphology.path_cost(lat3)
                if c is not None:
                    pre.append((c, lat3, r))
        # 読み全体に漢字を置けずかなのまま残ったときだけ、読みの変わらない語の表記を残した形も比べる
        # （置けた読みに足すと、同じ語の置き違い（田和番号）が二番に並んで決められなくなった）
        if (text == alt or moved or bad or lost) and src and r in src:
            for alt2, x, y, mid in _aligned(done, a, b, src[r], r):
                c2 = morphology.path_cost(alt2)
                if c2 is not None:
                    kana.append((c2, alt2, x, y, mid, r))
    # 置き直す所に漢字を置くのは、かなのままの並びの費用の安い順に ALIGN_PLACE だけ（全部に置くと1か所 数秒掛かった）
    kana.sort(key=lambda k: k[0])
    for n, (c, alt, x, y, mid, r) in enumerate(kana):
        pre.append((c, alt, r))
        if n >= ALIGN_PLACE:
            continue
        got = _place_trim(LK, alt, x, y, mid, store, dict_index, context_vec)
        if got and not (len(got) > 2 and got[2]) and got[0] != alt:
            c2 = morphology.path_cost(got[0])
            if c2 is not None:
                pre.append((c2, got[0], r))
                if not _reads_as(got[0][x:len(got[0]) - (len(alt) - y)], mid, allowed):
                    # 読みの違う漢字が置かれた形（だん に 弾 を置いて はじけた と読む形）: 一番より安いときだけ並ぶ形として
                    # 数える（_pick の further と同じ。2026-11-01 B）
                    _MISREAD.add(got[0])
    pre.sort()
    seen = set()
    return [x for x in pre if not (x[1] in seen or seen.add(x[1]))]


def _judge(done, a, b, texts, run, other_odd, typed=False):
    """{直した行: (費用, 紫が残らないか)}。"""
    import morphology
    import time
    seen = _Seen()
    deferred = DEFER_TWO.get()
    t0 = time.monotonic()
    brk = os.environ.get('CN_JUDGE_BREAK', '0')
    brk = int(brk) if brk.isdigit() else None      # CN_JUDGE_BREAK=off で前のまま（全部を補正し直す）
    for n, text in enumerate(texts):
        # 候補は置いた時点の費用の安い順。一番（紫なし）が出て、次の候補の費用から brk を引いても一番＋MARGIN に
        # 届かないなら、残りは補正し直さない（うに 11-07「有力な候補がでたらそこで Break」・切り替え CN_JUDGE_BREAK）
        if brk is not None and n and seen:
            oks = [c for c, ok in seen.values() if ok]
            rest = [morphology.path_cost(t) for t in texts[n:]]
            if oks and None not in rest and min(rest) - brk >= min(oks) + MARGIN:
                break
        # 打鍵中の行（defer_heavy）で、行全体の補正し直し1回が重い（長い行で数秒〜）なら、残りは手が止まってから
        # （答えは変えない: 後回しにした印を付け、呼び手が defer_heavy=False で解き直す・挙動関連担当の測り 2026-11-02）
        if deferred is not None and n and time.monotonic() - t0 > JUDGE_DEFER_SEC:
            deferred.append('odd_respell_judge')
            return _Seen()
        try:
            g = run(text)
        except Exception:
            continue
        if not isinstance(g, dict):
            continue
        fixed = g.get('corrected') or text
        if _splits_kanji_run(done, fixed, *((a, b) if typed else ())):
            continue
        cost = morphology.path_cost(fixed)
        if cost is None or fixed == done:
            continue
        # 戻した所の外に残る紫が、もとから在ったほかの紫と同じ所なら、この所の直しとしては紫が残らない
        shift = len(text) - len(done)
        tail = len(text) - (len(done) - b)
        ok = True
        for sp in list(g.get('odd_spans') or ()) + list(g.get('unsure_spans') or ()):
            x, y = sp[0], sp[1]
            if y <= a and (x, y) in other_odd:
                continue
            if x >= tail and (x - shift, y - shift) in other_odd:
                continue
            ok = False
            break
        if not ok and fixed != text and not any(
                not ((sp[1] <= a and tuple(sp[:2]) in other_odd)) for sp in (g.get('odd_spans') or ())):
            # 迷い（直し先の決まらない所）だけが残り、補正し直しが替えた形（かなに漢字を置いた行）をもう1度通すと
            # 紫も迷いも残らず変わらないなら、その迷いは置き方の迷いで、戻した形は落ち着いている（2026-11-01・かなの行）
            try:
                g2 = run(fixed)
            except Exception:
                g2 = None
            if (isinstance(g2, dict) and (g2.get('corrected') or fixed) == fixed
                    and not g2.get('odd_spans') and not g2.get('unsure_spans')):
                ok = True
        # 後ろの漢字の語とつないで辞書の1語に決まった形（修学旅行）は、頭の語だけ稀（修学）でも稀な語の置き違いではない
        if ok and fixed not in _JOIN_TEXTS and _rare_new_noun(done, fixed):
            ok = False        # 競う形としては残す
        if fixed not in seen or cost < seen[fixed][0]:
            seen[fixed] = (cost, ok)
            if fixed != text:
                seen.came[fixed] = text
            if text in _MISREAD or (fixed != text and not _same_reading(fixed, text)):
                # 補正し直しが読みを替えずに漢字を置いただけ（ばあい→場合）なら、もう1か所の直しではない（手分けA）
                seen.further.add(fixed)
                seen.source[fixed] = text
            else:
                seen.further.discard(fixed)
        elif text not in _MISREAD and (fixed == text or _same_reading(fixed, text)) and ok == seen[fixed][1]:
            # 同じ行に戻しだけで届く形が在れば、重ねた直しの形とは見ない（ぬ を足して抜いた形と、ふ を抜いた形が同じ行・手分けA）
            seen.further.discard(fixed)
            seen.source.pop(fixed, None)
    return seen


def _typed_noun_kept(done, fixed, t):
    """fixed の語 t の字がみな、done の同じ字のまま（差の所の外）残っているか。"""
    try:
        sm = difflib.SequenceMatcher(None, done, fixed, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == 'equal' and j1 <= t.start and t.end <= j2:
                return True
    except Exception:
        return False
    return False


def _rare_new_noun(done, fixed):
    """直した所に、一般の文章でめったに使わない漢字の名詞が出るか（短いかなの行が稀な漢字の語に替わる形: 短い行では並びの費用が
    稀な語を好む・2026-11-01）。"""
    try:
        import ime_reconvert
        from morphology import tokenize
    except Exception:
        return False
    spans = [(j1, j2) for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes()
             if tag != 'equal']
    for t in tokenize(fixed):
        if t.pos != '名詞' or not any(_kanji(c) for c in t.surface):
            continue
        if not any(x < t.end and t.start < max(y, x + 1) for x, y in spans):
            continue
        if os.environ.get('CN_RARE_NEW_TYPED') != '0' and _typed_noun_kept(done, fixed, t):
            # 打ったままの名詞（会計のｄ締め切り の 締め切り: 前の英字を消しただけ）は直しで出た語ではない（2026-12-10
            # ローマ字の巻き込み）。CN_RARE_NEW_TYPED=0 で前のまま
            continue
        if ime_reconvert._rank(t.surface) > COMMON_NEW:
            # 文章では仮名書きが多く頻度は低くても、身近な語と判定済みの名詞（物差し: 普段はものさし と書く）は稀な語ではない
            # （うに 11-10 手のずれ ねりさし→ものさし）。CN_RARE_EVERYDAY=0 で前のまま
            if os.environ.get('CN_RARE_EVERYDAY') != '0' and _IN_SHIFT[0]:
                try:
                    import kango_tier
                    if kango_tier.known_usage_tier(t.surface) == 1:
                        continue
                except Exception:
                    pass
            return True
    return False


def _same_reading(x, y):
    """2つの行が同じ読みか（漢字を置いただけの違いか）。読めなければ違うと見る。"""
    try:
        rx, ry = _line_reading(x), _line_reading(y)
    except Exception:
        return False
    return rx is not None and rx == ry


class _Seen(dict):
    """_judge の答え。further: 補正し直しでさらに替わった行（1打の戻しの上に、もう1か所の直しが重なった形）。"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.further = set()
        self.source = {}     # further の行 → 補正し直す前の行（戻しを当てただけの行）
        self.came = {}       # 補正し直した行 → 戻しを当てただけの行（読みの同じ置き換えも含む）


def _stacked_inside(done, a, b, seen, best, rds=()):
    """一番の形が、戻しを当てた行に補正し直しがもう1か所の読みの直しを重ねた形で、その重ねた直しが紫の所の中にあるか。
    同じ所に別々の段の直しが2つ重なった形は、2打の戻しを1つの段が選んだのと同じで根拠が弱い（作った形: 1打を抜いた読みに、
    補正し直しが同じ所の別の1字を重ねて替え、2打替えた語になった・手分けA）。決めずに紫に残す。"""
    if best not in getattr(seen, 'further', ()):
        return False
    text = getattr(seen, 'source', {}).get(best)
    if not text:
        return False
    end = b + (len(text) - len(done))       # 戻しを当てた行での紫の所の終わり
    try:
        rt, rb = _line_reading(text), _line_reading(best)
    except Exception:
        return False
    if not rt or not rb or rt == rb:
        return False
    # 一番の行の読みが、紫の所の読みの1打の戻しで届く読みなら、重ねた形ではない（別の道で同じ行になっただけ）
    try:
        from contextual_repair import key_repairs
        head, tail = _line_reading(done[:a]) if a else '', _line_reading(done[b:]) if b < len(done) else ''
        if head is not None and tail is not None:
            for rd in rds or ():
                for r in key_repairs(rd, done[:a][-1:], done[b:][:1]):
                    if head + getattr(r, 'reading', r) + tail == rb:
                        return False
    except Exception:
        pass
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, text, best, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        if not _same_reading(text[i1:i2] or ' ', best[j1:j2] or ' ') and i1 < end and a < max(i2, i1 + 1):
            return True
    return False


def _untouched(done, text, a, b):
    """text が done の [a, b) の字をそのまま残し、ほかの所だけを替えた形か"""
    ops = [o for o in difflib.SequenceMatcher(None, done, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    return bool(ops) and all(o[2] <= a or o[1] >= b for o in ops)


def _adds_far_edit(done, best, t):
    """読みで見て、t が 1打の形 best の直しをそのまま含み、best が打ったままにした所をさらに替えた形か
    （きりがないようなも: best ようにも に、が→かけ を重ねた 切り掛けないようにも）"""
    try:
        rd, rb, rt = _line_reading(done), _line_reading(best), _line_reading(t)
    except Exception:
        return False
    if not rd or not rb or not rt or rb == rt:
        return False
    sm = difflib.SequenceMatcher(None, rd, rb, autojunk=False)
    kept = set()
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            kept.update(range(j1, j2))
    ops = [o for o in difflib.SequenceMatcher(None, rb, rt, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    for tag, i1, i2, j1, j2 in ops:
        span = range(i1, i2) if i2 > i1 else range(max(0, i1 - 1), min(len(rb), i1 + 1))
        if not all(k in kept for k in span):
            return False
    return True


def _he_without_verb(text):
    """行に、後ろ（の を除く）に動詞の無い格助詞の へ が在るか（東京へ行く・東京へのお土産 は無い）。"""
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return False
    for k, t in enumerate(toks):
        if t.surface != 'へ' or t.pos != '助詞' or not str(t.pos_sub or '').startswith('格助詞'):
            continue
        rest = toks[k + 1:]
        if rest and rest[0].surface == 'の':
            continue
        if not any(x.pos == '動詞' for x in rest) and any(x.pos != '記号' for x in rest):
            return True
    return False


def _pick(seen, margin=MARGIN):
    """一番が紫なしで、二番と margin 以上離れていれば (行, 費用)。
    一番が戻しのまま（補正し直しで替わらない）なら、補正し直しでさらに替わった形（戻しの上にもう1か所の直しが重なる）
    は、一番より軽いときだけ並ぶ形として数える（2か所を替えたかなの形が1か所の形と費用で並んで、正しい1打の直しが
    紫に残っていた・2026-11-01 B）。"""
    if not seen:
        return None
    further = getattr(seen, 'further', ())
    ranked = sorted(seen.items(), key=lambda x: x[1][0])
    if len(ranked) >= 2 and os.environ.get('CN_PICK_HE_VERB') != '0':
        # 格助詞の へ（行き先）は後ろに動詞の述語が要る。後ろに動詞の無い へ の形（面談へ午後からです）は、並ぶ形の
        # 片方だけなら外す（2026-11-26 補正担当: bench の 面談ｈｗ で は と へ が並び、へ を採っていた）。CN_PICK_HE_VERB=0 で前のまま
        bad = {x[0] for x in ranked if _he_without_verb(x[0])}
        if bad and len(bad) < len(ranked):
            ranked = [x for x in ranked if x[0] not in bad]
    best, (cost, ok) = ranked[0]
    if not ok and os.environ.get('CN_PICK_SAME_READING_OK') != '0':
        # 一番が紫の残る形（稀な語の置き違い: 来襲）でも、同じ読みで紫の残らない形（来週）が在れば、打った読みは同じで
        # 表記の選び違いだけなので、それを一番とする（2026-11-10 1.18.2 ローマ字の画面: 同じ読みの2つが並んで紫のままだった）
        try:
            want = _line_reading(best)
            alt = [x for x in ranked[1:] if x[1][1] and want is not None and _line_reading(x[0]) == want]
        except Exception:
            alt = []
        if alt:
            ranked = [alt[0]] + [x for x in ranked if x is not alt[0]
                                 and not (not x[1][1] and _line_reading(x[0]) == want)]
            best, (cost, ok) = ranked[0]
    if not ok:
        if os.environ.get('CN_PICK_NGRAM_OK') != '0':
            # 一番が紫の残る形でも、紫の残らない形が2つ以上 MARGIN 以内に並ぶなら、直した所の前後の読みの3連で
            # はっきり勝つ1つを採る（2026-11-16 うに「前後2文字から次の1文字」: 切りがないようにも／ようなね）。
            # 紫の残らない形が1つだけなら今まで通り（費用の一番が紫のままの行）。CN_PICK_NGRAM_OK=0 で前のまま
            oks = [x for x in ranked if x[1][1]]
            # 紫の残る一番より MARGIN 以上重い形は比べない（一番の 玉ねぎ が紫のままで、ずっと重い たんまねぎ を採っていた）
            near = [x for x in oks if x[1][0] - oks[0][1][0] < margin] if oks else []
            if len(near) >= 2:
                win = _ngram_winner([x[0] for x in near])
                if win is not None and dict(near)[win][0] - cost < margin:
                    _NGRAM_PICKED[0] = True
                    return win, dict(near)[win][0]
        return None
    rivals = [x for x in ranked[1:] if not (best not in further and x[0] in further)]
    if os.environ.get('CN_PICK_OK_RIVAL') != '0':
        # 補正し直しても紫が残る形（ここでひゅう辞 → 給仕: 入口がなお異様と見る形）は、紫の残らない一番より重いなら
        # 並ぶ形として数えない（2026-11-13 補正担当: 1打で ひょうじ → 表示 が紫なしで一番なのに、紫の残る二番と並んで
        # 紫のままだった）。CN_PICK_OK_RIVAL=0 で前のまま
        rivals = [x for x in rivals if x[1][1] or x[1][0] < cost]
    # 一番と読みが同じで書き方だけ違う形（漢字を置いた形とかなのままの形）は、並ぶ形ではなく同じ答え
    # （一番に漢字を置いた形、二番が同じ読みのかなのままで、離れずに紫に残っていた・2026-11-01 B）
    if rivals:
        try:
            want = _line_reading(best)
            same = [x for x in rivals if want is not None and x[1][1] and _line_reading(x[0]) == want]
            rivals = [x for x in rivals if x not in same]
            # 同じ読みの形のうち、漢字を置いた形を採る（かなのままのほうが費用が安くても、IME で変換した所は漢字。
            # かなで書いた和語は後の kana_keep がかなに戻す）
            kanji = lambda t: sum(1 for c in t if _kanji(c))
            for x in same:
                if kanji(x[0]) > kanji(best):
                    best, cost = x[0], x[1][0]
                elif (kanji(x[0]) == kanji(best) and x[1][0] - cost < margin
                      and os.environ.get('CN_PICK_COMMON_FACE') != '0' and _commoner_face(x[0], best)):
                    # 同じ読みで漢字の数も同じ表記が並ぶ（来襲／来週）なら、身近な語の表記（打った読みは同じで、選び違いは
                    # IME の候補の順）。2026-11-10 1.18.2 ローマ字の画面: PC で 来襲 を採っていた。CN_PICK_COMMON_FACE=0 で前のまま
                    best, cost = x[0], x[1][0]
        except Exception:
            pass
    if rivals and rivals[0][1][0] - cost < margin and os.environ.get('CN_PICK_NGRAM') != '0':
        # 並んだ形を、直した所の前後2字から次の1字を見る読みの3連（ngram_yomi）で比べる（2026-11-16 うに「前後2文字から
        # 次の1文字を予想する」: きりがないようなも で ようにも と、も を消した ような が並んで紫のままだった）。
        # 窓の3連1つあたりで NGRAM_GAP 以上はっきり良い形が、並ぶ形すべてに勝つときだけ採る。CN_PICK_NGRAM=0 で前のまま
        near = [x for x in rivals if x[1][1] and x[1][0] - cost < margin]
        if near and len(near) == len([x for x in rivals if x[1][0] - cost < margin]):
            win = _ngram_winner([best] + [x[0] for x in near])
            if win is not None:
                if (win != best and ROMAJI_PLACING.get()
                        and os.environ.get('CN_ROMAJI_NGRAM_OVER_BEST') != '0'):
                    # ローマ字の読み直しで、費用の一番（紫なし）より重い形を読みの3連だけで採らない。並ぶなら紫
                    # （2026-12-10 ローマ字の誤字担当: 誕生日に → 誕生日一・割れて → 洗えて・食事 → 紹介 など、
                    # 3連が一番を覆した形が誤った書き換えの約1割）。CN_ROMAJI_NGRAM_OVER_BEST=0 で前のまま
                    return None
                _NGRAM_PICKED[0] = True
                if win != best:
                    cost = dict(near)[win][0] if win in dict(near) else cost
                return win, cost
    if rivals and rivals[0][1][0] - cost < margin:
        # 一番と二番が同じ所の助詞1字だけの違い（会は・会と: どちらも1打違い）なら、例文の組で決める
        win = _particle_rival(best, rivals[0][0]) if rivals[0][1][1] else None
        if win is None:
            return None
        k = next(i for i, (c, d) in enumerate(zip(best, rivals[0][0])) if c != d)
        if win != best:
            best, cost = win, rivals[0][1][0]
        # 同じ所の字を抜いた形（会を・会へ に対する 会）は、打った字が在る所なので、助詞の組で決めた形と並べない
        rest = [x for x in rivals[1:] if x[0] != best and x[0] != best[:k] + best[k + 1:]]
        if rest and rest[0][1][0] - cost < margin:
            return None
    return best, cost


NGRAM_GAP = 0.8
NGRAM_NEED = 0.9    # 3連で勝った形は、行が軽くなる幅をこれだけ緩める
_NGRAM_PICKED = [False]


def _ngram_window(r, a, b):
    """読み r の [a, b) を直した所として、前2字から次の1字の対数確率を、直した所から後ろ2字（行の終わりを含む）まで平均"""
    import math
    try:
        import ngram_yomi as Y
        dist = Y._all_next_distributions()
    except Exception:
        return None
    s = '^^' + r + '$'
    vals = []
    for i in range(a + 2, min(len(s), b + 2 + 2)):
        o = dist.get(s[i - 2:i])
        if not o:
            continue
        t = sum(o.values())
        vals.append(math.log((o.get(s[i], 0) + 1.0) / (t + len(o) + 1.0)))
    return sum(vals) / len(vals) if vals else None


def _ngram_winner(texts):
    """並んだ行のうち、読みの違う所の窓の3連が、ほかのどれよりも NGRAM_GAP 以上良い1つ。決まらなければ None"""
    reads = []
    for t in texts:
        r = _line_reading(t)
        if not r:
            return None
        reads.append(r)
    if len(set(reads)) < len(reads):
        return None
    p = 0
    while all(len(r) > p for r in reads) and len(set(r[p] for r in reads)) == 1:
        p += 1
    q = 0
    while all(len(r) - q > p for r in reads) and len(set(r[len(r) - 1 - q] for r in reads)) == 1:
        q += 1
    scores = []
    for r in reads:
        v = _ngram_window(r, p, len(r) - q)
        if v is None:
            return None
        scores.append(v)
    if os.environ.get('CN_PICK_NGRAM_TEXT') != '0':
        # 書いた形の文字3連（charngram: 漢字・かなの並び）も、違う所の前後で同じように平均して足す
        try:
            import charngram
            tp = 0
            while all(len(t) > tp for t in texts) and len(set(t[tp] for t in texts)) == 1:
                tp += 1
            tq = 0
            while all(len(t) - tq > tp for t in texts) and len(set(t[len(t) - 1 - tq] for t in texts)) == 1:
                tq += 1
            for k, t in enumerate(texts):
                e = len(t) - tq
                vals = [v for i, v in charngram.trigram_logps(t) if tp <= i <= e + 2]
                if vals:
                    scores[k] += sum(vals) / len(vals)
        except Exception:
            pass
    order = sorted(range(len(texts)), key=lambda k: -scores[k])
    if scores[order[0]] - scores[order[1]] < NGRAM_GAP:
        return None
    return texts[order[0]]


def _commoner_face(x, y):
    """同じ読みの2つの行 x・y の違う所の語で、x の語のほうが身近（ime_reconvert._rank が小さい）か。"""
    try:
        import ime_reconvert as R
        from morphology import tokenize
    except Exception:
        return False
    ops = [o for o in difflib.SequenceMatcher(None, y, x, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False

    def rank(text, a, b):
        rs = [R._rank(t.surface) for t in tokenize(text)
              if t.start < max(b, a + 1) and a < t.end and any(_kanji(c) for c in t.surface)]
        return max(rs) if rs else None
    rx = rank(x, ops[0][3], ops[-1][4])
    ry = rank(y, ops[0][1], ops[-1][2])
    return rx is not None and ry is not None and rx < ry


PARTICLE_SIDE_MIN = 5   # 決める助詞の組（名詞＋助詞・助詞＋述語）がこれだけ例文に在ること
PARTICLE_RATIO = 4      # もう片方の助詞の組の回数のこれだけ倍


def _particle_at_line(text, k):
    """text の k の字が 名詞の直後の助詞1字なら (助詞, 名詞, 後ろの最初の述語の基本形 or None)。"""
    import morphology
    import pair_choice
    toks = list(morphology.tokenize(text))
    for i, t in enumerate(toks):
        if t.start == k:
            if not (t.end == k + 1 and t.pos == '助詞' and i > 0 and pair_choice._noun(toks[i - 1])
                    and toks[i - 1].end == k):
                return None
            verb = next((pair_choice._base(u) for u in toks[i + 1:] if u.pos in ('動詞', '形容詞')
                         and (u.pos_sub or '').startswith('自立')), None)
            return t.surface, toks[i - 1].surface, verb
    return None


def _particle_rival(x, y):
    """x と y が同じ所の助詞1字だけ違うとき、例文の組（名詞＋助詞・助詞＋後ろの述語）がはっきり多いほう。決まらなければ None。"""
    if len(x) != len(y):
        return None
    diff = [i for i, (c, d) in enumerate(zip(x, y)) if c != d]
    if len(diff) != 1:
        return None
    k = diff[0]
    try:
        import impossible_slip
        by_verb, by_noun = impossible_slip._pair_sides()
    except Exception:
        return None
    score = []
    for t in (x, y):
        got = _particle_at_line(t, k)
        if got is None:
            return None
        p, noun, verb = got
        score.append(by_noun.get((p, noun), 0) + (by_verb.get((p, verb), 0) if verb else 0))
    if score[0] >= PARTICLE_SIDE_MIN and score[0] >= PARTICLE_RATIO * max(score[1], 1):
        return x
    if score[1] >= PARTICLE_SIDE_MIN and score[1] >= PARTICLE_RATIO * max(score[0], 1):
        return y
    return None


def _shift_face_repairs(rd):
    """読みの1字を、隣のキーのシフト面のかなに替えた読み（ほ → を: ほ の隣の わ のシフト面）。key_repairs の1打違いに
    入らない、隣＋シフトの2打（impossible_slip._with_shift_face と同じ形・2026-11-01 B）。"""
    try:
        from kana_layout import nearby_candidates, SHIFT_KANA_PAIR
    except Exception:
        return []
    out = []
    for k, ch in enumerate(rd):
        try:
            alts = nearby_candidates(ch, max_dist=1.0, include_phonetic=False, input_method='kana')
        except Exception:
            continue
        have = {x for x, _ in alts}
        for alt, dist in alts:
            other = SHIFT_KANA_PAIR.get(alt) if dist >= 1.0 else None
            # 小書きのかな（や の隣の ゅ 等）は入れない。並びの費用が同じ形がいくつも並び、比べる候補の枠（TOP）を
            # 埋めて正しい形が落ちた（2026-11-01 B）。シフト面の全角のかな（を）だけ
            if other and other not in have and other != ch and other not in 'ぁぃぅぇぉっゃゅょゎ':
                out.append(rd[:k] + other + rd[k + 1:])
    return out


def _between_repairs(rd):
    """続いて打った2字が、1つのキーを挟む両隣のキー（す の両隣の い・か）なら、その2字を間のキー1字に戻した読み
    （でいか → です: す を打つつもりで両隣を押した）。key_repairs の1打違いに入らない形（うに 11-08 未解決タブ）。
    CN_RESPELL_BETWEEN=0 で見ない。"""
    if os.environ.get('CN_RESPELL_BETWEEN') == '0':
        return []
    try:
        import kana_layout as k
        from contextual_repair import _key_neighbors, _render
    except Exception:
        return []
    keys = [key for c in rd for key in k.keystrokes(c)]
    out = []
    for i in range(len(keys) - 1):
        x, y = keys[i], keys[i + 1]
        if x in '゛゜' or y in '゛゜' or x == y:
            continue
        nx = {o for o, _d in _key_neighbors(x)}
        if y in nx:
            continue      # 隣どうしの2字（巻き込み）は key_repairs が見る
        for o, _d in _key_neighbors(y):
            if o in nx and o not in '゛゜':
                got = _render(tuple(keys[:i]) + (o,) + tuple(keys[i + 2:]))
                if got and got != rd and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in got) and got not in out:
                    out.append(got)
    return out


COMPOUND_REACH = 8   # 紫の所から前後に広げて見るかなの字数


def _noun_faces(reading):
    import reading_lattice
    reading_lattice.load()
    # 2字以上の漢字の名詞だけ（1字の名詞の組 炎＋天 は1語の読みと変わらず、複合語の決め手にならない）
    return {f for f, _l, _r, _c, pos in reading_lattice._table.get(reading, ())
            if pos == '名詞' and len(f) >= 2 and all(_kanji(c) for c in f)}


def _dict_compound_kana(done, a, b):
    """紫の所を含む平仮名の並びが、打った読みのまま辞書の複合語（名詞＋名詞で、合わせた表記が SudachiDict の
    見出し・固有名詞を除く狭い側）として読めるか。読めるなら、その所は正しく打った複合語のことがあり、1打違いの
    別の語に替えない（紫のまま・手分けA）。"""
    try:
        import seed_japanese
    except Exception:
        return False
    if not (0 <= a < b <= len(done)) or not _is_hira(done[a:b]):
        return False
    s0 = a
    while s0 > 0 and a - s0 < COMPOUND_REACH and _is_hira(done[s0 - 1]):
        s0 -= 1
    e0 = b
    while e0 < len(done) and e0 - b < COMPOUND_REACH and _is_hira(done[e0]):
        e0 += 1
    for x in range(s0, a + 1):
        for y in range(e0, b - 1, -1):
            seg = done[x:y]
            for k in range(2, len(seg) - 1):
                left = _noun_faces(seg[:k])
                if not left:
                    continue
                right = _noun_faces(seg[k:])
                for f1 in left:
                    for f2 in right:
                        if seed_japanese.is_common_unit(f1 + f2):
                            return True
    return False


LEFTOVER_ONE = 490   # 直していない1字の語はこれより珍しいときだけ崩れた変換の残りと見る
LEFTOVER_RARE = 520   # 直した所に接する語がこれより珍しい（ime_reconvert._token_rarity）なら途中までの直し


def _deconverted(done, fixed):
    """直しが、漢字の所をその漢字の読み（字ごとの読みをつないだもの）の平仮名に戻しただけか（彷徨う → ほうこう）。
    打ち違いを戻したのではなく、変換を外しただけで、行は自然にならない（漢語の読みのかなは漢字で書く語）。
    （2026-11-03 うに 優先の行: 漢字の紫を音読みのかなに替えていた）"""
    import difflib
    import os
    if os.environ.get('CN_DECONVERT_GUARD') == '0':
        return False
    try:
        from kanji_onkun import readings_of
    except Exception:
        return False
    if done == fixed:
        return False
    # 変わった所は1か所に見る（前後の同じ字を除いた所。difflib は かなの う を前後に割って並べることがある）
    p = 0
    while p < len(done) and p < len(fixed) and done[p] == fixed[p]:
        p += 1
    q = 0
    while q < len(done) - p and q < len(fixed) - p and done[-1 - q] == fixed[-1 - q]:
        q += 1
    # 漢字の所の後ろの送りがなは、置いた平仮名の側に含める（彷徨う → ほうこう: う が共通の尻尾に入る）
    while q > 0 and _is_hira(done[len(done) - q]) and p < len(done) - q and _kanji(done[len(done) - q - 1]):
        q -= 1
    for i1, i2, j1, j2 in ((p, len(done) - q, p, len(fixed) - q),):
        src, new = done[i1:i2], fixed[j1:j2]
        while src and _is_hira(src[-1]):
            src = src[:-1]
        if not src or not any(_kanji(c) for c in src) or not all(_kanji(c) for c in src):
            return False
        if not new or not all(_is_hira(c) for c in new):
            return False
        # 後ろに続く平仮名（送りがな）も読みの一部に入れて見る
        k = j2
        while k < len(fixed) and _is_hira(fixed[k]):
            k += 1
        tail = fixed[j2:k]
        reads = ['']
        for c in src:
            reads = [r + x for r in reads for x in (readings_of(c) or [])][:64]
        if not any(new == r or (new + tail).startswith(r) and len(r) >= len(new) for r in reads):
            return False
    return True


KANJI_BACK_GAP = 80   # 一番身近な漢字の表記が二番よりこれだけ身近なら1つに決まる


def _kanji_back(line, fixed):
    """読み直しが、元の行で漢字だった所を平仮名にして、その平仮名が前後の平仮名とつながって漢字で書く身近な名詞の
    読みになった形（も水戸 → もと: 打った漢字の所が かな の名詞になった）は、その名詞を一番身近な漢字の表記にする。
    打った漢字をかなに戻さない（うにの決まり）。表記が1つに決まらない（身近さの差が KANJI_BACK_GAP より小さい）
    ときはそのまま。2026-11-16 うに: 以前は 元に に直っていた。CN_RESPELL_KANJI_BACK=0 で前のまま。"""
    import difflib
    if os.environ.get('CN_RESPELL_KANJI_BACK') == '0' or not fixed or fixed == line:
        return fixed
    from morphology import tokenize
    import ime_reconvert as R
    toks = list(tokenize(fixed))
    new = fixed
    for tag, i1, i2, j1, j2 in sorted(difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes(),
                                      key=lambda o: o[3], reverse=True):
        if tag != 'replace' or not any(_kanji(c) for c in line[i1:i2]) or not _is_hira(fixed[j1:j2]):
            continue
        cover = [t for t in toks if t.start < j2 and j1 < t.end]
        if len(cover) != 1 or cover[0].pos != '名詞' or not _is_hira(cover[0].surface) or len(cover[0].surface) < 2:
            continue
        t = cover[0]
        if (str(t.pos_sub or '').startswith(('接尾:助動詞語幹', '非自立', '特殊'))
                and os.environ.get('CN_KANJI_BACK_SUFFIX') != '0'):
            # 接尾・非自立の名詞（降り｜そう だ: 様態の そう）は、前の語に付く かな の語で、漢字の名詞（総）にしない
            # （2026-11-26 補正担当: bench の 降り楚洲だから が 降り総だから になっていた）。CN_KANJI_BACK_SUFFIX=0 で前のまま
            continue
        faces = sorted((R._rank(f), f) for f in R._dict_faces(t.surface, 6)
                       if f and all(_kanji(c) for c in f))
        if not faces or faces[0][0] > 530 or (len(faces) > 1 and faces[1][0] - faces[0][0] < KANJI_BACK_GAP):
            continue
        new = new[:t.start] + faces[0][1] + new[t.end:]
    return new


def _new_common_one(done, ops, t):
    """1字の語 t（直した後の行の語）が、直しが新しく置いた字か: t の字が置き換えた所（直しの新しい字）の中に在り、
    その所の元の字には無く、よく使う語（ime_reconvert の段が LEFTOVER_ONE 未満）。"""
    try:
        import ime_reconvert
    except Exception:
        return False
    for tag, i1, i2, j1, j2 in ops:
        if tag in ('replace', 'insert') and j1 <= t.start and t.end <= j2:
            return t.surface not in done[i1:i2] and ime_reconvert._rank(t.surface) < LEFTOVER_ONE
    return False


def _leftover_piece(done, fixed, a=0, b=None):
    """直した所に接する語（直した字を含む語・すぐ隣の語）に、平仮名でない1字だけの語（漢字・片仮名1字）か、
    珍しい語が残るか（直した字を含まない隣の語は、元の紫の所 [a, b) の中に在った語だけ）。紫の所の一部だけを1打で戻して、崩れた変換の残り（1字の漢字・稀な語）が直した字に付いたまま
    になった形は、途中までの直し。決めずに紫に残す（隣のキー1打の作り文 1,466件で、正しく直った 64件には無く、
    別の誤りに替えた形にだけ在った・手分けA 2026-11-01）。"""
    import difflib
    try:
        import ime_reconvert
        from morphology import tokenize
    except Exception:
        return False
    ops = [o for o in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    lo, hi = min(o[3] for o in ops), max(o[4] for o in ops)
    b = len(done) if b is None else b
    shift = len(fixed) - len(done)
    for t in tokenize(fixed):
        if t.end < lo or t.start > hi:
            continue
        if not (t.start < hi and lo < t.end) and lo < hi:
            # 直した字を含まない隣の語は、元の紫の所の中に在った語（崩れた変換の残り）だけ見る
            s0, e0 = (t.start, t.end) if t.end <= lo else (t.start - shift, t.end - shift)
            if not (a <= s0 and e0 <= b):
                continue
        if len(t.surface) == 1 and not _is_hira(t.surface) and t.pos != '記号':
            # 直しが新しく置いた1字の語（崩れた所 ギ゜）鵜 を丸ごと 行 に替え、後ろの 番号 とつながる）は、崩れた変換の
            # 残りではない。直した所の元の字に無い字で、よく使う語なら残りと見ない（2026-11-03 うに 優先の行: 正しい
            # 答えをこの検査が止めていた）
            if (t.start < hi and lo < t.end) and _new_common_one(done, ops, t) \
                    and __import__('os').environ.get('CN_LEFTOVER_NEW_ONE') != '0':
                continue
            # 直した字を含まない1字の語は、よく使う1字の名詞（雨・靴・駅）なら正しく残った語のことが多い
            if (t.start < hi and lo < t.end) or ime_reconvert._rank(t.surface) >= LEFTOVER_ONE:
                return True
        # 珍しさは直した字を含まない語（紫の所に残った語）だけで見る。直した字を含む語は、珍しくても1打で戻した
        # 実在の語のことがある（取り掛かる・出掛ける）
        if not (t.start < hi and lo < t.end) and ime_reconvert._token_rarity(t) > LEFTOVER_RARE:
            return True
    return False


_LINE_END_MARKS = ' \u3000\t。、！？!?.,…'


def _drop_candidate(done, a, b, rds):
    """紫の所の読みが1字で、そのキーが前か後ろのかなのキーの隣なら、その1字を余分に打った形（所ごと抜いた行）を
    (費用, 行, '') で返す。1字の所は戻しの読みが空になるので key_repairs の巻き込みでは出ず、隣のキーへの替え
    （…た地 → …たと）だけが並んでいた（手分けB）。"""
    import morphology
    import kana_layout as k
    one = [rd for rd in rds if len(rd) == 1 and 'ぁ' <= rd <= 'ゖ']
    if not one or b - a > 2:
        return None
    if os.environ.get('CN_DROP_LINE_END') != '0' and not done[b:].strip(_LINE_END_MARKS):
        # 行の終わりの字は抜かない。巻き込みは次の語の頭を打ちかけた跡で、後ろに語の無い行の終わりの字（ようなも の も）を
        # 消すと、ようなも の不自然さを説明しないまま ような が自然に見えて選ばれる（2026-11-16 うに）。CN_DROP_LINE_END=0 で前のまま
        return None
    sides = [(c, end) for c, end in ((done[a - 1:a], -1), (done[b:b + 1], 0)) if c and 'ぁ' <= c <= 'ゖ']
    if not sides:
        return None
    try:
        near = any(0 < k.intrusion_key_distance(k.keystrokes(rd)[0], k.keystrokes(c)[end]) <= 1.0
                   for rd in one for c, end in sides)
    except Exception:
        return None
    if not near:
        return None
    text = done[:a] + done[b:]
    if not text.strip():
        return None
    cost = morphology.path_cost(text)
    return None if cost is None else (cost, text, '')


def _is_letter(c):
    return ('a' <= c <= 'z') or ('A' <= c <= 'Z') or ('ａ' <= c <= 'ｚ') or ('Ａ' <= c <= 'Ｚ')


def _only_letters_removed(before, after):
    """after が before から英字だけを1〜2字消した形か。"""
    if not (1 <= len(before) - len(after) <= 2):
        return False
    sm = difflib.SequenceMatcher(None, before, after, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            continue
        if tag != 'delete' or not all(_is_letter(c) for c in before[i1:i2]):
            return False
    return True


def _letter_drop_candidate(done, a, b):
    """紫の所に残ったローマ字の英字（隣のｌ席）を消しただけの行を (費用, 行, '') で返す。英字を消すだけの形が
    候補に無いと、英字を読みに組み込んだ別の語（遺跡）だけが並んで決まっていた（2026-11-06 ローマ字の試験文）。
    消すだけの形も並べて、費用が並べば紫に残す。CN_RESPELL_LETTER_DROP=0 で前のまま。"""
    if os.environ.get('CN_RESPELL_LETTER_DROP') == '0':
        return None
    lo, hi = max(0, a - 1), min(len(done), b + 1)
    idx = [i for i in range(lo, hi) if _is_letter(done[i])]
    if not idx or len(idx) > 2:
        return None
    text = ''.join(c for i, c in enumerate(done) if i not in idx)
    if not text.strip() or text == done:
        return None
    try:
        import morphology
        cost = morphology.path_cost(text)
    except Exception:
        return None
    return None if cost is None else (cost, text, '')


def _bad_join(done, fixed):
    """直した所に、活用の形・助詞の合わないつながりができたか: 終止形（基本形）の動詞・形容詞のすぐ後ろの ば
    （仮定の ば は仮定形に付く: 来れば・よければ）・続かない格助詞の並び（がの・をが）・行の終わりの終止形の動詞＋形容詞。1打の戻しが語の切れ目をずらしてできる形（手分けA 2026-11-01）。"""
    import difflib
    try:
        from morphology import tokenize
    except Exception:
        return False
    ops = [o for o in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    lo, hi = min(o[3] for o in ops), max(o[4] for o in ops)
    toks = list(tokenize(fixed))
    for x, y in zip(toks, toks[1:]):
        if y.end < lo or x.start > hi:
            continue
        if (x.pos in ('動詞', '形容詞') and (getattr(x, 'infl_form', '') or '') == '基本形'
                and y.surface == 'ば' and y.pos == '助詞'):
            return True
        # 接続助詞の つつ は連用形に付く（書きつつ）。終止形の動詞・形容詞の後ろには付かない
        # （2026-11-22 補正担当。CN_BAD_JOIN_TSUTSU=0 で前のまま）
        if (x.pos in ('動詞', '形容詞') and (getattr(x, 'infl_form', '') or '') == '基本形'
                and y.surface == 'つつ' and y.pos == '助詞'
                and os.environ.get('CN_BAD_JOIN_TSUTSU') != '0'):
            return True
        # 格助詞の が・を のすぐ後ろの格助詞（がの・をが・がを）、に のすぐ後ろの が・を は続かない
        if (x.pos == '助詞' and y.pos == '助詞' and (x.pos_sub or '').startswith('格助詞')
                and ((x.surface in ('が', 'を') and y.surface in ('の', 'が', 'を', 'に'))
                     or (x.surface == 'に' and y.surface in ('が', 'を')))):
            return True
    if _ra_special_join(toks, lo, hi):
        return True
    # 行の終わりの「終止形の動詞＋形容詞」（降る良い）: 動詞の終止形は形容詞に続かない
    if len(toks) >= 2:
        tail = [t for t in toks if t.pos != '記号']
        if len(tail) >= 2:
            x, y = tail[-2], tail[-1]
            if (x.pos == '動詞' and (getattr(x, 'infl_form', '') or '') == '基本形' and y.pos == '形容詞'
                    and (y.pos_sub or '') == '自立' and y.end >= lo and x.start <= hi):
                return True
    return False


_RA_SPECIAL = ('下さる', 'くださる', 'なさる', 'いらっしゃる', 'おっしゃる', 'ござる')


def _ra_special_join(toks, lo, hi):
    """敬語の ラ行特殊の動詞（下さる・なさる・いらっしゃる・おっしゃる・ござる）の い の形（下さい）は、ます の前か
    命令の形でだけ使う。い の形のすぐ後ろに ます 以外の語（下さいた・なさいて）が続くつながりは無い（過去は 下さった）。
    1打の戻しで くださつい → くださいた（入れ替え）が くださ｜い（つ を抜いた形）より軽く並んでいた（2026-11-26 補正担当）。
    CN_BAD_JOIN_RA_SPECIAL=0 で前のまま。"""
    if os.environ.get('CN_BAD_JOIN_RA_SPECIAL') == '0':
        return False
    for x, y in zip(toks, toks[1:]):
        if y.end < lo or x.start > hi:
            continue
        if (x.pos == '動詞' and (x.base_form or '') in _RA_SPECIAL and (x.surface or '').endswith('い')
                and y.pos != '記号' and not (y.surface or '').startswith('ま')):
            return True
    return False


def _ra_special_bad(done, fixed):
    """fixed の直した所に _ra_special_join のつながりができたか。"""
    try:
        from morphology import tokenize
    except Exception:
        return False
    ops = [o for o in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    lo, hi = min(o[3] for o in ops), max(o[4] for o in ops)
    try:
        return _ra_special_join(list(tokenize(fixed)), lo, hi)
    except Exception:
        return False


def _verb_after_run(field, rb):
    """field[rb] から漢字1字で始まる動詞（来ました の 来）が続けば、その動詞と後ろの平仮名の並びの終わりを返す。"""
    if rb >= len(field) or not _kanji(field[rb]) or (rb + 1 < len(field) and _kanji(field[rb + 1])):
        return None
    try:
        from morphology import tokenize
        toks = list(tokenize(field))
    except Exception:
        return None
    if not any(t.start == rb and t.pos == '動詞' for t in toks):
        return None
    e = rb + 1
    while e < len(field) and 'ぁ' <= field[e] <= 'ゖ':
        e += 1
    return e if e > rb + 1 else None


def _aux_reread(done, fixed):
    """直した所のすぐ後ろの、字の変わらない助動詞（ら｜まし｜ます の まし）が、直した行では自立の動詞（に｜まし: 増す）に
    読み替わったか。1打の戻しが前の語の切れ目を替えて、残した字の役目まで別の語にした形で、打ち違いの説明にならない
    （2026-11-27 補正担当 bench two_same_word-61: 五輪らまします → 五輪にまします）。CN_RESPELL_AUX_REREAD=0 で前のまま"""
    if os.environ.get('CN_RESPELL_AUX_REREAD') == '0':
        return False
    try:
        from morphology import tokenize
        ops = [o for o in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not ops:
            return False
        i2, j2 = ops[-1][2], ops[-1][4]
        before = {t.start - i2: t for t in tokenize(done) if t.start >= i2}
        for t in tokenize(fixed):
            if t.start < j2 or t.start > j2 + 1:
                continue
            o = before.get(t.start - j2)
            if (o is not None and o.surface == t.surface and o.pos == '助動詞' and t.pos == '動詞'
                    and (t.pos_sub or '') == '自立'):
                return True
    except Exception:
        return False
    return False


_TWO_USED = [False]   # 直前の _choose の答えが2打の戻し（_two_only）から来たか


def _keys(s):
    """読みを打鍵の並びに（かな入力: 濁点・半濁点は別のキー）。"""
    import unicodedata
    return unicodedata.normalize('NFD', s or '').replace('\u3099', '゛').replace('\u309a', '゜')


def _key_distance(x, y):
    d = list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        p, d[0] = d[0], i
        for j, cy in enumerate(y, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (cx != cy))
    return d[-1]


def _key_distance_swap(x, y):
    """_key_distance に、隣り合う2打の入れ替わりを1打と数える手を足したもの（制限付き Damerau）。
    かな入力の入れ替わり（れんくら → れんらく・おきおな → おおきな）は打ち違い1つだが、置き換え2つと数えると
    1打の戻しで直した答えが「打った読みから2打離れた」として捨てられていた（2026-12-10 かな担当）。CN_FAR_SWAP_ONE=0 で前のまま"""
    n, m = len(x), len(y)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (x[i - 1] != y[j - 1]))
            if i > 1 and j > 1 and x[i - 1] == y[j - 2] and x[i - 2] == y[j - 1] and x[i - 1] != x[i - 2]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[n][m]


def _far_distance(x, y):
    return _key_distance(x, y) if os.environ.get('CN_FAR_SWAP_ONE') == '0' else _key_distance_swap(x, y)


def _typed_field_reading(text):
    """欄の、打った読み（平仮名はそのまま、変換した所は PC で打った読みの記録）。記録の無い変換した所が在れば None。"""
    parts = _typed_field_parts(text)
    if parts is None:
        return None
    return ''.join(p[0] for p in parts)


def _typed_field_parts(text):
    """_typed_field_reading の、所ごとの読みの候補の並び（先頭が記録の最初の読み）。記録の無い変換した所が在れば None。
    1字の漢字だけで確定した所は、記録の読み（その字を前に単独で打ったときの読み）がこの所の読みとは限らない
    （時＝とき／じ）ので、その字の読みも候補に足す（2026-11-03 記録のある行: 打った読みを「とき」と取って、1打の直しが
    3打離れたとして捨てられていた）。"""
    try:
        from kanji_guess import ime_readings_for
    except Exception:
        return None
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if _is_hira(c) or c in 'ー゛゜' or c.isspace() or c in '。、，．,.！？!?「」『』':
            out.append((c if (_is_hira(c) or c in 'ー゛゜') else '',))
            i += 1
            continue
        j = i
        while j < n and not (_is_hira(text[j]) or text[j].isspace() or text[j] in '。、，．,.！？!?「」『』'):
            j += 1
        # 1回の確定は後ろの送り仮名・助詞や次の漢字まで含むことがある（開け手下さい）。句読点・空白までの長い方から引く
        got = None
        k = j
        while k < n and not (text[k].isspace() or text[k] in '。、，．,.！？!?「」『』'):
            k += 1
        for y in range(k, j - 1, -1):
            try:
                rs = [_hira(r) for r in (ime_readings_for(text[i:y]) or ())]
            except Exception:
                rs = []
            rs = [r for r in rs if r and all('ぁ' <= ch <= 'ゖ' or ch in 'ー゛゜' for ch in r)]
            if rs:
                got = (y, rs)
                break
        if got is None:
            return None
        y, rs = got
        opts = list(dict.fromkeys(rs))
        if y - i == 1 and not _is_hira(c) and not ('ァ' <= c <= 'ヶ'):
            try:
                from kanji_onkun import readings_of
                opts += [r for r in readings_of(c) if r and r not in opts]
            except Exception:
                pass
        out.append(tuple(opts))
        i = y
    return out


def _typed_field_readings(text, cap=32):
    """打った読みの候補（所ごとの候補の組み合わせ、cap 通りまで）。記録が無ければ []。"""
    parts = _typed_field_parts(text)
    if parts is None:
        return []
    outs = ['']
    for opts in parts:
        outs = [o + r for o in outs for r in opts][:cap]
    return outs


def _far_from_typed(done, fixed, limit=1):
    """PC で打った読みの記録が欄に在るとき、直した欄の読みが打った読みから limit 打より離れていれば True。
    1打（2打）の戻しで直したはずの答えが、補正し直しや漢字の置き方で打った読みからさらに離れた形
    （隣のキー1打の作り文 1,466件・記録ありで、正しく直った行はどれも打った読みから1打、別の誤りの半分ほどは2打以上だった・
    手分けA 2026-11-01）。記録が無ければ見ない。"""
    typed = _typed_field_reading(done)
    if not typed or typed == done:
        return False
    got = _line_reading(fixed)
    if not got:
        return False
    # 打った読み（_typed_field_reading）は句読点・空白を落としているので、直した読みからも落として比べる（。の1字が
    # 1打に数えられ、1打の直しがどれも「2打離れた」として捨てられていた: 2026-11-03 記録のある行）
    got = ''.join(c for c in got if not (c.isspace() or c in '。、，．,.！？!?「」『』'))
    alts = _typed_field_readings(done) if os.environ.get('CN_TYPED_ONE_KANJI') != '0' else [typed]
    if os.environ.get('CN_TYPED_STRAY_MARK') != '0':
        # 付く先の無い ゛゜（濁った字の後ろの ゜ など）は、抜くのが打ち違いの戻しの1つ目。打った読みからも抜いた形を
        # 候補にする（2026-11-03 うに 優先の行: 付く先の無い印と別の1打を戻した正しい答えが、2打離れたとして捨てられていた）
        alts = list(alts or [typed])
        alts += [x for x in (_drop_stray_marks(t) for t in list(alts)) if x and x not in alts]
    gots = [got]
    if os.environ.get('CN_FIXED_ONE_KANJI') != '0':
        strip = lambda x: ''.join(c for c in x if not (c.isspace() or c in '。、，．,.！？!?「」『』'))
        gots += [strip(x) for x in _line_reading_alts(fixed) if strip(x) != got]
    if min(_far_distance(_keys(t), _keys(g)) for t in (alts or [typed]) for g in gots) <= limit:
        return False
    if os.environ.get('CN_FAR_MID') != '0':
        # 直していない前後の語の読み（お手数 → おてかず）が打った読み（おてすう）と違うだけで離れたと数えないよう、
        # 替わった所だけ（襟数と → 折り返し）を、その所を打った読みの記録と比べる（2026-11-10 手のずれ）。CN_FAR_MID=0 で前のまま
        try:
            from kanji_guess import ime_readings_for
            p = 0
            while p < min(len(done), len(fixed)) and done[p] == fixed[p]:
                p += 1
            q = 0
            while q < min(len(done), len(fixed)) - p and done[-1 - q] == fixed[-1 - q]:
                q += 1
            md, mf = done[p:len(done) - q], fixed[p:len(fixed) - q]
            if md and mf:
                tr = [_hira(x) for x in (ime_readings_for(md) or ())]
                if not tr and all(_is_hira(c) or c in '゛゜ー' for c in md):
                    tr = [md]
                fr = _line_reading_alts(mf) if not all(_is_hira(c) for c in mf) else [mf]
                if tr and fr and min(_far_distance(_keys(t), _keys(g)) for t in tr for g in fr) <= limit:
                    return False
        except Exception:
            pass
    return True


def _mark_replaced(done, fixed):
    """欄に打った ゛゜ のキーを、直しが別のかなに替えたか（あ゛ → あせ・お゛ → おけ）。付く先の無い ゛゜ は、
    前の字を隣の濁れる字に戻す（か゛＝が）か印を抜くのが1打の戻しで、印のキーを別のかなにした答えは
    打ち違いの戻しとして通らない形が多かった（隣のキー1打の作り文・記録あり: 正しく直った行は印を残すか抜いていた・
    手分けA 2026-11-01）。打った読みが分からなければ見ない。"""
    import difflib
    typed = _typed_field_reading(done)
    if typed and typed != done:
        got = _line_reading(fixed)
        got = ''.join(c for c in (got or '') if not (c.isspace() or c in '。、，．,.！？!?「」『』'))
    else:
        # 記録が無ければ、直した所ごとに、元の側（平仮名と印はそのまま、漢字の所は解析の読み）と直した側の読みで比べる
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes():
            if tag != 'replace' or not any(c in '゛゜' for c in done[i1:i2]):
                continue
            src = done[i1:i2]
            parts = []
            k = 0
            while k < len(src):
                if _is_hira(src[k]) or src[k] in 'ー゛゜':
                    parts.append(src[k])
                    k += 1
                    continue
                m = k
                while m < len(src) and not (_is_hira(src[m]) or src[m] in 'ー゛゜'):
                    m += 1
                rd = _line_reading(src[k:m])
                if not rd:
                    parts = None
                    break
                parts.append(rd)
                k = m
            got = _line_reading(fixed[j1:j2]) if j2 > j1 else ''
            if parts is None or got is None:
                continue
            if _mark_swapped(_keys(''.join(parts)), _keys(got)):
                if os.environ.get('CN_MARK_REPLACED_SURFACE') != '0' and any(
                        not ('ぁ' <= c <= 'ゖ' or c in 'ー゛゜' or _kanji(c)) for c in src):
                    # 片仮名・記号の交じる所（ギ゜）鵜: ） は ょ のキー）は、表記から読み直した形（記号は同じキーのかな）
                    # でも印を別のかなにしたかを見る。どれか1つの読みで印を抜くだけの形なら、印を替えた答えではない
                    # （2026-11-17 補正担当: うに「゜ は巻き込み、） は ょ を変換すると出る」）。CN_MARK_REPLACED_SURFACE=0 で前のまま
                    # 漢字1字の読みは語の中で変わる（行＝ぎょう）ので、後ろに続く漢字まで含めて読む
                    ext = 0
                    while j2 + ext < len(fixed) and i2 + ext < len(done) and _kanji(fixed[j2 + ext]) \
                            and fixed[j2 + ext] == done[i2 + ext]:
                        ext += 1
                    try:
                        alt = _surface_readings(done[i1:i2 + ext])
                        got2 = _line_reading(fixed[j1:j2 + ext]) if j2 + ext > j1 else ''
                    except Exception:
                        alt, got2 = [], None
                    gots = [got2] if got2 else []
                    try:
                        import corrector
                        gots += [_hira(x) for x in corrector._table_readings_for_surface(fixed[j1:j2 + ext]) or ()
                                 if isinstance(x, str)]
                    except Exception:
                        pass
                    if any(not _mark_swapped(_keys(r), _keys(g)) for r in alt for g in gots):
                        continue
                return True
        return False
    if not typed or not any(c in '゛゜' for c in typed) or not got:
        return False
    return _mark_swapped(_keys(typed), _keys(got))


def _mark_swapped(tk, gk):
    import difflib
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, tk, gk, autojunk=False).get_opcodes():
        if tag == 'replace' and any(c in '゛゜' for c in tk[i1:i2]) and not any(c in '゛゜' for c in gk[j1:j2]):
            return True
    return False


@lru_cache(maxsize=512)
def _ime_phonetic_cached(text):
    try:
        from ime_language import JapaneseIME
        with JapaneseIME() as ime:
            if not ime.available:
                return ()
            got = ime.phonetic(text)
    except Exception:
        return ()
    got = _hira(got or '')
    return (got,) if got and all(_is_hira(c) or c == 'ー' for c in got) else ()


def _ime_phonetic(text):
    """PC の IME がその字の並びを読む読み（平仮名）の並び。IME が無い（雲）・読めなければ []。"""
    import os
    if not text or os.environ.get('CN_RESEGMENT_IME') == '0':
        return []
    return list(_ime_phonetic_cached(text))


def _choice_overlaps(line, fixed):
    """直した所に掛かる元の行のかなの並びのどこかが、本人の選び直しの元の表記として覚えてあるか。"""
    try:
        import last_choice
        ch = last_choice.active()
    except Exception:
        return False
    if ch is None or not getattr(ch, '_units', None):
        return False
    kana = lambda c: 'ぁ' <= c <= 'ゖ' or c == 'ー'
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        rs, re_ = i1, max(i2, i1 + 1)
        while rs > 0 and kana(line[rs - 1]) and i1 - rs < 8:
            rs -= 1
        while re_ < len(line) and kana(line[re_]) and re_ - i2 < 8:
            re_ += 1
        for x in range(rs, i1 + 1):
            for y in range(max(i2, x + 2), re_ + 1):
                try:
                    if ch.has(line[x:y]):
                        return True
                except Exception:
                    return False
    return False


def _resegment_suffix(done, a, b, rds, run, other_odd=()):
    """紫の所 [a, b) の読みを、すぐ前の漢字の名詞の読みとつないで区切り直し、「前の名詞を伸ばした名詞＋接尾の名詞1字」
    （おきゃく｜さまよう → お客様｜用）に置いた行が、元の行より GAIN 以上軽く、紫が残らず、そう置ける形が1つだけなら
    その行。IME が名詞の後ろの読みを別の語（動詞）に切って変換した形を、読みは変えずに戻す（2026-11-03 うに 優先の行）。
    名詞＋接尾は解析がそう切る（接尾の語と読む）ときだけ。"""
    import morphology
    try:
        import reading_lattice
        reading_lattice.load()
        table = reading_lattice._table
    except Exception:
        return None
    toks = list(morphology.tokenize(done))
    prev = [t for t in toks if t.end == a and t.pos == '名詞' and any(_kanji(c) for c in t.surface)
            and t.has_reading and t.reading]
    inside = False
    if not prev:
        # 紫の所が名詞から始まる（前の名詞ごと1度に確定した記録で、紫の所が名詞まで広がった）ときは、その名詞を前の名詞に
        head_t = [t for t in toks if t.start == a and t.end < b and t.pos == '名詞' and any(_kanji(c) for c in t.surface)
                  and t.has_reading and t.reading]
        if not head_t:
            return None
        prev, inside = head_t, True
    t = prev[0]
    pr = _hira(t.reading)
    base = morphology.path_cost(done)
    if base is None:
        return None
    # 紫の後ろの送りがな（彷徨｜う）も読みに入れる。どこまでが送りがなかは分からないので、後ろのかなの各長さで見る。
    # 読みは PC で打った読みの記録を先に
    hi = b
    while hi < len(done) and _is_hira(done[hi]):
        hi += 1
    try:
        from kanji_guess import ime_readings_for
    except Exception:
        ime_readings_for = None
    found = {}
    for b2 in range(b, hi + 1):
        tail_kana = done[b:b2]
        cands = []
        wholes = []
        if ime_readings_for is not None:
            try:
                for key, extra in ((done[a:b2], ''), (done[a:b], tail_kana)):
                    cands += [_hira(r) + extra for r in (ime_readings_for(key) or ())]
                # 前の名詞から送りがなまでを1回で確定した記録（おきゃくさまよう を1度に変換した）
                wholes += [_hira(r) for r in (ime_readings_for(done[t.start:b2]) or ())]
            except Exception:
                pass
        cands += [r + tail_kana for r in rds if r]
        wholes += [rd for rd in cands if rd] if inside else [pr + rd for rd in cands if rd]
        # 打った読みの記録が無ければ、PC の IME の読み（彷徨う → さまよう。解析の辞書に無い表記）も見る
        wholes += _ime_phonetic(done[t.start:b2])
        for whole in dict.fromkeys(wholes):
            if not whole or not all(_is_hira(c) or c == 'ー' for c in whole) or not whole.startswith(pr[:1]):
                continue
            for k in range(len(pr) + 1, len(whole)):
                head, tail = whole[:k], whole[k:]
                hf = [r[0] for r in table.get(head, ()) if len(r) > 4 and r[4] == '名詞' and r[0].startswith(t.surface)
                      and r[0] != t.surface]
                tf = [r[0] for r in table.get(tail, ()) if len(r) > 4 and r[4] == '名詞' and len(r[0]) == 1
                      and _kanji(r[0])]
                for h in dict.fromkeys(hf):
                    for x in dict.fromkeys(tf):
                        if h.endswith(x):
                            continue      # 同じ接尾の字を重ねる形（お客様｜様）は置かない
                        face = h + x
                        tt = list(morphology.tokenize(face))
                        if len(tt) != 2 or tt[0].surface != h or '接尾' not in (tt[1].pos_sub or ''):
                            continue
                        line = done[:t.start] + face + done[b2:]
                        c = morphology.path_cost(line)
                        if c is not None:
                            found[line] = c
    if not found:
        return None
    ranked = sorted(found.items(), key=lambda x: x[1])
    line, c = ranked[0]
    # 置ける形が2つ以上なら、一番が二番より MARGIN 以上軽いときだけ（お客様｜用 と お客様｜様）
    if len(ranked) > 1 and ranked[1][1] - c < MARGIN:
        return None
    if base - c < min(GAIN, GAIN_SHARE * base):
        return None
    try:
        got = run(line)
    except Exception:
        return None
    if not isinstance(got, dict) or (got.get('corrected') or line) != line or got.get('odd_spans'):
        return None
    return line


# 打ち違いのキーの数が一番少ない形を採る決め方は、前の段の直しを戻して紫にした所（correction_entry._frame_respell）
# だけで使う（どこでも使うと、正しい文の読みの紫を外して別の語にした: Tatoeba のかな 2行）
FEWEST = __import__('contextvars').ContextVar('cn_respell_fewest', default=False)


def _physical_one(x, y):
    """読み x から y への1打の戻しが、キーの並びで裏付けられるか: 1字を抜く戻しは抜いた打鍵が隣の打鍵のキーの隣
    （kana_layout.single_key_drop_adjacency）、1字を替える戻しは替えた字のキーが元の字のキーの隣（縦の隣を含め距離1.1以内）。"""
    if not x or not y:
        return False
    try:
        import kana_layout as k
        if len(x) == len(y) + 1:
            return bool(k.single_key_drop_adjacency(x, y))
        if len(x) == len(y):
            diff = [(p, q) for p, q in zip(x, y) if p != q]
            return len(diff) == 1 and k.kana_key_distance(diff[0][0], diff[0][1]) <= 1.1
    except Exception:
        return False
    return False


def _key_edits(x, y):
    """読み x から y へのキーの数えの編集距離（濁点・半濁点も1打）。読めなければ None。"""
    if not x or not y:
        return None
    try:
        import kana_layout as k
        kx = [s for c in x for s in k.keystrokes(c)]
        ky = [s for c in y for s in k.keystrokes(c)]
    except Exception:
        return None
    prev = list(range(len(ky) + 1))
    for i, p in enumerate(kx, 1):
        cur = [i]
        for j, q in enumerate(ky, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (p != q)))
        prev = cur
    return prev[-1]


PARTICLE_GAIN = 1500   # 助詞のかな1字だけの替え（まで → ので）で、軽くなる幅がこれ以上


def _particle_one_key(done, a, b, pre, base, run, other_odd=(), typed=False):
    """紫の所の1打の戻しの一番が、かな1字だけを替えて助詞の語を別の助詞の語にした形（疲れていた｜まで → ので）で、
    PARTICLE_GAIN 以上軽く、二番より MARGIN 以上軽く、補正し直しても紫が残らないなら、その行。助詞の替えは
    語の費用の差が小さく SCREEN に届かないが、紫の所の不自然さを説明する（2026-11-26 補正担当・うにの打鍵の記録）。
    CN_RESPELL_PARTICLE_ONE=0 で前のまま"""
    if os.environ.get('CN_RESPELL_PARTICLE_ONE') == '0' or not pre:
        return None
    try:
        from morphology import tokenize
        c0, t0 = pre[0][0], pre[0][1]
        if base - c0 < PARTICLE_GAIN:
            return None
        rest = [c for c, t, _r in pre[1:] if t != t0]
        if rest and rest[0] - c0 < MARGIN:
            return None
        if len(t0) != len(done):
            return None
        diff = [k for k in range(len(done)) if done[k] != t0[k]]
        if len(diff) != 1 or not (a <= diff[0] < b):
            return None
        k = diff[0]
        hira = lambda ch: 'ぁ' <= ch <= 'ゖ'
        if not (hira(done[k]) and hira(t0[k])):
            return None
        new_tok = next((t for t in tokenize(t0) if t.start <= k < t.end), None)
        old_tok = next((t for t in tokenize(done) if t.start <= k < t.end), None)
        if new_tok is None or old_tok is None or new_tok.pos != '助詞' or old_tok.pos != '助詞':
            return None
        seen = _judge(done, a, b, [t0], run, other_odd, typed)
        v = seen.get(t0)
        if not v or not v[1]:
            return None
        return t0
    except Exception:
        return None


def _shift_same_key(src, pre, best):
    """best を作った戻しの読みが、元の読みの字を同じキーの Shift の面（小書き↔大きい字）に替えただけか。"""
    try:
        from kana_layout import SMALL_KANA_PAIR
    except Exception:
        return False
    rd = next((r for _c, t, r in pre if t == best), None)
    if not rd:
        return False
    o = src.get(rd)
    if not o or len(o) != len(rd) or o == rd:
        return False
    return all(x == y or SMALL_KANA_PAIR.get(x) == y for x, y in zip(o, rd))


def _choose(done, a, b, rds, run, store, dict_index, context_vec, other_odd=(), typed=False):
    """(直した行) か None。other_odd: 同じ行のほかの紫（done の位置）。そこに残る紫は数えない。

    1打の戻しで一番が決まっても、2打の戻し（2か所の打ち違い: 1打だけ戻すと途中までの直しになる）の形がそれより
    MARGIN 以上自然なら、1打の答えは途中までの直し。2打の一番も二番と離れていればそれを採り、並べば紫のまま。"""
    import morphology
    from contextual_repair import key_repairs
    base = morphology.path_cost(done)
    if base is None:
        return None
    if _dict_compound_kana(done, a, b):
        return None
    tried = set(rds)
    reps = []
    src = {}      # 戻した読み → 元の読み（変わらない語の表記を残す形に使う）
    between = set()
    for rd in rds:
        bt = _between_repairs(rd)
        for r in list(key_repairs(rd, done[:a][-1:], done[b:][:1])) + _shift_face_repairs(rd) + bt:
            r = getattr(r, 'reading', r)
            if r and r not in tried:
                tried.add(r)
                reps.append(r)
                src[r] = rd
                if r in bt:
                    between.add(r)
    pre = _placed(done, a, b, reps, store, dict_index, context_vec, src, tried)
    drop = _drop_candidate(done, a, b, rds)
    if drop is not None:
        pre = sorted(pre + [drop])
    ldrop = _letter_drop_candidate(done, a, b)
    if ldrop is not None and all(t != ldrop[1] for _c, t, _r in pre):
        pre = sorted(pre + [ldrop])
    if os.environ.get('CN_BAD_JOIN_RA_SPECIAL') != '0':
        # 続かない敬語の形（下さいた）の候補は並べない。後で捨てると、それに負けた正しい形（下さい）まで紫に残る
        pre = [p for p in pre if not _ra_special_bad(done, p[1])]
    # 漢字を置いた時点で一番軽い形でも元の行より SCREEN（＝GAIN）軽くならなければ、補正し直しても直す形にはまず
    # ならない（雲の紫の行 65 か所で、直った所はどれも置いた時点で 9,000 以上軽かった）。補正し直しの前に見送る
    need = min(GAIN, GAIN_SHARE * base)
    if not pre:
        return None
    if base - pre[0][0] < min(SCREEN, need):
        got_p = _particle_one_key(done, a, b, pre, base, run, other_odd, typed)
        if got_p is not None:
            return got_p
        return _two_only(done, a, b, pre, tried, base, run, store, dict_index, context_vec, other_odd, typed)
    # 同じ行になった候補は1度だけ補正し直す（PC で紫1か所 6回×約3秒 掛かった・2026-11-01）
    texts = list(dict.fromkeys(t for _c, t, _r in pre[:TOP]))
    # 二番との差は短い行でも MARGIN のまま（割合にすると、かなの行で並んだ二番を越えて稀な漢字の語を選んだ）
    margin = MARGIN
    seen1 = _judge(done, a, b, texts, run, other_odd, typed)
    if os.environ.get('CN_PICK_UNTOUCHED_ONE') != '0':
        # 紫の所（なも）に手を付けずほかの所だけ替えて、なお紫の残る形（切り掛けないようなも）は、紫の所の不自然さを
        # 説明しない。一番の座に置かない（2026-11-16 うに「ようなも という不自然な形が残るものは優先してはいけない」）。
        # 既定オン（batch597、CN_PICK_UNTOUCHED_ONE=0 で前のまま）。前は既定オフ: 短い束で打ち違いの行の紫が1つ消えた（雲の692行では今は消えない）
        for t in [t for t, (c, ok) in list(seen1.items()) if not ok and _untouched(done, t, a, b)]:
            del seen1[t]
    _NGRAM_PICKED[0] = False
    got = _pick(seen1, margin)
    if got is not None and _NGRAM_PICKED[0] and os.environ.get('CN_PICK_NGRAM_NEED') != '0':
        # 前後の3連ではっきり勝った形は、軽くなる幅を NGRAM_NEED まで緩める（3連が裏付けの1つ）。CN_PICK_NGRAM_NEED=0 で前のまま
        need = need * NGRAM_NEED
    if got is None and between and os.environ.get('CN_RESPELL_BETWEEN') != '0':
        # 1打の打ち違いの形が一番自然で、二番が両隣の2打を1字にした形（2打の打ち違い）なら、少ない打ち違いの一番を採る
        # （「最大か」と「さいです」: さいでいか → で→だ の1打と、いか→す の2打）
        rd_of = {t: r for _c, t, r in pre}
        ok = sorted((c, t) for t, (c, v) in seen1.items() if v)
        # 同じ読みの置き方の違い（最大化・最大か）は1つにまとめる（安いほう）
        _rd_seen = set()
        ok = [x for x in ok if not (rd_of.get(x[1]) in _rd_seen or _rd_seen.add(rd_of.get(x[1])))]
        if ok and rd_of.get(ok[0][1]) not in between and all(
                rd_of.get(t) in between or c - ok[0][0] >= margin for c, t in ok[1:]):
            got = (ok[0][1], ok[0][0])
            # 打ち違いの少ない形を採ったので、下の2打の戻しの形（さいだいが）とは比べない
            if base - got[1] >= need and not _stacked_inside(done, a, b, seen1, got[0], rds):
                return got[0]
    if got is None and FEWEST.get() and os.environ.get('CN_RESPELL_FEWEST') != '0':
        # 紫の残らない形が MARGIN の内に並んだら、打った読みからの打ち違いの数（キーの数え）が一番少ない形が1つだけなら
        # それを採る（もみと: み の巻き込み1打を抜いた もと と、2打を替えた 文字・味噌）。少ない形が二番より
        # MARGIN 以上不自然なら採らない
        rd_of = {t: r for _c, t, r in pre}
        if os.environ.get('CN_FEWEST_SOURCE') != '0':
            # 補正し直しでさらに替わった行（漢字1字を後の段がかなに戻した形）は、戻しを当てた行の読みで数える
            # （戻しを当てた行にしか読みの控えが無く、数えられずに外れて紫のままだった・2026-11-14 未解決タブ）
            src_of = dict(getattr(seen1, 'came', {}) or {})
            src_of.update(getattr(seen1, 'source', {}) or {})
            for t in list(seen1):
                if t not in rd_of and src_of.get(t) in rd_of:
                    rd_of[t] = rd_of[src_of[t]]
        ok = sorted((c, t) for t, (c, v) in seen1.items() if v)
        if ok:
            dist = {t: _key_edits(src.get(rd_of.get(t), ''), rd_of.get(t)) for _c, t in ok}
            near = [(c, t) for c, t in ok if c - ok[0][0] < margin and dist.get(t) is not None]
            if near:
                lo = min(dist[t] for _c, t in near)
                few = [(c, t) for c, t in near if dist[t] == lo]
                rds_few = {rd_of.get(t) for _c, t in few}
                if len(rds_few) == 1 and all(dist[t] > lo for _c, t in near if (_c, t) not in few):
                    c0, t0 = few[0]
                    # 1打の戻しで紫が消える形がそれ1つなら、行が軽くなる幅は半分でよい（も水戸 → もと: 水戸 も読める語で、
                    # 元の行もそれほど重くない）
                    need1 = need / 2 if lo == 1 and len(ok) == 1 else need
                    if base - c0 >= need1 and not _stacked_inside(done, a, b, seen1, t0, rds):
                        return t0
                elif (lo == 1 and len(rds_few) == 2 and os.environ.get('CN_FEWEST_PHYSICAL') != '0'
                      and all(dist[t] > lo for _c, t in near if (_c, t) not in few)):
                    # 1打の戻しが2通り（1打を抜いた形と1打を替えた形）並ぶなら、キーの並びで裏付けのある方が1つだけならそれ
                    # （抜いた字が両隣のキーの隣＝巻き込み、替えた字が元の字のキーの隣＝打ち違い）。2026-11-14 未解決タブ20行目:
                    # 真ん中の巻き込みの1字を抜く形と、3字目を替えた別の語が数え1で並んで紫のままだった
                    sup = [(c, t) for c, t in few if _physical_one(src.get(rd_of.get(t), ''), rd_of.get(t))]
                    if len({rd_of.get(t) for _c, t in sup}) == 1:
                        c0, t0 = sup[0]
                        if base - c0 >= need and not _stacked_inside(done, a, b, seen1, t0, rds):
                            return t0
    if got is None or base - got[1] < need:
        return None
    best, cost = got
    if _stacked_inside(done, a, b, seen1, best, rds):
        return None
    if os.environ.get('CN_PICK_SHIFT_SAME_KEY') != '0' and _shift_same_key(src, pre, best):
        # 1打の一番が、同じキーの Shift の押し忘れ・押し過ぎ（つ↔っ・よ↔ょ: キーの場所は合っている）を戻しただけの形なら、
        # 2打の形（もらつた → 漏らさぬ: 別のキー2つ）とは比べない。打ち違いの見立てとして一番小さい（2026-12-10
        # かな入力の誤字(2): 花束をもらつた が 漏らさぬ に負けて紫のままだった）。CN_PICK_SHIFT_SAME_KEY=0 で前のまま
        return best
    reps2 = []
    for _c, _t, r1 in pre[:SECOND_FROM]:
        for r in key_repairs(r1, done[:a][-1:], done[b:][:1]):
            r = getattr(r, 'reading', r)
            if r and r not in tried:
                tried.add(r)
                reps2.append(r)
                src[r] = src.get(r1, r1)
    pre2 = [x for x in _placed(done, a, b, reps2, store, dict_index, context_vec, src, tried) if x[0] < cost - margin]
    if not pre2:
        return best
    seen2 = _judge(done, a, b, list(dict.fromkeys(t for _c, t, _r in pre2[:SECOND_TOP])), run, other_odd, typed)
    cut = False
    if os.environ.get('CN_PICK_UNTOUCHED') != '0':
        # 既定オン（2026-11-16 batch597。オフだった理由の紫の消えは、外して比べる形が無くなった時は決めないことで止めた）。2打の形のうち、紫の所から離れた所も替えた形（切り掛けないようにも の が→かけ）は比べない。打ち違いの跡は紫の所に
        # 在る（2026-11-16 うに「確率が低い文字連結の所にタイプミスがある」）。CN_PICK_UNTOUCHED=0 で前のまま
        for t in list(seen2):
            ops = [o for o in difflib.SequenceMatcher(None, done, t, autojunk=False).get_opcodes() if o[0] != 'equal']
            if any(o[2] < a or o[1] > b for o in ops) or _adds_far_edit(done, best, t):
                del seen2[t]
                cut = True
    if os.environ.get('CN_PICK_TABLE_COMPOUND') != '0':
        # 1打の一番が、直した所を含む漢字の並びを表に在る語（行番号）にしたなら、その並びを表に無い組（牛番号）にする
        # 2打の形とは比べない。打ち違いの数が少なく、語の裏付けもある形を、並びの費用だけで2打の形に替えない
        # （2026-11-17 補正担当: うに「過去は直っていた」付く先の無い ゜ の行）。CN_PICK_TABLE_COMPOUND=0 で前のまま
        run1 = _kanji_run_at(best, a, b + len(best) - len(done))
        if run1 and _table_word(run1):
            for t in list(seen2):
                r2 = _kanji_run_at(t, a, b + len(t) - len(done))
                if r2 != run1 and not (r2 and _table_word(r2)):
                    del seen2[t]
    if not any(ok and c < cost - margin for c, ok in seen2.values()):
        # 離れた所を替えた形を外したために比べる形が無くなったなら、決めずに紫のまま（外す前は二番で迷っていた所。
        # 2026-11-16 うに「壊れるから入れない判断を疑う」: 既定オフの理由だった打ち違いの行の紫の消えを、ここで止める）
        return None if cut else best
    seen2[best] = (cost, True)
    got2 = _pick(seen2, margin)
    return got2[0] if got2 else None


def _kanji_run_at(text, a, b):
    """text の [a, b) に掛かる漢字の並び（前後へ漢字が続く限り広げる）。2字以上でなければ ''。"""
    a, b = max(0, a), min(len(text), max(a, b))
    ks = [i for i in range(a, b) if _kanji(text[i])]
    if not ks:
        return ''
    s, e = ks[0], ks[-1] + 1
    if any(not _kanji(text[i]) for i in range(s, e)):
        return ''
    while s > 0 and _kanji(text[s - 1]):
        s -= 1
    while e < len(text) and _kanji(text[e]):
        e += 1
    return text[s:e] if e - s >= 2 else ''


def _table_word(w):
    try:
        import corrector
        return bool(corrector._table_readings_for_surface(w))
    except Exception:
        return False


_DROP_KANA = ('あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん'
              'がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽっゃゅょー')


def _choose_dropped(done, a, b, rds, run, store, dict_index, context_vec, other_odd=(), typed=False):
    """紫の所の読みに1字を足した形（かな入力の脱字: ならんで → なんで）だけで見る。決め方は1打と同じ
    （GAIN・MARGIN・紫が残らない）。うに 2026-11-02 の画面（脱字の行が直らず紫のまま）。"""
    import morphology
    base = morphology.path_cost(done)
    if base is None or _dict_compound_kana(done, a, b):
        return None
    tried = set(rds)
    reps, src = [], {}
    for rd in rds:
        if not rd or len(rd) > 8:
            continue
        for k in range(len(rd) + 1):
            for ch in _DROP_KANA:
                r = rd[:k] + ch + rd[k:]
                if r not in tried:
                    tried.add(r)
                    reps.append(r)
                    src[r] = rd
    pre = _placed(done, a, b, reps, store, dict_index, context_vec, src, tried)
    need = min(GAIN, GAIN_SHARE * base)
    if not pre or base - pre[0][0] < min(SCREEN, need):
        return None
    texts = list(dict.fromkeys(t for _c, t, _r in pre[:TOP]))
    seen = _judge(done, a, b, texts, run, other_odd, typed)
    # 抜けの戻しは候補が多く、費用だけでは別の語に化けやすい（onekey3 で誤りが増えた）。左の 名詞＋助詞 との組が
    # 例文か組の表に在る形が1つだけのときだけ採る
    got = _pick_by_frame(done, a, b, seen, MARGIN)
    if got is None or base - got[1] < need:
        return None
    return got[0]


def _choose_shifted(done, a, b, rds, run, store, dict_index, context_vec, other_odd=(), typed=False, beat=None):
    """紫の所の読みの、同じ手の続く2〜4打を同じ向きに1列戻した形（hand_shift・手の位置のずれ）だけで見る。
    決め方は1打と同じ（GAIN・MARGIN・紫が残らない）。2026-11-06 隣キーの巻き込みのサンプル文の試験。"""
    import morphology, hand_shift
    base = morphology.path_cost(done)
    if base is None or _dict_compound_kana(done, a, b):
        return None
    raw = done[a:b]
    if os.environ.get('CN_SHIFT_RAW_MARK') != '0' and raw and raw not in rds \
            and any(c in '゛゜' for c in raw) and all(_is_hira(c) or c in '゛゜' for c in raw):
        # 浮いた ゛゜ は1つのキー（うに 11-09）。片付けた後の読み（いがみ）でなく、゛ を1打に残した打った形
        # （いん゛み → てがみ: 左手が右へ1列）にもずれの戻しを当てる（2026-11-10 全体評価）。CN_SHIFT_RAW_MARK=0 で前のまま
        rds = [raw] + list(rds)
    tried = set(rds)
    reps, src = [], {}
    for rd in rds:
        if not rd or len(rd) > MAX_READ:
            continue
        for r in hand_shift.kana_repairs(rd):
            if r not in tried:
                tried.add(r)
                reps.append(r)
                src[r] = rd
    pre = _placed(done, a, b, reps, store, dict_index, context_vec, src, tried)
    if os.environ.get('CN_SHIFT_TRIM') != '0':
        # 前後の語を足して広げた読み（ですが＋えりすうと＋お）は、字のままの平仮名の前後（ですが・お）を外し、替わった所
        # （襟数と → おりかえし）だけに漢字を置き直した形も比べる。広げた読み全体に置くと、前後の助詞まで置き直そうと
        # して漢字に届かない（2026-11-10 全体評価の reject_trace）。CN_SHIFT_TRIM=0 で前のまま
        groups = {}
        for r in reps:
            rd = src.get(r) or ''
            if not rd:
                continue
            p = 0
            while p < min(len(r), len(rd), b - a) and r[p] == rd[p] and done[a + p] == rd[p]:
                p += 1
            q = 0
            while q < min(len(r), len(rd), b - a) - p and r[len(r) - 1 - q] == rd[len(rd) - 1 - q] \
                    and done[b - 1 - q] == rd[len(rd) - 1 - q]:
                q += 1
            if p or q:
                groups.setdefault((p, q), []).append(r)
        for (p, q), rs in groups.items():
            inner = [r[p:len(r) - q] for r in rs]
            sub = {r[p:len(r) - q]: src[r][p:len(src[r]) - q] for r in rs}
            try:
                got = _placed(done, a + p, b - q, inner, store, dict_index, context_vec, sub,
                              {x[p:len(x) - q] for x in tried})
            except Exception:
                got = []
            pre.extend(got)
        pre.sort(key=lambda x: x[0])
    need = min(GAIN, GAIN_SHARE * base)
    if not pre or base - pre[0][0] < min(SCREEN, need):
        return None
    if beat is not None and pre[0][0] >= beat and os.environ.get('CN_SHIFT_BEAT') != '0':
        # 1打の戻しの答え（紫なし）が、ずれの戻しのどの候補より軽いなら、ずれの側は補正し直さない（比べても1打が残る。
        # 補正し直しの時間で読み直しの時間切れに掛かり、1打の答えまで捨てていた: 1.18.3 の CI・挙動関連担当の切り分け）。
        # CN_SHIFT_BEAT=0 で前のまま
        return None
    texts = list(dict.fromkeys(t for _c, t, _r in pre[:TOP]))
    rep_of = {}
    for _c, t, r in pre[:TOP]:
        # どのずれの戻しか: 元の読みから替えた所（位置と替えた字）。読みの違う2つの元（出: で／しゅつ）でも同じずれは同じ
        rd0 = src.get(r)
        key = r
        if rd0:
            key = tuple((i1, i2, r[j1:j2]) for tag, i1, i2, j1, j2 in
                        __import__('difflib').SequenceMatcher(None, rd0, r, autojunk=False).get_opcodes() if tag != 'equal')
        rep_of.setdefault(t, key)
    came = {}     # 補正し直した行 → 戻した読み（どのずれの戻しから来たか）

    def run_noted(text, _run=run):
        g = _run(text)
        if isinstance(g, dict):
            came.setdefault(g.get('corrected') or text, set()).add(rep_of.get(text, text))
        return g
    _IN_SHIFT[0] = True
    try:
        seen = _judge(done, a, b, texts, run_noted, other_odd, typed)
    finally:
        _IN_SHIFT[0] = False
    # 補正し直しがさらに別の所を直した形（ずれの戻し＋もう1打の直し: おらよに → おらに）は、打った形から遠いので競わせない
    for t in list(seen.further):
        seen.pop(t, None)
    _SHIFT_LAST[0] = (done, dict(seen), need, base)
    got = _pick(seen, MARGIN)
    if got is None and os.environ.get('CN_SHIFT_SAME_GROUP') != '0':
        # 並ぶ形がどれも同じずれの戻し（てがみ）から来て、補正し直しが別の所の表記だけ分けた形（手紙を出した／
        # 手紙をでした）なら、打った形を多く残す形を採る（2026-11-10 いん゛み）。CN_SHIFT_SAME_GROUP=0 で前のまま
        oks = sorted((c, t) for t, (c, ok) in seen.items() if ok)
        if oks:
            close = {t: seen[t] for c, t in oks if c - oks[0][0] < MARGIN}
            if len(close) >= 2 and _shift_rivals(close, came, base, 0) == 1:
                def changed(t):
                    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in
                               __import__('difflib').SequenceMatcher(None, done, t, autojunk=False).get_opcodes()
                               if tag != 'equal')
                t = min(close, key=lambda t: (changed(t), close[t][0]))
                got = (t, close[t][0])
    if got is None or base - got[1] < need:
        return None
    # ずれの戻し方が2つ以上どれも紫なしに語になる（れら→りに・らく→せま の 分かりにくかった／分かれ狭かった）なら、
    # どちらのずれか決まらない。費用の差で選ばず紫のまま（2026-11-06 巻き込みの試し）。CN_SHIFT_RIVAL=0 で前のまま
    if __import__('os').environ.get('CN_SHIFT_RIVAL') != '0' and \
            _shift_rivals(seen, came, base, need) >= 2:
        return None
    # 漢字に変換されていた所を、ずれの戻しで平仮名だけに替える形（読んで → わなで）は採らない。ずれた打鍵を IME が
    # 漢字にしたなら、打つつもりの読みも IME は漢字に変換するはずで、戻した形が平仮名のまま残るのは打ったつもりの
    # 形ではない（2026-11-07 雲の試し）。CN_SHIFT_KEEP_KANJI=0 で前のまま
    if __import__('os').environ.get('CN_SHIFT_KEEP_KANJI') != '0':
        import difflib
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, done, got[0], autojunk=False).get_opcodes():
            if tag != 'equal' and any(_kanji(c) for c in done[i1:i2]) and got[0][j1:j2] \
                    and not any(_kanji(c) for c in got[0][j1:j2]):
                return None
    if os.environ.get('CN_SHIFT_KEEP_COMMON') != '0' and _shift_replaces_common_word(done, got[0]):
        return None
    _SHIFT_USED[0] = hand_shift.MAX_RUN     # 打った形からの遠さの許し（ずれた打鍵の数まで）
    return got[0]


_SHIFT_USED = [0]
_IN_SHIFT = [False]   # ずれの戻しを比べている間だけ True（身近な名詞を稀な語としない決まりはここだけ・無柄化→無縁 を避ける）


def _shift_rivals(seen, came, base, need):
    """紫なしに語になる形の、元のずれの戻し（読み）の数。同じ戻し（てがみ）から補正し直しで表記だけ分かれた形
    （手紙を出した／手紙をでした）は1つと数える（2026-11-10 いん゛み）。CN_SHIFT_RIVAL_BY_READ=0 なら形の数。"""
    oks = [t for t, (c, ok) in seen.items() if ok and base - c >= need]
    if os.environ.get('CN_SHIFT_RIVAL_BY_READ') == '0':
        return len(oks)
    groups = []
    for t in oks:
        src = came.get(t) or {t}
        for g in groups:
            if g & src:
                g |= src
                break
        else:
            groups.append(set(src))
    return len(groups)


_STOP = '。、，．,.！？!?「」『』（）() 　\t'


def _typed_window(field, fa, fb, side=3, limit=14, whole_word=True):
    """IME が漢字にした所の手のずれを見る並び: 紫の所に掛かる漢字・片仮名の語（打った読みの記録 ime_readings_for）と、
    前後の語1つずつ（平仮名は字のまま・近い side 字まで、漢字の語は記録の読み）をつないだ読み。
    ずれた読みを IME が 漢字の語＋後ろのかな に割った形（襟数｜と＝えりすうと → おりかえし）でも、ずれた打鍵の全体に届く
    （2026-11-10 全体評価の reject_trace）。(a, b, [読み], a, b)。記録が無ければ None。CN_SHIFT_TYPED_WINDOW=0 で見ない。"""
    try:
        from kanji_guess import ime_readings_for
    except Exception:
        return None
    lo, hi = fa, fb
    while lo > 0 and field[lo - 1] not in _STOP:
        lo -= 1
    while hi < len(field) and field[hi] not in _STOP:
        hi += 1
    runs = []          # [(開始, 終わり, 平仮名か)]
    i = lo
    while i < hi:
        h = _is_hira(field[i]) or field[i] in '゛゜ー'
        j = i
        while j < hi and (_is_hira(field[j]) or field[j] in '゛゜ー') == h:
            j += 1
        runs.append((i, j, h))
        i = j
    core = [k for k, (x, y, _h) in enumerate(runs) if x < fb and fa < y]
    if not core or all(runs[k][2] for k in core):
        return None

    def read(k):
        x, y, h = runs[k]
        if h:
            return _hira(field[x:y])
        got = [_hira(r) for r in (ime_readings_for(field[x:y]) or ()) if r]
        got = [r for r in got if r and all(_is_hira(c) or c in 'ー゛゜' for c in r)]
        return got[0] if got else None
    parts = []
    for k in range(core[0], core[-1] + 1):
        r = read(k)
        if r is None:
            return None
        parts.append(r)
    a, b = runs[core[0]][0], runs[core[-1]][1]
    reading = ''.join(parts)
    k = core[0] - 1
    if k >= 0:
        x, y, h = runs[k]
        word = None
        if whole_word and h and k >= 1 and not runs[k - 1][2] and os.environ.get('CN_SHIFT_WINDOW_WORD') != '0':
            # 前の平仮名が漢字の語の送り仮名（燃｜え）なら、語ごと（打った読みの記録 もえ）入れる。送り仮名だけを足すと
            # ずれた打鍵の頭（も）に届かず、後ろだけ置いた途中の直し（燃え少し）になる（2026-11-10 全体評価の束）
            got = [_hira(r) for r in (ime_readings_for(field[runs[k - 1][0]:y]) or ()) if r]
            got = [r for r in got if r and all(_is_hira(c) or c in 'ー゛゜' for c in r)]
            if got and len(got[0]) + len(reading) <= limit:
                word = (runs[k - 1][0], got[0])
        if word:
            reading, a = word[1] + reading, word[0]
        elif h:
            x = max(x, y - side)
            reading, a = _hira(field[x:y]) + reading, x
        else:
            r = read(k)
            if r and len(r) + len(reading) <= limit:
                reading, a = r + reading, x
    k = core[-1] + 1
    if k < len(runs):
        x, y, h = runs[k]
        if h:
            y = min(y, x + side)
            reading, b = reading + _hira(field[x:y]), y
        else:
            r = read(k)
            if r and len(r) + len(reading) <= limit:
                reading, b = reading + r, y
    if len(reading) > limit or len(reading) > MAX_READ:
        return None
    return a, b, [reading], a, b


def _shift_replaces_common_word(done, fixed):
    """ずれの戻しが替える所が、IME が漢字にした身近な1語（顔を｜書く の 書く）だけなら True。手の位置のずれで打った読みは
    IME が珍しい字の並び（策尾・口枷・襟数）にするもので、身近な語にまとまった所は打つつもりの語（うに 2026-11-10
    55行目: 顔を書く → 顔を好き）。CN_SHIFT_KEEP_COMMON=0 で前のまま。"""
    try:
        import ime_reconvert
        from morphology import tokenize
        ops = [o for o in difflib.SequenceMatcher(None, done, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not ops:
            return False
        a, b = ops[0][1], max(ops[-1][2], ops[0][1] + 1)
        toks = [t for t in tokenize(done) if t.start < b and a < t.end]
        if len(toks) != 1:
            return False
        t = toks[0]
        if not any(_kanji(c) for c in t.surface) or t.pos in ('記号',):
            return False
        return ime_reconvert._rank(t.surface) <= COMMON_NEW
    except Exception:
        return False


def _shift_spans(field, a, b, rds, fa, fb, dict_index, typed_window=True, most=3):
    """手のずれを見る所の候補（前から順に試す・多くて most 個）。各 (a, b, 読み, 並びの頭, 並びの終わり)。
    1) IME が漢字にした字があれば、紫の所（か、その所を含む打った読みの所 a, b）の漢字の語の打った読みに前後の語を
       つないだ並び（_typed_window）。前の送り仮名の語を語ごと入れた形（燃え｜髪は → もえかみは）、入れない形の順。
    2) 紫の所を含むかなの並び全体（浮いた ゛゜ も1打として並びに入れる）。広げられなければ元の所。"""
    def kana(c):
        return 'ぁ' <= c <= 'ゖ' or (c in '゛゜' and os.environ.get('CN_SHIFT_RAW_MARK') != '0')
    out = []

    def add(sp):
        if sp is not None and (sp[0], sp[1], tuple(sp[2])) not in [(x[0], x[1], tuple(x[2])) for x in out]:
            out.append(sp)
    if typed_window and os.environ.get('CN_SHIFT_TYPED_WINDOW') != '0':
        lo, hi = (min(fa, a), max(fb, b)) if os.environ.get('CN_SHIFT_WINDOW_AB') != '0' else (fa, fb)
        if any(not kana(c) for c in field[lo:hi]):
            tries = [(lo, hi)] + ([(fa, fb)] if (lo, hi) != (fa, fb) else [])
            # 広い所の語のどれかに記録が無ければ（終｜わ の 終）、紫に近い漢字の語から1つずつ見る
            pos = [x for x in range(lo, hi) if not kana(field[x]) and (x == lo or kana(field[x - 1]))]
            tries += [(x, x + 1) for x in sorted(pos, key=lambda x: min(abs(x - fa), abs(x - fb)))]
            for x, y in tries:
                if any(not kana(c) for c in field[x:y]):
                    w1 = _typed_window(field, x, y)
                    if w1 is not None:
                        add(w1)
                        add(_typed_window(field, x, y, whole_word=False))
                        break
    ra, rb = fa, fb
    while ra > 0 and kana(field[ra - 1]):
        ra -= 1
    while rb < len(field) and kana(field[rb]):
        rb += 1
    sp2 = None
    if (ra, rb) != (fa, fb) and rb - ra <= 12:
        sp2 = _span_reading(field, ra, rb, dict_index=dict_index)
    add((sp2[0], sp2[1], sp2[2], ra, rb) if sp2 is not None else (a, b, rds, fa, fb))
    return out[:most]


def _shift_rare_word(field, fixed):
    """手の位置のずれの戻し（続く2〜4打をまとめて替える見立て）が、替えた所に珍しい語（使われやすさの段が
    ime_reconvert.DOUBT 以上: 馳せ）を置いた形なら True。ずれの戻しは1打の戻しより多くの字を替えるので、語の並びの
    費用だけでは意味の通らない並び（でばーた → で馳せ下手）も軽く出る（2026-12-10 かな担当、うにのタイピング検査の行
    デパート が ではせへた になった）。CN_SHIFT_RARE_WORD=0 で前のまま"""
    if os.environ.get('CN_SHIFT_RARE_WORD') == '0' or not fixed or fixed == field:
        return False
    try:
        import ime_reconvert as _ir
        from morphology import tokenize
        toks = list(tokenize(fixed))
        ops = [o for o in difflib.SequenceMatcher(None, field, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
        hit = [t for t in toks if any(t.start < max(o[4], o[3] + 1) and o[3] < t.end for o in ops)]
        # 替えた所が内容の語1つ（手間取った: 動詞＋た）なら、珍しくても1語の読みとして確かめられている。珍しい語を含み、
        # 内容の語が2つ以上に割れた形（馳せ｜へた）だけ止める
        content = [t for t in hit if t.pos in ('名詞', '動詞', '形容詞', '副詞', '形容動詞', '連体詞')]
        if len(content) < 2:
            return False
        for t in hit:
            if _ir._token_rarity(t, toks) >= _ir.DOUBT:
                return True
    except Exception:
        return False
    return False


def _shift_span(field, a, b, rds, fa, fb, dict_index, typed_window=True):
    """_shift_spans の一番目。"""
    return _shift_spans(field, a, b, rds, fa, fb, dict_index, typed_window)[0]


_SHIFT_LAST = [None]   # 最後の _choose_shifted の (行, {形: (費用, 紫なし)}, need, base)。1打の戻しと比べる所が読む


def _pick_by_frame(done, a, b, seen, margin):
    """一番と並ぶ形（MARGIN の内）のうち、紫の所の述語が左の 名詞＋助詞 と語の組の表（collocation_table）の組に
    なる形が1つだけなら、それ（列に＋並ぶ・学ぶ／舞う が並んだ時の 並ぶ）。決まらなければ None。"""
    try:
        import morphology
        import collocation_repair as C
        triples = C.table()[0]
    except Exception:
        return None
    try:
        import pair_choice
        pairs = (pair_choice._table() or ({}, {}))[0]
    except Exception:
        pairs = {}
    ranked = sorted(((c, t) for t, (c, ok) in seen.items() if ok), key=lambda x: x[0])
    if not ranked:
        return None
    close = [(c, t) for c, t in ranked if c - ranked[0][0] < margin]
    hits = []
    for c, t in close:
        toks = list(morphology.tokenize(t))
        shift = len(t) - len(done)
        e2 = b + shift
        for i, p, v, k in C._frames(toks, t):
            # 組の表か、例文（Tatoeba）の 名詞＋助詞＋述語 の組に3回以上在る
            if toks[k].start < e2 and a < toks[k].end and (
                    (toks[i].surface, p, v) in triples or pairs.get('\t'.join((p, toks[i].surface, v)), 0) >= 3):
                hits.append((t, c))
                break
    if len(hits) != 1:
        return None
    return hits[0]


import os
import contextvars as _cv
# 打鍵中の行は2打の戻しを後回しにする（挙動関連担当 2026-11-02: 1字目に約10秒・_two_only の補正し直し）。
# 後回しにした行は答えに deferred_stages が付き、呼び手が手の止まった時に後回しなしで解析し直す。答えはそこで同じになる
JUDGE_DEFER_SEC = 1.0   # 打鍵中の行で、_judge の補正し直しがこの秒を超えたら残りを後回しにする
DEFER_TWO = _cv.ContextVar('odd_respell_defer_two', default=None)   # None: 後回しにしない／list: 後回しにした印を足す


def _defer(name):
    """打鍵中の行（DEFER_TWO が list）なら name を後回しの印に足して False（その段は手が止まってから）。"""
    deferred = DEFER_TWO.get()
    if deferred is None:
        return True
    if name not in deferred:
        deferred.append(name)
    return False


def _two_only(done, a, b, pre, tried, base, run, store, dict_index, context_vec, other_odd, typed):
    deferred = DEFER_TWO.get()
    if deferred is not None:
        deferred.append('odd_respell_two')
        return None
    return _two_only_now(done, a, b, pre, tried, base, run, store, dict_index, context_vec, other_odd, typed)


def _two_only_now(done, a, b, pre, tried, base, run, store, dict_index, context_vec, other_odd, typed):
    """1打の戻しではどれも軽くならないとき、2打の戻し（小書きと隣のキーの2か所の打ち違い）だけで見る。
    行のほかの所がもう正しいと、1打の形がどれも SCREEN に届かず、2打の形を見ないまま紫に残っていた（ほかの所に
    打ち違いが残っている間だけ直っていた・2026-11-01 B）。決め方は1打と同じ（GAIN・MARGIN・紫が残らない）。"""
    from contextual_repair import key_repairs
    reps2 = []
    for _c, _t, r1 in pre[:SECOND_FROM]:
        for r in key_repairs(r1, done[:a][-1:], done[b:][:1]):
            r = getattr(r, 'reading', r)
            if r and r not in tried:
                tried.add(r)
                reps2.append(r)
    pre2 = _placed(done, a, b, reps2, store, dict_index, context_vec, None, tried)
    need = min(GAIN, GAIN_SHARE * base)
    if not pre2 or base - pre2[0][0] < min(SCREEN, need):
        return None
    texts = list(dict.fromkeys(t for _c, t, _r in pre2[:SECOND_TOP]))
    # 1打の形が2打の一番と MARGIN 以内に並ぶなら、それも一緒に比べる（1打で自然な文になる形 忘れちゃった を
    # 見ないまま、2打の 忘れちゃって に替えていた）。並べば紫のまま。CN_TWO_WITH_ONE=0 で前のまま
    if os.environ.get('CN_TWO_WITH_ONE') != '0':
        texts += [t for c, t, _r in pre[:SECOND_FROM] if c < pre2[0][0] + MARGIN and t not in texts][:2]
    seen = _judge(done, a, b, texts, run, other_odd, typed)
    got = _pick(seen, MARGIN)
    if got is None or base - got[1] < need:
        return None
    if got[0] in {t for _c, t, _r in pre}:
        return None
    _TWO_USED[0] = True
    return got[0]


def _kata_common_pair(field, fixed):
    """直しが消す・替える所が、身近な片仮名の語と身近な漢字の語の並び（タブ｜欄）だけでできているか。片仮名の語は書き手が
    IME で選んだ外来語で、身近な語2つの組み合わせは表に無いだけの複合語（2026-11-17 うに 誤判定: 隣のタブ欄の →
    隣の多分の）。CN_RESPELL_KATA_PAIR=0 で前のまま"""
    if os.environ.get('CN_RESPELL_KATA_PAIR') == '0' or not fixed or fixed == field:
        return False
    try:
        from morphology import tokenize
        import ime_reconvert as R
        toks = list(tokenize(field))
    except Exception:
        return False
    sm = difflib.SequenceMatcher(None, field, fixed, autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    a, b = ops[0][1], max(ops[-1][2], ops[0][1] + 1)
    hit = [t for t in toks if t.start < b and a < t.end]
    kata = lambda x: all('ァ' <= c <= 'ヶ' or c == 'ー' for c in x)
    return (len(hit) >= 2 and all(t.pos == '名詞' and R._rank(t.surface) < R.DOUBT for t in hit)
            and any(kata(t.surface) and len(t.surface) >= 2 for t in hit))


def _common_changed_rare_left(field, fixed, fa, fb):
    """紫の所の読み直しが、紫の中の身近な漢字の語（値）の読みだけを替え、紫の中の珍しい語（総尺）の読みには触れないか。
    紫の理由は珍しい語のほうにあるので、身近な語を替える直しは理由に答えていない（2026-11-17 うに 誤判定: 値総尺 →
    当て総尺）。読みで比べる（読み直しの途中は 当てそうしゃく のようにかなで出る）。CN_RESPELL_RARE_LEFT=0 で前のまま"""
    if os.environ.get('CN_RESPELL_RARE_LEFT') == '0' or not fixed or fixed == field:
        return False
    try:
        from morphology import tokenize
        import ime_reconvert as R
        ftoks = list(tokenize(field))
        xtoks = list(tokenize(fixed))
    except Exception:
        return False
    hira = lambda x: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in (x or ''))
    if not all(t.reading for t in ftoks + xtoks):
        return False
    fr = ''.join(hira(t.reading) for t in ftoks)
    xr = ''.join(hira(t.reading) for t in xtoks)
    p = 0
    while p < min(len(fr), len(xr)) and fr[p] == xr[p]:
        p += 1
    q = 0
    while q < min(len(fr), len(xr)) - p and fr[len(fr) - 1 - q] == xr[len(xr) - 1 - q]:
        q += 1
    a, b = p, max(p + 1, len(fr) - q)
    hit, rest, pos = [], [], 0
    for t in ftoks:
        n = len(hira(t.reading))
        if t.start < fb and fa < t.end:
            (hit if pos < b and a < pos + n else rest).append(t)
        pos += n
    kan = lambda t: all('一' <= c <= '鿿' or c == '々' for c in t.surface)
    if not hit or not rest or not all(kan(t) and t.pos == '名詞' for t in hit):
        return False
    return (all(R._rank(t.surface) < R.DOUBT for t in hit)
            and any(kan(t) and R._rank(t.surface) >= R.DOUBT_KEY for t in rest))


def _ascii_letter_dropped(before, after):
    """直しが、数の代わりに置いた半角の英字1字（その n 文字目・n 回目・x 個）を消すか替えるか。英字の後ろが数える語
    （助数詞・…目）なら、英字は数を表す記号で打ち残しではない（2026-11-17 うに 誤判定: その n 文字目 → その文字目。
    ローマ字の打ち残しの半角英字 さm歩 は今までどおり直す）。CN_RESPELL_KEEP_ASCII=0 で前のまま"""
    if os.environ.get('CN_RESPELL_KEEP_ASCII') == '0' or not after:
        return False
    import difflib
    try:
        from morphology import tokenize
    except Exception:
        return False
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        for k in range(i1, i2):
            c = before[k]
            if not (c.isascii() and c.isalpha()) or (k > 0 and before[k - 1].isascii() and before[k - 1].isalnum()) \
                    or (k + 1 < len(before) and before[k + 1].isascii() and before[k + 1].isalnum()):
                continue
            rest = before[k + 1:].lstrip(' ')
            try:
                toks = list(tokenize(rest[:8]))
            except Exception:
                continue
            if not toks:
                continue
            if str(toks[0].pos_sub or '').endswith('助数詞'):
                return True
            run = ''
            for t in toks:
                if not all('一' <= ch <= '鿿' for ch in t.surface):
                    break
                run += t.surface
            if run.endswith('目') and len(run) >= 2:
                return True
    return False


def _reduplicated(field, fa, fb):
    """紫を含むかなの並びが、2字以上の同じ並びを2回くり返した形（わうわう・ぴよぴよ）か。畳語の擬音・擬態語は
    打ち違いでは揃って出ないので、書き手が打ったままとみて読み直さない（2026-11-17 うに 誤判定: わうわう → わあわあ）。
    切り替え CN_RESPELL_KEEP_REDUP=0 で前のまま"""
    if os.environ.get('CN_RESPELL_KEEP_REDUP') == '0':
        return False
    def kana(c):
        return 'ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヶ' or c in 'ーゝゞ'
    ra, rb = fa, fb
    while ra > 0 and kana(field[ra - 1]):
        ra -= 1
    while rb < len(field) and kana(field[rb]):
        rb += 1
    for x in range(ra, rb):
        for n in range(2, (rb - x) // 2 + 1):
            if field[x:x + n] == field[x + n:x + 2 * n] and x < fb and fa < x + 2 * n:
                return True          # 紫に掛かるくり返し（がころころと の ころころ）
    return False


def _latin_dropped(field, fixed):
    """読み直しが、行の英字（その n 文字目 の n・x 軸の x）を消すか、別の字に替えるか。英字は日本語の行の中でも書き手が
    わざと置く記号・変数のことが多く、かなのキーの打ち違いの跡と決められない（2026-11-17 うに 誤判定: その n 文字目 →
    その文字目）。紫のまま残す。CN_RESPELL_KEEP_LATIN=0 で前のまま"""
    if os.environ.get('CN_RESPELL_KEEP_LATIN') == '0' or not fixed:
        return False
    lat = lambda t: [c for c in t if c.isascii() and c.isalpha() or 'ａ' <= c <= 'ｚ' or 'Ａ' <= c <= 'Ｚ']
    a, b = lat(field), lat(fixed)
    return bool(a) and len(b) < len(a)


def _off_mark(field, fixed, fa, fb):
    """紫の所の読み直しが、紫の所（field の [fa, fb)）に1字も掛からず、紫の外だけを替えたか（察して｜返事 の 返事 の紫で
    察して → そっと と替えた: 2026-11-17 補正担当）。紫の所を直さない直しは、紫の理由に答えていない。
    CN_RESPELL_OFF_MARK=0 で前のまま"""
    if os.environ.get('CN_RESPELL_OFF_MARK') == '0' or not fixed or fixed == field or fb <= fa:
        return False
    p = 0
    while p < min(len(field), len(fixed)) and field[p] == fixed[p]:
        p += 1
    q = 0
    while q < min(len(field), len(fixed)) - p and field[len(field) - 1 - q] == fixed[len(fixed) - 1 - q]:
        q += 1
    a, b = p, len(field) - q
    if b <= a:
        return False      # 字を足しただけ（挟んだ所が紫の端なら紫に掛かる）
    if (os.environ.get('CN_RESPELL_OFF_MARK_SWAP') != '0' and (b == fa or a == fb)
            and b - a == 2 and len(fixed) == len(field) and fixed[a:b] == field[a:b][::-1]):
        # 紫の端に接する2字の入れ替わり（なっ｜のた → なっ｜たの）は、紫の語の続き（なっ の後ろの た）を戻す直しで、
        # 紫の理由に答えている（2026-12-10 かな入力の誤字(2): 寒くなっのたで）。CN_RESPELL_OFF_MARK_SWAP=0 で前のまま
        return False
    return b <= fa or fb <= a


# 元の字を「確かな元の文」として守る門のうち、紫の所の中では元の字が証拠にならないもの。紫は、その所の語が
# 前後とつながらない・品詞が分からないと見た所で、そこに IME が置いた漢字（置き｜小名・連句｜ら）は打ち違いの読みの
# 変換で、本人が書いた語の証拠ではない（last_keystroke の文節の証明 ime_clause_proof と同じ考え）。
# 書き換えた所が全部、行の紫の中に在る時だけ外す（2026-12-10 かな入力の誤字(2): 連句ら→連絡・置き小名→大きな が
# 候補の一番なのに最後の検品で捨てられ紫のままだった）。CN_RESPELL_FINAL_ODD_SOURCE=0 で前のまま
_ODD_SOURCE_REASONS = ('unproven_original_object_predicate', 'native_nominal_verb_prefix')


def _inside_odd(i1, i2, odd):
    """[i1, i2) が紫の所（重なり・隣り合いをつないだもの）の中に収まるか。"""
    if not odd:
        return False
    cover = []
    for x, y in sorted(tuple(sp[:2]) for sp in odd):
        if cover and x <= cover[-1][1]:
            cover[-1] = (cover[-1][0], max(cover[-1][1], y))
        else:
            cover.append((x, y))
    if i1 == i2:
        return any(x <= i1 <= y for x, y in cover)     # 字を足すだけの所は、紫の端に接していれば紫の所
    return any(x <= i1 and i2 <= y for x, y in cover)


def _swap_touch(line, fixed, odd):
    """直しが紫の端に接する2字の入れ替わり（なっ｜のた → なっ｜たの）だけなら、その2字の所 [(a, b)]。ほかは []。
    入れ替わりの2字は紫の語の続き（_off_mark と同じ見方）なので、紫の所に数える。"""
    if not odd or len(line) != len(fixed) or line == fixed:
        return []
    p = 0
    while line[p] == fixed[p]:
        p += 1
    q = 0
    while line[len(line) - 1 - q] == fixed[len(fixed) - 1 - q]:
        q += 1
    a, b = p, len(line) - q
    if b - a != 2 or fixed[a:b] != line[a:b][::-1]:
        return []
    if any(y == a or x == b or (x < b and a < y) for x, y in (tuple(sp[:2]) for sp in odd)):
        return [(a, b)]
    return []


_SHIFT_FACES = {a + b for a, b in zip('つやゆよあいうえおわか', 'っゃゅょぁぃぅぇぉゎゕ')}


def _shift_face_one(t, g):
    """g が t の1字を同じキーの Shift の面（つ ↔ っ・あ ↔ ぁ など）に替えただけか"""
    if len(t) != len(g) or t == g:
        return False
    d = [k for k in range(len(t)) if t[k] != g[k]]
    return len(d) == 1 and (t[d[0]] + g[d[0]] in _SHIFT_FACES or g[d[0]] + t[d[0]] in _SHIFT_FACES)


def _near_name(line, i1, i2):
    """[i1, i2) が名前と見る所（敬称の前・@の後ろ）に掛かるか（名前の所の直しは後ろの段が戻し、紫も外すので、
    ここで門を外すと直しも紫も無い行になる: デシャン氏）。"""
    try:
        import correction_entry as _ce
        return any(x < max(i2, i1 + 1) + 1 and i1 - 1 < y for x, y in _ce._name_spans(line))
    except Exception:
        return False


_ONE_SLIP_LOOSE = []   # 空でない間は _one_slip_from_typed を前の広い決め（1打の内なら何でも）で見る


def _one_slip_from_typed(line, fixed):
    """打った読みの記録が在り、直した行の読みが打った読みの隣り合う2打の入れ替わり1つだけか（れんくら → れんらく・
    おきおな → おおきな）。紫の中の元の字を証拠から外すのは、この時だけ。1字の替え・抜き（しだて → そだて・
    あがお → かお）や2打以上の読み直し（もつねれ → もつもり）は外さない（2026-12-10 かな入力の誤字(2): 1打の替えまで
    外すと 詩建て → 育て・信号亜顔 → 信号顔 の誤った書き換えが出た）。"""
    try:
        typed = _typed_field_reading(line)
        if not typed or typed == line:
            return False
        if os.environ.get('CN_RESPELL_FINAL_ODD_SWAP_ONLY') == '0' or _ONE_SLIP_LOOSE:
            return not _far_from_typed(line, fixed, 1)   # 前のまま（1打の内なら何でも）
        strip = lambda x: ''.join(c for c in (x or '') if not (c.isspace() or c in '。、，．,.！？!?「」『』'))
        gots = {strip(_line_reading(fixed))} | {strip(x) for x in _line_reading_alts(fixed)}
        shift_ok = os.environ.get('CN_RESPELL_FINAL_ODD_SHIFT') != '0'
        for t in _typed_field_readings(line) or [typed]:
            for g in gots:
                if g and _key_distance_swap(_keys(t), _keys(g)) == 1 and _key_distance(_keys(t), _keys(g)) == 2:
                    return True
                # 同じキーの Shift の面1字（おしぇた → おしえた・てっだって → てつだって）も1打の打ち違いとして外す
                # （2026-12-10 874 の束: 入れ替えだけに絞ったら shift_extra-26・45 の正しい直しが紫に戻った）
                if shift_ok and g and _shift_face_one(t, g):
                    return True
        return False
    except Exception:
        return False


def _final_check_ok(line, fixed, ops, store, dict_index, odd=()):
    """紫の所の読み直しの書き換えも、ほかの直しと同じ共通の最終検査（corrector._check_replacement）を通す（適用点を
    1つでも迂回させると守りの門を素通りする。2026-11-26 補正担当: tests_ime_one_key の 共通の最終検査の試験）。
    CN_RESPELL_FINAL_CHECK=0 で前のまま。"""
    if os.environ.get('CN_RESPELL_FINAL_CHECK') == '0' or store is None:
        return True
    try:
        import corrector
        tk = corrector.make_tokenizer(store)
        odd = list(odd or ()) + _swap_touch(line, fixed, odd)
        for _tag, i1, i2, j1, j2 in ops:
            accepted, _reason = corrector._check_replacement(line, (i1, i2, fixed[j1:j2], '紫の所の打ち違い'),
                                                             store, tk, dict_index, ime_purple_proof=True)
            # キーの段（シフト）を見る門は、紫の所の1打の戻し（へんじほ→返事を）を止めた（2026-11-26 補正担当・
            # うに 写しアプリの報告）。CN_RESPELL_FINAL_PROOF=0 で前のまま
            if (accepted is None and _reason == 'original_key_shift_state'
                    and os.environ.get('CN_RESPELL_FINAL_PROOF') != '0'):
                continue
            if (accepted is None and _reason in _ODD_SOURCE_REASONS and _inside_odd(i1, i2, odd)
                    and os.environ.get('CN_RESPELL_FINAL_ODD_SOURCE') != '0' and _one_slip_from_typed(line, fixed)
                    and not _near_name(line, i1, i2)):
                continue
            # 手の位置のずれの戻し（続く2〜4打を1つのずれで説明した直し）は、打った用言＋名詞の頭（燃え｜髪）ごと別の語に
            # なるのが当たり前（もえかみ → もうすこ: 2026-12-10 かな担当、束 hand_shift-86）。書いた頭を守る門は当てない。
            # CN_SHIFT_FINAL_PREFIX=0 で前のまま
            if (accepted is None and _reason == 'native_nominal_verb_prefix' and _SHIFT_USED[0]
                    and os.environ.get('CN_SHIFT_FINAL_PREFIX') != '0'):
                continue
            # 手の位置のずれの戻し（続く2〜4打を1つのずれで説明した直し）は、打った用言＋名詞の頭（燃え｜髪）ごと別の語に
            # なるのが当たり前（もえかみ → もうすこ: 2026-12-10 かな担当、束 hand_shift-86）。書いた頭を守る門は当てない。
            # CN_SHIFT_FINAL_PREFIX=0 で前のまま
            if (accepted is None and _reason == 'native_nominal_verb_prefix' and _SHIFT_USED[0]
                    and os.environ.get('CN_SHIFT_FINAL_PREFIX') != '0'):
                continue
            if accepted is None and _reason not in _KEY_UNIT_REASONS:
                return False
    except Exception:
        return True
    return True


# 字の数・混ぜ書き・連体詞を見る門は、キーの単位の読み直し（べきんょう→勉強・じょうだん→冗談: 字数が変わるのが当たり前。
# ええ鼻→大きな: 直した形が連体詞）には当てない（2026-11-26 補正担当: bench・試験でこの3つの門だけが正しい直しを止めた）
_KEY_UNIT_REASONS = ('length_delta', 'native_mixed_kana_word', 'completed_adnominal_modifier')


def _detail(cur, fixed):
    p = 0
    while p < min(len(cur), len(fixed)) and cur[p] == fixed[p]:
        p += 1
    q = 0
    while q < min(len(cur), len(fixed)) - p and cur[len(cur) - 1 - q] == fixed[len(fixed) - 1 - q]:
        q += 1
    return [cur[p:len(cur) - q], fixed[p:len(fixed) - q], '紫の所の打ち違い']


def _stray_long_marks(line):
    """助詞のすぐ後ろで1語に切れた ー（かな入力で ー の隣のキーのかなを打つつもりが ー になり、IME が後ろを記号まじりに
    変換した形）から、次の助詞・記号の手前まで。紫が無くても見る（決め方はほかの紫と同じ GAIN・MARGIN なので、
    戻しがはっきり自然なときだけ直る・2026-11-01 B）。"""
    try:
        from morphology import tokenize
        toks = list(tokenize(line))
    except Exception:
        return []
    out = []
    for i, t in enumerate(toks):
        if t.surface != 'ー' or i == 0 or toks[i - 1].pos != '助詞' or toks[i - 1].end != t.start:
            continue
        j = i
        while (j + 1 < len(toks) and toks[j + 1].start == toks[j].end and toks[j + 1].pos not in ('助詞', '記号', '助動詞')
               and toks[j + 1].end - t.start <= MAX_READ):
            j += 1
        out.append((t.start, toks[j].end))
    return out


_ALT_MARK = {'\u3099': '゛', '\u309a': '゜', '\uff9e': '゛', '\uff9f': '゜'}


def _spacing_marks(text):
    """付く先の無い結合用・半角の濁点・半濁点（ギ＋結合の半濁点、空白＋結合の半濁点 など。IME・貼り付け・NFKC で
    来る形）を ゛゜ 1字にした文字列。合成できる所（か＋結合の濁点＝が）と、半角カタカナに付く半角の濁点は変えない。"""
    import unicodedata
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ''
        if c == ' ' and nxt in '\u3099\u309a':
            out.append(_ALT_MARK[nxt])
            i += 2
            continue
        if c in _ALT_MARK:
            prev = text[i - 1] if i else ''
            keep = (c in '\uff9e\uff9f' and prev and '\uff66' <= prev <= '\uff9d') or \
                   (c in '\u3099\u309a' and prev and len(unicodedata.normalize('NFC', prev + c)) == 1)
            out.append(c if keep else _ALT_MARK[c])
        else:
            out.append(c)
        i += 1
    return ''.join(out)


def _map_spans(src, dst, spans):
    """src の上の [(開始, 終了)] を dst の上に写す（変わった所に掛かる端は、その所の端まで広げる）。"""
    ops = difflib.SequenceMatcher(None, src, dst, autojunk=False).get_opcodes()

    def pos(p, end):
        for tag, i1, i2, j1, j2 in ops:
            if tag == 'equal' and i1 <= p <= i2:
                return j1 + (p - i1)
            if i1 <= p < i2 or (end and i1 < p <= i2):
                return j2 if end else j1
        return len(dst) if end else 0
    out = []
    for sp in spans or ():
        x, y = pos(sp[0], False), pos(sp[1], True)
        if x < y:
            out.append((x, y))
    return out


def _field(text, a, b):
    """text の a の所を含む欄（タブで区切った所）の (開始, 終了)。タブが無ければ行全体。"""
    fs = text.rfind('\t', 0, a) + 1
    fe = text.find('\t', a)
    return fs, (len(text) if fe < 0 else fe)


import threading as _threading
# 1行の読み直しのあいだだけの控え（同じ読みの格子の置き方を何度も問う: 挙動関連担当の PC の測り 2026-11-06、
# 1行で 637 回・別の問い 319）。行が終われば捨てる（本人の語彙が替わっても次の行は問い直す）。答えは変えない
_LINE_MEMO = _threading.local()


# 紫の所の読み直しで、候補の行を補正に通す回数の上限（1回の repair_line ごと）。0 は上限なし（前のまま）。
# うに 2026-11-10 03:20Z「11回という回数をパラメータに出す」。アプリはデバッグメニューの値を set_attempt_limit で渡す。
# 切り替え CN_RESPELL_ATTEMPTS（数）でも上書きできる
ATTEMPT_LIMIT = 0

# 何回目の候補を採ったかの集計（うに 2026-11-10 03:20Z デバッグ機能。既定はオフ）。オンの間だけ数え、
# RANK_LATE 回目以降で採った行は原文も残す（うにの指定）。数はメモリに足し、take_rank_stats() で呼び手が受け取る
RANK_STATS_ON = False
RANK_LATE = 8
RANK_SAMPLES_MAX = 200   # 原文を残す数の上限（古いものから捨てる）
RANK_LINES_MAX = 3000    # 行ごとの記録の上限（古いものから捨てる）
_RANK_COUNTS = {}        # 何回目 → 採った数（'?' は採った行が通した候補と一致しない形）
_RANK_TRIED = {}         # 通した回数 → 行の数（その行で何回通したか）
_RANK_SAMPLES = []       # [(何回目, 通した回数, 元の行, 採った行)]
# 行ごとの記録（うに 2026-11-20「同じ行をまとめて、候補の種類も残す」）。元の行 → [何回目, 通した回数, 採った行,
# [候補ごとの種類…]]。同じ行は最後の1回だけ残す（何度補正し直しても1行と数える）
_RANK_LINES = {}


def _hira_reading(text):
    """text の読み（ひらがな）。読みの無い字句は字のまま。"""
    try:
        from morphology import tokenize
        out = []
        for t in tokenize(text):
            r = t.reading if getattr(t, 'reading', None) and t.reading != '*' else t.surface
            out.append(''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in r))
        return ''.join(out)
    except Exception:
        return text


def candidate_kind(line, cand):
    """打った行 line に対する候補の行 cand の種類: 変えた所の読みを比べる。同じ読み（表記だけ替えた）・
    1字置き換え・1字抜き・1字足し・入れ替え（隣り合う2字）・2字以上。"""
    import difflib
    ops = [o for o in difflib.SequenceMatcher(None, line, cand, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return '同じ行'
    i1, i2, j1, j2 = ops[0][1], ops[-1][2], ops[0][3], ops[-1][4]
    a, b = _hira_reading(line[i1:i2]), _hira_reading(cand[j1:j2])
    if a == b:
        return '同じ読み'
    if len(a) == len(b):
        d = [k for k in range(len(a)) if a[k] != b[k]]
        if len(d) == 1:
            return '1字置き換え'
        if len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]]:
            return '入れ替え'
    for x, y, name in ((a, b, '1字抜き'), (b, a, '1字足し')):
        if len(x) == len(y) + 1 and any(x[:k] + x[k + 1:] == y for k in range(len(x))):
            return name
    return '2字以上'


def set_attempt_limit(n):
    global ATTEMPT_LIMIT
    try:
        ATTEMPT_LIMIT = max(0, int(n))
    except (TypeError, ValueError):
        ATTEMPT_LIMIT = 0


def set_rank_stats(on):
    global RANK_STATS_ON
    RANK_STATS_ON = bool(on)


def take_rank_stats():
    """集計を渡して手元を空にする。何も無ければ None。{'rank': {n: 数}, 'tried': {n: 数}, 'late': [[n, 回数, 元, 採った]]}"""
    if not (_RANK_COUNTS or _RANK_TRIED or _RANK_SAMPLES or _RANK_LINES):
        return None
    out = {'rank': dict(_RANK_COUNTS), 'tried': dict(_RANK_TRIED), 'late': [list(x) for x in _RANK_SAMPLES],
           'lines': {k: list(v) for k, v in _RANK_LINES.items()}}
    _RANK_LINES.clear()
    _RANK_COUNTS.clear()
    _RANK_TRIED.clear()
    del _RANK_SAMPLES[:]
    return out


def _attempt_limit():
    v = os.environ.get('CN_RESPELL_ATTEMPTS')
    if v is not None:
        try:
            return max(0, int(v))
        except ValueError:
            pass
    return ATTEMPT_LIMIT


def _counting_run(run, book, limit):
    """run を包み、通した順に番号を付ける（book['order']: 補正の答えの行 → 初めて出た番号）。limit を越えたら通さない。"""
    def counted(text, *a, **k):
        if limit and book['n'] >= limit:
            return None
        book['n'] += 1
        if RANK_STATS_ON:
            book.setdefault('texts', []).append(text)
        g = run(text, *a, **k)
        if isinstance(g, dict):
            book['order'].setdefault(g.get('corrected') or text, book['n'])
            book['order'].setdefault(text, book['n'])
        return g
    return counted


def _note_rank(line, result, out, book):
    before = (result.get('corrected') if isinstance(result, dict) else None) or line
    after = (out.get('corrected') if isinstance(out, dict) else None) or before
    if not book['n']:
        return
    _RANK_TRIED[book['n']] = _RANK_TRIED.get(book['n'], 0) + 1
    if after == before:
        return
    rank = book['order'].get(after, '?')
    _RANK_COUNTS[rank] = _RANK_COUNTS.get(rank, 0) + 1
    if rank == '?' or rank >= RANK_LATE:
        _RANK_SAMPLES.append((rank, book['n'], line, after))
        del _RANK_SAMPLES[:-RANK_SAMPLES_MAX]


def _note_line(line, result, out, book):
    """行ごとの記録（何回目・通した回数・採った行・候補の種類）。直さなかった行も、候補を通したなら残す。"""
    if not book['n']:
        return
    before = (result.get('corrected') if isinstance(result, dict) else None) or line
    after = (out.get('corrected') if isinstance(out, dict) else None) or before
    rank = book['order'].get(after, '?') if after != before else 0
    texts = book.get('texts') or ()
    if rank == '?':
        # 後ろの段が表記だけ替えた形（もとに戻ります → 元に戻ります）は、読みが同じ候補を採ったと見る
        want = _hira_reading(after)
        rank = next((i + 1 for i, t in enumerate(texts) if _hira_reading(t) == want), '?')
    kinds = [candidate_kind(line, t) for t in texts]
    _RANK_LINES.pop(line, None)
    _RANK_LINES[line] = [rank, book['n'], after, kinds]
    while len(_RANK_LINES) > RANK_LINES_MAX:
        _RANK_LINES.pop(next(iter(_RANK_LINES)))


def repair_line(line, result, run, store, dict_index, context_vec=None, decided=(), input_method='kana'):
    """結合用・半角・空白＋結合の ゛゜ を ゛゜ 1字にしてから見る。直さなかった所の字は元のまま返す。"""
    outer = getattr(_LINE_MEMO, 'lattice', None)
    if outer is None and os.environ.get('CN_RESPELL_LINE_MEMO') != '0':
        _LINE_MEMO.lattice = {}
    book = {'n': 0, 'order': {}}
    limit = _attempt_limit()
    depth = getattr(_LINE_MEMO, 'rank_depth', 0)
    if limit or RANK_STATS_ON:
        run = _counting_run(run, book, limit)
    _LINE_MEMO.rank_depth = depth + 1
    try:
        out = _repair_line_norm(line, result, run, store, dict_index, context_vec, decided, input_method)
        _gtok = GUARD_ROMAJI.set(input_method == 'romaji')
        try:
            out = _lone_kanji_noun_guard(result, _kana_verb_guard(result, _homophone_guard(result, out, line), line), line)
        finally:
            GUARD_ROMAJI.reset(_gtok)
        out = _inner_delete_guard(result, _typed_words_guard(result, out, line), line)
        out = _long_mark_word_guard(result, out, line)
        out = _kana_word_reading_guard(result, out, line)
        out = _compound_kun_guard(result, out, line)
        out = _small_vowel_extra_guard(result, out, line)
        out = _same_reading_list_guard(result, out, line)
        # 打った読みのままで身近な語になる所を別の読みの語に替える直し（い血 → 医師）は採らず紫（typed_reading_keep・
        # 2026-12-10 変換ミス担当 henkan_05）。CN_TYPED_READING_KEEP=0 で前のまま
        try:
            import typed_reading_keep
            out = typed_reading_keep.guard(result, out, line, run)
        except Exception:
            pass
        if (isinstance(out, dict) and out is not result and isinstance(result, dict)
                and (result.get('corrected') or line) == line and (out.get('corrected') or line) != line
                and _aux_reread(line, out.get('corrected'))):
            out = result
        if RANK_STATS_ON and depth == 0:
            # 候補の行を補正に通す中で呼ばれた読み直し（入れ子）は数えない。数えるのは打った行の読み直しだけ
            try:
                _note_rank(line, result, out, book)
                _note_line(line, result, out, book)
            except Exception:
                pass
        return out
    finally:
        _LINE_MEMO.rank_depth = depth
        if outer is None:
            _LINE_MEMO.lattice = None


_SMALL_VOWELS = str.maketrans('ぁぃぅぇぉ', 'あいうえお')


def _same_reading_list_guard(result, out, line):
    """読み直しが漢字だけの語（諫止）を読みの違う語（隠し）に替えたが、同じ行にその語と同じ読みの漢字の語がほかに2つ以上
    ある（監視・環視・冠詞 … みな かんし）なら、行はその読みの語を並べたもので、読みは打ったとおり。替えない（紫は
    残る。2026-11-30 補正担当・写しアプリの全タブ比べ）。CN_RESPELL_SAME_READING_LIST=0 で前のまま。"""
    try:
        if os.environ.get('CN_RESPELL_SAME_READING_LIST') == '0' or not isinstance(out, dict) or out is result:
            return out
        base = (result.get('corrected') if isinstance(result, dict) else None) or line
        got = out.get('corrected') or base
        if got == base:
            return out
        import difflib
        from morphology import tokenize
        kan = lambda w: bool(w) and all('一' <= c <= '鿿' or c == '々' for c in w)
        toks = [t for t in tokenize(base) if kan(t.surface) and len(t.surface) >= 2 and t.reading]
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, got, autojunk=False).get_opcodes():
            if tag == 'equal':
                continue
            src = [t for t in toks if t.start <= i1 < t.end and i2 <= t.end]
            if not src:
                continue
            rd = src[0].reading
            same = [t for t in toks if t is not src[0] and t.reading == rd]
            dst_rd = ''.join(t.reading or t.surface for t in tokenize(got[j1 - (i1 - src[0].start):j2 + (src[0].end - i2)]))
            if len(same) >= 2 and dst_rd != rd:
                return result
    except Exception:
        return out
    return out


# 小書きの母音が前の字と1つの音になる並び（外来語・方言の書き方）
_SMALL_VOWEL_SOUNDS = frozenset(
    ['ふぁ', 'ふぃ', 'ふぇ', 'ふぉ', 'ゔぁ', 'ゔぃ', 'ゔぇ', 'ゔぉ', 'てぃ', 'でぃ', 'とぅ', 'どぅ', 'うぃ', 'うぇ', 'うぉ',
     'しぇ', 'じぇ', 'ちぇ', 'つぁ', 'つぃ', 'つぇ', 'つぉ', 'くぁ', 'くぃ', 'くぇ', 'くぉ', 'ぐぁ', 'いぇ', 'すぃ', 'ずぃ',
     'きぇ', 'ぎぇ', 'にぇ', 'ひぇ', 'びぇ', 'ぴぇ', 'みぇ', 'りぇ', 'でゅ', 'てゅ', 'ふゅ', 'ほぅ', 'とぉ'])


def _small_vowel_extra_guard(result, out, line):
    """小書きの母音の打ち違い（どうしよぅ: ぅ を並の う に替えれば読める）のある行で、読み直しが その字のほかの字まで
    替えた（どうじよう）なら替えない（紫は残る。迷うなら紫・2026-11-30 補正担当・作った文）。小書きの母音を並にした行が
    解析で全部読める（読みの無い語が無い）時だけ。CN_RESPELL_SMALL_VOWEL_EXTRA=0 で前のまま。"""
    try:
        if (os.environ.get('CN_RESPELL_SMALL_VOWEL_EXTRA') == '0' or not isinstance(out, dict) or out is result
                or not any(c in 'ぁぃぅぇぉ' for c in line)):
            return out
        got = out.get('corrected') or line
        if got == line:
            return out
        # 前の字の母音と長音の形になる小書きだけ（よぅ・せぃ・かぁ: お段＋ぅ・え段＋ぃ・同じ段）。しぉ・もぇ は別の打ち違い
        long_of = {'あ': 'ぁ', 'い': 'ぃ', 'う': 'ぅ', 'え': 'ぇぃ', 'お': 'ぉぅ'}
        spots = {i for i, c in enumerate(line) if c in 'ぁぃぅぇぉ' and i > 0
                 and c in long_of.get(_VOWEL_OF.get(line[i - 1], ''), '')}
        # 前の段が既に書き換えた行（二度目の読み直し）では足さない。戻す先の result がその書き換え（ほぇひく → ほえ低）で、
        # 紫のまま残すことにならない（2026-12-10 まとめ役 run954: two_same_word-21）
        any_spots = {i for i, c in enumerate(line) if c in 'ぁぃぅぇぉ' and i > 0 and 'ぁ' <= line[i - 1] <= 'ゖ'
                     and line[i - 1] + c not in _SMALL_VOWEL_SOUNDS and line[i - 1] not in 'ぁぃぅぇぉゃゅょっゎー'
                     and line[i - 1] not in 'きぎしじちぢにひびぴみり'}
        before = (result.get('corrected') or line) if isinstance(result, dict) else line
        # 前の段が小書きを並にしただけの行（手もぇとは → 手もえとは）は一度目と同じに見る（2026-12-10 まとめ役 run957:
        # two_same_word-64 手もぇとは → 手前とは の誤った書き換え）
        only_small = before == ''.join(c.translate(_SMALL_VOWELS) if i in any_spots else c for i, c in enumerate(line))
        if (os.environ.get('CN_RESPELL_SMALL_VOWEL_ANY') != '0'
                and (before == line or os.environ.get('CN_RESPELL_SMALL_VOWEL_ANY_FIRST') == '0'
                     or (only_small and os.environ.get('CN_RESPELL_SMALL_VOWEL_ANY_ONLY_SMALL') != '0'))):
            # 前の平仮名と音にならない小書きの母音（かぇ・あぃ: Shift の押し過ぎ）も同じ。読み直しがその字を抜く・ほかの字まで
            # 替える（かぇりに → かりに・あぃしつ → あいつ）なら、Shift の押し過ぎと余分な1打のどちらか決め手が無いので紫のまま
            # （2026-12-10 かな入力の誤字(2)）。CN_RESPELL_SMALL_VOWEL_ANY=0 で前のまま
            spots |= any_spots
            # イ段の後ろ（しぉ）は、ゃゅょ の隣のキーの打ち違い（しゃ）のことがあるので見ない
        plain = ''.join(c.translate(_SMALL_VOWELS) if i in spots else c for i, c in enumerate(line))
        from morphology import tokenize
        if not all(getattr(t, 'has_reading', True) for t in tokenize(plain) if t.pos != '記号'):
            return out
        import difflib
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, plain, got, autojunk=False).get_opcodes():
            if tag != 'equal' and line[i1:i2].translate(_SMALL_VOWELS) != got[j1:j2]:
                return result
        return out
    except Exception:
        return out


def _ends_on_conjunction(text, j1, j2):
    """直した行が、直した所の接続詞（さて・しかし）で文を終える（欠航｜な｜さて）か。接続詞は後ろに文が続く語なので、
    文の終わりには来ない。CN_RESPELL_END_CONJ=0 で見ない（2026-11-08 手分けA）。"""
    if os.environ.get('CN_RESPELL_END_CONJ') == '0':
        return False
    from morphology import tokenize
    toks = [t for t in tokenize(text) if t.pos != '記号']
    if not toks:
        return False
    last = toks[-1]
    return last.pos == '接続詞' and last.start < j2 and j1 < last.end


_NOUN_PARTICLES = frozenset('はがをにもでへとの')

TYPED_WORDS_RANK = 720       # 打った漢字の語がこれより身近（段が小さい）なら、確かに選んで確定した語と見る
_TYPED_PARTICLES = frozenset('はがをにもでへとのや')




_VOWEL_OF = {}
for _vw, _row in (('あ', 'あかさたなはまやらわがざだばぱぁゃ'), ('い', 'いきしちにひみりぎじぢびぴぃ'),
                  ('う', 'うくすつぬふむゆるぐずづぶぷぅゅ'), ('え', 'えけせてねへめれげぜでべぺぇ'),
                  ('お', 'おこそとのほもよろをごぞどぼぽぉょ')):
    for _c in _row:
        _VOWEL_OF[_c] = _vw


def _long_mark_word_guard(result, out, line):
    """ひらがなの後ろの伸ばし棒（ばーちゃん・じーちゃん）を、その字の母音に置いた行（ばあちゃん）で辞書の1語になる所を、
    読み直しで書き替えない（解析が ば｜ー｜ちゃん に崩して紫の無い正しい語を バー茶なら にしていた・2026-11-20 例文の
    正しい文）。CN_RESPELL_LONG_MARK_WORD=0 で前のまま。"""
    try:
        if (os.environ.get('CN_RESPELL_LONG_MARK_WORD') == '0' or not isinstance(out, dict) or out is result
                or 'ー' not in line):
            return out
        got = out.get('corrected') or line
        if got == line:
            return out
        marks = [i for i in range(1, len(line)) if line[i] == 'ー' and line[i - 1] in _VOWEL_OF]
        if not marks:
            return out
        norm = ''.join(_VOWEL_OF[line[i - 1]] if i in marks else c for i, c in enumerate(line))
        from morphology import tokenize
        words = [(t.start, t.end) for t in tokenize(norm)
                 if any(t.start < i < t.end for i in marks) and t.pos == '名詞'
                 and getattr(t, 'has_reading', True) and len(t.surface) >= 3]
        if not words:
            return out
        import difflib
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, got, autojunk=False).get_opcodes():
            if tag != 'equal' and any(a <= i2 and i1 <= b for a, b in words):
                return result
        return out
    except Exception:
        return out


def _kana_word_reading_guard(result, out, line):
    """ひらがなだけの所を別のひらがなに替える読み直しで、替えた所を含む内容語の並び（助詞・助動詞を除いた ひらがなの
    字句の続き: もくせ｜い）の読みが辞書の語の読み（もくせい: 木犀）なのに、替えた後の同じ所の読み（みくらい）が辞書の
    語の読みでないなら、替えない（紫は残る・2026-11-20 例文の正しい文）。CN_RESPELL_KANA_WORD_READING=0 で前のまま。"""
    try:
        if (os.environ.get('CN_RESPELL_KANA_WORD_READING') == '0' or not isinstance(out, dict) or out is result):
            return out
        got = out.get('corrected') or line
        if got == line:
            return out
        import difflib
        from morphology import tokenize
        import ime_reconvert
        toks = list(tokenize(line))
        hira = lambda x: bool(x) and all('ぁ' <= c <= 'ゖ' for c in x)
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, got, autojunk=False).get_opcodes():
            if tag == 'equal':
                continue
            if not (hira(line[i1:i2]) and hira(got[j1:j2])):
                continue
            ks = [k for k, t in enumerate(toks) if t.start < max(i2, i1 + 1) and i1 < t.end]
            if not ks:
                continue
            lo, hi = ks[0], ks[-1]
            while lo > 0 and hira(toks[lo - 1].surface) and toks[lo - 1].pos not in ('助詞', '助動詞') \
                    and toks[lo - 1].end == toks[lo].start:
                lo -= 1
            while hi + 1 < len(toks) and hira(toks[hi + 1].surface) and toks[hi + 1].pos not in ('助詞', '助動詞') \
                    and toks[hi + 1].start == toks[hi].end:
                hi += 1
            seg = toks[lo:hi + 1]
            if not all(hira(t.surface) and t.pos not in ('助詞', '助動詞') for t in seg) or len(seg) < 2:
                continue
            a, b = seg[0].start, seg[-1].end
            if not (a <= i1 and i2 <= b):
                continue
            old_rd, new_rd = line[a:b], line[a:i1] + got[j1:j2] + line[i2:b]
            if len(old_rd) < 3 or not ime_reconvert._dict_faces(old_rd, 4):
                continue
            if not ime_reconvert._dict_faces(new_rd, 4):
                return result
        return out
    except Exception:
        return out


def _inner_delete_guard(result, out, line):
    """読み直しが字を消すだけで、消す所が元の行の辞書の1語（読みがある3字以上の語）の中なら採らない（ぐっすり
    おやすみ → ぐっすりやすみ の お）。辞書どおりの語の中の1字を打ち過ぎと見る決め手が無い。
    CN_RESPELL_INNER_DELETE=0 で前のまま。"""
    if (os.environ.get('CN_RESPELL_INNER_DELETE') == '0' or not isinstance(out, dict)
            or not isinstance(result, dict) or out is result):
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if after == before or before != line:
        return out
    ops = [o for o in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops or any(o[0] != 'delete' for o in ops):
        return out
    try:
        from morphology import tokenize
        toks = list(tokenize(before))
    except Exception:
        return out
    for o in ops:
        if not any(t.start <= o[1] and o[2] <= t.end and t.end - t.start >= 3 and t.has_reading
                   and t.pos != '記号' and t.pos_sub != '固有名詞' for t in toks):
            return out
    return result

# 未然形に付く助動詞（基本形）。これ以外の助動詞が未然形の用言に直に付く並びは文法に無い
_MIZEN_AUX = frozenset(('ない', 'ぬ', 'ん', 'ず', 'れる', 'られる', 'せる', 'させる', 'う', 'よう', 'まい', 'しめる',
                        'す', 'さす', 'る', 'らる', 'じ', 'む', 'んず', 'ねえ', 'へん', 'ひん', 'なんだ', 'なかっ'))


def _typed_words_guard(result, out, line):
    """読み直しが替えた所が、元の行で身近な漢字の語（と助詞）だけで出来ている（今｜彼｜の・殴る｜蹴る・時化｜で）なら
    採らない。どの語も辞書に読みがあり、漢字を含む内容語は身近（TYPED_WORDS_RANK 以内）で、固有名詞・1字の かな の語
    （札｜ん｜港 の ん）が無いので、打った人が選んで確定した語の並び。読みを打ち違いと見て別の語にする決め手が無い
    （紫は前の段のまま）。2026-11-20 正しい文の見直し: 今彼の → これかの・殴る蹴る → 殴れる・時化で → 死刑へ。
    CN_RESPELL_TYPED_WORDS=0 で前のまま。"""
    if (os.environ.get('CN_RESPELL_TYPED_WORDS') == '0' or not isinstance(out, dict)
            or not isinstance(result, dict) or out is result):
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if after == before or before != line:
        return out               # 前の段が書き換えた行（打った字のままでない所）は見ない
    ops = [o for o in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return out
    a, b = ops[0][1], ops[-1][2]
    try:
        from morphology import tokenize
        import ime_reconvert as R
    except Exception:
        return out
    all_toks = list(tokenize(before))
    cover = [t for t in all_toks if t.start < max(b, a + 1) and a < t.end]
    if not cover:
        return out
    content = 0
    for k, t in enumerate(cover):
        if not t.has_reading or t.pos_sub == '固有名詞':
            return out
        if t.pos in ('名詞', '動詞', '形容詞'):
            if not any(_kanji(c) for c in t.surface):
                return out
            # 名詞が助詞を挟まず名詞に続く所（血｜初夏｜化・秋｜者）は、IME が崩れた読みを字ごとに当てた跡のことがある。
            # 前が時の名詞（今｜彼: 副詞可能）のときだけ守る
            n = all_toks.index(t)
            if any(x.pos == '名詞' and y.pos == '名詞' and x.end == y.start
                   and not str(x.pos_sub or '').startswith('副詞可能')
                   for x, y in ([(all_toks[n - 1], t)] if n else []) + ([(t, all_toks[n + 1])] if n + 1 < len(all_toks) else [])):
                return out
            # 助詞の後ろの漢字1字の名詞がすぐ動詞に続く所（に｜居｜置い）も同じ（形容詞などに修飾された 甘い｜物｜食べ は守る）
            if t.pos == '名詞' and len(t.surface) == 1:
                n = all_toks.index(t)
                if (n + 1 < len(all_toks) and all_toks[n + 1].pos == '動詞' and all_toks[n + 1].start == t.end
                        and (n == 0 or all_toks[n - 1].pos in ('助詞', '記号'))):
                    return out
            # 用言の連用形のすぐ後ろの名詞・動詞（出かけ｜塔・燃え｜髪・居｜置い）も、崩れた読みに字を当てた跡のことがある
            # （隣の語は替えた所の外でも見る）
            n = all_toks.index(t)
            nb = [(all_toks[n - 1], t)] if n else []
            if n + 1 < len(all_toks):
                nb.append((t, all_toks[n + 1]))
            if any(x.pos in ('動詞', '形容詞') and '連用' in str(x.infl_form or '') and x.end == y.start
                   and y.pos in ('名詞', '動詞') for x, y in nb):
                return out
            # 前の語との続きが活用の形の合わない続き（なった｜煮: た の後ろに動詞）なら、選んで確定した語の並びではない
            # （2026-11-27 補正担当 bench one_slip-153）。CN_TYPED_WORDS_CONJ=0 で前のまま
            if n and os.environ.get('CN_TYPED_WORDS_CONJ') != '0':
                try:
                    import last_keystroke as _lk
                    if (n - 1) in _lk._conjugation_mismatch(all_toks):
                        return out
                except Exception:
                    pass
            # 送りがなの無い漢字だけの用言の切れ端（長｜測: 形容詞の語幹の後ろに そう・さ・過ぎる 以外、動詞の 体言接続特殊 の
            # 漢字だけの形）は、崩れた読みに字を当てた跡（おさそく → 長測。2026-12-10 かな担当、うにのタイピング検査）。
            # CN_TYPED_WORDS_BARE_STEM=0 で前のまま
            if os.environ.get('CN_TYPED_WORDS_BARE_STEM') != '0':
                from dict_word_keep import bare_stem
                if bare_stem(t, all_toks[n + 1] if n + 1 < len(all_toks) else None):
                    return out
            # 未然形の用言のすぐ後ろの名詞（下さ｜対）は、未然形が助動詞にしか続かないので、選んで確定した語の並びではない
            # （2026-11-26 補正担当: 下さい の い の前に つ を余分に打って つい → 対 と変換された行）。CN_TYPED_WORDS_MIZEN=0 で前のまま
            if (os.environ.get('CN_TYPED_WORDS_MIZEN') != '0' and n and t.pos == '名詞'
                    and all_toks[n - 1].pos in ('動詞', '形容詞') and '未然' in str(all_toks[n - 1].infl_form or '')
                    and all_toks[n - 1].end == t.start):
                return out
            try:
                rk = R._rank(t.base_form if t.pos != '名詞' and t.base_form and t.base_form != '*' else t.surface)
            except Exception:
                return out
            if rk > TYPED_WORDS_RANK:
                return out
            content += 1
        elif t.pos == '助詞':
            if t.surface not in _TYPED_PARTICLES:
                return out
            # 行の頭・記号の後ろの助詞（も｜水戸）は、前に付く語が無く、崩れた読みの頭の跡
            n = all_toks.index(t)
            if n == 0 or all_toks[n - 1].pos == '記号':
                return out
        elif (t.pos == '助動詞' and k and cover[k - 1].pos in ('動詞', '形容詞') and cover[k - 1].end == t.start
              and '未然' in str(cover[k - 1].infl_form or '') and str(t.base_form or t.surface) not in _MIZEN_AUX
              and os.environ.get('CN_TYPED_WORDS_MIZEN_AUX') != '0'):
            # 未然形の用言に、未然形に付かない助動詞が付いた所（盛ら｜つ｜た: つ は連用形に付く）は、選んで確定した語の
            # 並びではない（もらった の っ を Shift なしで打った跡・2026-12-10 かな入力の誤字(2)）。CN_TYPED_WORDS_MIZEN_AUX=0 で前のまま
            return out
        elif t.pos == '助動詞' and k and cover[k - 1].pos in ('動詞', '形容詞', '助動詞') and cover[k - 1].end == t.start:
            # 言い切りの形に付く助動詞（らしい・みたい）が未然形の用言に付いた続き（打て｜らしい）は、選んで確定した語の
            # 並びではない（あたらしい を うてらしい と手の位置ずれで打った跡。2026-12-10 かな担当、束 hand_shift-6/97）。
            # CN_TYPED_WORDS_AUX_FORM=0 で前のまま
            if (os.environ.get('CN_TYPED_WORDS_AUX_FORM') != '0' and t.base_form in ('らしい', 'みたい')
                    and cover[k - 1].pos in ('動詞', '形容詞') and '未然' in str(cover[k - 1].infl_form or '')):
                return out
            pass                 # 用言に付いた助動詞（食べ｜たい）
        else:
            return out
    return result if content else out


def _lone_kanji_noun_guard(result, out, line):
    """読み直しが、漢字1字の名詞＋助詞（恋と｜戦｜は）だけを替えて用言にする直し（戦は → 立たす）なら採らない。
    1字の名詞は表に読みのある語で、助詞が後ろに付いて文の形が立っているので、別の語にする決め手が無い
    （紫は前の段のまま）。2026-11-09 手分けA: 正しい文 恋と戦は手段を選ばず。CN_RESPELL_LONE_NOUN_GUARD=0 で前のまま。"""
    if (os.environ.get('CN_RESPELL_LONE_NOUN_GUARD') == '0' or not isinstance(out, dict)
            or not isinstance(result, dict) or out is result):
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if after == before:
        return out
    ops = [o for o in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return out
    a, b = ops[0][1], ops[-1][2]
    j1, j2 = ops[0][3], ops[-1][4]
    try:
        from morphology import tokenize
        import corrector
    except Exception:
        return out
    for k in range(max(0, a - 1), min(b + 1, len(before) - 1)):
        c = before[k]
        if not _kanji(c) or (k > 0 and _kanji(before[k - 1])) or before[k + 1] not in _NOUN_PARTICLES:
            continue
        if not (k <= a and b <= k + 2):
            continue                 # 替えた所が 1字の名詞＋助詞 の中だけの時
        toks = list(tokenize(c))
        if len(toks) != 1 or toks[0].pos != '名詞':
            continue
        try:
            if not corrector._table_readings_for_surface(c):
                continue
        except Exception:
            continue
        if before[k + 1] == 'の':
            # 連体の の は後ろに名詞が要る。用言が続く（李の｜遅れた）なら文の形が立っていないので守らない
            nxt = [t for t in tokenize(before) if t.start >= k + 2 and t.pos != '記号'][:1]
            if not nxt or nxt[0].start != k + 2 or nxt[0].pos != '名詞':
                continue
        if any(t.pos in ('動詞', '形容詞') and t.start < j2 and j1 < t.end for t in tokenize(after)):
            return result
    return out


def _compound_kun_guard(result, out, line):
    """読み直しが、漢字の名詞（2字以上）にすぐ続く・すぐ前に在る漢字1字の名詞だけを替えて、その1字を解析の訓読み
    （乳 を ちち）から1打違えた読みの字にする直しなら採らない。漢字の並びの中の1字は音読み（人工乳 は じんこうにゅう）で
    打つのが普通で、訓読みからの打ち違いの見立てには打った読みの裏付けが無い（2026-11-28 補正担当: 正しい文
    人工乳 → 人工達）。その字に音読みが在る時だけ。CN_RESPELL_COMPOUND_KUN=0 で前のまま。"""
    if (os.environ.get('CN_RESPELL_COMPOUND_KUN') == '0' or not isinstance(out, dict)
            or not isinstance(result, dict) or out is result):
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if after == before:
        return out
    ops = [o for o in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if len(ops) != 1 or ops[0][0] != 'replace' or ops[0][2] - ops[0][1] != 1:
        return out
    k = ops[0][1]
    c = before[k]
    if not _kanji(c):
        return out
    try:
        from morphology import tokenize
        toks = list(tokenize(before))
    except Exception:
        return out
    hit = [i for i, t in enumerate(toks) if t.start == k and t.end == k + 1]
    if not hit:
        return out
    i = hit[0]
    t = toks[i]
    if t.pos != '名詞' or not getattr(t, 'has_reading', False):
        return out

    def _kanji_noun(u):
        return (u is not None and u.pos == '名詞' and len(u.surface) >= 2
                and all(_kanji(x) or x == '々' for x in u.surface))
    prev = toks[i - 1] if i > 0 and toks[i - 1].end == k else None
    nxt = toks[i + 1] if i + 1 < len(toks) and toks[i + 1].start == k + 1 else None
    if not (_kanji_noun(prev) or _kanji_noun(nxt)):
        return out
    try:
        kinds = _onkun().get(c) or {}
    except Exception:
        return out
    rd = _hira(t.reading or '')
    if kinds.get(rd) != 'kun' or not any(v not in ('kun', 'na') for v in kinds.values()):
        return out
    return result


KANA_VERB_COMMON = 470   # かなで書いた用言の基本形の、漢字の表記の身近さ（wordfreq の段）がこれ以下なら身近な用言


def _common_kana_verbs(text):
    """text のかなだけで書いた自立の用言（動詞・形容詞）のうち、基本形の漢字の表記が身近な語（欲しい・食べる）の
    [(開始, 終了)]。後ろに続く接尾・非自立の動詞（ほし｜がる）、助動詞もその用言の並びに含める。"""
    try:
        from morphology import tokenize
        import ime_reconvert as R
    except Exception:
        return []
    toks = list(tokenize(text))
    out = []
    for i, t in enumerate(toks):
        if t.pos not in ('動詞', '形容詞') or (t.pos_sub or '') != '自立' or not _is_hira(t.surface):
            continue
        base = getattr(t, 'base_form', '') or ''
        if not base or not _is_hira(base):
            continue
        try:
            faces = [f for f in R._dict_faces(base, 8) if any(_kanji(c) for c in f)]
        except Exception:
            faces = []
        if not faces or min(R._rank(f) for f in faces) > KANA_VERB_COMMON:
            continue
        e = t.end
        run = [t]
        for u in toks[i + 1:]:
            if u.start != e:
                break
            if u.pos == '助動詞' or (u.pos == '動詞' and (u.pos_sub or '').startswith(('接尾', '非自立'))):
                e = u.end
                run.append(u)
                continue
            break
        if (os.environ.get('CN_KANA_VERB_SPLIT_SMALL') != '0' and e < len(text) and text[e] in 'ゃゅょぁぃぅぇぉゎ'):
            # 用言の直後が小書きのかな（ひり｜ゅ）なら、拗音を2つに切った読み違いで、書くつもりのかなの用言ではない
            # （2026-11-10 1.18.2 ローマ字の画面: おひりゅ の ひり を身近な用言と見て直しを止めていた）
            continue
        if e - t.start >= 2 and _kana_run_clean(text, t.start, e) and _verb_run_sound(run):
            out.append((t.start, e))
    return out


_LONE_MARKS = frozenset(('゛', '゜', '\u3099', '\u309a', 'ﾞ', 'ﾟ'))


def _kana_run_clean(text, a, b):
    """a〜b を含むかなの連続に、浮いた ゛゜ や書けない小書き（kana_rules.bad_spots）が無いか（うすく｜な゛ は崩れた並び）。"""
    i, j = a, b
    while i > 0 and (_is_hira(text[i - 1]) or text[i - 1] in _LONE_MARKS):
        i -= 1
    while j < len(text) and (_is_hira(text[j]) or text[j] in _LONE_MARKS):
        j += 1
    run = text[i:j]
    if any(c in _LONE_MARKS for c in run):
        return False
    try:
        import kana_rules
        return not kana_rules.bad_spots(run)
    except Exception:
        return True


# 今の書き言葉の助動詞（文語の つ・り・けり などは入れない: かっ｜つ｜た は説明が付かない）
_MODERN_AUX = frozenset(('た', 'だ', 'ます', 'ない', 'たい', 'れる', 'られる', 'せる', 'させる', 'う', 'よう',
                         'ん', 'ぬ', 'まい', 'そうだ', 'らしい', 'です', 'たがる', 'ず'))


def _verb_run_sound(run):
    """用言＋助動詞の並びが活用の文法でつながるか。助動詞は今の語だけ、音便の後の た／だ・て／で は語の行に合う方
    （よん｜た・かい｜だ は説明が付かない）。"""
    last = run[-1].infl_form or ''
    if not (last in ('基本形', '連用形', '連用テ接続') or last.startswith('命令')):
        return False               # 未然・ガル接続・音便の形で切れた（やさ｜宇井・かか｜たっ）は続きが無い
    for k, u in enumerate(run):
        if u.pos == '助動詞' and (getattr(u, 'base_form', '') or u.surface) not in _MODERN_AUX:
            return False
        form = u.infl_form or ''
        if k + 1 < len(run):
            nb = getattr(run[k + 1], 'base_form', '') or run[k + 1].surface
            if form == 'ガル接続' and nb != 'がる':
                return False
            if form == '未然ウ接続' and nb not in ('う', 'よう'):
                return False       # たと｜ん は未然ウ接続に ん が付いて説明が付かない
            if form.startswith(('仮定縮約', '体言接続')):
                return False
        if k + 1 < len(run) and form == '連用タ接続':
            nxt = run[k + 1].surface
            if nxt[:1] not in ('た', 'だ'):
                return False
            base = getattr(u, 'base_form', '') or ''
            voiced = base[-1:] in ('ぶ', 'む', 'ぬ', 'ぐ')
            if voiced != (nxt[:1] == 'だ'):
                return False
    return True


def _kana_verb_guard(result, out, line):
    """紫の所の読み直しが、かなで書いた身近な用言（ほし｜がる: 欲しい＋がる）を別の語に替える直しなら採らない。
    その用言は書くつもりで書いたかななので、そこに掛かる紫も外す（2026-11-09 手分けA: 正しい文
    ほしがるだけの → しかけるだけの）。CN_RESPELL_KANA_VERB_GUARD=0 で前のまま。"""
    if (os.environ.get('CN_RESPELL_KANA_VERB_GUARD') == '0' or not isinstance(out, dict)
            or not isinstance(result, dict) or out is result):
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if after == before:
        return out
    ops = [o for o in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return out
    a, b = ops[0][1], max(ops[-1][2], ops[0][1] + 1)
    verbs = [v for v in _common_kana_verbs(before) if v[0] < b and a < v[1]]
    if verbs and os.environ.get('CN_KANA_VERB_GUARD_PER_OP') != '0':
        # 直した所ごとに見る。離れた2か所の直し（きり→切り と な→に）の間に挟まれただけの用言（ない）は替えていない
        # （2026-11-16 うに: きりがないようなも）。CN_KANA_VERB_GUARD_PER_OP=0 で前のまま（最初から最後の直しまでを1つに見る）
        verbs = [v for v in verbs if any(v[0] < max(o[2], o[1] + 1) and o[1] < v[1] for o in ops)]
    if not verbs:
        return out
    if os.environ.get('CN_SHIFT_PASS_VERB_GUARD') != '0' and _shift_explained(before, after, ops):
        # 替えた所が手の位置のずれ（同じ手の続く打鍵が揃って隣のキー）で説明できるなら、かなの用言に見えた所
        # （ねり｜さし の ねり）も打ち違いの一部（うに 11-10 08:09Z ねりさし→ものさし）。CN_SHIFT_PASS_VERB_GUARD=0 で前のまま
        return out
    if (GUARD_ROMAJI.get() and os.environ.get('CN_ROMAJI_KANA_VERB_LATIN') != '0'
            and any(any('a' <= c.lower() <= 'z' or 'ａ' <= c <= 'ｚ' or 'Ａ' <= c <= 'Ｚ' for c in before[o[1]:o[2]])
                    for o in ops if any(v[0] < max(o[2], o[1] + 1) and o[1] < v[1] for v in verbs))):
        # ローマ字入力で、かなの用言に見えた所（ひた・ひました）と一緒に打ち残しの英字（まsjひた・連らkスひ）も替えた直しは、
        # 崩れた所の読み直しで、用言はその崩れの一部（2026-12-10 ローマ字の誤字担当）。CN_ROMAJI_KANA_VERB_LATIN=0 で前のまま
        return out
    if GUARD_ROMAJI.get() and _romaji_key_explained(before, after, ops):
        # ローマ字入力で、替えた所のかなが打鍵1つの戻し（すい → し: sui の u は h の隣のキー）で説明できるなら、かなの用言に
        # 見えた所も打ち違いの一部（2026-12-10 ローマ字の誤字担当: 修正すいました）。CN_ROMAJI_KANA_VERB_KEY=0 で前のまま
        return out
    kept = dict(result)
    # 紫の所に用言の外の英字（母にrたのまれて の r）が在るなら、その紫は用言のせいではないので残す（2026-11-20 補正担当、
    # 束の打ち違いの行で紫も消えていた）。CN_KANA_VERB_GUARD_LATIN=0 で前のまま
    _latin = lambda c: ('a' <= c <= 'z' or 'A' <= c <= 'Z' or 'ａ' <= c <= 'ｚ' or 'Ａ' <= c <= 'Ｚ')
    def _foreign(x):
        return (os.environ.get('CN_KANA_VERB_GUARD_LATIN') != '0'
                and any(_latin(before[k]) and not any(s <= k < e for s, e in verbs)
                        for k in range(max(0, x[0]), min(len(before), x[1]))))
    def _rest(x):
        # 紫が用言の外の字（門｜どいた の 門）にも掛かるなら、用言の外の所は紫に残す（2026-12-10 かな担当: 用言に掛かる
        # 紫を丸ごと外して、手紙門どいた の 門 まで紫が消えていた）。CN_KANA_VERB_GUARD_TRIM=0 で前のまま（丸ごと外す）
        if os.environ.get('CN_KANA_VERB_GUARD_TRIM') == '0':
            return []
        pieces = [(x[0], x[1])]
        for s, e in verbs:
            pieces = [p for a_, b_ in pieces for p in ((a_, min(b_, s)), (max(a_, e), b_)) if p[1] > p[0]]
        return [(a_, b_) + tuple(x[2:]) for a_, b_ in pieces
                if any(not ('ぁ' <= before[k] <= 'ゖ') for k in range(a_, min(b_, len(before))))]
    for key in ('odd_spans', 'unsure_spans'):
        if result.get(key):
            kept[key] = [y for x in result[key]
                         for y in ([x] if _foreign(x) or not any(x[0] < e and s < x[1] for s, e in verbs)
                                   else [type(x)(p) if isinstance(x, list) else p for p in _rest(x)])]
    if result.get('odd_reasons'):
        kept['odd_reasons'] = [y for r in result['odd_reasons']
                               for y in ([r] if _foreign(r) or not any(r[0] < e and s < r[1] for s, e in verbs)
                                         else [type(r)(p) if isinstance(r, list) else p for p in _rest(r)])]
    return kept


def _breaks_kana_verb(line, fixed, shift_ok=False):
    """line → fixed の直しが、かなで書いた身近な用言（_common_kana_verbs）を替えるか（_kana_verb_guard が採らない形）。
    shift_ok: 手の位置のずれで説明できる直しは替えるとしない（_kana_verb_guard と同じ）。"""
    try:
        ops = [o for o in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not ops:
            return False
        a, b = ops[0][1], max(ops[-1][2], ops[0][1] + 1)
        if not any(v[0] < b and a < v[1] for v in _common_kana_verbs(line)):
            return False
        if shift_ok and os.environ.get('CN_SHIFT_PASS_VERB_GUARD') != '0' and _shift_explained(line, fixed, ops):
            return False
        return True
    except Exception:
        return False


GUARD_ROMAJI = __import__('contextvars').ContextVar('cn_guard_romaji', default=False)


def _romaji_key_explained(before, after, ops):
    """before → after の替えた所（ひらがなだけ・1か所）が、ローマ字の打鍵1つの戻し（入れ替え・隣のキー・巻き込みの抜き）
    で説明できるか。CN_ROMAJI_KANA_VERB_KEY=0 で常に偽。"""
    if os.environ.get('CN_ROMAJI_KANA_VERB_KEY') == '0' or len(ops) != 1 or ops[0][0] != 'replace':
        return False
    _t, i1, i2, j1, j2 = ops[0]
    x, y = before[i1:i2], after[j1:j2]
    if not x or not y or not _is_hira(x) or not _is_hira(y):
        return False
    # 漢字の名詞のすぐ後ろに助詞も無く続いたかなの用言（修正｜すい）を、名詞＋する（修正｜し）にした形だけ。行の頭や
    # 記号の後ろのかなの語（よるかつ → よりかつ）は替えない（tabsclean の正しい行）
    if not (i1 > 0 and _kanji(before[i1 - 1])):
        return False
    try:
        from morphology import tokenize
        if y not in _romaji_key_repairs(x):
            return False
        toks = list(tokenize(after))
        n = next((t for t in toks if t.end == j1), None)
        v = next((t for t in toks if t.start == j1), None)
        return (n is not None and v is not None and n.pos == '名詞' and v.pos == '動詞' and v.base_form == 'する'
                and j2 <= v.end)
    except Exception:
        return False


def _shift_explained(before, after, ops):
    """before → after の替えた所（かなだけ）が、手の位置のずれ1つで説明できるか（hand_shift・hand_shift_wide）。"""
    try:
        import hand_shift
    except Exception:
        return False
    if len(ops) != 1 or ops[0][0] != 'replace':
        return False
    _t, i1, i2, j1, j2 = ops[0]
    x, y = before[i1:i2], after[j1:j2]
    if not x or not y or len(x) != len(y) or not all('ぁ' <= c <= 'ゖ' for c in x + y):
        return False
    try:
        if hand_shift.kana_explains(x, y):
            return True
    except Exception:
        pass
    try:
        import hand_shift_wide
        return y in set(hand_shift_wide.shifted_readings(x))
    except Exception:
        return False


def _frame_unique(text, j1, j2):
    """替わった所の名詞のすぐ後ろが を／に＋動詞 で、その組の例文の名詞に、名詞と同じ読みの身近な表記のうち
    この表記だけが在る（元に戻る: 基・素・許 は無い）なら True。例文が表記を1つに決めるので、同じ読みの表記が並ぶ
    ことは紫の根拠にならない（2026-11-16 うに: も水戸に戻ります）。CN_RESPELL_HOMO_FRAME=0 で見ない。"""
    try:
        from morphology import tokenize
        import ime_reconvert as R
        import correction_entry as ce
        toks = list(tokenize(text))
    except Exception:
        return False
    for k in range(len(toks) - 2):
        n, p, v = toks[k], toks[k + 1], toks[k + 2]
        if (not (n.start < j2 and j1 < n.end) and n.pos == '名詞' and p.surface in ('を', 'に') and p.pos == '助詞'
                and v.pos == '動詞' and os.environ.get('CN_RESPELL_HOMO_FRAME_COMPOUND') != '0'):
            got = _frame_unique_compound(text, toks, k, j1, j2, p, v)
            if got is not None:
                return got
        if not (n.start < j2 and j1 < n.end) or n.pos != '名詞' or p.surface not in ('を', 'に') or p.pos != '助詞' \
                or v.pos != '動詞' or not n.reading:
            continue
        nouns = ce._frame_nouns(p.surface, v.base_form)
        if len(nouns) < ce.FRAME_GUARD_PEERS or n.surface not in nouns:
            return False
        rivals = [f for f in R._dict_faces(_hira(n.reading), 8) if f != n.surface and any(_kanji(c) for c in f)]
        return not any(f in nouns for f in rivals)
    return False


def _frame_unique_compound(text, toks, k, j1, j2, p, v):
    """_frame_unique の続き: を／に の前の名詞（物）が替わった所に掛からず、その前に続く漢字の名詞（洗濯）が替わった所に
    掛かるなら、続けた複合語（洗濯物）で例文の組を見る。組の例文の名詞に複合語が在り、替わった語を同じ読みの別の表記に
    した形（選択物）が無ければ True、在れば False。複合語で見られない時は None（2026-12-10 ローマ字の誤字担当:
    センタｋｙ物を干して の 洗濯 が 選択 と並ぶとして紫にしていた）。CN_RESPELL_HOMO_FRAME_COMPOUND=0 で見ない。"""
    try:
        import ime_reconvert as R
        import correction_entry as ce
        kan = lambda w: bool(w) and all(_kanji(c) for c in w)
        i = k
        while i > 0 and k - i < 2 and toks[i - 1].pos == '名詞' and toks[i - 1].end == toks[i].start \
                and kan(toks[i - 1].surface) and kan(toks[i].surface):
            i -= 1
        if i == k:
            return None
        hit = [t for t in toks[i:k + 1] if t.start < j2 and j1 < t.end]
        if not hit:
            return None
        nouns = ce._frame_nouns(p.surface, v.base_form)
        word = text[toks[i].start:toks[k].end]
        if len(nouns) < ce.FRAME_GUARD_PEERS or word not in nouns:
            return None
        a = toks[i].start
        for t in hit:
            if not t.reading:
                return None
            for f in R._dict_faces(_hira(t.reading), 8):
                if f != t.surface and any(_kanji(c) for c in f):
                    if word[:t.start - a] + f + word[t.end - a:] in nouns:
                        return False
        return True
    except Exception:
        return None


def _homophone_guard(result, out, line):
    """読み直した所の名詞に、同じ読みの身近な別の表記が並ぶ（涼しい｜風邪／風）なら、直さず紫にとどめる
    （ime_reconvert._homophone_tie と同じ決まり。2026-11-08 手分けA: 枷゜ → 風邪）。CN_RESPELL_HOMO_TIE=0 で前のまま。"""
    if (isinstance(out, dict) and isinstance(result, dict) and out is not result
            and os.environ.get('CN_RESPELL_KEEP_EXPLAINED') != '0' and result.get('_explained_rejected')
            and (out.get('corrected') or line) == result.get('_explained_rejected')):
        # 入口の直しを「読める形を別の読める形に替える」として戻した所（_explained_kana_revert: もじのほせい → もじり…）を、
        # 紫を読み直してまた同じ直しにしない（2026-11-08 手分けA）。CN_RESPELL_KEEP_EXPLAINED=0 で前のまま
        return result
    if os.environ.get('CN_RESPELL_HOMO_TIE') == '0' or not isinstance(out, dict) or not isinstance(result, dict) or out is result:
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if after == before:
        return out
    ops = [o for o in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return out
    try:
        import ime_reconvert
        bad = ime_reconvert._homophone_tie(before, after) or _ends_on_conjunction(after, ops[0][3], ops[-1][4])
    except Exception:
        return out
    if not bad:
        return out
    if os.environ.get('CN_RESPELL_HOMO_FRAME') != '0' and _frame_unique(after, ops[0][3], ops[-1][4]):
        return out
    a, b = ops[0][1], ops[-1][2]
    if b <= a:
        return out
    kept = dict(result)
    kept['odd_spans'] = [list(x) for x in sorted(set(tuple(x[:2]) for x in (result.get('odd_spans') or ())) | {(a, b)})]
    kept['odd_reasons'] = list(result.get('odd_reasons') or ()) + [
        (a, b, f'「{before[a:b]}」は打ち違いかもしれません（戻した読みの表記が1つに決まりません）')]
    return kept


def _repair_line_norm(line, result, run, store, dict_index, context_vec=None, decided=(), input_method='kana'):
    norm = _spacing_marks(line) if isinstance(line, str) else line
    if norm == line or not isinstance(result, dict) or (result.get('corrected') or line) != line:
        return _repair_line(line, result, run, store, dict_index, context_vec, decided, input_method)
    res = dict(result)
    res['corrected'] = norm
    for key in ('odd_spans', 'face_doubt_spans'):
        if result.get(key):
            res[key] = _map_spans(line, norm, [tuple(x[:2]) for x in result[key]])
    dec = _map_spans(line, norm, decided)
    out = _repair_line(norm, res, run, store, dict_index, context_vec, dec, input_method)
    if out is res or (out.get('corrected') or norm) == norm:
        return result
    fixed = out.get('corrected')
    back = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, norm, fixed, autojunk=False).get_opcodes():
        if tag == 'equal':
            # 直さなかった所は元の行の字（結合用の印もそのまま）
            o = _map_spans(norm, line, [(i1, i2)])
            back.append(line[o[0][0]:o[0][1]] if o and (o[0][1] - o[0][0]) >= (i2 - i1) else fixed[j1:j2])
        else:
            back.append(fixed[j1:j2])
    fixed = ''.join(back)
    out = dict(out)
    out['corrected'] = fixed
    ops = [o for o in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
    out['changed'] = bool(ops)
    out['spans'] = [[o[3], o[4]] for o in ops]
    out['original_spans'] = [[o[1], o[2]] for o in ops]
    out['odd_spans'] = _map_spans(norm, line, out.get('odd_spans'))
    return out


def _repair_line(line, result, run, store, dict_index, context_vec=None, decided=(), input_method='kana'):
    """result: 行のほかの補正の答え。run(text): 後段を通さない補正。直せなければ result のまま。"""
    if isinstance(result, dict) and input_method == 'romaji' and os.environ.get('CN_ROMAJI_RESPELL') != '0' \
            and _defer('odd_respell_romaji'):
        return _romaji_repair(line, result, run, store, dict_index, context_vec, decided)
    if not isinstance(result, dict) or input_method != 'kana':
        return result
    odd = []
    face_doubt = {tuple(sp[:2]) for sp in (result.get('face_doubt_spans') or ())}
    spans = [tuple(sp[:2]) for sp in (result.get('odd_spans') or ()) if tuple(sp[:2]) not in face_doubt]
    # 付く先の無い ゛゜（かなに付けば1字に合成される。単独で残るのは打ち違い）は、紫が無くても見る
    # （ぎ に ゜ を重ねて打つと IME が記号まじりに変換し、紫の付かない行がある・うにさん 11-01）
    done0 = result.get('corrected') or line
    if done0 == line:
        spans += [(i, i + 1) for i, c in enumerate(line) if c in '゛゜' and not _voice_mark(line, i)
                  and not any(x <= i < y for x, y in spans)]
    spans += [sp for sp in _stray_long_marks(line) if not any(x < sp[1] and sp[0] < y for x, y in spans)]
    # 重なる紫はひとつの所として見る（内側の小さな紫だけを直すと、外側の迷いが残ったまま決めてしまう）
    touch = os.environ.get('CN_RESPELL_JOIN_TOUCH') == '1'
    for x, y in sorted(spans):
        # CN_RESPELL_JOIN_TOUCH=1: 隣り合う紫（ギ｜゜｜）｜鵜: 1字ずつ別の理由で付いた紫）も、ひとつの崩れた所として読む
        # （2026-11-16 うに: 以前は PC で 行番号を に直っていた。PC の IME の道で確かめるまで既定は外す）
        if odd and (x < odd[-1][1] or (touch and x == odd[-1][1])):
            odd[-1] = (odd[-1][0], max(odd[-1][1], y))
        else:
            odd.append((x, y))
    if not odd:
        return _stray_mark_repair(line, result, run, store, dict_index, context_vec, decided)
    # 紫の中の付く先の無い ゛゜ も、左へ広げた読み直し（入れ替わり: 明日マテに゛ → 明日までに）を先に見る。
    # 紫の所だけの読みでは ゛ を打った字に届かない（新しい試験 2026-11-02）
    if os.environ.get('CN_STRAY_IN_PURPLE') != '0' and any(
            c in '゛゜' and not _voice_mark(line, i) and any(x <= i < y for x, y in odd) for i, c in enumerate(line)
    ) and _defer('odd_respell_stray'):
        r2 = _stray_mark_repair(line, result, run, store, dict_index, context_vec, decided)
        done2 = r2.get('corrected') or line
        if done2 != (result.get('corrected') or line):
            result = r2
            odd = [sp for sp in odd if _to_done(line, done2, *sp) is not None]
            if not odd:
                return result
    done = result.get('corrected') or line
    out = result
    tie_spans = []
    loose_spans = []   # 絞った門だけで落ちた直しの所（同じ所に IME の欄の紫が在っても理由を足す）
    for a0, b0 in sorted(odd, reverse=True):
        if any(x < b0 and a0 < y for x, y in (decided or ())):
            continue
        # 声の表記（あ゛ー）を含む所・接する所（後ろの ー だけの紫）は打ち違いとして読み直さない
        if any(line[k] in '゛゜' and _voice_mark(line, k) for k in range(max(0, a0 - 2), min(b0 + 1, len(line)))):
            continue
        cur = out.get('corrected') or line
        at = _to_done(line, cur, a0, b0)
        if at is None and os.environ.get('CN_RESPELL_UNDO_OVERLAP') != '0':
            # 紫の所に前の段の書き換えが掛かっていて、元の行の位置を写せない（PC の IME の道: 後で取り消される直しが
            # 紫の所に重なっていた、2026-11-13 挙動関連担当の切り分け）。紫が残っている＝その書き換えは効いていない
            # ので、紫に掛かる書き換えだけ元の字に戻した形で読み直す。採れた時だけ戻した形が答えに入る。
            # CN_RESPELL_UNDO_OVERLAP=0 で前のまま
            cur2 = _undo_overlap(line, cur, a0, b0)
            if cur2 is not None:
                cur = cur2
                at = _to_done(line, cur, a0, b0)
        if at is None:
            continue
        # タブは欄の終わり（打った行＋タブ＋メモ の行で、紫の所の読み・行の費用・補正し直しにメモまで入れない・手分けA）
        fs, fe = _field(cur, *at)
        field = cur[fs:fe]
        fa, fb = at[0] - fs, min(at[1], fe) - fs
        if fa >= fb:
            continue
        span = _span_reading(field, fa, fb, dict_index=dict_index)
        shrunk = False
        if span is None and os.environ.get('CN_RESPELL_SHRINK') != '0':
            # 紫が長く、読みが長すぎて見られない（直るようにしてくたせさい の なおる… が13字）なら、紫の頭の語を
            # 1つずつ外して、紫の終わりまでの読みが収まる所から見る（打ち違いは紫の後ろ寄りに在ることが多い:
            # 紫は前の語から広がる）。CN_RESPELL_SHRINK=0 で前のまま
            try:
                from morphology import tokenize as _tkz
                _tl = list(_tkz(field))
                for _k, t in enumerate(_tl):
                    if t.start <= fa or t.start >= fb:
                        continue
                    # 外す頭は句の切れ目まで（前が用言・助詞・助動詞で、頭が接尾・非自立の語でない: 質問｜め の め から
                    # 見ると 質問 に掛かる打ち違いを外してしまう）。CN_RESPELL_SHRINK_CLAUSE=0 で前のまま
                    if os.environ.get('CN_RESPELL_SHRINK_CLAUSE') != '0':
                        _p = _tl[_k - 1] if _k else None
                        if (_p is None or _p.pos not in ('動詞', '形容詞', '助詞', '助動詞')
                                or (t.pos_sub or '').startswith(('接尾', '非自立'))
                                or t.surface[:1] in 'ーぁぃぅぇぉゃゅょっゎ゛゜'):
                            continue
                    span = _span_reading(field, t.start, fb, dict_index=dict_index)
                    if span is not None:
                        fa = t.start
                        shrunk = True
                        break
            except Exception:
                span = None
        if span is None:
            continue
        a, b, rds = span
        try:
            others = set()
            for x0, y0 in odd:
                if (x0, y0) != (a0, b0):
                    m = _to_done(line, cur, x0, y0)
                    if m and fs <= m[0] and m[1] <= fe:
                        others.add((m[0] - fs, m[1] - fs))
            _TWO_USED[0] = False
            _SHIFT_USED[0] = 0
            fixed = _choose(field, a, b, rds, run, store, dict_index, context_vec, others,
                            _typed_run(field, fa, fb) is not None)
            if fixed is not None and os.environ.get('CN_HAND_SHIFT') != '0' \
                    and os.environ.get('CN_SHIFT_COMPETE') != '0':
                # 1打の戻しが決まっても、手の位置のずれ（片手が横に1キーずれて同じ向きに続けて打ち違う）を戻した形も
                # 同じ場で比べ、はっきり自然（MARGIN 以上軽い）ならそちら（うに 2026-11-10 08:09Z「ホームポジションの
                # ずれによる連続ミス」: 1打の戻し ものそば が先に採られて、ずれの戻しを見ていなかった）。
                # 並ぶなら1打のまま（打った形に近い）。CN_SHIFT_COMPETE=0 で前のまま
                try:
                    two_used = _TWO_USED[0]
                    # ずれは続けての打鍵に出るので、紫の所を含むかなの並び全体の読みで見る（紫が は の1字だけでも
                    # ものそは 全体）
                    shifted = None
                    # 打った読みの並び（前後の語まで）で決まらなければ、狭い並び・かなの並びでも見る
                    import morphology as _mo
                    c1 = _mo.path_cost(fixed)
                    for sa, sb, srds, sta, stb in _shift_spans(field, a, b, rds, fa, fb, dict_index):
                        _SHIFT_LAST[0] = None
                        shifted = _choose_shifted(field, sa, sb, srds, run, store, dict_index, context_vec, others,
                                                  _typed_run(field, sta, stb) is not None,
                                                  beat=None if (two_used and os.environ.get('CN_SHIFT_OVER_TWO_KEY') != '0') else c1)
                        if shifted is not None:
                            break
                    import morphology as _mo
                    c1 = _mo.path_cost(fixed)
                    if shifted is None and _SHIFT_LAST[0] and _SHIFT_LAST[0][0] == field and c1 is not None:
                        # ずれの戻しだけで比べると、紫の残る二番（もの引き）と並んで決めなかった形でも、1打の戻しより
                        # はっきり自然で、ずれの形の中で一番軽く、紫の残らない形がそれ1つなら、それを1打の戻しと比べる
                        _d, sseen, sneed, sbase = _SHIFT_LAST[0]
                        oks = [(c, t) for t, (c, ok) in sseen.items() if ok and sbase - c >= sneed]
                        if len(oks) == 1 and oks[0][0] == min(c for c, _ok in sseen.values()) \
                                and not _deconverted(field, oks[0][1]):
                            shifted = oks[0][1]
                            _SHIFT_USED[0] = __import__('hand_shift').MAX_RUN
                    c2 = _mo.path_cost(shifted) if shifted else None
                    if shifted and shifted != fixed and c1 is not None and c2 is not None and (
                            c2 + MARGIN <= c1 or (c2 < c1 and os.environ.get('CN_SHIFT_OVER_VERB_FIX') != '0'
                                                   and _breaks_kana_verb(field, fixed))
                            or (two_used and c2 < c1 + MARGIN and os.environ.get('CN_SHIFT_OVER_TWO_KEY') != '0')):
                        # 1打の戻しが2か所を替えた形（2打の戻し: 打てらし → 腕ライブ）は、後ろで書き換えずに紫にする弱い見立て
                        # （CN_TWO_KEY_PURPLE）。ずれの戻し（片手が揃って1つずれた2打）は1つの原因で説明できるので、費用が
                        # はっきり重く（MARGIN 以上）なければそちらを採る（2026-12-10 かな担当: 打てらしい部署 → 新しい部署）。
                        # CN_SHIFT_OVER_TWO_KEY=0 で前のまま
                        # 1打の戻しが、かなで書いた身近な用言（ねり｜さし の ねり → 寝る）を替える形なら、後ろの守り
                        # （_kana_verb_guard）で採られずに紫だけが外れる。ずれの戻しの方が軽ければそちら（2026-11-10
                        # 挙動関連担当の PC の跡: 寝るさし／物差し）。CN_SHIFT_OVER_VERB_FIX=0 で前のまま
                        fixed = shifted
                        if os.environ.get('CN_SHIFT_OVER_TWO_KEY') != '0':
                            # 採ったのはずれの戻し。1打の戻しの「2打を替えた」印を残すと後ろ（CN_TWO_KEY_PURPLE）で捨てられる
                            _TWO_USED[0] = False
                    else:
                        _SHIFT_USED[0] = 0
                        _TWO_USED[0] = two_used
                except Exception:
                    _SHIFT_USED[0] = 0
            # 頭を外して見た紫は、並び全体へ広げ直さない（外した頭へ戻って打ち違いを探してしまう: 質問めのーる → めのへる）
            _tied = False
            if (fixed is not None and os.environ.get('CN_HAND_SHIFT') != '0'
                    and os.environ.get('CN_SHIFT_TIE_PURPLE') != '0'):
                # 読みの2字以上を替えた直し（すきにん → すきな: に・ん の2打を間の な の1打と見た形）と、手の位置のずれ
                # （両手が左へ1つ: すきにん → かくにん）の戻しが、どちらも紫の残らない形になるなら、原因の見立てが2つ並ぶ。
                # 費用（短い語の並びほど軽い）だけでは決めず紫にする（2026-11-17 補正担当: うにの報告の誤字 すきにん は 確認）。
                # CN_SHIFT_TIE_PURPLE=0 で前のまま
                _saved = (_SHIFT_USED[0], _TWO_USED[0], _SHIFT_LAST[0])
                try:
                    import respell_budget as _rb
                    _p0 = _rb._COUNT['passes']
                except Exception:
                    _rb = _p0 = None
                try:
                    r0, r1 = _line_reading(field), _line_reading(fixed)
                    # 数えるのは打鍵: 濁点・半濁点の字は 字＋゛ の2打（かせ → が は せ を ゛ と打った1打の違い）
                    _keys = lambda r: __import__('unicodedata').normalize('NFD', r).replace('\u3099', '゛').replace('\u309a', '゜')
                    # 隣り合う2打の入れ替わり（なっのた → なったの）は打ち違い1つ。2字を替えた直しと数えず、ずれの見立てと
                    # 並べない（2026-12-10 かな入力の誤字(2): 寒くなっのたで がずれの形と並んで紫のままだった）。
                    # CN_SHIFT_TIE_SWAP_ONE=0 で前のまま
                    _cnt = (_key_distance_swap if os.environ.get('CN_SHIFT_TIE_SWAP_ONE') != '0' else _edit_count)
                    if r0 and r1 and _cnt(_keys(r0), _keys(r1)) >= 2 and not __import__('hand_shift').kana_explains(r0, r1):
                        for sa, sb, srds, sta, stb in _shift_spans(field, a, b, rds, fa, fb, dict_index):
                            _SHIFT_LAST[0] = None
                            import hand_shift_wide as _hsw
                            _hsw.BOTH[0] = True
                            try:
                                alt = _choose_shifted(field, sa, sb, srds, run, store, dict_index, context_vec, others,
                                                      _typed_run(field, sta, stb) is not None)
                            finally:
                                _hsw.BOTH[0] = False
                            if alt is None and _SHIFT_LAST[0] and _SHIFT_LAST[0][0] == field:
                                # ずれの形の中で決めきれなくても（確認 と 好きなか）、一番軽い形が紫の残らない形で
                                # 元の並びよりはっきり軽ければ、見立ての1つとして並べる
                                _d, sseen, sneed, sbase = _SHIFT_LAST[0]
                                if sseen:
                                    cmin, tmin = min((c, t) for t, (c, ok) in sseen.items())
                                    if sseen[tmin][1] and sbase - cmin >= sneed and not _deconverted(field, tmin):
                                        alt = tmin
                            if alt is not None and alt != fixed:
                                fixed = None
                                _tied = True
                                tie_spans.append((a0, b0, alt))
                                break
                except Exception:
                    pass
                if _rb is not None:
                    # 見比べの通しは読み直しの回数（respell_budget）に数えない。数えると後ろの段（漢字へ戻す直し）が回数切れで
                    # 走らず、前は直った行が紫に戻る（うに 11-17: も水戸に戻ります）
                    _rb._COUNT['passes'] = _p0
                if not _tied:
                    # 見比べのために呼んだ _choose_shifted が書き換えた記録（どの戻しで決めたか）を元に戻す。残すと後ろの段が
                    # ずれの戻しで決めたと読み、1打の直しを捨てる（も水戸に戻ります → 元に が紫に戻った）
                    _SHIFT_USED[0], _TWO_USED[0], _SHIFT_LAST[0] = _saved
            if fixed is None and not _tied and os.environ.get('CN_RESPELL_WHOLE_RUN') != '0' and not shrunk:
                # 紫がかなの並びの一部（「さい｜でいか」の でいか）だけなら、並び全体（括弧・記号・漢字で切れる所まで）の
                # 読みでも戻しを見る。紫の所だけでは 最大化（さいだいか）のように並びの頭から続く語に届かない
                # （うに 11-08 04:04Z「単体で行に置くと正しく補正される」）。CN_RESPELL_WHOLE_RUN=0 で見ない
                ra, rb = fa, fb
                while ra > 0 and 'ぁ' <= field[ra - 1] <= 'ゖ':
                    ra -= 1
                while rb < len(field) and 'ぁ' <= field[rb] <= 'ゖ':
                    rb += 1
                if (ra, rb) != (fa, fb) and rb - ra <= 12:
                    span2 = _span_reading(field, ra, rb, dict_index=dict_index)
                    if span2 is not None:
                        fixed = _choose(field, span2[0], span2[1], span2[2], run, store, dict_index, context_vec,
                                        others, _typed_run(field, ra, rb) is not None)
                if fixed is None and os.environ.get('CN_RESPELL_RUN_VERB') != '0':
                    # 並びのすぐ後ろが漢字1字で始まる動詞（で｜来ました）なら、その動詞まで含めた読みでも見る。打ち違いで
                    # 前の語が崩れると、IME は続く読み（でき）を別の切れ目で変換する（で｜来）。紫の所と並びだけでは
                    # その動詞の読みに届かない（2026-11-26 補正担当 タイピング検査: ができました を かずで｜来ました）。
                    # CN_RESPELL_RUN_VERB=0 で前のまま
                    vb = _verb_after_run(field, rb)
                    if vb is not None and vb - ra <= 12:
                        span3 = _span_reading(field, ra, vb, dict_index=dict_index)
                        if span3 is not None:
                            fixed = _choose(field, span3[0], span3[1], span3[2], run, store, dict_index, context_vec,
                                            others, _typed_run(field, ra, vb) is not None)
            if fixed is None and not _tied and os.environ.get('CN_DROPPED_KANA') == '1' and _defer('odd_respell_dropped'):
                # 1打の戻しで決まらない紫は、最後に1字の抜け（脱字）を戻す形を見る（低い優先度: 打ち違いの形が先）。
                # 2026-11-07 から既定で外す（CN_DROPPED_KANA=1 で戻る）: 脱字の試験60行・かなの試験168行で答えは1行も
                # 変わらず、補正の時間が約3割増えていた（うに「効果のない重い処理を外す」）
                fixed = _choose_dropped(field, a, b, rds, run, store, dict_index, context_vec, others,
                                        _typed_run(field, fa, fb) is not None)
            if fixed is None and not _tied and os.environ.get('CN_HAND_SHIFT') != '0':
                # 1打の戻しで決まらない紫は、手の位置のずれ（同じ手の続く2〜4打が揃って隣のキー）を戻す形も見る
                if os.environ.get('CN_SHIFT_COMPETE') != '0':
                    # ずれは続けての打鍵に出るので、1打と比べる所と同じく紫を含むかなの並び全体で見る（いん゛み の い）
                    spans = _shift_spans(field, a, b, rds, fa, fb, dict_index)
                else:
                    spans = [(a, b, rds, fa, fb)]
                for sa, sb, srds, sta, stb in spans:
                    fixed = _choose_shifted(field, sa, sb, srds, run, store, dict_index, context_vec, others,
                                            _typed_run(field, sta, stb) is not None)
                    if fixed is not None:
                        break
        except Exception:
            fixed = None
        if fixed and (_leftover_piece(field, fixed, a, b) or _bad_join(field, fixed) or _aux_reread(field, fixed)
                      or _deconverted(field, fixed)
                      or _far_from_typed(field, fixed, max(2 if _TWO_USED[0] else 1, _SHIFT_USED[0]) + _stray_mark_extra(field)) or _mark_replaced(field, fixed)
                      or _off_mark(field, fixed, fa, fb) or _latin_dropped(field, fixed)
                      or _common_changed_rare_left(field, fixed, fa, fb) or _reduplicated(field, fa, fb)
                      or _kata_common_pair(field, fixed)):
            fixed = None
        if fixed and _SHIFT_USED[0] and _shift_rare_word(field, fixed):
            fixed = None
        if fixed and _TWO_USED[0] and os.environ.get('CN_TWO_KEY_PURPLE') != '0':
            # 2打の戻し（2か所の打ち違いを前提にした直し）は、1打の直しより見立てが弱く、並びの費用だけで意味の通らない
            # 語（結婚する｜政治）を選びやすい。書き換えずに紫のまま（2026-11-26 補正担当・Fable 5.2 の意見: 誤った
            # 書き換えは紫より悪い）。CN_TWO_KEY_PURPLE=0 で前のまま
            fixed = None
        if not fixed and os.environ.get('CN_RESEGMENT_SUFFIX') != '0':
            # 打ち違いの戻しで決まらない紫は、前の名詞と読みをつないで区切り直す形（名詞＋接尾の語）を見る
            try:
                fixed = _resegment_suffix(field, a, b, rds, run)
            except Exception:
                fixed = None
        if not fixed:
            continue
        fixed = cur[:fs] + fixed + cur[fe:]
        try:
            import kana_keep as _kk
            fixed = _kk.wago_kana_respell(line, fixed)
        except Exception:
            pass
        try:
            fixed = _kanji_back(line, fixed)
        except Exception:
            pass
        if os.environ.get('CN_RESPELL_CHOICE') != '0' and _choice_overlaps(line, fixed):
            # 本人が選び直した元の表記（くたせさい→下さい と選んだ）に掛かる読み直しは採らない。選び直しは表示で効く
            # （2026-11-03 tests_mixed_choice_scope）
            continue
        if os.environ.get('CN_RESPELL_MIXED_KATA') != '1':
            # 混ぜ書きの片仮名の名詞（スくりーん）は書いたままの語（tests_mixed_nominal_argument の決まり）。
            # その中を書き換える読み直しは採らない（2026-11-03）
            try:
                import broken_shape as _bs
                mixed = _bs.mixed_katakana_spans(line)
                # 混ぜ書きの名詞を同じ読みの片仮名にそろえただけ（スくりーん→スクリーン: 後段 kana_kata_mix・うに 外来語は
                # 片仮名に）は書き換えに数えない。数えると、同じ行の別の所の直し（くたせさい→ください）まで捨てていた
                # （2026-12-05 v1.20.1 の検査）。CN_RESPELL_MIXED_KATA_SCRIPT=0 で前のまま
                _same_script = (os.environ.get('CN_RESPELL_MIXED_KATA_SCRIPT') != '0'
                                and os.environ.get('CN_KANA_KATA_MIX') != '0')
                _h = lambda t: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in t)
                if mixed and any(o[0] != 'equal' and any(ms < max(o[2], o[1] + 1) and o[1] < me for ms, me in mixed)
                                 and not (_same_script and o[0] == 'replace' and _h(line[o[1]:o[2]]) == _h(fixed[o[3]:o[4]]))
                                 for o in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes()):
                    continue
            except Exception:
                pass
        ops = [o for o in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not ops or any(x < o[2] and o[1] < y for o in ops for x, y in (decided or ())):
            continue
        if not _final_check_ok(line, fixed, ops, store, dict_index, odd):
            # 入れ替えだけに絞った門で落ちた直しが、前の広い決め（打った読みから1打の内）なら通る時は、書き換えずに
            # その所を紫に残す（2026-12-10 まとめ役 run957: two_apart-44 送り島市 の紫が、絞った後は後ろの段
            # odd_reason_fill の IME の欄の狭めで外れていた）。CN_RESPELL_FINAL_ODD_KEEP=0 で前のまま
            if os.environ.get('CN_RESPELL_FINAL_ODD_KEEP') != '0' and os.environ.get('CN_RESPELL_FINAL_ODD_SWAP_ONLY') != '0':
                _ONE_SLIP_LOOSE.append(1)
                try:
                    loose = _final_check_ok(line, fixed, ops, store, dict_index, odd)
                finally:
                    _ONE_SLIP_LOOSE.pop()
                if loose:
                    x0, y0 = min(o[1] for o in ops), max(o[2] for o in ops)
                    u0, u1 = min(o[3] for o in ops), max(o[4] for o in ops)
                    if u1 - u0 < 2:     # 抜くだけ・1字の直しは前後の字も添えて見せる（亜顔 → 顔）
                        u0, u1 = max(0, u0 - 1), min(len(fixed), u1 + 1)
                    loose_spans.append((x0, max(y0, x0 + 1), fixed[u0:u1]))
            continue
        near = [(o[1], o[2]) for o in ops]
        new = dict(out)
        new.update({'original': line, 'corrected': fixed, 'changed': True,
                    'details': list(out.get('details') or []) + [_detail(cur, fixed)],
                    'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops]})
        for key in ('odd_spans', 'unsure_spans'):
            new[key] = [sp for sp in (out.get(key) or ()) if not any(x < sp[1] and sp[0] < y for x, y in near)
                        and not (a0 <= sp[0] and sp[1] <= b0)]
        if 'odd_reasons' in out:
            new['odd_reasons'] = [r for r in (out.get('odd_reasons') or ())
                                  if not any(x < r[1] and r[0] < y for x, y in near + [(a0, b0)])]
        out = new
    if out is result:
        out = _stray_mark_repair(line, result, run, store, dict_index, context_vec, decided)
    if loose_spans and isinstance(out, dict) and (out.get('corrected') or line) == line:
        have = {tuple(r[:3]) for r in (out.get('odd_reasons') or ()) if len(r) >= 3}
        add = [(x, y, f'「{line[x:y]}」は打ち違いかもしれません（「{alt}」とも読めますが、直し方を確かめられません）')
               for x, y, alt in dict.fromkeys(loose_spans)]
        add = [r for r in add if r not in have]
        if add:
            out = dict(out)
            spans_now = {tuple(sp[:2]) for sp in (out.get('odd_spans') or ())}
            out['odd_spans'] = [list(sp) for sp in sorted(spans_now | {(x, y) for x, y, _t in add})]
            out['odd_reasons'] = list(out.get('odd_reasons') or ()) + add
    if tie_spans and isinstance(out, dict) and (out.get('corrected') or line) == line:
        # 見立てが2つ並んで紫に残した所には、その訳を添える（訳のない紫は後ろの段が外す）
        have = {tuple(r[:2]) for r in (out.get('odd_reasons') or ()) if len(r) >= 2}
        spans_now = {tuple(sp[:2]) for sp in (out.get('odd_spans') or ())}
        add = [(x, y, f'「{line[x:y]}」は打ち違いかもしれません（「{alt}」など、直し方が1つに決まりません）')
               for x, y, alt in tie_spans if (x, y) not in have]
        if add:
            out = dict(out)
            out['odd_spans'] = [list(sp) for sp in sorted(spans_now | {(x, y) for x, y, _t in add})]
            out['odd_reasons'] = list(out.get('odd_reasons') or ()) + add
    return out


# ------------------------------------------------------------
# ローマ字入力で英字が残った紫（打鍵順の入れ替わり・隣のキーの打ち違い・巻き込みの余分な1打）
# 新しい試験（2026-11-02・作った30文の打鍵順入れ替え／ローマ字の隣キー）で、英字の残る行は紫は付くがほとんど
# 直らなかった（入れ替え 241件で直る11）。英字は IME が音にできなかった打鍵。打った読み（かな＋英字）を打鍵に戻し、
# 隣り合う2打の入れ替え・隣のキーへの置き換え・1打の抜きで英字の残らない読みにして、かなの1打の戻しと同じ決め方
# （漢字を置く→補正し直し→二番と離れていれば採る）で選ぶ。
# ------------------------------------------------------------
_ROMAJI_WIDEN = 2      # 紫の語から左右へ広げる語の数（IME の文節を跨いだ入れ替わり: 能ｈｃい合わせ）
_HALF = str.maketrans({chr(0xFF41 + i): chr(0x61 + i) for i in range(26)} | {chr(0xFF21 + i): chr(0x61 + i) for i in range(26)})
_FULL_LETTERS = frozenset(chr(0xFF41 + i) for i in range(26)) | frozenset(chr(0xFF21 + i) for i in range(26))


def _romaji_units(rd):
    """かな＋英字の読み → 打鍵の綴りの組の並び（英字は1打）。読めない字があれば None。"""
    import romaji_swap_repair as R
    out = []
    i = 0
    while i < len(rd):
        c = rd[i]
        if 'a' <= c <= 'z':
            out.append((c,))
            i += 1
            continue
        j = i
        while j < len(rd) and not ('a' <= rd[j] <= 'z'):
            j += 1
        u = _units_small(rd[i:j], R)
        if u is None:
            return None
        out.extend(u)
        i = j
    return out


# IME が小さいかなで残した打鍵（f＋a の ふぁ・l＋a の ぁ）。romaji_swap_repair._units は読めず、その所に英字が
# 残っていても打鍵の戻しを1つも作れなかった（しましｔファ: shitfa の f の巻き込み・ｋぁった: kla の l の巻き込み）。
# 綴りは IME の入力の決まり（ヘボン式・訓令式の順）。CN_ROMAJI_SMALL_KANA=0 で前のまま
_SMALL_COMBO = {
    'ふぁ': ('fa',), 'ふぃ': ('fi',), 'ふぇ': ('fe',), 'ふぉ': ('fo',), 'ふゅ': ('fyu',),
    'てぃ': ('thi',), 'でぃ': ('dhi',), 'とぅ': ('twu',), 'どぅ': ('dwu',),
    'うぃ': ('wi',), 'うぇ': ('we',), 'いぇ': ('ye',),
    'しぇ': ('she', 'sye'), 'じぇ': ('je', 'zye'), 'ちぇ': ('che', 'tye'),
    'つぁ': ('tsa',), 'つぃ': ('tsi',), 'つぇ': ('tse',), 'つぉ': ('tso',),
    'ゔぁ': ('va',), 'ゔぃ': ('vi',), 'ゔぇ': ('ve',), 'ゔぉ': ('vo',),
}
_SMALL_ONE = {
    'ぁ': ('la', 'xa'), 'ぃ': ('li', 'xi'), 'ぅ': ('lu', 'xu'), 'ぇ': ('le', 'xe'), 'ぉ': ('lo', 'xo'),
    'ゃ': ('lya', 'xya'), 'ゅ': ('lyu', 'xyu'), 'ょ': ('lyo', 'xyo'), 'ゔ': ('vu',),
}


def _units_small(kana, R):
    if os.environ.get('CN_ROMAJI_SMALL_KANA') == '0':
        return R._units(kana)
    out = []
    i = k = 0
    while k < len(kana):
        two = kana[k:k + 2]
        if two in _SMALL_COMBO and kana[k + 2:k + 3] not in ('ぁ', 'ぃ', 'ぅ', 'ぇ', 'ぉ', 'ゃ', 'ゅ', 'ょ'):
            unit, step = _SMALL_COMBO[two], 2
        elif kana[k] in _SMALL_ONE and not (k > i and R._units(kana[k - 1:k + 1])):
            # 前の字と組む小さいかな（しゃ・きゃ）は今までの読み方のまま
            unit, step = _SMALL_ONE[kana[k]], 1
        else:
            k += 1
            continue
        if k > i:
            u = R._units(kana[i:k])
            if u is None:
                return None
            out.extend(u)
        out.append(unit)
        k += step
        i = k
    if i < len(kana):
        u = R._units(kana[i:])
        if u is None:
            return None
        out.extend(u)
    return out


def _romaji_spellings(rd, limit=4):
    units = _romaji_units(rd)
    if units is None:
        return []
    out = []
    for style in (0, 1):
        s = ''
        for k, u in enumerate(units):
            if u == ('*',):
                nxt = units[k + 1] if k + 1 < len(units) else None
                if not nxt or nxt == ('*',) or nxt[0][0] in 'aiueon-':
                    s = None
                    break
                s += nxt[min(style, len(nxt) - 1)][0]
                continue
            if u == ('n', 'nn'):
                nxt = units[k + 1] if k + 1 < len(units) else None
                s += 'nn' if nxt is None or nxt[0][0] in 'aiueoyn' else 'n'
                continue
            s += u[min(style, len(u) - 1)]
        if s and s not in out:
            out.append(s)
    return out[:limit]


def _romaji_key_repairs(rd, drop_only=None):
    """英字の残る打った読み → 1打の戻し（入れ替え・隣のキー・抜き）で英字の残らない読み。"""
    import romaji_swap_repair as R
    import keyboard_layout as KB
    near = {}
    for x, y in KB.letter_intrusion_pairs():
        near.setdefault(x, set()).add(y)
        near.setdefault(y, set()).add(x)
    out = []
    seen = set()
    for sp in _romaji_spellings(rd):
        tries = _romaji_tries(sp, near)
        for t, drop in tries:
            for k in R._to_kanas(t):
                if not k or not _is_hira(k):
                    continue
                if drop_only is not None:
                    drop_only[k] = drop_only.get(k, True) and drop
                if k not in seen:
                    seen.add(k)
                    out.append(k)
    return out


def _romaji_vowel_repairs(rd):
    """英字の残る打った読みに、母音を1打足して英字の残らない読みにした形（ます を mas と打って まs → ます）。
    1打の戻し（入れ替え・隣のキー・巻き込みの抜き）で英字の残らない形が1つも無い時だけ使う（足す見立ては弱い。
    並べると、正しい1打の戻しと並んで紫に戻った: 2026-12-10 ローマ字の誤字担当の束）。CN_ROMAJI_VOWEL_DROP=0 で使わない"""
    if os.environ.get('CN_ROMAJI_VOWEL_DROP') == '0' or not any('a' <= c <= 'z' for c in rd):
        return []
    import romaji_swap_repair as R
    out, seen = [], set()
    for sp in _romaji_spellings(rd):
        for i in range(1, len(sp) + 1):
            if sp[i - 1] in 'aiueo':
                continue
            for v in 'aiueo':
                for k in R._to_kanas(sp[:i] + v + sp[i:]):
                    if k and _is_hira(k) and k not in seen:
                        seen.add(k)
                        out.append(k)
    return out


def _romaji_tries(sp, near):
    """綴り sp の1打の戻しの綴り [(綴り, 抜きか)]（入れ替え・隣のキー・巻き込みの1打の抜き・手の位置のずれ）。"""
    if True:
        tries = []
        for i in range(len(sp)):
            if i + 1 < len(sp) and sp[i] != sp[i + 1]:
                tries.append((sp[:i] + sp[i + 1] + sp[i] + sp[i + 2:], False))
            for y in near.get(sp[i], ()):
                tries.append((sp[:i] + y + sp[i + 1:], False))
            # 1打の抜きは、隣のキーと一緒に押した余分な1打（巻き込み）だけ: 前か後ろの打鍵が隣のキー
            # （英字を抜くだけの戻しは別の語を作りやすい: 台所ｄへ→台所へ）
            if (i and sp[i - 1] in near.get(sp[i], ())) or (i + 1 < len(sp) and sp[i + 1] in near.get(sp[i], ())):
                tries.append((sp[:i] + sp[i + 1:], True))
        if os.environ.get('CN_HAND_SHIFT') != '0':
            # 手の位置のずれ（同じ手の続く2〜4打が揃って隣のキー）を戻す綴り（hand_shift・2026-11-06）
            import hand_shift
            tries.extend((t, False) for t in hand_shift.romaji_shifts(sp))
        return tries


def _romaji_two_key_repairs(rd):
    """英字の残る打った読みで、1打の戻しでは英字が残る時の、2打の戻し（入れ替えの上に巻き込みの1打: tenikgtaii →
    tenkigaii）で英字の残らない読み。英字が残るのは打ち違いの確かな跡なので、2打まで見る（2026-11-19 うに: ローマ字の
    手にkg大尉 が 天気がいい に直らない）。CN_ROMAJI_TWO_KEY=0 で見ない"""
    if os.environ.get('CN_ROMAJI_TWO_KEY') == '0':
        return []
    import romaji_swap_repair as R
    import keyboard_layout as KB
    near = {}
    for x, y in KB.letter_intrusion_pairs():
        near.setdefault(x, set()).add(y)
        near.setdefault(y, set()).add(x)
    out, seen = [], set()
    for sp in _romaji_spellings(rd):
        if len(sp) > 14:
            continue
        for t1, _d in _romaji_tries(sp, near):
            for t2, _d2 in _romaji_tries(t1, near):
                for k in R._to_kanas(t2):
                    if k and _is_hira(k) and k not in seen:
                        seen.add(k)
                        out.append(k)
    return out


_IME_LINE = {}


def _ime_line_slice(done, s, e):
    """行を IME で読み直した読み（打った読みに一番近い: 黄合木 → きあいぎ。解析の読みは きごうき）の [s, e) の所。
    IME の語の区切りが s・e に在る時だけ。IME が無い・区切りが合わないなら None（2026-11-19 うに: ローマ字で
    会議 を kiaigi と打った 黄合木 が直らない）。CN_ROMAJI_IME_READING=0 で前のまま"""
    if os.environ.get('CN_ROMAJI_IME_READING') == '0':
        return None
    if done not in _IME_LINE:
        got = None
        try:
            from ime_language import JapaneseIME
            with JapaneseIME() as ime:
                if ime.available:
                    got = ime.reverse_words(done)
        except Exception:
            got = None
        if len(_IME_LINE) > 64:
            _IME_LINE.clear()
        _IME_LINE[done] = got
    got = _IME_LINE[done]
    if not got or not isinstance(got[0], str):
        return None
    starts = {w[0]: w[2] for w in got[1]}
    ends = {w[1]: w[3] for w in got[1]}
    if s not in starts or e not in ends:
        return None
    # 雲の代わりの辞書（dict_ime）は種類を返さない（全部 0）。種類の無い答えは本物の IME の読みではない
    if not any(w[4] for w in got[1]):
        return None
    r = _hira(got[0][starts[s]:ends[e]])
    return r if _is_hira(r) else None


def _romaji_spans(done, a, b, letters=True, widen=_ROMAJI_WIDEN):
    """紫の所を語の区切りまで広げ、左右へ _ROMAJI_WIDEN 語まで広げた [(開始, 終了, [打った読み])]（英字を含む読みだけ）。"""
    from morphology import tokenize
    toks = list(tokenize(done))
    idx = [k for k, t in enumerate(toks) if t.end > a and t.start < b]
    if not idx:
        return []
    try:
        from kanji_guess import ime_readings_for
    except Exception:
        return []
    out = []
    for dl in range(widen + 1):
        for dr in range(widen + 1):
            i, j = idx[0] - dl, idx[-1] + dr
            if i < 0 or j >= len(toks):
                continue
            s, e = toks[i].start, toks[j].end
            if any(c in '。、，．,.！？!?「」『』（）() 　\t' for c in done[s:e]):
                continue
            rds = []
            for r in ime_readings_for(done[s:e]) or ():
                r = _hira(r.translate(_HALF)).lower()
                if (not letters or any('a' <= c <= 'z' for c in r)) and r not in rds and len(r) <= MAX_READ + 4 \
                        and (letters or _is_hira(r)):
                    rds.append(r)
            if not rds:
                # 打った読みの記録が無ければ、語ごとの読み（英字はそのまま1打・漢字は語の読み）を並べる
                rds = [r for r in _romaji_token_readings(toks[i:j + 1], need_letters=letters) if len(r) <= MAX_READ + 4]
                if not letters:
                    ir = _ime_line_slice(done, s, e)
                    if ir and ir not in rds and len(ir) <= MAX_READ + 4:
                        rds.insert(0, ir)
            if rds:
                out.append((s, e, rds))
    return out


def _leftover_letters(line, x, y):
    """紫の所の英字が、IME が音にできずに残した打鍵に見えるか: 英字の並びがどれも3字以下・大文字なし（全角は可）で、
    かなか漢字に接している（英語の語・略語は見ない）。"""
    import re
    lo = x
    while lo > 0 and (line[lo - 1] in _FULL_LETTERS or 'a' <= line[lo - 1].lower() <= 'z'):
        lo -= 1
    hi = y
    while hi < len(line) and (line[hi] in _FULL_LETTERS or 'a' <= line[hi].lower() <= 'z'):
        hi += 1
    runs = list(re.finditer('[a-zA-Zａ-ｚＡ-Ｚ]+', line[lo:hi]))
    if not runs:
        return False
    jp = lambda c: _is_hira(c) or _kanji(c) or 'ァ' <= c <= 'ヶ' or c == 'ー'
    for m in runs:
        a, b = lo + m.start(), lo + m.end()
        t = m.group()
        if len(t) > 3 or any('A' <= c <= 'Z' for c in t):
            return False
        if not ((a > 0 and jp(line[a - 1])) or (b < len(line) and jp(line[b]))):
            return False
        if os.environ.get('CN_ROMAJI_NOTATION_LETTER') != '0' and any(
                k is not None and 0 <= k < len(line) and _notation_char(line[k]) for k in (a - 1, b)):
            # 半角の記号・数字に直に付いた英字（seed_context.py の py・a/b の b・語尾 -a・100g）は、半角の英数で書いた
            # 名前・記号の一部。ローマ字の打ち残しなら IME の中で打つので、隣は全角の字になる（2026-12-10 ローマ字の
            # 誤字担当: 写しのタブの正しい行をローマ字の行として通すと .py→.ぴゅあ・a/b→a/ に書き換えていた）。
            # CN_ROMAJI_NOTATION_LETTER=0 で前のまま
            return False
        if _english_not_romaji(t):
            return False
    return True


_ROMAJI_WHOLE = __import__('re').compile(r'^(?:[aiueo]|[kgsztdnhbpmyrwfjvc]y?[aiueo]|sh[aiueo]|ch[aiueo]|ts[aiueo]|nn?)+$')


NOTATION_MARKS = './-_\\:@#'


def _notation_char(c):
    """名前・記号の書き方に使う半角の字（数字・ファイル名や語尾の . / - _ \\ : @ #）。= などの1字の記号は、IME の中で
    隣のキーの打ち違いとして出ることもあるので入れない（ローマ字のサンプルの 洗濯物を=s知恵 は紫のまま残す）。"""
    return ('0' <= c <= '9') or c in NOTATION_MARKS


def _english_not_romaji(t):
    """半角の英字2字以上の並びが英語の語・略語（ok）で、ローマ字のかなに組めない（o｜k の k が残る）なら真。
    英語として書いた語で、IME が音にできずに残した打鍵ではない（2026-12-03 うにの誤判定タブ）。
    ローマ字に組める並び（no・to）は打ち残しかもしれないので見ない。CN_ROMAJI_ENGLISH_WORD=0 で前のまま"""
    if os.environ.get('CN_ROMAJI_ENGLISH_WORD') == '0' or len(t) < 2 or not t.isascii():
        return False
    if _ROMAJI_WHOLE.match(t.lower()):
        return False
    if not any(c in 'aiueo' for c in t.lower()):
        return False  # 母音がない（by・ky）: 1つのかなの打ちかけ。英語の語より打ち残しと見る
    try:
        from last_keystroke import _english_word
        return bool(_english_word(t))
    except Exception:
        return False


def _garbled_neighbour(fixed, changed):
    """直した所のすぐ隣に片仮名の切れ端が残るか（のhノン→のんノン・のhスッ長→のんスッ長: IME が英字の周りを崩して
    片仮名にした所）。漢字の並びは見ない（契約ｚ書→契約書 のように正しく直った所も2語に分かれる）。"""
    kata = lambda c: 'ァ' <= c <= 'ヶ' or c == 'ー'
    for j1, j2 in changed:
        for k in ([j1 - 1] if j1 > 0 else []) + ([j2] if j2 < len(fixed) else []):
            if kata(fixed[k]) and not any(kata(c) for c in fixed[j1:j2]):
                return True
    return False


def _romaji_token_readings(toks, limit=4, need_letters=True):
    import itertools
    opts = []
    for t in toks:
        sf = t.surface.translate(_HALF)
        if all('a' <= c.lower() <= 'z' for c in sf):
            opts.append([sf.lower()])
            continue
        if any('a' <= c.lower() <= 'z' for c in sf):
            per = []
            for c in sf:
                if 'a' <= c.lower() <= 'z':
                    per.append(c.lower())
                elif _is_hira(_hira(c)):
                    per.append(_hira(c))
                else:
                    return []
            opts.append([''.join(per)])
            continue
        rs = _token_readings(t, None)
        if not rs and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in sf) and _is_hira(_hira(sf)):
            # IME が片仮名にした打鍵（a→ア）は、その音のまま
            rs = [_hira(sf)]
        if not rs:
            return []
        opts.append(rs[:2])
    out = [''.join(x) for x in itertools.islice(itertools.product(*opts), limit)]
    return [r for r in out if not need_letters or any('a' <= c <= 'z' for c in r)]


def _romaji_one_key_elsewhere(cur, text, fx, s, e):
    """補正し直しで読みが替わった所が、戻した所 [s, e) の外の1語だけで、その語の読みのローマ字1打の戻し
    （隣のキー・入れ替え: みってい → にってい）になっているか。行に2つ在る打ち違いのもう1つ（紫の付いていない方）が
    直った形として数える（2026-11-19 うに: kiaiginomittei の 黄合木の密偵 が 会議の日程 に直らない）。
    CN_ROMAJI_ONE_KEY_ELSEWHERE=0 で前のまま"""
    if os.environ.get('CN_ROMAJI_ONE_KEY_ELSEWHERE') == '0':
        return False
    shift = len(text) - len(cur)
    tail = e + shift
    ops = [o for o in difflib.SequenceMatcher(None, text, fx, autojunk=False).get_opcodes() if o[0] != 'equal']
    if len(ops) != 1:
        return False
    _tag, i1, i2, j1, j2 = ops[0]
    if i1 < tail and s < max(i2, i1 + 1):
        return False
    try:
        from morphology import tokenize
        old = [t for t in tokenize(text) if t.start < max(i2, i1 + 1) and i1 < t.end]
        new = [t for t in tokenize(fx) if t.start < max(j2, j1 + 1) and j1 < t.end]
    except Exception:
        return False
    if len(old) != 1 or len(new) != 1 or not old[0].has_reading or not new[0].has_reading:
        return False
    if old[0].start < tail and s < old[0].end:
        return False
    ro, rn = _hira(old[0].reading), _hira(new[0].reading)
    if ro == rn or not _is_hira(ro) or not _is_hira(rn):
        return False
    return rn in _romaji_key_repairs(ro)


def _fixes_other_odd(cur, text, fx, s, e, spans):
    """補正し直しで読みが替わった所が、戻した所 [s, e) の外で、元の行のほかの紫（もう1つの打ち違い: おひりゅ と パス板）
    の上かその隣だけなら、重ねた別の直しではなく、行に2つ在る打ち違いのもう1つが直った形として数える。CN_ROMAJI_OTHER_ODD_FIX=0
    で前のまま（2026-11-10 うに 1.18.2 のローマ字の画面）。"""
    if os.environ.get('CN_ROMAJI_OTHER_ODD_FIX') == '0':
        return False
    shift = len(text) - len(cur)
    tail = e + shift
    ops = [o for o in difflib.SequenceMatcher(None, text, fx, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    for _tag, i1, i2, _j1, _j2 in ops:
        if i1 < tail and s < max(i2, i1 + 1):
            return False
        if i2 <= s:
            x1, x2 = i1, i2
        elif i1 >= tail:
            x1, x2 = i1 - shift, i2 - shift
        else:
            return False
        if not any(sp[0] <= x2 and x1 <= sp[1] for sp in spans):
            return False
    return True


ROMAJI_ROUNDS = 3   # 1行の中の打ち違いを1か所ずつ直す回数（前半と後半に1つずつの行: うにさん 11-03 のメール例）


def _romaji_repair(line, result, run, store, dict_index, context_vec=None, decided=()):
    """紫ごとに、打鍵の1打の戻し（入れ替え・隣のキー・巻き込みの1打）で直す形を1つずつ選ぶ。1か所直したら、残りの
    紫をその上でもう一度見る（2か所の打ち違いで、1か所目を直さないと費用が下がり切らない）。決まらなければ result のまま。"""
    if not isinstance(result, dict):
        return result
    out = result
    tok = ROMAJI_PLACING.set(True)
    try:
        for _ in range(ROMAJI_ROUNDS):
            new = _romaji_repair_once(line, out, run, store, dict_index, context_vec, decided)
            if new is out:
                break
            out = new
    finally:
        ROMAJI_PLACING.reset(tok)
    return out


def _has_letters(text):
    return any(c in _FULL_LETTERS or 'a' <= c.lower() <= 'z' for c in text)


# 文の形の段の紫（correction_entry._shape_respell）は語の途中で切れる（遊び｜ましちゃ）。ひらがなだけの紫でも左右へ1語
# 広げて見る（遊びました）。その段の時だけ。
import contextvars as _cv_shape
SHAPE_WIDEN = _cv_shape.ContextVar('cn_shape_widen', default=False)
# ローマ字の紫の読み直し（_romaji_repair_once）の中で _placed を呼んでいる時だけ真（格子の置き方の読みの確かめに使う）
ROMAJI_PLACING = _cv_shape.ContextVar('cn_romaji_placing', default=False)


ROLL_GAIN_SHARE = 0.5


def _roll_gain_share(cur, text):
    """行に浮いた英字1字を消しただけの形（履いてｗ散歩 → 履いて散歩）なら、行が軽くなる幅の決まりを ROLL_GAIN_SHARE 倍に緩める。
    英字は打ち違いの確かな跡で、消すだけなら打った語はみなそのまま。英字1字の費用が小さい行では、消しても GAIN に届かず
    候補にならなかった（2026-12-10 ローマ字の巻き込み）。CN_ROMAJI_ROLL_GAIN=0 で前のまま（1.0）。"""
    if os.environ.get('CN_ROMAJI_ROLL_GAIN') == '0':
        return 1.0
    try:
        if len(cur) - len(text) == 1 and _only_letters_removed(cur, text):
            return ROLL_GAIN_SHARE
    except Exception:
        pass
    return 1.0


def _romaji_repair_once(line, result, run, store, dict_index, context_vec=None, decided=()):
    import morphology
    cur = result.get('corrected') or line
    spans = []
    # 読み直しを当てない印の付いた紫（face_doubt_spans: 直し先の決まらない品詞の並び）は、かなの道と同じく見ない
    # （2026-12-05 水江おやって → 嫌って）。CN_ROMAJI_FACE_DOUBT=0 で前のまま
    # （ほかの段の face_doubt はローマ字の道では今まで通り読み直す: 病院三いきます → 病院に行きます が直らなくなった）
    _fd = set()
    if os.environ.get('CN_ROMAJI_FACE_DOUBT') != '0':
        try:
            import pos_seq_odd as _pso
            _fd = set(_pso.INTERJ_SPANS.get(line, ()))
        except Exception:
            _fd = set()
    for x0, y0 in sorted({tuple(sp[:2]) for sp in (result.get('odd_spans') or ())} - _fd):
        if any(x < y0 and x0 < y for x, y in (decided or ())):
            continue
        m = _to_done(line, cur, x0, y0)
        if m is None:
            continue
        x, y = m
        if _has_letters(cur[x:y]):
            if _leftover_letters(cur, x, y):
                spans.append((x, y, True, _ROMAJI_WIDEN))
        elif os.environ.get('CN_ROMAJI_PLAIN') != '0' and any(not _is_hira(c) for c in cur[x:y]):
            # 英字の残らない打ち違い（かけよう を kakeyuo と打って 出かけ湯尾）も、紫の所の打った読みを打鍵に戻して見る
            spans.append((x, y, False, _ROMAJI_WIDEN))
        elif os.environ.get('CN_ROMAJI_PLAIN') != '0' and (any(_kanji(c) for c in cur) or SHAPE_WIDEN.get()):
            # ひらがなだけの紫（がいにおで: IME が仮名のまま残した打ち違い）は、行のどこかを漢字に変換した行で、
            # 紫の語だけを見る（左右へ広げると重い: 挙動関連担当の測り 11-03 で止まった後に33秒。かなだけの行は見ない）
            spans.append((x, y, False, 1 if SHAPE_WIDEN.get() else 0))
    if not spans:
        return result
    base = morphology.path_cost(cur)
    if base is None:
        return result
    need = min(GAIN, GAIN_SHARE * base)
    # 紫ごとに別々に決める（1行に打ち違いが2つあると、片方の紫で一番と二番が並んでも、もう片方ははっきり決まる。
    # まとめて並べると、並んだほうに引きずられて両方とも紫のままだった・うにさん 11-03 のメール例）
    groups = []
    suffix_seen = {}
    for a0, b0, letters, widen in spans:
        pool = {}
        drop_only = {}
        keep = set()
        for s, e, rds in _romaji_spans(cur, a0, b0, letters, widen):
            reps, src, tried = [], {}, set(rds)
            for rd in rds:
                for r in _romaji_key_repairs(rd, drop_only):
                    if r not in tried:
                        tried.add(r)
                        reps.append(r)
                        src[r] = rd
            if letters and not reps:
                # 1打の戻しが無い時: 母音の1打の抜け（まs → ます）を先に、それも無ければ2打の戻し
                for rd in rds:
                    for r in _romaji_vowel_repairs(rd):
                        if r not in tried:
                            tried.add(r)
                            reps.append(r)
                            src[r] = rd
            if letters and not reps:
                for rd in rds:
                    for r in _romaji_two_key_repairs(rd):
                        if r not in tried:
                            tried.add(r)
                            reps.append(r)
                            src[r] = rd
            try:
                placed = _placed(cur, s, e, reps, store, dict_index, context_vec, src, tried)
            except Exception:
                placed = []
            for c, text, r in placed:
                if text not in pool or c < pool[text][0]:
                    pool[text] = (c, s, e, drop_only.get(r, False))
            if letters:
                for c, text, r in _romaji_suffix_placed(cur, placed, store, dict_index, suffix_seen):
                    # 接尾の字を置くと前の漢字の語とつながる（美術＋館）。補正し直しで漢字の並びを切った形と見られない
                    # よう、紫の所を前の漢字の並びの頭まで広げる
                    s2 = s
                    while s2 > 0 and _kanji(cur[s2 - 1]):
                        s2 -= 1
                    if text not in pool or c < pool[text][0]:
                        pool[text] = (c, s2, e, drop_only.get(r, False))
            if not letters and os.environ.get('CN_ROMAJI_PLAIN_RIVAL') != '0':
                # 英字の無い紫では、打った読みのまま置き直した形（打ち違いが無いとした形）も並べる。打ち違いの戻しは、
                # これよりはっきり軽いときだけ（かなのままの正しい行 しゅうまつはかぞく を 週末が家族 にしていた）
                try:
                    same = _placed(cur, s, e, list(rds), store, dict_index,
                                   context_vec, None, set(rds))
                except Exception:
                    same = []
                for c, text, r in same:
                    if text != cur and (text not in pool or c < pool[text][0]):
                        pool[text] = (c, s, e, False)
                        keep.add(text)
        ranked = sorted(pool.items(), key=lambda x: x[1][0])
        if ranked and base - ranked[0][1][0] >= min(SCREEN, need) * _roll_gain_share(cur, ranked[0][0]):
            groups.append((ranked[0][1][0], a0, b0, ranked, keep))
    for _c0, a0, b0, ranked, keep in sorted(groups, key=lambda g: g[:3]):
        # ほかの紫（もう1つの打ち違い）が直した形に残っても、この所の直しとしては紫が残らない
        other = {(x, y) for x, y, _l, _w in spans if not (x < b0 and a0 < y)}
        seen = _Seen()
        drops = set()
        for text, (c, s, e, drop) in ranked[:TOP]:
            # 紫の残らない形が出て、次の候補の置いた時点の費用がそれより MARGIN 以上重いなら、残りは補正し直さない
            # （_judge の CN_JUDGE_BREAK と同じ考え: うに 11-07「有力な候補がでたらそこで Break」。PC で1行22秒・
            # 8秒の上限で打ち切られて直らなかった 2026-11-10）。CN_ROMAJI_JUDGE_BREAK=0 で前のまま
            if os.environ.get('CN_ROMAJI_JUDGE_BREAK') != '0' and seen:
                oks = [v[0] for v in seen.values() if v[1]]
                if oks and c >= min(oks) + MARGIN:
                    break
            want = _line_reading(text) if os.environ.get('CN_ROMAJI_SAME_READING') != '0' else None
            for fx, v in _judge(cur, s, e, [text], run, other, True).items():
                # 補正し直しで読みまで替わった形（1打の戻しの上に別の直しが重なった: あたrさひい→おもねっらしい）は見ない
                if (want is not None and fx != text and _line_reading(fx) != want
                        and not _fixes_other_odd(cur, text, fx, s, e, spans)
                        and not _romaji_one_key_elsewhere(cur, text, fx, s, e)):
                    continue
                if fx not in seen or v[0] < seen[fx][0]:
                    seen[fx] = v
                    (drops.add if drop else drops.discard)(fx)
                    if text in keep:
                        keep.add(fx)
        if os.environ.get('CN_ROMAJI_KEEP_FACE_OUTSIDE') != '0':
            seen = _keep_face_outside(cur, seen, a0, b0)
        got = _roll_letter_first(cur, seen)
        roll = got is not None
        if got is None:
            got = _pick(seen, MARGIN)
        if got is None and drops and os.environ.get('CN_ROMAJI_DROP_RIVAL') != '0':
            # 一番が打鍵の入れ替え・隣のキーの戻しで、並ぶ二番が1打を抜いたときだけの形（ゆお→よう と よ）なら、
            # 二番は数えない（抜きは余分な1打を仮に置いた弱い見立て。一番のほうが軽いときだけ）
            best = min(seen.items(), key=lambda x: x[1][0])[0]
            if best not in drops:
                # 残った英字（隣のｌ席 の ｌ）を消しただけの形は弱い見立てではないので数え続ける
                # （CN_ROMAJI_LETTER_DROP_KEEP=0 で前のまま）
                if os.environ.get('CN_ROMAJI_LETTER_DROP_KEEP') != '0':
                    drops = {k for k in drops if not _only_letters_removed(cur, k)}
                kept = _Seen({k: v for k, v in seen.items() if k not in drops})
                kept.further = {k for k in seen.further if k in kept}
                kept.source = {k: v for k, v in seen.source.items() if k in kept}
                got = _pick(kept, MARGIN)
        if got is None or base - got[1] < need * _roll_gain_share(cur, got[0]) or got[0] in keep:
            continue
        if (os.environ.get('CN_ROMAJI_KEEP_TYPED_VERB') != '0'
                and _typed_verb_to_kana(cur, got[0])):
            # 選んだ形が打った漢字の用言をかなにしただけの形なら、二番手を選ばず紫のまま（二番手は もと のように崩れる）
            continue
        fixed = got[0]
        if _ascii_letter_dropped(cur, fixed):
            continue
        if _romaji_fix_ok(cur, fixed, [sp[:3] for sp in spans if sp[0] < b0 and a0 < sp[1]],
                          roll and fixed == got[0] and os.environ.get('CN_ROMAJI_ROLL_KEEP_FACE') != '0'):
            break
    else:
        return result
    lops = [o for o in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not lops or any(x < o[2] and o[1] < y for o in lops for x, y in (decided or ())):
        return result
    near = [(o[1], o[2]) for o in lops]
    new = dict(result)
    new.update({'original': line, 'corrected': fixed, 'changed': True,
                'details': list(result.get('details') or []) + [_detail(cur, fixed)],
                'spans': [[o[3], o[4]] for o in lops], 'original_spans': [[o[1], o[2]] for o in lops]})
    for key in ('odd_spans', 'unsure_spans'):
        new[key] = [sp for sp in (result.get(key) or ()) if not any(x < sp[1] and sp[0] < y for x, y in near)]
    if 'odd_reasons' in result:
        new['odd_reasons'] = [r for r in (result.get('odd_reasons') or ())
                              if not any(x < r[1] and r[0] < y for x, y in near)]
    return new


def _romaji_suffix_placed(cur, placed, store, dict_index, seen):
    """戻した読みを置いた形のうち、漢字の名詞のすぐ後ろに接尾の語の読みがかなのまま残った形（今週ちゅうに）に、
    noun_suffix と同じ決まりでその字を置いた形（今週中に）を [(費用, 行, 読み)] で返す。_placed は接尾の字を置かず、
    かなのままの形が重いので、IME の別の語（今週っちゅうに: ｔｙ通 の t を っ と読んだ形）に負けていた（2026-12-10
    ローマ字の巻き込み: tyuu に t を1打多く打った 今週ｔｙ通に）。seen: 同じ行を2度見ない控え。
    CN_ROMAJI_NOUN_SUFFIX=0 で前のまま（[] を返す）。"""
    if os.environ.get('CN_ROMAJI_NOUN_SUFFIX') == '0' or not placed:
        return []
    try:
        import noun_suffix
        import morphology
    except Exception:
        return []
    out = []
    # 置いた形のどれよりも軽くなる形だけ並べる（一番を替えない形を足すと、紫ごとの決める順や打ち切りが変わって
    # ほかの行の答えが動いた: 美術亜ｋんで が直らなくなった）
    top = min(c for c, _t, _r in placed)
    for _c, text, r in placed:
        if text in seen:
            if seen[text] is not None:
                out.append((seen[text][0], seen[text][1], r))
            continue
        seen[text] = None
        ops = [o for o in difflib.SequenceMatcher(None, cur, text, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not ops:
            continue
        lo, hi = ops[0][3], ops[-1][4]
        # 直した所かそのすぐ前が漢字で、直した所にかなが在る形だけ（重い置き方の調べを減らす）
        if not any(_is_hira(ch) for ch in text[lo:hi]) or not any(_kanji(ch) for ch in text[max(0, lo - 1):hi]):
            continue
        try:
            places = [p for p in noun_suffix._places(text, store, dict_index) if p[0] < hi and lo <= p[1]]
        except Exception:
            places = []
        if len(places) != 1:
            continue
        a, b, f = places[0]
        k = a
        while k > 0 and _kanji(text[k - 1]):
            k -= 1
        if a - k < 2:
            # 前の名詞が漢字1字（金g句 → 金号・線ｊつ → 線樹）は、その字も IME が崩れた読みで置いた残りのことが多い。
            # 2字以上の名詞（今週・美術・企画）の後ろだけ置く
            continue
        alt = text[:a] + f + text[b:]
        try:
            cost = morphology.path_cost(alt)
        except Exception:
            cost = None
        if cost is None:
            continue
        seen[text] = (cost, alt)
        out.append((cost, alt, r))
    return [x for x in out if x[0] < top and not _has_letters(x[1])]


def _typed_verb_heads(cur):
    """行で打った漢字の用言（動詞・形容詞の自立語: 履い・荒れ）の (頭の位置, 平仮名の読み)。すぐ前が英字（まｑ止めた の 止め）
    のものは、巻き込みで読みの切れ目がずれて IME が変換した語なので外す（まとめた の一部は かな でよい）。"""
    out = []
    try:
        import morphology
        toks = list(morphology.tokenize(cur))
    except Exception:
        return out
    for t in toks:
        if t.pos not in ('動詞', '形容詞') or not (t.pos_sub or '').startswith('自立'):
            continue
        if not any(_kanji(c) for c in t.surface) or not t.has_reading or not t.reading:
            continue
        if t.start > 0 and _has_letters(cur[t.start - 1]):
            continue
        out.append((t.start, _hira(t.reading)))
    return out


def _kanji_to_kana_inside(cur, t):
    """cur から t への書き替えに、打った漢字をひらがなだけにした所があるか（塔 → よう）。"""
    import difflib
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, cur, t, autojunk=False).get_opcodes():
        if tag == 'replace' and any(_kanji(c) for c in cur[i1:i2]) and _is_hira(t[j1:j2]):
            return True
        if tag == 'delete' and any(_kanji(c) for c in cur[i1:i2]):
            return True
    return False


def _keep_face_outside(cur, seen, a0, b0):
    """同じ読みで並ぶ紫の残らない形のうち、紫の所の外の打った字をそのまま残す形が在れば、外の字を書き替えた形
    （近づいｔへいる → 近付いている。打った 近づい の づ を 付 にした）は外す。紫の外は打ち違いの跡ではなく、
    書き方は打った人の選び（2026-12-10 ローマ字の巻き込み）。CN_ROMAJI_KEEP_FACE_OUTSIDE=0 で前のまま。"""
    if not seen or len(seen) < 2:
        return seen
    import difflib
    def outside(t):
        n = 0
        for tag, i1, i2, _j1, _j2 in difflib.SequenceMatcher(None, cur, t, autojunk=False).get_opcodes():
            # 紫の所に重なるか接する書き替え（ｔへ → て）は紫の所の直し
            if tag != 'equal' and not (i1 <= b0 and i2 >= a0):
                n += 1
        return n
    groups = {}
    for t, v in seen.items():
        if not v[1]:
            continue
        try:
            rd = _line_reading(t)
        except Exception:
            rd = None
        if rd is not None:
            groups.setdefault(rd, []).append(t)
    bad = set()
    for ts in groups.values():
        if len(ts) < 2:
            continue
        outs = {t: outside(t) for t in ts}
        # 外の字を残す形が、打った漢字をかなにする形（出かけ塔 → 出かけよう: 塔 を よう）だけなら外さない。打った漢字の
        # 所の直しは、打った漢字を書き替える形（出掛けよう）と同じ重みで、後の段（potential_keep の接尾の漢字）が
        # 打った漢字の所だけの直しを戻して直らなくなる（2026-12-10 まとめ役 run957 one_slip-105）
        keep0 = [t for t in ts if outs[t] == 0 and not _kanji_to_kana_inside(cur, t)]
        if keep0:
            bad |= {t for t in ts if outs[t] > 0}
    if not bad:
        return seen
    kept = _Seen({k: v for k, v in seen.items() if k not in bad})
    kept.further = {k for k in seen.further if k in kept}
    kept.source = {k: v for k, v in seen.source.items() if k in kept}
    kept.came = {k: v for k, v in seen.came.items() if k in kept}
    return kept


def _typed_verb_to_kana(cur, fixed):
    """打った漢字の用言の語幹を、同じ読みの平仮名にしただけの形か（新しい靴を履いｔふぇ → はいって散歩した）。
    うに「打った漢字をかなに戻さない」。打った漢字を全部守ると正しい直し（ｑ荒れて → 割れて ほか11行）まで止まるので、
    前が変わらずに用言の頭がその読みの平仮名になった形だけを見る。そうなら直さず紫のまま（2026-12-10 ローマ字の巻き込み・
    まとめ役）。CN_ROMAJI_KEEP_TYPED_VERB=0 で前のまま。"""
    for k, rd in _typed_verb_heads(cur):
        if (fixed[:k] == cur[:k] and fixed[k:k + len(rd)] == rd and _is_hira(rd)
                and cur[k:k + len(rd)] != rd):
            return True
    return False


ROLL_READ_MARGIN = 300


def _roll_next_kanas(letter, kana):
    """英字 letter のすぐ後ろのかな kana の綴りの頭の1打を巻き込みの余分な1打と見て抜いた、英字＋残りの綴りのかな。
    抜く打鍵は英字の隣のキーだけ（ｔら → ta → た、ｋぁ → ka → か）。"""
    if not _is_hira(kana) or len(kana) != 1:
        return []
    import unicodedata
    lt = unicodedata.normalize('NFKC', letter).lower()
    if not ('a' <= lt <= 'z'):
        return []
    try:
        import romaji_swap_repair as R
        import keyboard_layout as KB
    except Exception:
        return []
    near = set()
    for x, y in KB.letter_intrusion_pairs():
        if x == lt:
            near.add(y)
        elif y == lt:
            near.add(x)
    out = []
    for sp in _romaji_spellings(kana):
        if len(sp) < 2 or sp[0] not in near:
            continue
        for k in R._to_kanas(lt + sp[1:]):
            if k and _is_hira(k) and k not in out:
                out.append(k)
    return out


def _roll_reading_kept(cur, ranked, seen=None):
    """紫の残らない形のうち、行に残った英字1字を抜いた読みのままの形（履いｙ手 → 履いて: y を抜くと はいて）が
    一番から MARGIN の内に在り、その読みの形が1つの読みに決まるなら、その一番軽い形。読みを替えて別の語にした形
    （入手）が少し軽くても、巻き込みの1打で全部説明できる形を採る（2026-12-10 ローマ字の巻き込み）。
    英字を抜いた読みの形が2つ以上の読みに分かれる・在らないなら None。"""
    lets = [i for i, c in enumerate(cur) if _is_letter(c)]
    if not lets or len(lets) > 2:
        return None
    want = set()
    for i in lets:
        try:
            r = _line_reading(cur[:i] + cur[i + 1:])
        except Exception:
            r = None
        if r:
            want.add(r)
        # 英字のすぐ後ろのかなの頭の子音が巻き込みの1打（いｔらします: t と r を一緒に押して ra が残った → た）
        if i + 1 < len(cur) and os.environ.get('CN_ROMAJI_ROLL_READ_NEXT') != '0':
            nxt = [_hira(cur[i + 1])]
            if _kanji(cur[i + 1]) and os.environ.get('CN_ROMAJI_ROLL_READ_NEXT_KANJI') != '0':
                # 後ろが1字の漢字（でg路 の 路 = ろ: g と r を一緒に押して ro が残り、IME が 路 にした）なら、その字の
                # 1音の読みで見る（2026-12-10 ローマ字の巻き込み）
                try:
                    import kanji_onkun
                    rks = [_hira(x) for x in (kanji_onkun.readings_of(cur[i + 1]) or ())]
                except Exception:
                    rks = []
                nxt = [x for x in rks if x]
            for k in (x + n_[1:] for n_ in nxt for x in _roll_next_kanas(cur[i], n_[:1])):
                try:
                    r = _line_reading(cur[:i] + k + cur[i + 2:])
                except Exception:
                    r = None
                if r:
                    want.add(r)
    if not want:
        return None
    top = ranked[0][1][0]
    hits = []
    for t, (c, v) in ranked:
        # 並ぶ幅は狭く（ROLL_READ_MARGIN）。英字を抜いた読みの形は入れ替え・隣のキーの打ち違い（ｑ荒れて の q は w の
        # 替わり）でも出来るので、はっきり重い形まで採ると 割れて の行を 荒れて にする
        if c - top >= ROLL_READ_MARGIN:
            break
        if not v or _has_letters(t):
            continue
        try:
            r = _line_reading(t)
        except Exception:
            r = None
        if r in want:
            hits.append((t, c, r))
    if not hits or not ranked[0][1][1]:
        return None
    if len({r for _t, _c, r in hits}) != 1:
        return None
    if hits[0][0] == ranked[0][0]:
        # 一番がそれ自身なら、打った漢字をみな残す形（送っｔは → 送った）のときだけ採る。打った漢字を替えた形
        # （毎ｗさ → 舞いさ: w は a の替わり）は今までの選び方に任せる
        # 今までの選び方（3連）で決まる行はそのまま（おrと: 音 と 夫 が並び、3連で 夫）。決まらず紫に残る行だけ
        kept = hits[0][0]
        # 英字のすぐ後ろの1字の漢字は、巻き込みの読みに組み込んだ字（でg路 の 路）なので数えない
        # 漢字の並び（r逓増 の 逓増: IME が巻き込みで崩れた読みをまとめて変換した語）ごと数えない
        used = set()
        for i in lets:
            k = i + 1
            while k < len(cur) and _kanji(cur[k]):
                used.add(cur[k])
                k += 1
        if not all(c in kept for c in cur if _kanji(c) and c not in used):
            return None
        if seen is not None:
            flag = _NGRAM_PICKED[0]
            try:
                if _pick(seen, MARGIN) is not None:
                    return None
            finally:
                _NGRAM_PICKED[0] = flag
        return hits[0][0], hits[0][1]
    # 一番が打った字をより多く書き替えた形（履いｙ手 の 履い手 を 入手）のときだけ。書き替えの量が同じ（おrと → 夫／音）
    # なら、入れ替え・隣のキーの打ち違いと巻き込みのどちらとも言えないので、今までの選び方に任せる
    def edits(t):
        n = 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, cur, t, autojunk=False).get_opcodes():
            if tag != 'equal':
                n += max(i2 - i1, j2 - j1)
        return n
    if edits(hits[0][0]) >= edits(ranked[0][0]):
        return None
    # 一番も英字の前後の1打の戻し（入れ替え・隣のキー）で説明できる形（うkみ → くみ: uk の入れ替え）なら、
    # どちらとも言えないので今までの選び方に任せる
    try:
        reads = _one_key_reads(cur, lets)
        if any(v and c <= hits[0][1] and t != hits[0][0] and _line_reading(t) in reads
               for t, (c, v) in ranked):
            return None
    except Exception:
        return None
    return hits[0][0], hits[0][1]


def _one_key_reads(cur, lets):
    """英字とその前後1字の綴りに1打の戻し（入れ替え・隣のキー・抜き）を当てた行の読みの集まり。"""
    import romaji_swap_repair as R
    import keyboard_layout as KB
    near = {}
    for x, y in KB.letter_intrusion_pairs():
        near.setdefault(x, set()).add(y)
        near.setdefault(y, set()).add(x)
    import unicodedata
    out = set()
    for i in lets:
        a, b = max(0, i - 1), min(len(cur), i + 2)
        pre = _line_reading(cur[a:i]) if a < i else ''
        post = _line_reading(cur[i + 1:b]) if i + 1 < b else ''
        if pre is None or post is None:
            continue
        lt = unicodedata.normalize('NFKC', cur[i]).lower()
        for sp1 in (_romaji_spellings(pre) if pre else ['']):
            for sp2 in (_romaji_spellings(post) if post else ['']):
                sp = sp1 + lt + sp2
                for t, _d in _romaji_tries(sp, near):
                    for k in R._to_kanas(t):
                        if k and _is_hira(k):
                            r = _line_reading(cur[:a] + k + cur[b:])
                            if r:
                                out.add(r)
    return out


def _roll_letter_first(cur, seen):
    """紫の残らない形のうち一番軽いのが、行に残った英字1字を消しただけの形（電車ｗが → 電車が）なら、それを (行, 費用) で返す。
    ローマ字で余分な1キーを一緒に押した（巻き込み）跡は、英字1字が浮いて残る。消すだけの形は打鍵1つの説明で、行も一番軽い。
    MARGIN の内に並ぶ別の形（英字を読みに組み込んで別の語にした 電車上が）を、前後の読みの3連で選ぶと、軽い消すだけの形を
    退けて誤った書き換えになっていた（2026-12-10 ローマ字の巻き込みのサンプル）。並ぶ形も英字を消しただけなら決めない。
    CN_ROMAJI_ROLL_LETTER_FIRST=0 で前のまま（None を返す）。"""
    if os.environ.get('CN_ROMAJI_ROLL_LETTER_FIRST') == '0' or not seen:
        return None
    ranked = sorted(seen.items(), key=lambda x: x[1][0])
    best, (cost, ok) = ranked[0]
    if os.environ.get('CN_ROMAJI_ROLL_READ_KEEP') != '0':
        got = _roll_reading_kept(cur, ranked, seen)
        if got is not None:
            return got
    if not ok or len(cur) - len(best) != 1 or not _only_letters_removed(cur, best):
        return None
    for t, (c, v) in ranked[1:]:
        if c - cost >= MARGIN:
            break
        if v and _only_letters_removed(cur, t):
            return None
    return best, cost


def _romaji_fix_ok(cur, fixed, spans, roll=False):
    """roll: 英字1字を消しただけの形（_roll_letter_first）。巻き込みの余分な1打だけなら、IME はその前後を正しく変換して
    いる（散歩ｊは → 散歩は）。紫の所に残る漢字は崩れた変換の残りではないので、下の「ひらがなだけ」の決まりは当てない
    （2026-12-10 ローマ字の巻き込みのサンプル: 消すだけの形が一番で決まっても、紫の所の 散歩 が残るので捨てていた）。
    英字の残りと、隣の片仮名の切れ端は今までどおり見る。"""
    allops = difflib.SequenceMatcher(None, cur, fixed, autojunk=False).get_opcodes()
    ops = [o for o in allops if o[0] != 'equal']
    if not ops:
        return False
    # 英字を戻した所に英字が残る形、直した紫の所に IME が崩した漢字・片仮名がそのまま残る形（のhノン→のんノン）は、
    # 途中までの直し。紫の所で残ってよいのはひらがなだけ
    for x, y, letters in spans:
        if not any(x < o[2] + (o[1] == o[2]) and o[1] < y + (o[1] == o[2]) for o in ops):
            continue
        if letters and _has_letters(fixed[_cur_to_fixed(allops, x):_cur_to_fixed(allops, y)]):
            return False
        if roll:
            continue
        for tag, i1, i2, j1, j2 in allops:
            if tag == 'equal' and any(x <= k < y and not _is_hira(cur[k]) for k in range(i1, i2)) and letters:
                return False
    return not _garbled_neighbour(fixed, [(o[3], o[4]) for o in ops])


def _cur_to_fixed(allops, k):
    for tag, i1, i2, j1, j2 in allops:
        if i1 <= k < i2 or (k == i2 and tag == 'equal'):
            return j1 + (k - i1 if tag == 'equal' else 0)
    return allops[-1][4] if allops else k

