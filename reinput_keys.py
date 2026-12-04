# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""再変換の欄（候補の一覧）の右に、その語で打ったキーを見せる小さい欄（2026-11-27 08:38 JST うにさん「2-8のAを入れます。
再変換の欄内に、入力したキーを表示する。縦に長すぎるようになるので、追加で欄を右にくっつけて出す。ローマ字入力では、
ひらがなに変換される固まりの間に半角スペースを入れる。かなにゅぅりょくでは、濁点と半濁点は1つのキーとして分離して
表示する。今の再変換の欄の横幅を抑えたいので、確認しています　の表示は見出しに書かず、項目の所に書く。また、横幅を
文字の幅に合わせる。」）。

・見せるのは、候補を出している語に掛かる IME の確定（本文の控えの確定の記録）の打鍵。確定ごとに1行
・ローマ字入力: ひらがなになる固まりごとに半角スペースで区切る（ka n ji・kya）。固まりは IME と同じ読み方
  （romaji_table の型の表・_feed）で決める（っ になる重なりの t は1つの固まり: ka t ta）。BackSpace は ⌫
・かな入力: キーごとに並べる。濁点 ゛ と半濁点 ゜ は前の字に合わせず、1つのキーとして見せる（か゛）
・キーの記録が無ければ、右の欄は出さない
・欄は一覧と同じ窓の中で、一覧の右にくっつける（窓の位置・画面の端の決まりは一覧と同じ）
CN_REINPUT_KEYS_PANEL=0 で出さない（前の形）。CN_REINPUT_CHECKING_IN_ITEM・CN_REINPUT_FIT_WIDTH は app.py の側。
"""
import os

BACKSPACE = '⌫'
# キーの段を出さなかった理由（2026-11-27 取りまとめ: 本物で出ない時の手がかり）。符号ごとの数をメモリの中で数える。行の字・
# 打鍵は書かない。開発の印（このファイルの隣の reinput_keys.enable か CN_REINPUT_KEYS_LOG=1）がある時だけ、時刻と符号を
# reinput_keys.log に書く（同じ符号は1回の起動で最初の LOG_FIRST 回）。quiet_errors と同じ形
#   shown: 出した / no_target: 打ったキーを見ない欄（補正欄など） / no_reinput: 再入力変換の部品が無い
#   no_record: その語に確定の記録が無い / row_mismatch: 欄の行の字と本文の控えの行の字が違い、記録を引けない
#   no_keys: 記録はあるが打鍵が付いていない / unreadable: 打鍵はあるが字にできない
LOG_NAME = 'reinput_keys.log'
LOG_MARKER = 'reinput_keys.enable'
LOG_FIRST = 5
_reasons = {}


def _log_on():
    if os.environ.get('CN_REINPUT_KEYS_LOG') == '1':
        return True
    return os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), LOG_MARKER))


def note(code):
    """キーの段の結果を1つ数える（例外は出さない）。"""
    try:
        n = _reasons.get(code, 0) + 1
        _reasons[code] = n
        if n <= LOG_FIRST and _log_on():
            import time
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), LOG_NAME), 'a', encoding='utf-8') as f:
                f.write('%s\t%s\t%d\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), code, n))
    except Exception:
        pass


# --- 語に当たる字の分だけ（2026-11-28・CN_REINPUT_KEYS_SLICE）---------------------------------------------------------
# うにさん 11-28 01:22 JST「確認していると書き、しているをクリックすると「かくにんして」と出る」: 語の範囲に掛かる確定の
# 打鍵を丸ごと出していた。確定の表記と読みを字ごとに対応させ（かなの字はそのまま・漢字の続きはまとめて1つ）、語に当たる
# 読みの分の打鍵を stroke_split で切り出す。語の切れ目が漢字の続きの途中・対応が1つに決まらない・打鍵を読みで切れない
# 時は None（呼び手はずれたキーを出さず、キーの段を出さない）
KEYS_HEAD = '－ 押したキー －'


def slice_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_KEYS_SLICE') != '0'


def _hira(text):
    try:
        from ime_readings import reading_to_hiragana
        return reading_to_hiragana(text)
    except Exception:
        return text


def _is_run(ch):
    import unicodedata
    return ch in '々〆ヶヵ' or unicodedata.name(ch, '').startswith('CJK ')


def align(surface, reading):
    """表記の字ごとの読みの範囲 [(読みの始まり, 終わり)]（漢字の続きは同じ範囲）。決まらなければ None。"""
    import re
    reading = _hira(reading or '')
    if not surface or not reading:
        return None
    parts = []                                 # (表記の始まり, 終わり, 漢字の続きか)
    for i, ch in enumerate(surface):
        run = _is_run(ch)
        if parts and run and parts[-1][2]:
            parts[-1] = (parts[-1][0], i + 1, True)
        else:
            parts.append((i, i + 1, run))
    found = []
    for lazy in ('(.+?)', '(.+)'):
        pattern = ''.join(lazy if run else '(' + re.escape(_hira(surface[a:b])) + ')' for a, b, run in parts)
        m = re.fullmatch(pattern, reading)
        if m is None:
            return None
        found.append([m.span(k + 1) for k in range(len(parts))])
    if found[0] != found[1]:
        return None
    out = []
    for (a, b, _run), span in zip(parts, found[0]):
        out.extend([span] * (b - a))
    return out, reading


def slice_strokes(x, start, end, method, spec=None):
    """確定 x の打鍵のうち、行の start〜end に当たる字の分 (strokes, shifts)。切り出せなければ None。"""
    strokes = tuple(getattr(x, 'strokes', ()) or ())
    shifts = tuple(getattr(x, 'shifts', ()) or ())
    a, b = max(start, x.start) - x.start, min(end, x.end) - x.start
    surface = getattr(x, 'surface', '') or ''
    if a <= 0 and b >= len(surface):
        return strokes, shifts
    got = align(surface, getattr(x, 'reading', '') or '')
    if got is None or not 0 <= a < b <= len(surface):
        return None
    spans, reading = got
    if (a > 0 and spans[a - 1] == spans[a]) or (b < len(surface) and spans[b - 1] == spans[b]):
        return None                              # 語の切れ目が漢字の続きの途中
    ra, rb = spans[a][0], spans[b - 1][1]
    pieces = [p for p in (reading[:ra], reading[ra:rb], reading[rb:]) if p]
    import stroke_split
    parts = stroke_split.split(strokes, shifts, pieces, method, spec)
    if parts is None or len(parts) != len(pieces):
        return None
    return parts[1 if ra > 0 else 0]


def panel_break_on(environ=None):
    """右の欄で、括弧の注釈を改行して書き、狭い幅で折り返すか（2026-11-30 17:01Z うにさん「右の欄の、括弧の注釈は改行してから
    書く。横幅を使うものは改行する」・CN_REINPUT_PANEL_BREAK=0 で前の形・試験 tests_dropdown_scrollbar_panel_20261201）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_PANEL_BREAK') != '0'


