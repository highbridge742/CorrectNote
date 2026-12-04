# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""確定ごとの記録と再入力変換の読み直しの直し（2026-11-25 07:21Z うにさん「まずそれを対応してください」・AI分析の4件のうち3件。
もう1件＝Ctrl・Alt・Win と押したキーは stroke_keys）。指紋のファイル（analysis_work・reinput・typed_kana・halfwidth・
ime_readings）は変えず、本体のプロセスで包む（functools.update_wrapper）。

1. 確定した時の入力方式（かな／ローマ字）を確定の打鍵の記録に残し、再入力変換はその方式で読み直す（CN_COMMIT_INPUT_METHOD）。
   Occurrence（analysis_work・指紋）には欄を足せないので、打鍵の1つずつ（(キー, ms) の組）を、方式を持つ組（Stroke）にする。
   値も並びも等しさも前と同じで、子のプロセスへ渡す時（pickle）はただの組になる（補正の答え・控えは前と同じ）。
   方式の無い古い確定は今の設定で読む（今までどおり）。押したキーから平仮名に戻す決まり・字数の比べは reinput と同じ
3. 読みに ゔ（ヴ）・ゕ・ゖ（ヵ・ヶ）を含む確定も記録する（CN_KANA_READING_VU）。ime_readings.is_kana_reading が ぁ〜ん しか
   通さないので、Document.remember には通る字（う・か・け）に置き換えて渡し、記録できたら本当の読みに戻す
4. 再入力変換のローマ字の読み直しを、標準の Microsoft IME のローマ字表に合わせる（CN_ROMAJI_MS_TABLE）。小さい字（xtu・ltu・
   ltsu・xya・lya・xwa・xka・xke）・va〜vo・ye・wha〜who・qa〜qo・tha〜tho・dha〜dho・twa・dwa・fya・kwa・gwa など。vu は
   平仮名の ゔ。うにさんの IME はローマ字の型が MS-IME（独自の表なし・2026-11-25 に設定を読んで確かめた）。halfwidth の表
   （補正の側も使う・指紋）は変えず、再入力変換の読み直し（typed_kana._romaji）だけがこの表を使う
"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import functools
import os
from dataclasses import replace

METHODS = ('kana', 'romaji')


def method_on(environ=None):
    """確定した時の入力方式を打鍵の記録に残し、再入力変換はその方式で読むか（CN_COMMIT_INPUT_METHOD=0 で前の形）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMIT_INPUT_METHOD') != '0'


def vu_on(environ=None):
    """読みに ゔ・ゕ・ゖ を含む確定も記録するか（CN_KANA_READING_VU=0 で前の形＝記録しない）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_KANA_READING_VU') != '0'


def romaji_on(environ=None):
    """再入力変換のローマ字の読み直しに、標準の MS-IME の表（romaji_table）を使うか（CN_ROMAJI_MS_TABLE=0 で halfwidth の表）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROMAJI_MS_TABLE') != '0'


# --- 1. 打鍵に入力方式を持たせる -------------------------------------------------------------------------------------
class Stroke(tuple):
    """(キー, 押した ms) の組に、確定した時の入力方式（input_method）を持たせたもの。値・等しさはただの組と同じ。"""

    def __reduce__(self):
        return (tuple, (tuple(self),))

    def __reduce_ex__(self, protocol):
        return (tuple, (tuple(self),))


def conditions_on(environ=None):
    """確定の記録に配列・同時押しも書き足す（2026-11-25 21:37Z うにさん・AI分析 第3章の1）。=0 で入力方式だけ（前の形）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMIT_CONDITIONS') != '0'


def tag(strokes, method, layout=None):
    """打鍵の組に、確定した時の条件を持たせる: input_method（かな／ローマ字）・keyboard_layout（配列）。
    前に付いていた印（modified＝Ctrl などと一緒に押して外したキーの数・stroke_keys）は引き継ぐ。"""
    if method not in METHODS:
        return strokes
    out = []
    for s in strokes or ():
        if isinstance(s, tuple):
            t = Stroke(s)
            t.__dict__.update(getattr(s, '__dict__', None) or {})
            t.input_method = method
            if layout and conditions_on():
                t.keyboard_layout = layout
            out.append(t)
        else:
            out.append(s)
    return tuple(out)


