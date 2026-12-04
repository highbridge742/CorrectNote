# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""The keys typed for each IME commit, for keystroke_doubt (2026-10-24 うにさん「ぜんぶ1.16に入れる」).

The memo's own KeyPress/KeyRelease (Tk bindings on that Text only: no global hook, no Win32 call) go to a
keystroke_doubt.StrokeClock; the times are time.perf_counter (Tk's %t moves in 15.6ms steps). Each commit takes
the keys typed for it and they ride on that commit's Occurrence (analysis_work), so they move with edits and go
with the reading. Nothing is written anywhere: the keys live in memory with the current text only.

`key_of_keycode` turns a Windows virtual key into the unshifted character of the JIS keyboard as
keyboard_layout names them; any other key is None (it still cuts the sequence in StrokeClock)."""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import time

_KEYS = {0xBA: ':', 0xBB: ';', 0xBC: ',', 0xBD: '-', 0xBE: '.', 0xBF: '/', 0xC0: '@', 0xDB: '[',
         0xDC: '¥', 0xDD: ']', 0xDE: '^', 0xE2: '\\'}
KEEP_MS = 2000.0          # keys left from no commit are dropped after this, while nothing is being converted


# 字でないキーの種類（2026-11-22 うにさん「再入力変換は、実際にどのキーを押したかという情報から、平仮名にしてください」・
# 打鍵の記録で変換の Space と BackSpace が見分けられなかった）。記録の字は前と同じ空の字のまま（読む所は全部「空の字＝字で
# ないキー」として扱うので、答えは変わらない）で、種類の名前だけを足す（NonChar.name）。子のプロセスへ渡す時（pickle）は
# ただの空の字になるので、補正の答えも控えも前と同じ。読むのは typed_kana（再入力変換）だけ。CN_STROKE_KEY_KINDS=0 で前の形
KIND_OF_KEYCODE = {8: 'BackSpace', 9: 'Tab', 13: 'Return', 27: 'Escape', 32: 'space', 33: 'Prior', 34: 'Next', 35: 'End',
                   36: 'Home', 37: 'Left', 38: 'Up', 39: 'Right', 40: 'Down', 46: 'Delete', 0x1C: 'Convert',
                   0x1D: 'NonConvert', 0x75: 'F6', 0x76: 'F7', 0x77: 'F8', 0x78: 'F9', 0x79: 'F10',
                   0xF3: 'Zenkaku_Hankaku', 0xF4: 'Zenkaku_Hankaku'}


class NonChar(str):
    """字でないキーの記録。値は空の字（'' と等しく、偽）。name に種類（BackSpace・space など。知らないキーは 'other'）。"""

    def __new__(cls, name):
        self = str.__new__(cls, '')
        self.name = name
        return self

    def __reduce__(self):
        return (str, ('',))

    def __reduce_ex__(self, protocol):
        return (str, ('',))


# Ctrl・Alt・Win と一緒に押したキー（Ctrl+S の s など）は字を打ったのではないので、打鍵の記録に入れない（2026-11-25 07:21Z
# うにさん「まずそれを対応してください」・AI分析「Ctrl+S の s が読みに混ざる」）。Shift は外さない（かなの小さい字・記号）。
# AltGr（Ctrl＋Alt）で字が入る配列でも外す（その字は記録に無くなり、再入力変換は字数が合わないので IME の読みを使う）。
# 押している間は、キーの押し・離しで覚える（Win には Tk の state の印が無い）ほか、Tk の state の Control(0x4)・Alt(0x20000)
# も見る（NumLock の 0x8 は見ない）。CN_STROKE_SKIP_MODIFIED=0 で前の形
MODIFIER_KEYCODES = frozenset((0x11, 0xA2, 0xA3, 0x12, 0xA4, 0xA5, 0x5B, 0x5C))
STATE_CONTROL = 0x4
STATE_ALT = 0x20000


# 重ねて打った時の順（2026-11-25 13:19Z うにさん「まとめて対応して」・CN_STROKE_PRESS_KEY）。IME が受けたキーの押しは Tk に
# 229 で届き、どのキーかは離しで分かる。押しを先着順に離しと組むので、重ねて打って離しの順が押しの順と違うと（あ→い を
# 押して い→あ と離す）、字の押した時刻が入れ替わり、打った順が逆になっていた（keystroke_doubt.StrokeClock は指紋の
# ファイルなので変えない）。押した時にそのとき下がっている字のキー（GetAsyncKeyState・読むだけ）から新しく下がった1つを
# 見つけ、その字を押した時刻で記録する。1つに決まらない時は今までどおり離しで組む
PRESS_KEY_CANDIDATES = tuple(range(0x30, 0x3A)) + tuple(range(0x41, 0x5B)) + tuple(_KEYS)


def press_key_on(environ=None):
    environ = __import__('os').environ if environ is None else environ
    return environ.get('CN_STROKE_PRESS_KEY') != '0'


def _async_down(candidates=PRESS_KEY_CANDIDATES):
    """いま下がっている字のキー（仮想キーの集まり）。分からなければ None。"""
    import sys
    if sys.platform != 'win32':
        return None
    try:
        import ctypes
        get = ctypes.windll.user32.GetAsyncKeyState
        return {vk for vk in candidates if get(vk) & 0x8000}
    except Exception:
        return None


def skip_modified_on(environ=None):
    environ = __import__('os').environ if environ is None else environ
    return environ.get('CN_STROKE_SKIP_MODIFIED') != '0'


def kind_of_keycode(keycode):
    return KIND_OF_KEYCODE.get(keycode, 'other')


def key_of_keycode(keycode):
    if 0x41 <= keycode <= 0x5A:
        return chr(keycode + 32)
    if 0x30 <= keycode <= 0x39:
        return chr(keycode)
    return _KEYS.get(keycode)


class Strokes:
    """One clock for one Text (shift_slip.ShiftStrokeClock: the keys and the Shift presses).
    `for_commits(n)` hands them to exactly one commit, else to none."""

    def __init__(self):
        import shift_slip
        self.clock = shift_slip.ShiftStrokeClock(key_of_keycode)
        self._held = set()          # 押している Ctrl・Alt・Win
        self._pressed = set()       # 押した時に決めた字のキー（離しは記録に渡さない）
        self._skipped = set()       # それらと一緒に押したキー（離しも記録に渡さない）
        self._modified_keys = []    # 外したキー ((修飾キーの名前, ...), キーの名前)（確定の記録の条件・CN_COMMIT_DETAILS）

    def _modified(self, event, keycode):
        """このキーは Ctrl・Alt・Win と一緒か（それら自身の押し・離しは押している間として覚えるだけ）。"""
        if not skip_modified_on():
            return False
        if keycode in MODIFIER_KEYCODES:
            return True
        try:
            state = int(getattr(event, 'state', 0) or 0)
        except Exception:
            state = 0
        if not state & STATE_CONTROL:
            self._held -= {0x11, 0xA2, 0xA3}         # 離しを取りこぼした Ctrl・Alt（窓の外で離した）
        if not state & STATE_ALT:
            self._held -= {0x12, 0xA4, 0xA5}
        return bool(self._held) or bool(state & (STATE_CONTROL | STATE_ALT))

    def _note_modified_key(self, event, keycode):
        """外したキーを、修飾キーの名前の組とキーの名前で覚える（2026-11-29・確定の記録の条件・CN_COMMIT_DETAILS）。"""
        try:
            import input_record
            if not input_record.details_on():
                return
            state = int(getattr(event, 'state', 0) or 0)
        except Exception:
            return
        held = self._held
        mods = []
        if held & {0x11, 0xA2, 0xA3} or state & STATE_CONTROL:
            mods.append('Ctrl')
        if held & {0x12, 0xA4, 0xA5} or state & STATE_ALT:
            mods.append('Alt')
        if held & {0x5B, 0x5C}:
            mods.append('Win')
        name = key_of_keycode(keycode) or KIND_OF_KEYCODE.get(keycode) or ('vk%02X' % keycode)
        if not hasattr(self, '_modified_keys'):
            self._modified_keys = []
        self._modified_keys.append((tuple(mods), name))

    def _focus_in(self, event=None):
        self._pressed.clear()
        self._held.clear()          # Win は state に印が無い: 焦点が戻ったら離したとみなす（Win の後はたいてい焦点が外れる）
        self._skipped.clear()

    def install(self, widget):
        widget.bind('<KeyPress>', self._press, add=True)
        widget.bind('<KeyRelease>', self._release, add=True)
        widget.bind('<FocusIn>', self._focus_in, add=True)

    def _press(self, event):
        try:
            keycode = int(event.keycode)
            if self._modified(event, keycode):
                if keycode in MODIFIER_KEYCODES:
                    self._held.add(keycode)
                else:
                    self._skipped.add(keycode)
                    self._modified_count = getattr(self, '_modified_count', 0) + 1   # 確定の条件に書き足す
                    self._note_modified_key(event, keycode)
                return
            if keycode == 229 and press_key_on():
                down = _async_down()
                new = (down or set()) - self._pressed
                if down is not None and len(new) == 1:
                    vk = next(iter(new))
                    self._pressed.add(vk)
                    self.clock.press(vk)        # 字のキー: 押した時刻でそのまま記録する
                    return
            self.clock.press(keycode)
        except Exception:
            _quiet('stroke_keys.Strokes._press#1')

    def _release(self, event):
        try:
            keycode = int(event.keycode)
            if skip_modified_on() and (keycode in MODIFIER_KEYCODES or keycode in self._skipped):
                self._held.discard(keycode)
                self._skipped.discard(keycode)
                if keycode in (0x11, 0x12):         # 左右の区別の無いキーの離し: 左右とも離した
                    self._held -= {0xA2, 0xA3} if keycode == 0x11 else {0xA4, 0xA5}
                return
            if keycode in self._pressed:
                self._pressed.discard(keycode)      # 押した時に記録した（229 の待ちは足していない）
                return
            strokes = self.clock.strokes
            before = len(strokes)
            self.clock.release(keycode)
            if (len(self.clock.strokes) == before + 1 and self.clock.strokes[-1][0] == ''
                    and not isinstance(self.clock.strokes[-1][0], NonChar)
                    and __import__('os').environ.get('CN_STROKE_KEY_KINDS') != '0'):
                at = self.clock.strokes[-1][1]
                self.clock.strokes[-1] = (NonChar(kind_of_keycode(keycode)), at)
        except Exception:
            _quiet('stroke_keys.Strokes._release#1')

    def for_commits(self, count, before_ms=None):
        """(keys, shifts) since the last commit when exactly one commit came now; with two or more nobody can
        tell which key went where, so ((), ()) (the correction then goes on without them).
        before_ms: 確定の知らせが届いた時刻（perf_counter の ms）。それより後に押したキーは次の確定の物として残す
        （2026-11-26・AI分析 11-25 版 FABLE #7「確定の記録に時刻が無い」: 見回りが遅れると、次の語の最初のキーが前の確定に
        入っていた）。None なら今までどおり全部"""
        keys, shifts = self.clock.take()
        if before_ms is not None and count == 1:
            later = [k for k in keys if k[1] > before_ms]
            if later and len(later) < len(keys):
                keys = [k for k in keys if k[1] <= before_ms]
                self.clock.strokes = later + list(self.clock.strokes)      # 次の確定へ
                last = keys[-1][1]
                self.clock.shifts = [x for x in shifts if x[0] > last] + list(getattr(self.clock, 'shifts', []))
                shifts = [x for x in shifts if x[0] <= last]
        modified, self._modified_count = getattr(self, '_modified_count', 0), 0
        details, self._modified_keys = list(getattr(self, '_modified_keys', ())), []
        if count != 1:
            return ((), ())
        keys = tuple(keys)
        try:        # 外したキーの名前と、確定した時刻（知らせの時刻・分からなければ今）を書き足す（CN_COMMIT_DETAILS）
            import input_record
            if input_record.details_on():
                at = before_ms if before_ms is not None else time.perf_counter() * 1000.0
                keys = input_record.mark_details(keys, details, at)
        except Exception:
            _quiet('stroke_keys.Strokes.for_commits#2')
        if modified:
            # この確定の間に Ctrl・Alt・Win と一緒に押して外したキーの数（確定の記録の条件・input_record.conditions）
            try:
                import input_record
                if input_record.conditions_on():
                    keys = input_record.mark_modified(keys, modified)
            except Exception:
                _quiet('stroke_keys.Strokes.for_commits#1')
        return (keys, tuple(shifts))

    def idle(self, composing, now_ms=None):
        """No commit came: while nothing is being converted, keys older than KEEP_MS are not anyone's."""
        if composing:
            return
        now_ms = time.perf_counter() * 1000.0 if now_ms is None else now_ms
        self.clock.strokes = [s for s in self.clock.strokes if s[1] >= now_ms - KEEP_MS]
        self.clock.shifts = [s for s in self.clock.shifts if s[1] >= now_ms - KEEP_MS]