PANEL_WRAP_PX = 320       # 右の欄の1行の長さの上限（括弧の注釈を改行した上で、長い説明はこの幅で折り返す）


def panel_wrap_px():
    return PANEL_WRAP_PX if panel_break_on() else WRAP_PX


def _break_note(line):
    """行の途中の括弧の注釈（「（」から）を次の行へ。行頭の字下げは次の行にも付ける。"""
    at = line.find('（')
    if at <= 0 or not line[:at].strip():
        return [line]
    indent = line[:len(line) - len(line.lstrip(' 　'))]
    return [line[:at].rstrip(), indent + line[at:]]


def panel_lines(keys, extra):
    """右の欄の行: 見出し「押したキー」とキー、空の行、品詞判定・補正根拠（どちらか無ければその段を省く）。"""
    keys = list(keys or ())
    extra = [str(t) for t in (extra or ())]
    if panel_break_on():
        extra = [part for line in extra for part in _break_note(line)]
    if keys and os.environ.get('CN_REINPUT_KEYS_HEAD') != '0':
        keys = [KEYS_HEAD] + keys
    if keys and extra:
        keys = keys + ['']
    return keys + extra


def trace_on(environ=None):
    """確定の記録を作る所の道と打鍵の有無も数えるか（2026-11-28・=0 で前の形＝数えない・no_target は全部の一覧で数える）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_KEYS_TRACE') != '0'


def trace(code):
    """確定の記録の道の符号を1つ数える（commit_event_keyed / commit_event_nokeys / commit_poll / keys_split_failed /
    keys_single_empty）。字・打鍵は書かない。例外は出さない。"""
    if trace_on():
        note(code)


def reasons():
    """{符号: 回数}（写し）。"""
    return dict(_reasons)
WRAP_PX = 460            # 右の欄の1行の長さの上限（説明の長い行は折り返す・画面をはみ出さない）


def panel_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_KEYS_PANEL') != '0'


def checking_in_item_on(environ=None):
    """「確かめています…」を見出しでなく項目の所に出すか（=0 で前の形＝見出しの中）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_CHECKING_IN_ITEM') != '0'