def details_on(environ=None):
    """確定の記録に、外したキーの修飾キーとキーの名前・確定した時刻も書き足す（2026-11-29 06:50Z うにさん「確定の記録に、打った
    ときの条件を残す」・取りまとめ 06:54Z）。=0 で前の形（外した数だけ）。試験: tests_commit_details_20261129"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMIT_DETAILS') != '0'


def mark_details(strokes, modified_keys, committed_ms):
    """確定の打鍵の1つ目に、外したキー ((修飾キーの名前の組, キーの名前), ...) と確定した時刻（perf_counter の ms・打鍵の
    時刻と同じ時計）を付ける。メモリの中だけ（子へはただの組で渡る）。"""
    if not strokes or not details_on():
        return strokes
    out = []
    for i, s in enumerate(strokes):
        if isinstance(s, tuple):
            t = Stroke(s)
            t.__dict__.update(getattr(s, '__dict__', None) or {})
            if i == 0:
                t.modified_keys = tuple(modified_keys or ())
                t.committed_ms = committed_ms
            out.append(t)
        else:
            out.append(s)
    return tuple(out)


def conditions(strokes):
    """確定した時の条件 {'input_method', 'keyboard_layout', 'modified', 'modified_keys', 'committed_ms'}（分からない所は
    None・0・()）。"""
    out = {'input_method': None, 'keyboard_layout': None, 'modified': 0, 'modified_keys': (), 'committed_ms': None}
    for s in strokes or ():
        d = getattr(s, '__dict__', None) or {}
        for key in out:
            if d.get(key) and not out[key]:
                out[key] = d[key]
    return out


def mark_modified(strokes, count):
    """Ctrl・Alt・Win と一緒に押して記録から外したキーの数を、その確定の打鍵に付ける（stroke_keys）。"""
    if not count or not strokes:
        return strokes
    out = []
    for i, s in enumerate(strokes):
        if isinstance(s, tuple):
            t = Stroke(s)
            t.__dict__.update(getattr(s, '__dict__', None) or {})
            if i == 0:
                t.modified = int(count)
            out.append(t)
        else:
            out.append(s)
    return tuple(out)


def recorded_method(strokes):
    for s in strokes or ():
        m = getattr(s, 'input_method', None)
        if m in METHODS:
            return m
    return None


# --- 3. ゔ・ゕ・ゖ ---------------------------------------------------------------------------------------------------
EXTRA_KANA = 'ゔゕゖ'
_STAND_IN = str.maketrans({'ゔ': 'う', 'ゕ': 'か', 'ゖ': 'け'})


def kana_reading(reading):
    """ゔ・ゕ・ゖ も通す is_kana_reading。"""
    from ime_readings import is_kana_reading
    return bool(reading) and is_kana_reading(reading.translate(_STAND_IN))


# --- 4. 標準の Microsoft IME のローマ字表 ----------------------------------------------------------------------------
from romaji_table import (MS_IME_EXTRA, ms_table, romaji_to_kana, PUNCT, EDGE_MARKS, romaji_char,   # 表は1か所
                          _prefixes, _feed, _flush)


# --- 5. ローマ字の打鍵から読みを作る（2026-11-25 13:19Z うにさん「まとめて対応して」・CN_ROMAJI_KEYS） -------------------
# typed_kana._romaji は Shift を見ず（Shift を押した英字は IME では英字のまま）、kan'i の ' を読めず、, . の付いた打鍵や、
# kya と打った後の BackSpace（ゃ だけ消える）で読みを作れなかった。打鍵を1つずつ IME と同じように読む:
#   ・まだかなになっていない字（k・ky・n など）は待たせ、BackSpace はその字を1つ消す。無ければかなを1字消す
#   ・n は次の字を見てから ん にする（nn・n' は ん）。子音の重なりは っ
#   ・Shift を押していた英字は英字のまま → 読みにできないので None（IME の読みに戻る）
#   ・' は JIS では Shift+7、US では ' のキー。, . / - [ ] は 、 。 ・ ー 「 」（読みの前後の記号は落とす）
# 作れない時は None（呼ぶ側は今までどおり IME の読みを使う）
_layout_of = None       # キーボードの配列（app の設定 keyboard_layout）
_layout_override = None  # 再入力変換で、確定した時の配列で読む間


def romaji_keys_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROMAJI_KEYS') != '0'


def _table_now():
    if romaji_on():
        import romaji_table
        return romaji_table.profile_table()      # 既定は Microsoft IME（CN_ROMAJI_PROFILE で型を選べる・隠し）
    import halfwidth
    return halfwidth.ROMAJI_TO_KANA


def by_ime_mode_on(environ=None):
    """かなのモードの確定の打鍵は、大文字（Shift）の英字もローマ字として読むか（=0 で前の形＝Shift の英字は読めない字）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_REINPUT_KEYS_BY_IME_MODE') != '0'


