# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""ローマ字⇄かなの表（1か所・2026-11-26 うにさん「入れてみてください」・AI分析 11-25 版 第3章の1）。

標準の Microsoft IME のローマ字表（うにさんの IME のローマ字の型は MS-IME・独自の表なし）と、IME と同じ読み方:
・長い綴りから読む。子音の重なりは っ（n を除く）。nn・n'・xn は ん、n の後に続かない字が来たら ん
・まだかなになっていない字（k・ky・n）は待つ（打鍵を1つずつ読む時・feed）
・vu は平仮名の ゔ（halfwidth の表は片仮名の ヴ）
・ye は いぇ・wi は うぃ・we は うぇ・wu は う・yi は い（IME と同じ）
・, . / - [ ] は 、 。 ・ ー 「 」
読む所（再入力変換の打鍵の読み・input_record）はここだけを使う。halfwidth・last_keystroke・romaji_swap_repair・
romaji_source・corrector（解析の指紋のファイル）を、この表に寄せる差分案は tools_local\proposalsomaji_one_table_20261126\。
"""

BASE = None     # halfwidth の表（読み込んだ時に写す）


MS_IME_EXTRA = {
    # 小さい字
    'xya': 'ゃ', 'lya': 'ゃ', 'xyu': 'ゅ', 'lyu': 'ゅ', 'xyo': 'ょ', 'lyo': 'ょ',
    'xtu': 'っ', 'ltu': 'っ', 'xtsu': 'っ', 'ltsu': 'っ', 'xwa': 'ゎ', 'lwa': 'ゎ',
    'xka': 'ゕ', 'lka': 'ゕ', 'xke': 'ゖ', 'lke': 'ゖ', 'xyi': 'ぃ', 'lyi': 'ぃ', 'xye': 'ぇ', 'lye': 'ぇ',
    'xn': 'ん', "n'": 'ん',
    # ゔ
    'va': 'ゔぁ', 'vi': 'ゔぃ', 'vu': 'ゔ', 've': 'ゔぇ', 'vo': 'ゔぉ',
    'vya': 'ゔゃ', 'vyi': 'ゔぃ', 'vyu': 'ゔゅ', 'vye': 'ゔぇ', 'vyo': 'ゔょ',
    # や行・わ行
    'yi': 'い', 'ye': 'いぇ', 'wu': 'う', 'wyi': 'ゐ', 'wye': 'ゑ',
    'wha': 'うぁ', 'whi': 'うぃ', 'whu': 'う', 'whe': 'うぇ', 'who': 'うぉ',
    # か行・く
    'ca': 'か', 'ci': 'し', 'cu': 'く', 'ce': 'せ', 'co': 'こ',
    'qa': 'くぁ', 'qi': 'くぃ', 'qu': 'く', 'qe': 'くぇ', 'qo': 'くぉ',
    'kwa': 'くぁ', 'qwa': 'くぁ', 'qwi': 'くぃ', 'qwu': 'くぅ', 'qwe': 'くぇ', 'qwo': 'くぉ',
    'qya': 'くゃ', 'qyi': 'くぃ', 'qyu': 'くゅ', 'qye': 'くぇ', 'qyo': 'くょ',
    'kyi': 'きぃ', 'kye': 'きぇ', 'gyi': 'ぎぃ', 'gye': 'ぎぇ',
    'gwa': 'ぐぁ', 'gwi': 'ぐぃ', 'gwu': 'ぐぅ', 'gwe': 'ぐぇ', 'gwo': 'ぐぉ',
    # さ行・ざ行
    'syi': 'しぃ', 'zyi': 'じぃ', 'jyi': 'じぃ',
    'swa': 'すぁ', 'swi': 'すぃ', 'swu': 'すぅ', 'swe': 'すぇ', 'swo': 'すぉ',
    # た行・だ行
    'cya': 'ちゃ', 'cyi': 'ちぃ', 'cyu': 'ちゅ', 'cye': 'ちぇ', 'cyo': 'ちょ',
    'tyi': 'ちぃ', 'dyi': 'ぢぃ', 'dye': 'ぢぇ',
    'tsi': 'つぃ',
    'tha': 'てゃ', 'thu': 'てゅ', 'the': 'てぇ', 'tho': 'てょ',
    'dha': 'でゃ', 'dhe': 'でぇ', 'dho': 'でょ',
    'twa': 'とぁ', 'twi': 'とぃ', 'twu': 'とぅ', 'twe': 'とぇ', 'two': 'とぉ',
    'dwa': 'どぁ', 'dwi': 'どぃ', 'dwu': 'どぅ', 'dwe': 'どぇ', 'dwo': 'どぉ',
    # な行・は行・ま行・ら行・ば行・ぱ行
    'nyi': 'にぃ', 'nye': 'にぇ', 'hyi': 'ひぃ', 'hye': 'ひぇ', 'myi': 'みぃ', 'mye': 'みぇ',
    'ryi': 'りぃ', 'rye': 'りぇ', 'byi': 'びぃ', 'bye': 'びぇ', 'pyi': 'ぴぃ', 'pye': 'ぴぇ',
    'fya': 'ふゃ', 'fyi': 'ふぃ', 'fyu': 'ふゅ', 'fye': 'ふぇ', 'fyo': 'ふょ',
    'fwa': 'ふぁ', 'fwi': 'ふぃ', 'fwu': 'ふぅ', 'fwe': 'ふぇ', 'fwo': 'ふぉ',
    'hwa': 'ふぁ', 'hwi': 'ふぃ', 'hwe': 'ふぇ', 'hwo': 'ふぉ', 'hwyu': 'ふゅ',
}
_TABLE = None
_KEYS = None


def ms_table():
    global _TABLE, _KEYS
    if _TABLE is None:
        import halfwidth
        table = dict(halfwidth.ROMAJI_TO_KANA)
        table.update(MS_IME_EXTRA)
        _TABLE = table
        _KEYS = sorted(table, key=len, reverse=True)
    return _TABLE


def romaji_to_kana(text, table=None):
    """halfwidth.romaji_to_kana と同じ決まり（子音の重なりは っ・n の重なりは ん）で、標準の MS-IME の表を使う。
    戻り値も同じ (かな, かなにできた字数, 対象の字数)。
    2026-11-27: 表は今の型（romaji_ime の設定・profile_table）。nn の読み方も型ごと（NN_MODE）。CN_ROMAJI_IME_SETTING=0 で前の形
    （いつも Microsoft IME の表）"""
    if table is None:
        table = profile_table() if _ime_setting_on() else ms_table()
    keys = _keys_of(table)
    carry = getattr(table, 'nn', 'single') == 'carry'
    if not text:
        return '', 0, 0
    s = text.lower()
    out = []
    i = 0
    n = len(s)
    converted = target = 0
    while i < n:
        ch = s[i]
        if ch in ' \t\n':
            out.append(ch)
            i += 1
            continue
        target += 1
        if i + 1 < n and ch == s[i + 1] and ch.isalpha() and ch not in 'aiueon':
            out.append('っ')
            converted += 1
            i += 1
            continue
        if carry and s.startswith('nn', i) and i + 2 < n and s[i + 2] in 'aiueoy':
            out.append('ん')                    # nn の後の母音・y には n を1つ回す（konnichiha → こんにちは）
            converted += 1
            i += 1
            continue
        for key in keys:
            if s.startswith(key, i):
                out.append(table[key])
                converted += 1
                target += len(key) - 1
                i += len(key)
                break
        else:
            out.append(ch)
            i += 1
    return ''.join(out), converted, target



PUNCT = {',': '、', '.': '。', '/': '・', '-': 'ー', '[': '「', ']': '」'}
EDGE_MARKS = '、。・「」'

def romaji_char(key, shifted, layout=None):
    """打鍵の記録の字（JIS の刻印の名前）→ ローマ字入力で入る字。読みにできない字は None。"""
    layout = layout or 'qwerty_jis'
    if len(key) == 1 and key.isascii() and key.isalpha():
        return None if shifted else key.lower()
    if layout == 'qwerty_jis':
        if shifted:
            return "'" if key == '7' else None
        return PUNCT.get(key, key if key.isdigit() else None)
    if layout == 'qwerty_us':
        if shifted:
            return None
        if key == '^':                       # US の ' のキー（0xDE）
            return "'"
        return PUNCT.get(key, key if key.isdigit() else None)
    return None if shifted else (key if key.isdigit() else None)



_PREFIXES = {}


def _prefixes(table):
    got = _PREFIXES.get(id(table))
    if got is None:
        got = _PREFIXES[id(table)] = {k[:i] for k in table for i in range(1, len(k))}
    return got


def _feed(kana, buf, table):
    """IME と同じに、待っている字（buf）からかなにできる所をかなにする。(かな, 待つ字)。"""
    prefixes = _prefixes(table)
    carry = getattr(table, 'nn', 'single') == 'carry'
    while buf:
        if carry and buf == 'nn':
            return kana, buf                                  # 次の字を見てから（母音・y なら n を1つ回す）
        if carry and len(buf) >= 3 and buf[:2] == 'nn':
            # 母音・y の前なら n を1つ回す。ほかの字（n・'・子音）の前なら nn で ん（一度に読む romaji_to_kana と同じ）
            kana, buf = kana + 'ん', buf[1:] if buf[2] in 'aiueoy' else buf[2:]
            continue
        if buf in table and buf not in prefixes:
            return kana + table[buf], ''
        if buf in prefixes:
            return kana, buf                                  # まだ続きを待つ（k・ky・n など）
        if len(buf) >= 2 and buf[0] == buf[1] and buf[0].isalpha() and buf[0] not in 'aiueon':
            kana, buf = kana + 'っ', buf[1:]                  # 子音の重なり
            continue
        if buf[0] == 'n' and len(buf) > 1:
            kana, buf = kana + 'ん', buf[1:]                  # n の後に続かない字
            continue
        if buf in table:
            return kana + table[buf], ''
        kana, buf = kana + buf[0], buf[1:]                    # 読めない字（最後に None になる）
    return kana, buf


def _flush(kana, buf, table):
    """続きが来ないので、待っている字を決める（n は ん）。"""
    while buf:
        if buf in table:
            return kana + table[buf]
        kana, buf = _feed(kana, buf, table)
        if buf and buf in _prefixes(table) and buf not in table:
            return kana + buf                                 # 読めない（ky などのまま）
    return kana




def read_letters(letters, table=None):
    """英字の並びを IME と同じに読んだかな（読めない字はそのまま残る）。"""
    table = table or ms_table()
    kana, buf = _feed('', '', table)
    for ch in letters.lower():
        kana, buf = _feed(kana, buf + ch, table)
    return _flush(kana, buf, table)


def spellings(kana_unit, table=None):
    """かな（1字か、拗音の2字）になる綴りの一覧（短い順）。"""
    table = table or ms_table()
    return sorted((k for k, v in table.items() if v == kana_unit), key=lambda k: (len(k), k))


# --- IME ごとの読み方の型（2026-11-25 23:49Z うにさん「ほかのIMEも視野に入れます」・AI分析 11-25 版 #12・2-8 案 C の下ごしらえ） ---
# 既定は Microsoft IME の初期設定（うにさんの答えは変わらない）。選ぶのは隠しの値 CN_ROMAJI_PROFILE だけ（設定の画面はまだ無い）。
# 入れたのは、公開されている表で確かめられた違いだけ:
#   google: Google 日本語入力（Mozc の romanji-hiragana.tsv・2026-11-26 に読んだ）。xka・lka は ヵ、xke・lke は ヶ（片仮名の小書き）、
#           yi の行は無い（y だけが残る）。nn・n'・xn・xtu・ltu・ltsu・ye・wi・we・wu・vu・ca〜cu・子音の重なりは MS と同じ
#   atok:   ATOK は公開の表を確かめられなかったので、MS と同じ（違いが分かったら足す）
# IME でない入力（IME を通らない入力）の型は作らない（うにさん: 補正が安定してから）
PROFILE_OVERRIDES = {
    'ms_ime': {},
    'google': {'xka': 'ヵ', 'lka': 'ヵ', 'xke': 'ヶ', 'lke': 'ヶ', 'yi': None},
    'atok': {},
}
DEFAULT_PROFILE = 'ms_ime'
_PROFILE_TABLES = {}
# nn の読み方（2026-11-27 うにさん「nn を IME に合わせる設定を作るか → 作ります」・romaji_ime）:
#   'single': nn はいつも ん（konnichiha → こんいちは）。Microsoft IME の初期設定と Google 日本語入力（Mozc の表）
#   'carry':  nn の後に母音・y が来たら、n を1つ次の字へ回す（konnichiha → こんにちは）
# ATOK は公開の表を確かめられないので、今は Microsoft IME と同じ 'single'（違いが分かったらこの1行を変える）
NN_MODE = {'ms_ime': 'single', 'google': 'single', 'atok': 'single'}


class ProfileTable(dict):
    """型の表（中身は dict のまま）。nn の読み方を持つ。"""
    nn = 'single'


def _ime_setting_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROMAJI_IME_SETTING') != '0'


_KEYS_OF = {}


def _keys_of(table):
    got = _KEYS_OF.get(id(table))
    if got is None or got[0] is not table:
        got = _KEYS_OF[id(table)] = (table, sorted(table, key=len, reverse=True))
    return got[1]


def profile_name(environ=None):
    """今の型。CN_ROMAJI_PROFILE → 設定 romaji_ime（auto なら見分けた IME・分からなければ Microsoft IME）。"""
    import os
    environ = os.environ if environ is None else environ
    if _ime_setting_on(environ):
        try:
            import romaji_ime
            return romaji_ime.resolve(environ)
        except Exception:
            pass
    name = environ.get('CN_ROMAJI_PROFILE') or DEFAULT_PROFILE
    return name if name in PROFILE_OVERRIDES else DEFAULT_PROFILE


def profile_table(name=None):
    """その型の表（既定は CN_ROMAJI_PROFILE・無ければ Microsoft IME）。"""
    name = name or profile_name()
    got = _PROFILE_TABLES.get(name)
    if got is None:
        got = ProfileTable(ms_table())
        got.nn = NN_MODE.get(name, 'single')
        for key, value in PROFILE_OVERRIDES.get(name, {}).items():
            if value is None:
                got.pop(key, None)
            else:
                got[key] = value
        _PROFILE_TABLES[name] = got
    return got