def pos_in_panel_on(environ=None):
    """品詞の判定と補正の根拠を、一覧から外して右の欄（打ったキーの下）に出すか（2026-11-27 09:26 JST うにさん
    「品詞の判定と根拠も右の欄に移します。一番上が入力キー」）。=0 で前の形（一覧のいちばん下）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_POS_IN_PANEL') != '0'


def split_explanations(items, heads):
    """一覧の項目のうち、説明（品詞判定・補正根拠の見出しから下）を切り出す。(残す項目の数, 説明の項目)。"""
    for i, (text, cb) in enumerate(items):
        if cb is None and text in heads and i > 0:
            return i, list(items[i:])
    return len(items), []


def fit_width_on(environ=None):
    """再変換の欄の横幅を、中の字の幅に合わせるか（=0 で前の形＝半角20字ぶん以上）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_FIT_WIDTH') != '0'


def romaji_chunks(strokes, shifts=(), layout=None, table=None):
    """ローマ字入力の打鍵 → ひらがなになる固まりの並び（['ka', 'n', 'ji']）。読めない字はそのまま1つの固まり。"""
    import typed_kana
    import romaji_table
    table = table or romaji_table.profile_table()
    keys = typed_kana._events(strokes) or ()
    chunks = []
    kana, buf, chunk = '', '', ''
    for key, at, kind in keys:
        if kind == 'BackSpace':
            if chunk:
                chunks.append(chunk)
            chunks.append(BACKSPACE)
            kana, buf, chunk = '', '', ''
            continue
        if not key:
            continue
        ch = romaji_table.romaji_char(key, typed_kana._shifted(at, shifts), layout)
        if ch is None or ch in romaji_table.PUNCT.values() or (not ch.isalpha() and ch != "'"):
            if chunk:
                chunks.append(chunk)
            chunks.append(ch if ch else str(key))
            kana, buf, chunk = '', '', ''
            continue
        typed = chunk + ch
        kana, buf = romaji_table._feed(kana, buf + ch, table)
        done = len(typed) - len(buf)          # かなになった字の数（残りはまだ待っている字）
        if done > 0:
            chunks.append(typed[:done])
            chunk = typed[done:]
        else:
            chunk = typed
    if chunk:
        chunks.append(chunk)
    return chunks


def kana_keys(strokes, shifts=()):
    """かな入力の打鍵 → キーごとのかな（濁点 ゛・半濁点 ゜ はそれだけで1つ）。読めないキーはキーの字のまま。"""
    import typed_kana
    table = typed_kana._key_table()
    out = []
    for key, at, kind in typed_kana._events(strokes) or ():
        if kind == 'BackSpace':
            out.append(BACKSPACE)
            continue
        if not key:
            continue
        got = table.get(key)
        if got is None:
            out.append(str(key))
            continue
        out.append(got[1] if typed_kana._shifted(at, shifts) else got[0])
    return out


def commit_text(strokes, shifts, method, layout=None):
    if method == 'romaji':
        return ' '.join(romaji_chunks(strokes, shifts, layout))
    return ''.join(kana_keys(strokes, shifts))


def keys_lines(app, widget_kind, row, start, end):
    """語（行 row の start〜end）に掛かる確定の打鍵を、確定ごとに1行の字にした並び。無ければ []。"""
    inst = getattr(app, '_quick_reinput' if widget_kind == 'quick' else '_reinput', None)
    if inst is None:
        note('no_reinput')
        return []
    try:
        found = inst._line_readings(row) or ()
    except Exception:
        found = ()
    if not found:
        note(_why_none(app, inst, widget_kind, row))
        return []
    try:
        import input_record
        method_of, conditions = input_record.recorded_method, input_record.conditions
    except Exception:
        method_of, conditions = (lambda s: None), (lambda s: {})
    try:
        now_method = app.settings.get('input_method') or 'kana'
        now_layout = app.settings.get('keyboard_layout')
    except Exception:
        now_method, now_layout = 'kana', None
    lines = []
    over = [x for x in found if x.start < end and start < x.end]
    if not over:
        note('no_record')
        return []
    if not any(getattr(x, 'strokes', ()) for x in over):
        note('no_keys')
        return []
    try:
        import keyboard_layout
        spec = keyboard_layout.spec(app.settings)
    except Exception:
        spec = None
    for x in sorted(found, key=lambda x: x.start):
        strokes = tuple(getattr(x, 'strokes', ()) or ())
        if not strokes or not (x.start < end and start < x.end):
            continue
        method = method_of(strokes) or now_method
        layout = (conditions(strokes) or {}).get('keyboard_layout') or now_layout
        shifts = tuple(getattr(x, 'shifts', ()) or ())
        if slice_on():
            # 語に当たる字の分だけ。切り出せない確定が1つでもあれば、ずれたキーを出さずキーの段ごと出さない
            got = slice_strokes(x, start, end, method, spec)
            if got is None:
                note('keys_misaligned')
                return []
            strokes, shifts = got
            if not strokes:
                continue
        try:
            text = commit_text(strokes, shifts, method, layout)
        except Exception:
            text = ''
        if text.strip():
            lines.append(text)
    note('shown' if lines else 'unreadable')
    return lines