def romaji_from_keys(strokes, shifts=(), layout=None):
    import typed_kana
    keys = typed_kana._events(strokes)
    if not keys or not any(k for k, _t, _kind in keys):
        return None
    table = _table_now()
    kana, buf = '', ''
    for key, at, kind in keys:
        if kind == 'BackSpace':
            if buf:
                buf = buf[:-1]
            elif kana:
                kana = kana[:-1]
            else:
                return None
            continue
        shifted = typed_kana._shifted(at, shifts)
        if shifted and by_ime_mode_on() and len(key) == 1 and key.isascii() and key.isalpha():
            # 確定の記録の打鍵は IME のかなのモードの確定にだけ付く。そのモードでは Shift の英字もローマ字として読む
            # （2026-11-28 01:48 JST うにさん「KAKUNINSHIMASUと打って…再入力変換で平仮名にする」・CN_REINPUT_KEYS_BY_IME_MODE）
            shifted = False
        ch = romaji_char(key, shifted, layout)
        if ch is None:
            return None
        if ch in PUNCT.values():
            kana, buf = _flush(kana, buf, table) + ch, ''
            continue
        kana, buf = _feed(kana, buf + ch, table)
    kana = _flush(kana, buf, table).strip(EDGE_MARKS)
    return kana if kana and typed_kana._all_kana(kana) else None


def _wrap_from_keys(original):
    def from_keys(strokes, shifts=(), method='kana'):
        if method == 'romaji' and romaji_keys_on():
            try:
                layout = _layout_override or (_layout_of() if _layout_of is not None else None)
                return romaji_from_keys(strokes, shifts, layout)
            except Exception:
                return None
        got = original(strokes, shifts, method)
        if got is None and method == 'kana' and kana_edge_on():
            try:
                trimmed = _trim_kana_edge_marks(strokes, shifts)
                if trimmed is not None:
                    got = original(trimmed, shifts, method)
            except Exception:
                got = None
        return got
    return functools.update_wrapper(from_keys, original)


def kana_edge_on(environ=None):
    """かな入力の打鍵の前後に付いた 、。・「」 のキーを外して読む（2026-11-26・AI分析 11-25 版 SOL「句読点が付くと、打ったキーから
    読みを作れない」。読みの前後の記号は確定の記録でも落としている）。=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_KANA_KEYS_EDGE_MARKS') != '0'


def _trim_kana_edge_marks(strokes, shifts):
    """前後の、記号（、。・「」）になるキーを外した打鍵。外す物が無ければ None。"""
    import typed_kana
    table = typed_kana._key_table()
    keys = list(strokes or ())

    def mark(entry):
        key, at = entry[0], entry[1]
        if not key:
            return False
        got = table.get(key)
        if got is None:
            return False
        kana = got[1] if typed_kana._shifted(at, shifts) else got[0]
        return kana in EDGE_MARKS
    lo, hi = 0, len(keys)
    while lo < hi and mark(keys[lo]):
        lo += 1
    while hi > lo and (mark(keys[hi - 1]) or not keys[hi - 1][0]):
        hi -= 1
    tail = [k for k in keys[hi:] if not k[0]]                    # 確定の Enter など字でないキーは残す
    if lo == 0 and hi == len(keys):
        return None
    return tuple(keys[lo:hi]) + tuple(tail)


# --- 包む -------------------------------------------------------------------------------------------------------------
_originals = {}
_method_of = None       # 確定した時の入力方式を返す（app の設定）


def _current_method(app):
    try:
        return 'romaji' if app.settings.get('input_method') == 'romaji' else 'kana'
    except Exception:
        return None


def keep_keys_on(environ=None):
    """同じ確定がキー無しで2度目に届いた時、キーつきの記録を残す（2026-11-26・AI分析 11-25 版 #17）。=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMIT_KEEP_KEYS') != '0'