def _why_none(app, inst, widget_kind, row):
    """その行の記録が引けなかった理由の符号（記録が無い・欄の行の字が本文の控えと違う）。"""
    try:
        doc = getattr(app, '_quick_calculation_document' if widget_kind == 'quick' else '_input_document', None)
        if doc is None or not getattr(doc, 'occurrences', ()):
            return 'no_record'
        shown = inst.widget.get('%d.0' % row, '%d.end' % row)
        kept = doc.text.split(chr(10))
        if not 0 < row <= len(kept) or kept[row - 1] != shown:
            return 'row_mismatch'
    except Exception:
        pass
    return 'no_record'


def fit_chars(labels, measure, unit, low=4):
    """一覧の幅（Listbox の幅の単位＝「0」の字の幅）を、いちばん長い字の幅に合わせた値（余白2・下限 low）。"""
    import math
    px = max((measure(t) for t in labels), default=0)
    return max(low, int(math.ceil(px / float(max(1, unit)))) + 2)


def attach(app, dd, lb, colors, extra=()):
    """候補の一覧（lb・窓 dd）の右に欄をくっつける。いちばん上に打ったキー（記録が無ければその段は省く）、その下に
    extra（一覧から移した品詞の判定・補正の根拠の行）。どちらか一方でもあれば出して True。開く時の待ちを増やさない
    よう、控えの記録を読むだけ（解析も IME も呼ばない）。"""
    target = getattr(app, '_dropdown_keys_for', None)
    app._dropdown_keys_for = None
    lines = []
    if panel_on() and target is not None:
        kind, row, start, end = target
        lines = keys_lines(app, kind, row, start, end)
    elif panel_on() and (not trace_on() or getattr(app, '_dropdown_reconvert', False)):
        # 再変換の一覧でキーの的が無い時（補正欄から開いた）だけ。予測・タブの一覧は数えない（2026-11-28・CN_REINPUT_KEYS_TRACE）
        note('no_target')
    lines = panel_lines(lines, extra)       # 見出し「押したキー」（2026-11-28 01:22 JST うにさん・CN_REINPUT_KEYS_HEAD）
    if not lines:
        return False
    import tkinter as tk
    bg, fg = colors[0], colors[1]
    rule = colors[2] if len(colors) > 2 else None
    # 一覧の周りに見えている線は、一覧（Listbox）の焦点の枠の色（highlightcolor）。窓の地の色（RULE）は線に見えない
    # （2026-11-27 16:01 JST うにさん「枠に線がない」）。一覧と同じ色にする。CN_REINPUT_PANEL_LIST_LINE=0 で前の形（RULE）
    if rule and os.environ.get('CN_REINPUT_PANEL_LIST_LINE') != '0':
        try:
            rule = str(lb.cget('highlightcolor')) or rule
        except Exception:
            pass
    # 一覧と同じ線で囲む（2026-11-27 09:48 JST うにさん「右の欄の枠も同じように線で囲んでください」）
    # Windows の Tk は Label の焦点の枠（highlight）を描かないので、線の色の Frame で包んで線にする（2026-11-27 16:01 JST
    # うにさん「枠に線がない」: highlightthickness を付けても線が出ていなかった）
    holder = tk.Frame(dd, bg=rule, bd=0, highlightthickness=0) if rule else dd
    label = tk.Label(holder, text='\n'.join(lines), justify='left', anchor='nw', bg=bg, fg=fg,
                     font=('Yu Gothic UI', 10), padx=6, pady=2, wraplength=panel_wrap_px(), highlightthickness=0)
    if rule:
        label.pack(fill='both', expand=True, padx=1, pady=1)
        label = holder
    # 一覧のつまみ（Scrollbar）があれば、その右（窓のいちばん右）に。一覧の行の高さを測った後に置く（app 側で呼ぶ所）
    from tkinter import ttk
    scroll = [w for w in dd.pack_slaves() if isinstance(w, (tk.Scrollbar, ttk.Scrollbar))]
    label.pack(side='right', fill='y', padx=(0, 1), pady=1, **({'before': scroll[0]} if scroll else {}))
    app._dropdown_keys_label = label
    return True