def _already_keyed(doc, start, end, surface, reading):
    """同じ範囲・同じ字・同じ読みの、キーつきの記録が在るか。"""
    try:
        from ime_readings import reading_to_hiragana
        want = reading_to_hiragana(reading)
    except Exception:
        want = reading
    for x in getattr(doc, 'occurrences', ()) or ():
        if (x.start, x.end, x.surface) == (start, end, surface) and x.strokes and x.reading in (reading, want):
            return True
    return False


def keep_keys_cover_on(environ=None):
    """文節に分かれた確定のキーつきの記録を、確定まるごとの読みだけの記録で消さない（2026-11-27 うにさん「打っても…キーは
    出ません」）。=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMIT_KEEP_KEYS_COVER') != '0'


def _covered_by_keyed(doc, start, end, surface, reading):
    """start〜end に重なる記録が全部キーつきで、すき間なく同じ字・同じ読みで覆っているか（文節ごとの記録・漢字｜を）。
    読みが違えば今までどおり置き換える（IME が別の読みを返した時）。"""
    inside = sorted((x for x in getattr(doc, 'occurrences', ()) or () if x.start < end and start < x.end),
                    key=lambda x: x.start)
    if not inside or not all(x.strokes for x in inside):
        return False
    at = start
    for x in inside:
        if x.start != at or x.end > end:
            return False
        at = x.end
    if at != end or ''.join(x.surface for x in inside) != surface:
        return False
    try:
        from ime_readings import reading_to_hiragana
        want = reading_to_hiragana(reading)
    except Exception:
        want = reading
    return ''.join(x.reading for x in inside) in (reading, want)


def _wrap_remember(original):
    def remember(self, start, end, surface, reading, strokes=(), shifts=()):
        if not strokes and keep_keys_on() and keep_keys_cover_on() and _covered_by_keyed(self, start, end, surface, reading):
            # 定期の見回りの確定まるごとの記録（読みだけ）が、Windows の知らせの文節ごとのキーつきの記録を消さない
            return False
        if not strokes and keep_keys_on() and _already_keyed(self, start, end, surface, reading):
            # Windows からの知らせ（キーつき）と定期の見回り（読みだけ）の両方から同じ確定が届いた: キーの無い記録で
            # 上書きしない（打ったキーの記録が消えて、再入力変換・打鍵の手がかりが使えなくなっていた）
            return False
        if method_on() and strokes and _method_of is not None:
            try:
                strokes = tag(strokes, _method_of(), _layout_of() if _layout_of is not None else None)
            except Exception:
                _quiet('input_record._wrap_remember.remember#1')
        if not vu_on():
            return original(self, start, end, surface, reading, strokes, shifts)
        try:
            from ime_readings import reading_to_hiragana, is_kana_reading
            real = reading_to_hiragana(reading)
            special = bool(real) and any(c in EXTRA_KANA for c in real) and not is_kana_reading(real)
        except Exception:
            special = False
        if not special:
            return original(self, start, end, surface, reading, strokes, shifts)
        stand_in = real.translate(_STAND_IN)
        before = set(self.occurrences)
        kept = original(self, start, end, surface, stand_in, strokes, shifts)
        if kept:
            fixed = []
            for x in self.occurrences:
                if x not in before and x.reading and x.reading in stand_in:
                    at = stand_in.find(x.reading)
                    x = replace(x, reading=real[at:at + len(x.reading)])
                fixed.append(x)
            self.occurrences = tuple(sorted(fixed, key=lambda x: (x.start, x.end, x.reading)))
            self._reading_rows = None
        return kept
    return functools.update_wrapper(remember, original)


def _wrap_typed_reading(original):
    def _typed_reading(self, x):
        global _layout_override
        strokes = tuple(getattr(x, 'strokes', ()) or ())
        recorded = recorded_method(strokes) if method_on() else None
        layout = conditions(strokes).get('keyboard_layout') if conditions_on() else None
        try:
            now_layout = self.app.settings.get('keyboard_layout')
        except Exception:
            now_layout = None
        if (recorded is None or not strokes or os.environ.get('CN_REINPUT_FROM_KEYS') == '0'
                or (recorded == _current_method(self.app) and (not layout or layout == now_layout))):
            return original(self, x)
        reading = x.reading
        try:
            import reinput
            import typed_kana
            _layout_override = layout          # 確定した時の配列で読む
            try:
                kana = typed_kana.from_keys(strokes, tuple(getattr(x, 'shifts', ()) or ()), recorded)
            finally:
                _layout_override = None
            if kana and len(kana) == len(reinput._hiragana(reading or '')):
                if getattr(reinput, 'prefer_ime_on', lambda: False)() and kana != reinput._hiragana(reading or ''):
                    note = getattr(self, 'note_mismatch', None)
                    if note is not None:
                        note(kana, reading)
                    return reading          # 食い違う時は IME の読み（2026-11-25 21:37Z うにさん）
                return kana
        except Exception:
            _quiet('input_record._wrap_typed_reading._typed_reading#1')
        return reading
    return functools.update_wrapper(_typed_reading, original)


def _wrap_romaji(original):
    def _romaji(keys):
        if not romaji_on():
            return original(keys)
        import typed_kana

        def kana_of(letters):
            try:
                return romaji_to_kana(''.join(letters))[0]
            except Exception:
                return None
        letters = []
        for key, _at, kind in keys:
            if kind != 'BackSpace':
                letters.append(key)
                continue
            if not letters:
                return None
            now = kana_of(letters)
            if now is None:
                return None
            if now and not typed_kana._all_kana(now[-1]):
                letters.pop()
                continue
            want = now[:-1]
            for cut in range(len(letters) - 1, -1, -1):
                if kana_of(letters[:cut]) == want:
                    letters = letters[:cut]
                    break
            else:
                return None
        kana = kana_of(letters)
        return kana if kana and typed_kana._all_kana(kana) else None
    return functools.update_wrapper(_romaji, original)


def install(app=None):
    """本体のプロセスで一度だけ包む。app があれば、確定した時の入力方式をその設定から取る。"""
    global _method_of, _layout_of
    if app is not None:
        _method_of = lambda: _current_method(app)
        _layout_of = lambda: app.settings.get('keyboard_layout')
    if _originals:
        return
    import analysis_work
    import reinput
    import typed_kana
    _originals['remember'] = analysis_work.Document.remember
    analysis_work.Document.remember = _wrap_remember(_originals['remember'])
    _originals['typed_reading'] = reinput.ReInput._typed_reading
    reinput.ReInput._typed_reading = _wrap_typed_reading(_originals['typed_reading'])
    _originals['romaji'] = typed_kana._romaji
    typed_kana._romaji = _wrap_romaji(_originals['romaji'])
    _originals['from_keys'] = typed_kana.from_keys
    typed_kana.from_keys = _wrap_from_keys(_originals['from_keys'])


def uninstall():
    """試験の後始末。"""
    global _method_of, _layout_of
    _layout_of = None
    if not _originals:
        return
    import analysis_work
    import reinput
    import typed_kana
    analysis_work.Document.remember = _originals.pop('remember')
    reinput.ReInput._typed_reading = _originals.pop('typed_reading')
    typed_kana._romaji = _originals.pop('romaji')
    typed_kana.from_keys = _originals.pop('from_keys')
    _method_of = None
