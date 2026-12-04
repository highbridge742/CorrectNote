# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
半角入力モードで打ってしまった文字列を、かなに戻す。

かな入力の人が日本語入力をオフのまま打つと、
キーに割り当てられたかなではなく半角文字がそのまま入る。
  「もじにゅうりょく」と打ったつもりが → 「md@i(4l)h」

このモジュールは、その半角文字列を
JISかな配列の対応に従ってかなに戻す。

戻したものが意味の通るかなになっていれば、
それは半角モードのまま打ってしまった誤りだと判断できる。
"""
import os

# ============================================================
# JISかな配列: 半角文字 -> かな
# ============================================================
# kana_layout.py の KANA_POSITIONS と同じ配列を、
# 半角文字側から引けるようにしたもの。
#
#  数字段: 1  2  3  4  5  6  7  8  9  0  -  ^  \
#          ぬ ふ あ う え お や ゆ よ わ ほ へ ろ
#  上段:   Q  W  E  R  T  Y  U  I  O  P  @  [
#          た て い す か ん な に ら せ ゛ ゜
#  中段:   A  S  D  F  G  H  J  K  L  ;  :  ]
#          ち と し は き く ま の り れ け む
#  下段:   Z  X  C  V  B  N  M  ,  .  /  _
#          つ さ そ ひ こ み も ね る め ろ

HALFWIDTH_TO_KANA = {
    # --- 数字段 ---
    '1': 'ぬ', '2': 'ふ', '3': 'あ', '4': 'う', '5': 'え',
    '6': 'お', '7': 'や', '8': 'ゆ', '9': 'よ', '0': 'わ',
    '-': 'ほ', '^': 'へ', '\\': 'ろ',
    # --- 上段 ---
    'q': 'た', 'w': 'て', 'e': 'い', 'r': 'す', 't': 'か',
    'y': 'ん', 'u': 'な', 'i': 'に', 'o': 'ら', 'p': 'せ',
    '@': '゛', '[': '゜',
    # --- 中段 ---
    'a': 'ち', 's': 'と', 'd': 'し', 'f': 'は', 'g': 'き',
    'h': 'く', 'j': 'ま', 'k': 'の', 'l': 'り', ';': 'れ',
    ':': 'け', ']': 'む',
    # --- 下段 ---
    'z': 'つ', 'x': 'さ', 'c': 'そ', 'v': 'ひ', 'b': 'こ',
    'n': 'み', 'm': 'も', ',': 'ね', '.': 'る', '/': 'め',
    '_': 'ろ',
}

# Shift を押しながら打ったときの対応（小書きかな・記号）。
# 半角では Shift + キー で別の文字が入る。
SHIFT_TO_KANA = {
    '#': 'ぁ', '$': 'ぅ', '%': 'ぇ', '&': 'ぉ',
    "'": 'ゃ', '(': 'ゅ', ')': 'ょ',
    'E': 'ぃ', 'Z': 'っ',
    '"': 'ふ',      # Shift+2
    '!': 'ぬ',      # Shift+1
    '=': 'ほ', '~': 'へ',
    '<': '、', '>': '。', '?': 'め',
    '*': 'や',      # Shift+7 相当（環境により異なる）
    '{': 'む', '}': 'ー',
    '|': 'ー',
    '+': 'れ',
}


def halfwidth_to_kana(text):
    """
    半角文字列を、JISかな配列の対応でかなに変換する。

    変換できない文字（かなに割り当てのない記号や全角文字）は
    そのまま残す。呼び出し側で「どれくらい変換できたか」を見て
    半角入力かどうかを判断する。

    戻り値: (変換後の文字列, 変換できた文字数, 対象だった文字数)
    """
    if not text:
        return '', 0, 0

    out = []
    converted = 0
    target = 0

    for ch in text:
        # 空白・改行はそのまま
        if ch in ' \t\n':
            out.append(ch)
            continue
        target += 1
        kana = SHIFT_TO_KANA.get(ch)
        if kana is None:
            kana = HALFWIDTH_TO_KANA.get(ch.lower() if ch.isalpha() else ch)
        if kana is None:
            out.append(ch)
            continue
        out.append(kana)
        converted += 1

    return ''.join(out), converted, target


# **同じ文字を出す2つのキー**（設計45・項目48-KB・2026-08-27）。
#
# 日本語キーボードには 0x5C（`\`）を出すキーが**2つ**ある——
# **ろ**（右 Shift の左）と **ー**（BackSpace の左・¥）。半角のまま
# 打つとどちらも同じ文字になるので、`\` は ろ とも ー とも読める。
# 表（`HALFWIDTH_TO_KANA`）は ろ を既定にしているが、それだけだと
# `rh\\.`（すくろーる＝**スクロール**）が すくろろる になって届かない
# （うにさんの正解メモ・実装方針5「ー系の穴と同根」）。
AMBIGUOUS_KEYS = {'\\': ('ろ', 'ー')}


def halfwidth_to_kana_variants(text, cap=8):
    """
    `\\` を **ー と読む側**の変換も並べる（既定の形＝全部 ろ は含まない）。

    `halfwidth_to_kana` は入力1文字につき出力1文字なので、
    位置がそのまま使える。曖昧なキーが多すぎる行（2^n > cap）は
    諦めて空を返す（そういう行は式・罫線の類）。
    """
    spots = [i for i, ch in enumerate(text) if ch in AMBIGUOUS_KEYS]
    if not spots or 2 ** len(spots) > cap:
        return []
    base, _, _ = halfwidth_to_kana(text)
    if len(base) != len(text):
        return []                   # 1文字→1かなの前提が崩れている
    out = []
    n = len(spots)
    for mask in range(1, 2 ** n):
        chars = list(base)
        for k in range(n):
            if (mask >> k) & 1:
                chars[spots[k]] = 'ー'
        out.append(''.join(chars))
    return out


def _hira_to_kata(s):
    return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c
                   for c in s)


def _in_katakana_table(word):
    """同梱のカタカナ語の表（seed_katakana・回数を見ない）に在るか。"""
    try:
        import seed_katakana
        return word in seed_katakana.KATAKANA_WORDS
    except Exception:
        return False


# 式・識別子で「語」と「語／数」を繋ぐ記号。
#
# **かな配列でよく打つキーは入れない。** かな入力の列に必ず現れる
# ので、入れると本物のかな打ちを巻き込む:
#
#     @ [ … 濁点・半濁点     ( ) ' … 小書きかな
#     ] : _ < > , … む・け・ろ・、。・ね
#
# 実際、`[` を入れたらうにさん提示の実例 `md[ki)4l)h` を
# 止めてしまった（`[` の両側が md と ki で、どちらも2文字だった）。
# 残したのは、式・識別子で「繋ぐ」働きをする4つだけ。
# `=` はかな配列に割り当てが無いので、いちばん安全。
_JOIN_SYMBOLS = set('=-./')


def keyboard_chord_ranges(text):
    """Known modifier/key relationships, independent of Japanese vocabulary."""
    import re
    pattern=(r'(?<![A-Za-z0-9_])'
        r'(?:(?:Ctrl|Control|Alt|Shift|Win|Cmd|Command|Option|Meta)[ ]*\+[ ]*)+'
        r'(?:F(?:[1-9]|1[0-9]|2[0-4])|Tab|Enter|Return|Esc|Escape|Space|Delete|Backspace|Home|End|PageUp|PageDown|Up|Down|Left|Right|[A-Za-z0-9])'
        r'(?![A-Za-z0-9_])')
    return tuple(m.span() for m in re.finditer(pattern,text,re.I))


def _is_keyboard_chord(text):
    # Wrapping punctuation does not alter the named key combination.
    return any(not (text[:a]+text[b:]).strip(' \t()[]{}<>「」『』【】.,:;!?*`\'"')
               for a,b in keyboard_chord_ranges(text))


_HEX_DIGITS = frozenset('0123456789abcdefABCDEF')


_GUID_RE = None


def _has_hex_identifier(text, min_len=12):
    """
    16進の ID の形を含むか（2026-10-15）。

    - 記号で区切られた英数字の1かたまりが12字以上で、0-9 と a-f だけ・
      数字も英字も2字以上（ハッシュ、ログの ID、GUID の末尾の12字）。
    - GUID の形（8-4-4-4-12 の16進）。
    かな入力で日本語を打つと、a〜f（ち こ そ し い は）と数字段
    （ぬ ふ あ う え お や ゆ よ わ）のキーだけが記号を挟まずに12打続く
    ことはまず無い（測った: 同梱の読み 266,950 件と、うにさんの材料の
    文 2,385 区切りをかなキーに戻して、10打以上でも当たり 0）。
    """
    import re
    global _GUID_RE
    if _GUID_RE is None:
        _GUID_RE = re.compile(r'[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-'
                              r'[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}')
    if _GUID_RE.search(text):
        return True
    for m in re.finditer(r'[0-9A-Za-z]+', text):
        run = m.group()
        if (len(run) >= min_len and all(ch in _HEX_DIGITS for ch in run)
                and sum(ch.isdigit() for ch in run) >= 2
                and sum(ch.isalpha() for ch in run) >= 2):
            return True
    return False


def _side_of_join(run):
    """
    記号の片側が「語」または「数」として立っているか。

    英字なら**2文字以上**を求める。かな入力では英字1つが
    かな1つなので、1文字だけの側は「語」ではなく打鍵1回。
    英字と数字が混じった並び（`4l` `4r`）も語ではない。
    """
    if not run:
        return False
    if run.isdigit():
        return True
    return run.isalpha() and len(run) >= 2


def _joins_word_and_value(text):
    """記号が「語」と「語／数」を繋いでいるか（＝式・識別子の形）。"""
    n = len(text)
    for i, ch in enumerate(text):
        if ch not in _JOIN_SYMBOLS:
            continue
        j = i - 1
        while j >= 0 and text[j].isascii() and text[j].isalnum():
            j -= 1
        left = text[j + 1:i]
        k = i + 1
        # `=` はかな配列に割り当てが無いので、**引用符を飛ばして**
        # 右側を見てよい（state='disabled' / mode="edit"）。
        # かな打ちの列に `=` が出ることはない。
        if ch == '=':
            while k < n and text[k] in '\'"':
                k += 1
        start = k
        while k < n and text[k].isascii() and text[k].isalnum():
            k += 1
        right = text[start:k]
        if _side_of_join(left) and _side_of_join(right):
            return True
    return False


def original_ascii_expression(line, start, end):
    """Prove the original run is an operand of written ASCII syntax.

    The candidate run is opaque: its JIS parentheses and dot keys must not
    be reinterpreted as source delimiters. Syntax must remain outside it.
    This does not declare a bare parenthesized typing fragment to be code.
    """
    import re
    if not 0 <= start < end <= len(line):return False
    def run_char(ch):
        return not ch.isspace() and (ch.isascii() or 0xFF01<=ord(ch)<=0xFF5E)
    if not all(run_char(ch) for ch in line[start:end]):return False
    lo,hi=start,end
    while lo and run_char(line[lo-1]):lo-=1
    while hi<len(line) and run_char(line[hi]):hi+=1
    field_lo,field_hi=0,len(line)
    for boundary in re.finditer(r'[\t\r\n⇒→。！？]',line):
        if boundary.end()<=lo:field_lo=boundary.end()
        elif boundary.start()>=hi:field_hi=boundary.start();break
        else:return False
    # Detached edge symbols do not erase the written ASCII syntax of a
    # field. Only the existing source separator proof can remove them;
    # internal symbols, names and attached marks remain in the skeleton.
    from morphology import detached_symbol_separators
    field=line[field_lo:field_hi]
    symbols=detached_symbol_separators(field);left,right=0,len(field)
    for a,b in symbols:
        if not field[left:a].strip():left=max(left,b)
        else:break
    for a,b in reversed(symbols):
        if not field[b:right].strip():right=min(right,a)
        else:break
    base=field_lo;field_lo+=left;field_hi=base+right
    if not field_lo<=lo<hi<=field_hi:return False
    before=zenkaku_to_hankaku(line[field_lo:lo])
    after=zenkaku_to_hankaku(line[hi:field_hi])
    outside=before+after
    if not outside.isascii() or not any(c in outside for c in '(.=<>!['):return False
    marker='_correctnote_operand_'
    while marker in outside:marker+='x'
    skeleton=(before+marker+after).strip()
    import ast
    try:tree=ast.parse(skeleton)
    except (SyntaxError,ValueError,RecursionError):return False
    def contains(node):
        return any(isinstance(x,ast.Name) and x.id==marker for x in ast.walk(node))
    def external_name(node):
        return any(isinstance(x,ast.Name) and x.id!=marker for x in ast.walk(node))
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and external_name(node.func):
            if any(contains(x) for x in node.args):return True
        if isinstance(node,ast.Attribute) and node.attr==marker and external_name(node.value):return True
        if isinstance(node,ast.Subscript) and external_name(node.value) and contains(node.slice):return True
        if isinstance(node,(ast.Assign,ast.AnnAssign,ast.AugAssign)) and contains(node):
            # Either a surviving source identifier or an explicit numeric
            # value supplies the other side of a written assignment.
            if external_name(node) or any(isinstance(x,ast.Constant) and
                    isinstance(x.value,(int,float,complex)) for x in ast.walk(node)):return True
        if isinstance(node,ast.Compare) and contains(node) and external_name(node):return True
    return False


def looks_like_halfwidth_input(text, min_len=4):
    """
    この文字列は「半角モードのまま打ってしまったかな」に見えるか。

    ここでは形だけを見る（長さ・文字種）。
    「変換できるかどうか」では判断できない点に注意。
    ラテン文字はどんな並びでもかなに変換できてしまうため、
    「Python」も「hello」も変換自体は成功してしまう。

    本当に半角入力の誤りかどうかは、
    変換した結果が意味の通る語になっているかで決まる。
    その判定は語彙を参照する必要があるので correct_halfwidth() で行う。
    """
    if not text or len(text) < min_len:
        return False
    if _is_keyboard_chord(text):
        return False

    # 48-VR: 記号を添えた既知の英単語も、意図した英字列。
    # 数字や別の英字の途中から切り出さず、同梱の英語辞書を共有する。
    # 半角補正の最小長と同じ4字以上で見る（短い打鍵断片とは分ける）。
    import re
    # 数値＋単位と、括弧内の別単位での表記は完成した数量表現。
    # 数字の比率では、後ろの数量をかなキーと誤認するので構造で見る。
    # 全体一致に限り、4du4 のような数字・英字の混在打鍵は除外しない。
    _number = r'[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)'
    _quantity = _number + r'\s*[A-Za-zµμ%°]+'
    if re.fullmatch(_quantity + r'(?:\s*\(\s*' + _quantity + r'\s*\))?',
                    normalize_zenkaku_input(text).strip()):
        return False
    if any(_is_dictionary_english(m.group()) for m in re.finditer(
            r'(?<![A-Za-z0-9])[A-Za-z]{4,}(?![A-Za-z0-9])', text)):
        return False
    # 2026-10-15: 英字の名前・ID の形（実機で、貼り付けた英文の中の
    # 利用者名と ID がかなに化けた）。どちらも意味の判定より先に形で止める
    # （IME が手元にあると、かなに戻した列が漢字に化けて読めてしまうため）。
    #  - 英字の名前の中の英単語（x7controls の controls）。上の判定は数字を
    #    境に数えない（数字段もかなキーなので）。ここは同梱の英語辞書
    #    （6字以上だけ）に丸ごと載る英字の並びに限って、数字を境に認める。
    #  - 16進の ID（ハッシュ・GUID）。`_has_hex_identifier` を見よ。
    if any(_is_dictionary_english(m.group()) for m in re.finditer(
            r'(?<![A-Za-z])[A-Za-z]{6,}(?![A-Za-z])', text)):
        return False
    # 2026-10-18: 数字や _ と隣り合う4〜5字の英単語（batch196_a/b・stage195・test_01）。上の2つは数字を境に
    # 数えない（4字以上）か 6字以上の名簿に限るので、こういう名前はかなに戻って本人の短い語で読めてしまった
    # （batch196_a/b→コチ加速ぬよおろちめこ）。同梱の英語辞書（en_pos: 短い語も載る）に載る語そのものに限って、
    # 数字・_ を境に認める。かな配列の打鍵が偶然4〜5字の英単語を成し、しかも数字と隣り合うことはまず無い
    # （JIS かなでは数字の段もかなキー）
    if any(_is_bundled_english(m.group()) for m in re.finditer(
            r'(?<![A-Za-z])(?:(?<=[0-9_])[A-Za-z]{4,5}|[A-Za-z]{4,5}(?=[0-9_]))(?![A-Za-z])', text)):
        return False
    if _has_hex_identifier(text):
        return False

    # 日本語を含む場合は、半角モードの打ち間違いではなく
    # 意図した半角混じりの文章とみなす
    for ch in text:
        if '\u3041' <= ch <= '\u30f6' or '\u4e00' <= ch <= '\u9fff':
            return False

    # 大文字が混じる場合は意図した英単語の可能性がある。
    # ただし、かな入力では小書きかな（っ ゃ ゅ ょ）を打つのに
    # Shift を使うため、その分の大文字は正当なものとして数えない。
    # 「くりっくでもどす」を打つと Z（＝っ）が何度も現れる。
    SHIFT_KANA_KEYS = set('ZEAIUO')
    upper_others = sum(1 for ch in text
                       if ch.isupper() and ch not in SHIFT_KANA_KEYS)
    if upper_others >= 2:
        return False

    # 「大文字1字＋小文字2字以上」の並びを含むのは、意図して打った
    # 英単語（Shift, Ctrl, Python 等）。大文字が1つしか無いため
    # 上の条件では止まらず、「Shift+=」がかなに化けて
    # 「特にはかれほ」になる誤爆が実機で起きた。
    # 先頭だけを見ると「(Shift」のように記号を伴った途端に
    # 見逃す（実機で発生）ので、文字列のどこにあっても止める。
    # かな入力の小書き（Shift+キー）で大文字が入る場合、直後も
    # Shift由来の大文字か記号になるのが普通で、小文字が2つ
    # 続くことはまず無い。
    # 小書きかな用の Shift キー（Z E A I U O）は例外
    # （「くりっく」の っ は Z として入るため）。
    for i in range(len(text) - 2):
        if (text[i].isupper() and text[i] not in SHIFT_KANA_KEYS
                and text[i + 1].islower() and text[i + 2].islower()):
            return False

    # コードの断片は変換しない。
    # 技術メモには `_looks_like_valid_japanese` や
    # `kana_layout.nearby_candidates()` のような識別子が現れる。
    # 語彙が育つと makes_sense_as_japanese が「かなに戻すと
    # 説明できてしまう」ようになり（何にでも一致する短い語が
    # 増えるため。学び12と同根）、識別子が丸ごとかなに化ける
    # 誤爆が実機で起きた。意味の判定に頼る前に、形で止める:
    #   - バッククォートを含む（Markdown のコード引用）
    #   - 英字が「_」「.」で繋がれている（snake_case / メソッド呼び出し）。
    #     ただし「@」（かな入力の濁点キー）を含む場合は除く。
    #     かなを半角のまま打った列には濁点の @ がほぼ必ず混ざる一方、
    #     コードの識別子に @ が入ることはまず無いので、これで
    #     「hd(4r.bsw@」（かな打ち）と「kana_layout.nearby」（コード）
    #     を見分けられる。
    if '`' in text:
        return False
    # 引用符で始まって英字が続くのは文字列リテラル（'corrected' 等）。
    # かな入力で「ゃ」（'）を語頭に打つことは無いので安全に断れる。
    if len(text) >= 2 and text[0] in '\'"' and text[1].isalpha():
        return False
    if '@' not in text:
        for i in range(1, len(text) - 1):
            if text[i] in '_.' and text[i - 1].isalpha() \
                    and text[i + 1].isalpha():
                return False

    # **記号が「語」と「語または数」を繋いでいるなら、式・識別子**
    # （うにさんの指定・2026-08-11・項目48-AQ）。
    #
    # うにさんの筋道:「**数字の意図は見る必要があります。
    # 後ろが単位の文字なのか、あとは計算式になっているか**、
    # そういうところから」。
    #
    # 実機の材料で壊していたのは、まさにこの形だった:
    #
    #     width=1 / state='disabled' / &sort=releasedate   ← 代入
    #     0-indexed / 1-indexed / sex-related              ← 数や語を繋ぐ
    #     width/height / there/three                       ← 並列
    #     9.py                                             ← 数＋拡張子
    #
    # **かな打ちの列と分けられるのは、両側の「長さ」で見るから。**
    # かな入力では英字1つがかな1つになるので、記号のまわりに
    # 「2文字以上の英字の並び」と「数字だけの並び」が揃うことは
    # まれ。うにさん提示の実例はすべて片側が1文字か混じりになる:
    #
    #     md@i(4l)h    ( の左は i（1文字）
    #     i(4l)hoy     ) の左は 4l（英字と数字の混じり）
    #     hd(4r.bsw@   . の左は 4r（混じり）
    #     c4w@r,       , の左は r（1文字）
    #
    # `@` は濁点キーなので、この判定からは外す（かな打ちに
    # ほぼ必ず出るため。既存の `_.` の判定と同じ考え）。
    if _joins_word_and_value(text):
        return False

    # 記号がまったく無い英小文字だけの並びは、英単語とみなす
    # （検証レポート 2-F・2-G。after → ち破壊す、ctypes → そかん生徒、
    #  before → 濃いはら、response → すいとせらみとい）。
    #
    # かな配列で日本語を打つと、濁点「@」半濁点「[」小書き「( ) '」
    # 長音「\」句読点「< >」などの記号キーが**ほぼ必ず**混ざる。
    # うにさんが挙げた半角入力の実例は12例すべてに記号がある
    # （md@i(4l)h / qyb@kzut@l / ^ytyx;ue / c4w@r, / bkzg@f /
    #   i(4l)hoy / fythkjji(4l)h / hd(4r.bsw@ / md[ki)4l)h /
    #   cmcmbk:\rf / b@^ytyg)94w@gjr / up@uo<5eqyb@t@b@^ytyx;wm）。
    #
    # 意味の判定（makes_sense_as_japanese）には頼れない。
    # `before` は「こいはらすい」で説明が100%付いてしまう一方、
    # 直したい `md[ki)4l)h` は67%しかない。**割合では分けられない。**
    #
    # 前後の記号（Markdown の ** や引用符・読点）は剥がしてから見る。
    # 「**after」「**（response,」のような形で紛れ込むため。
    # ローマ字のべた打ち（mojinyuuryoku 等）はここで断っても、
    # この後の correct_romaji が受け持つので取りこぼしにならない。
    # `\` は剥がさない（設計45・項目48-KB）——ろ／ー のかなキーそのもの
    # なので、句読点ではない。剥がすと `rh\\.` の芯が `rh` になり、
    # 「小文字の英字だけ」としてここで弾かれていた。
    _core = text.strip('*"\'`,.:;!?()[]{}<>~=+|/-—…　（）「」『』【】')
    if _core and _core.isascii() and _core.isalpha() and _core.islower():
        return False

    # 小文字の英字だけでできた文字列（ctypes, hover 等）も変換しない。
    # かなを半角のまま打つと、母音（あうえお＝数字段）や濁点（@）
    # などの記号・数字がほぼ必ず混ざるため、英字だけの並びが
    # かな入力の誤りであることはまず無い。ローマ字のべた打ち
    # （tanjonoturagari）は correct_romaji 側が引き受けるので、
    # ここで断っても取りこぼしにはならない。
    if text.isalpha():
        return False

    # 英文の断片（response, / bytes). / innuendo; / sex-related）。
    # 前後の句読点・括弧を剥がした中身が英字（とハイフン）だけなら、
    # 意図した英語とみなす。かなを半角のまま打った列には、母音の
    # 数字や濁点の @ などがほぼ必ず**中に**混ざるため、
    # 「英字だけ＋末尾の句読点」がかな入力の誤りであることはまず無い
    # （実機で英文のメモが丸ごとかなに化けた: response,→す意図せらみ
    # トイ根 等）。
    core_en = text.strip('.,;:!?()[]"\'')
    if core_en and all(ch.isalpha() or ch == '-' for ch in core_en):
        return False

    _, n_conv, n_target = halfwidth_to_kana(text)
    if n_target == 0:
        return False

    # 数式・記号の並び（「/*-0.3」「1+2*3」など）は、
    # かなを半角のまま打った誤りではなく、意図して打った式である。
    # かな配列では数字キーにもかなが割り当たっているため
    # （0→わ、3→あ、-→ほ、.→る）、そのまま変換をかけると
    # 意味の無いかな列に化けてしまう
    # （実機で「/*-0.3」が「/*+03」になると報告された）。
    #
    # 数字と演算記号だけでできている文字列は、日本語の入力ミス
    # ではあり得ないので、はっきり対象から外す。
    if all(ch.isdigit() or ch in '+-*/=.,()%^ ' for ch in text):
        return False

    # ほぼ全ての文字がかなキーに対応していること
    return (n_conv / n_target) >= 0.9


# かな配列で日本語を打つときに使う記号キー。
# 濁点・半濁点・小書きかな・長音などがここに含まれるため、
# 日本語を半角で打つとこれらがほぼ必ず混じる。
SYMBOL_KEYS = set('@[]:;,./\\^-()#$%&\'"!<>?_{}|+=*~')


def _digits_after_letters(text, n_letters):
    """
    **数字が、英字より後ろにも現れるか**（項目48-CN）。

    上の「数字のほうが英字より多いか同じなら数値とみなす」は、
    「かなの大半は英字キーから出る」という前提だった。ところが
    **あ行の多い短い語では崩れる**——数字段から出るかなは
    `ぬふあうえおやゆよわ` の10個で、これが半分を占める語がある:

        うしなう → 4du4   数字2・英字2  （止まっていた）
        やくわり → 7h0l   数字2・英字2
        あしおと → 3d6s   数字2・英字2

    数値・単位・版数と分けるのは**数字の並び方**。
    `2.5kg` `35mm` `12.5cm` `1.5L` `48-B.` `v1.1.0` は
    **数字が先にまとまって、そのあと英字**が来る。かな打ちの列は
    **英字のあとにも数字が出る**。

    英字が1つしか無いものは数値側に寄せる（`v1.1.0` `v2`）。

    実測: 数値・版数・項目番号の材料19例で**緩むものは0件**、
    うにさん提示の半角入力の実例10件も**そのまま通る**。
    うにさんの語400語のうち **25語**がこれで通るようになった。
    """
    if n_letters < 2:
        return False
    seen_letter = False
    for ch in text:
        if ch.isascii() and ch.isalpha():
            seen_letter = True
        elif ch.isdigit() and seen_letter:
            return True
    return False


def correct_halfwidth(text, store, find_readings, max_dist=1.6, judge=None,
                      native_context_accept=None):
    """
    半角モードのまま打ってしまった文字列を、かなに戻して補正する。

    変換しただけでは「Python」のような意図した英単語まで
    かなに変えてしまうので、変換後の文字列が
    語彙にある語として意味を成すことを確認してから採用する。

    戻り値: 補正後のかな文字列。半角入力でないと判断したら None。
    """
    if not looks_like_halfwidth_input(text):
        return None

    # 数字と数の区切り記号だけの並びは、数値・電話番号・版数
    # （03-6230-9666・3.0・12/25）。かな配列でも打ててしまう形
    # （0=わ・.=る 等）だが、数字だけの並びが「半角のまま打った
    # 日本語」であることはまず無い。方針「数字・記号・英字を含む
    # 範囲は触らない」の数字版の関門（実機で電話番号が
    # 「けわあほオフ…」に化けた・2026-08-09）。
    if all(ch in '0123456789.,-:/()%+ ' for ch in text):
        return None

    # Exact alternate source-key readings precede the digit/letter heuristic.
    # Shape, quantities, identifiers and numeric-only guards already passed.
    # --- 同じ文字を出す2つのキー（設計45・項目48-KB）---
    # `\` は ろ／ー のどちらのキーでもある。既定（全部 ろ）で読めない
    # とき、ー と読んだ形が**同梱のカタカナ語の表にただ1つ**当たるなら、
    # それを採る（`rh\\.` → すくろーる → **スクロール**）。
    # 証拠は回数を見ない閉じた表——初期語彙の実績（スクロールは1）に
    # 頼らないので、初期状態でも立つ。2つ以上当たるなら決めない
    # （異様判定の立っていない場面の門は「ただ1つのときだけ採る」）。
    if '\\' in text:
        hits = []
        for v in halfwidth_to_kana_variants(text):
            try:
                from morphology import normalize_marks as _nm
                v = _nm(v)
            except Exception:
                pass
            kat = _hira_to_kata(v)
            if _in_katakana_table(kat) and kat not in hits:
                hits.append(kat)
        if len(hits) == 1:
            return hits[0]

    # 上の関門は英字が1〜2文字混ざるだけで破れる（検証レポート 2-E）。
    #   2.5kg → 震えのき / 12.5cm → ぬ震えそも / 1.5L → ぬるり
    #   35mm  → あ獲物   / v1.1.0 → ややひぬるぬるわやや
    #   48-B. → うゆ誇る
    # 単位・版数・項目番号は「数字＋短い英字」の形なので、英字を
    # 数えるだけでは足りない。**数字のほうが英字より多いか同じ**なら
    # 数値とみなす。
    #
    # なぜこれで分けられるか: かな配列で日本語を打つと、かなの大半は
    # 英字キーから出る（数字段から出るのは ぬふあうえおやゆよわ の
    # 10個だけ）。だから「半角のまま打った日本語」は必ず英字が優勢に
    # なる。うにさん提示の実例も md@i(4l)h（数字1・英字5）、
    # c4w@r,（数字1・英字4）、i(4l)hoy（数字1・英字6）と、
    # すべて英字が数字を大きく上回る。
    _digits = sum(ch.isdigit() for ch in text)
    _letters = sum(ch.isascii() and ch.isalpha() for ch in text)
    if (_digits and _digits >= _letters
            and not _digits_after_letters(text, _letters)):
        return None

    kana, _, _ = halfwidth_to_kana(text)
    try:
        from morphology import normalize_marks
        kana = normalize_marks(kana)
    except Exception:
        pass

    if not kana:
        return None

    # --- 採用の判断 ---
    # かな配列で日本語を打つと、濁点「@」小書き「(」長音「\\」など
    # 記号キーがほぼ必ず混じる。これは「日本語を半角で打った」ことを
    # 示す手がかりになる。
    #
    # ただし記号の有無だけでは判断できない。
    # コードやURL（foo.bar()、http://... など）も記号を多く含むためで、
    # これらをかなに変換してしまうと大きな害になる。
    #
    # そこで記号は補助的な材料とし、
    # 「かなに戻したものが日本語として読めるか」を主な根拠にする。
    # 記号が混じっている場合は、日本語である可能性が高い分、
    # やや緩めのしきい値で判定する。
    has_symbol = any(ch in SYMBOL_KEYS for ch in text)
    min_ratio = 0.4 if has_symbol else 0.6

    # dict_words: 戻したかなをそのまま（直さずに）読む所だけ、語彙に無い身近な語も使う（直しを伴う下の道では使わない）
    if makes_sense_as_japanese(kana, store, min_ratio=min_ratio, dict_words=True):
        # 半角モードでは日本語入力（IME）を一度も経由していないため、
        # 「ひらがなのまま入力した」という意図を読み取れない。
        # そこで語彙にある表記が分かる範囲で漢字・カタカナに変換する
        # （もじにゅうりょく → 文字入力）。
        return kana_to_kanji_where_possible(kana, store, judge=judge)

    # An exact JIS restoration may form a native clause even when its
    # content words are not seed phrases. Require the unchanged full field
    # and the common gate before admitting such a new restoration.
    if native_context_accept is not None and _complete_restored_reading(kana, store):
        accepted=_native_accept(kana, store, judge, native_context_accept)
        if accepted is not None:return accepted

    # --- 訂正を伴う場合 ---
    # 半角モードでも隣のキーを押し間違えるので、
    # かなに戻した後の誤字も直せるようにする
    # （md[ki)4l)h → もじのにょうりょく → もじにゅうりょく）。
    # ただし英単語が偶然かなの語に化ける危険があるため、
    # 訂正後も「日本語として意味が通る」ことを必ず確かめる。
    #
    # 4〜5文字の短い語（「ふれろむ」→「ふれーむ」等、外来語の
    # 長音キーを別の半角記号として解釈する場合など）は、6文字未満だと
    # 一律に対象外にしていたため訂正の機会が無かった
    # （実機で「半角入力の再変換候補にカタカナの補正が入らない。
    #   2;\\] ⇒ フレーム」と報告された）。
    # 短い語では誤爆のリスクが上がる分、訂正数を1箇所までに絞り、
    # 一致の質もより厳しく見ることでバランスを取る。
    if len(kana) < 4:
        return None
    short = len(kana) < 6
    max_e = 1 if short else 3
    found = find_readings(kana, store, max_dist=max_dist, max_edits=max_e)
    for cand_reading, cost, edits in found:
        # 訂正が多すぎるものは、たまたま似た語に届いただけなので除く
        if edits > 0 and cost / edits > 1.35:
            continue
        if short and edits > 1:
            continue
        # 長さが大きく変わるものも、別の語に化けている可能性が高い
        if abs(len(cand_reading) - len(kana)) > 1:
            continue
        if makes_sense_as_japanese(cand_reading, store):
            return kana_to_kanji_where_possible(cand_reading, store,
                                                judge=judge)

    return None


# ============================================================
# ローマ字入力への対応
# ============================================================
# ローマ字入力の人が半角モードのまま打つと、
# ローマ字がそのまま残る（「mojinonyuuryoku」など）。
# これをかなに直して補正できるようにする。

# ローマ字 -> かな。長いものから照合する必要があるため、
# 変換時に長さ順で試す。
ROMAJI_TO_KANA = {
    # --- 3文字（拗音） ---
    'kya': 'きゃ', 'kyu': 'きゅ', 'kyo': 'きょ',
    'sha': 'しゃ', 'shu': 'しゅ', 'sho': 'しょ',
    'sya': 'しゃ', 'syu': 'しゅ', 'syo': 'しょ',
    'cha': 'ちゃ', 'chu': 'ちゅ', 'cho': 'ちょ',
    'tya': 'ちゃ', 'tyu': 'ちゅ', 'tyo': 'ちょ',
    'nya': 'にゃ', 'nyu': 'にゅ', 'nyo': 'にょ',
    'hya': 'ひゃ', 'hyu': 'ひゅ', 'hyo': 'ひょ',
    'mya': 'みゃ', 'myu': 'みゅ', 'myo': 'みょ',
    'rya': 'りゃ', 'ryu': 'りゅ', 'ryo': 'りょ',
    'gya': 'ぎゃ', 'gyu': 'ぎゅ', 'gyo': 'ぎょ',
    'jya': 'じゃ', 'jyu': 'じゅ', 'jyo': 'じょ',
    'zya': 'じゃ', 'zyu': 'じゅ', 'zyo': 'じょ',
    'bya': 'びゃ', 'byu': 'びゅ', 'byo': 'びょ',
    'pya': 'ぴゃ', 'pyu': 'ぴゅ', 'pyo': 'ぴょ',
    'dya': 'ぢゃ', 'dyu': 'ぢゅ', 'dyo': 'ぢょ',
    'tsu': 'つ', 'chi': 'ち', 'shi': 'し',
    # --- **ヘボン式／IME の既定の綴りが抜けていた**（項目48-CM）---
    #
    # `jya` `zyu` は入っていたのに、**`ja` `ju` `jo` が無かった**。
    # これは MS-IME・Google 日本語入力の**既定**であり、
    # ヘボン式でもこちらが標準。同じく `fa` `fi` `fe` `fo`
    # （ファイル・フォルダ）、`che`（チェック）、`thi`（ティ）も
    # 無かった。
    #
    # 効き（実測）: うにさんの語彙 15,493語のうち **1,167語（7.5%）**
    # がこの綴りを必要とする。しかも**いちばんよく使う語**が並ぶ:
    #
    #     フォント1192回 ／ 順番1175回 ／ 通常1171回 ／ 重視1170回
    #     チェック1163回 ／ フォーカス1142回 ／ ディスプレイ1124回
    #     ファイル902回 ／ 情報855回 ／ 大丈夫592回
    #
    # つまり「日本語入力をオフのままローマ字で打った」とき、
    # **もっともよく使う語ほど戻せなかった**。
    #
    # `ca` `ci` `cu` `ce` `co` `qu` は**入れない**。英語の綴りと
    # ぶつかりやすく（code・care・cut）、得より害が大きい。
    'ja': 'じゃ', 'ju': 'じゅ', 'jo': 'じょ', 'je': 'じぇ',
    'jye': 'じぇ', 'zye': 'じぇ',
    'fa': 'ふぁ', 'fi': 'ふぃ', 'fe': 'ふぇ', 'fo': 'ふぉ',
    'che': 'ちぇ', 'tye': 'ちぇ',
    'she': 'しぇ', 'sye': 'しぇ',
    'thi': 'てぃ', 'dhi': 'でぃ', 'dhu': 'でゅ',
    'wi': 'うぃ', 'we': 'うぇ',
    'tsa': 'つぁ', 'tse': 'つぇ', 'tso': 'つぉ',
    'vu': 'ゔ',     # 平仮名（2026-11-26 案・romaji_table と同じ）
    # 小さい字・n'・xn（標準の Microsoft IME の表・romaji_table と同じ。ca・qu などの英語とぶつかる綴りは足さない）
    'xtu': 'っ', 'ltu': 'っ', 'xtsu': 'っ', 'ltsu': 'っ',
    'xya': 'ゃ', 'lya': 'ゃ', 'xyu': 'ゅ', 'lyu': 'ゅ', 'xyo': 'ょ', 'lyo': 'ょ', 'xwa': 'ゎ', 'lwa': 'ゎ',
    'xka': 'ゕ', 'lka': 'ゕ', 'xke': 'ゖ', 'lke': 'ゖ', "n'": 'ん', 'xn': 'ん',
    'va': 'ゔぁ', 'vi': 'ゔぃ', 've': 'ゔぇ', 'vo': 'ゔぉ', 'ye': 'いぇ',
    # --- 2文字 ---
    'ka': 'か', 'ki': 'き', 'ku': 'く', 'ke': 'け', 'ko': 'こ',
    'sa': 'さ', 'si': 'し', 'su': 'す', 'se': 'せ', 'so': 'そ',
    'ta': 'た', 'ti': 'ち', 'tu': 'つ', 'te': 'て', 'to': 'と',
    'na': 'な', 'ni': 'に', 'nu': 'ぬ', 'ne': 'ね', 'no': 'の',
    'ha': 'は', 'hi': 'ひ', 'hu': 'ふ', 'fu': 'ふ', 'he': 'へ', 'ho': 'ほ',
    'ma': 'ま', 'mi': 'み', 'mu': 'む', 'me': 'め', 'mo': 'も',
    'ya': 'や', 'yu': 'ゆ', 'yo': 'よ',
    'ra': 'ら', 'ri': 'り', 'ru': 'る', 're': 'れ', 'ro': 'ろ',
    'wa': 'わ', 'wo': 'を', 'nn': 'ん',
    'ga': 'が', 'gi': 'ぎ', 'gu': 'ぐ', 'ge': 'げ', 'go': 'ご',
    'za': 'ざ', 'zi': 'じ', 'ji': 'じ', 'zu': 'ず', 'ze': 'ぜ', 'zo': 'ぞ',
    'da': 'だ', 'di': 'ぢ', 'du': 'づ', 'de': 'で', 'do': 'ど',
    'ba': 'ば', 'bi': 'び', 'bu': 'ぶ', 'be': 'べ', 'bo': 'ぼ',
    'pa': 'ぱ', 'pi': 'ぴ', 'pu': 'ぷ', 'pe': 'ぺ', 'po': 'ぽ',
    'la': 'ぁ', 'li': 'ぃ', 'lu': 'ぅ', 'le': 'ぇ', 'lo': 'ぉ',
    'xa': 'ぁ', 'xi': 'ぃ', 'xu': 'ぅ', 'xe': 'ぇ', 'xo': 'ぉ',
    # --- 1文字（母音・ん） ---
    'a': 'あ', 'i': 'い', 'u': 'う', 'e': 'え', 'o': 'お',
    'n': 'ん', '-': 'ー',
}

_ROMAJI_KEYS = sorted(ROMAJI_TO_KANA, key=len, reverse=True)


def romaji_to_kana(text):
    """
    ローマ字をかなに変換する。

    「っ」（促音）は子音の重なりで表されるので、
    同じ子音が続いたら「っ」に置き換える。
      「gakkou」→「がっこう」

    戻り値: (変換後の文字列, 変換できた文字数, 対象だった文字数)
    """
    if not text:
        return '', 0, 0

    s = text.lower()
    out = []
    i = 0
    n = len(s)
    converted = 0
    target = 0
    # 2026-11-27: ローマ字の読み方の型（romaji_ime の設定）が nn の後の母音・y に n を1つ回す型なら、そのとおりに読む
    # （romaji_table.NN_MODE・今はどの型も 'single' なので答えは変わらない）
    try:
        import romaji_table as _rt
        _carry = getattr(_rt.profile_table(), 'nn', 'single') == 'carry'
    except Exception:
        _carry = False

    while i < n:
        ch = s[i]
        if ch in ' \t\n':
            out.append(ch)
            i += 1
            continue
        target += 1

        # 促音: 同じ子音が2つ続く（ただし n は「ん」なので除く）
        if (i + 1 < n and ch == s[i + 1] and ch.isalpha()
                and ch not in 'aiueon'):
            out.append('っ')
            converted += 1
            i += 1
            continue

        if _carry and s.startswith('nn', i) and i + 2 < n and s[i + 2] in 'aiueoy':
            out.append('ん')
            converted += 1
            i += 1
            continue

        # 長いローマ字から順に照合する
        matched = False
        for key in _ROMAJI_KEYS:
            if s.startswith(key, i):
                out.append(ROMAJI_TO_KANA[key])
                converted += 1
                # 2文字目以降も「対象だった文字」として数える
                target += len(key) - 1
                i += len(key)
                matched = True
                break
        if matched:
            continue

        out.append(ch)
        i += 1

    return ''.join(out), converted, target


def _is_bundled_english(text):
    """その並びは同梱の英語辞書（en_pos・短い語も載る）に載る語そのものか。数字と隣り合う英字の名前の判定に使う。"""
    try:
        import en_pos
        return bool(text) and text.isalpha() and bool(en_pos.codes_for(text))
    except Exception:
        return False


def _is_dictionary_english(text):
    """
    ★★ **その並びは、英語の辞書に載っている語そのものか**（項目48-TX）。

    載っているなら、**打ち間違いではなく、そう書いたもの**。
    ①（異様か）が立っていないので、その先へ進めない
    （`corrector._chunk_is_intact` と同じ考え方・48-KI）。

    ★ **掛けてあるのは `correct_romaji` の中だけ**（検品で指摘・
    2026-09-07）。かな配列として読む道（`correct_halfwidth`）には
    掛けていない——**そちらは英単語 236,938 語を全部当てて 0件**
    だったため（`tools_local/probe_english_romaji.py` の兄弟の測り）。
    かな配列は英字の並びをかなに置き換えるので、英単語がたまたま
    日本語として意味を成すことがまず無い。

    出どころは `loanword._english_seed_all()`——**既に在る名簿**
    （SCOWL size 60・米英の両方・6文字以上）。これは元から
    「**触らない語の一覧**」として置かれているもので、
    新しい判定も新しい表も作らない（48-GN・48-RG）。

    なぜ要るか（実測・うにさんの語彙で `_english_seed_all` を全部当てた）:

        ローマ字として読み直されて化ける英単語  **278語**
          attention → あっ天地オン ／ challenge → 直感 ／
          automation → アウトライン ／ emission → エミッション ／
          detention → で天地オン ／ amazon → アマゾン …

    `Amazon`（頭が大文字）は 2026-08-09 に止めてあるが、
    **小文字で書く語**はここを素通りしていた。

    ★ 代わりに失うもの: 英語に入った日本語（`daikon`・`banzai`・
      `chanson`）を、かな入力モードを忘れて打った回。**戻せなくなる**。
      それでも**壊さない ＞ 直る**——`attention` が壊れるのは
      「打った文字が消える」側で、`daikon` が直らないのは
      「打った文字がそのまま残る」側。
    """
    if not text:
        return False
    try:
        import loanword as _lw
        return text.lower() in _lw._english_seed_all()
    except Exception:
        return False       # 名簿が無ければ意見なし（今までどおり）


def _complete_restored_reading(kana, store):
    """Require full unchanged reading evidence, including native grammar."""
    if makes_sense_as_japanese(kana, store, min_ratio=1.0):return True
    from reading_segments import completed_native_reading,native_nominal_phrase_faces
    return bool(native_nominal_phrase_faces(kana) or completed_native_reading(kana))


_complete_romaji_reading = _complete_restored_reading


def correct_romaji(text, store, find_readings, max_dist=1.6, min_len=4,
                   judge=None, native_context_accept=None, source_keys_text=None):
    """
    ローマ字のまま打ってしまった文字列を、かなに戻して補正する。

    半角かな入力の場合と同じく、変換しただけでは
    英単語まで変換してしまうので、
    変換結果が語彙にある語として意味を成すことを確認してから採用する。

    戻り値: 補正後のかな文字列。ローマ字入力でないと判断したら None。
    """
    if not text or len(text) < min_len:
        return None
    # 日本語を含むなら、意図した半角混じりの文章
    for ch in text:
        if '\u3041' <= ch <= '\u30f6' or '\u4e00' <= ch <= '\u9fff':
            return None
    # 大文字が多いものは意図した英単語・略語
    if sum(1 for ch in text if ch.isupper()) >= 2:
        return None
    # 「大文字1字＋小文字の続き」も意図した英単語（Amazon・Python）。
    # かな配列の判定（looks_like_halfwidth_input）と同じ理屈。
    # ローマ字のべた打ちは Shift を使う理由が無いので、頭が大文字の
    # 列を対象から外しても取りこぼしにはならない
    # （実機で Amazon が アマゾン に化けた・2026-08-09）。
    if len(text) >= 3 and text[0].isupper() and text[1:].islower():
        return None
    # ローマ字は英字だけで構成される
    if not all(ch.isalpha() or ch == '-' for ch in text):
        return None
    # ★★ **英語の辞書に載っている語は、そう書いたもの**（項目48-TX）。
    # ①（異様か）が立たないので、ここから先へは進めない。
    if _is_dictionary_english(text):
        return None

    kana, n_conv, n_target = romaji_to_kana(text)
    if n_target == 0 or not kana:
        return None
    # ほとんどがかなに変換できていること
    if not all('\u3041' <= c <= '\u3096' or c == 'ー' for c in kana):
        return None

    # 短い英単語はローマ字としても読めてしまう（more→もれ→漏れ、
    # sake→さけ 等）。かなに戻して4文字未満にしかならない列は、
    # 偶然の一致とみなして触らない（実機で英文の more が 漏れ に
    # 化けた）。かな入力の取りこぼしにはならない: べた打ちの報告例は
    # いずれも語＋助詞の長い列（tanjonoturagari 等）。
    if len(kana) < 4:
        return None
    entries = [e for e in store.lookup(kana) if e['count'] >= 2]
    # ローマ字のべた打ちは「日本語をそのまま打った」ものなので、
    # 戻したかなは**丸ごと**日本語として説明が付くはず。穴があるなら、
    # それは英単語がたまたまローマ字として読めただけ
    # （検証レポート 2-F。change → ちゃんげ）。
    #
    # 実測（うにさんのメモの語彙で）:
    #   ローマ字べた打ち  mojinyuuryoku / gakkou / pasokon /
    #                     mojinonyuuryoku / tangonotunagari → 割合 1.00
    #   英単語            change 0.75 / delete 0.67 / manage 0.67 /
    #                     remote 0.67
    # englishの多くは、そもそも純粋なかなに戻らないので手前で落ちる
    # （before→'べfおれ'、window→'wいんどw'）。ここに来るのは
    # 「たまたま最後までローマ字として読めた」ものだけ。
    if entries or makes_sense_as_japanese(kana, store, min_ratio=1.0):
        return kana_to_kanji_where_possible(kana, store, judge=judge)
    # Newly recognized native phrases need their original field, including
    # any ASCII syntax. Existing seed-based restoration keeps its old path.
    if native_context_accept is not None and _complete_restored_reading(kana, store):
        accepted=_native_accept(kana, store, judge, native_context_accept)
        if accepted is not None:return accepted

    # 訂正を伴う場合は、英単語が偶然かなの語に化けないよう厳しくする
    if len(kana) < 6:
        return None
    found = find_readings(kana, store, max_dist=max_dist, max_edits=3)
    for cand_reading, cost, edits in found:
        if edits > 0 and cost / edits > 1.35:
            continue
        if abs(len(cand_reading) - len(kana)) > 1:
            continue
        from romaji_source import checked_source_keys
        raw_keys=text if source_keys_text is None else source_keys_text
        # A mixed fullwidth/kana fallback has already reconstructed some
        # letters. Those inferred letters are not observed original keys.
        if (raw_keys and all(c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-' for c in raw_keys)
                and not checked_source_keys(raw_keys,cand_reading).proved):
            continue
        if makes_sense_as_japanese(cand_reading, store):
            return kana_to_kanji_where_possible(cand_reading, store,
                                                judge=judge)

    return None


# ============================================================
# かな -> 半角（逆引き）
# ============================================================
# ローマ字入力のつもりでかな入力モードのまま打つと、
# ローマ字の各キーに割り当てられたかなが入ってしまう。
#   「mojinonyuuryoku」と打ったつもりが
#   → 「もらまにみらみんななすんらのな」
# キー配列を逆に引いて半角に戻し、ローマ字として読み直す。

KANA_TO_HALFWIDTH = {}
for _half, _kana in HALFWIDTH_TO_KANA.items():
    # 同じかなに複数のキーが対応する場合は先に出たほうを使う
    KANA_TO_HALFWIDTH.setdefault(_kana, _half)


def kana_to_halfwidth(text):
    """
    かな列を、JISかな配列の対応で半角文字に戻す。

    戻り値: (変換後の文字列, 変換できた文字数, 対象だった文字数)
    """
    if not text:
        return '', 0, 0
    out = []
    converted = 0
    target = 0
    for ch in text:
        if ch in ' \t\n':
            out.append(ch)
            continue
        target += 1
        half = KANA_TO_HALFWIDTH.get(ch)
        if half is None:
            out.append(ch)
            continue
        out.append(half)
        converted += 1
    return ''.join(out), converted, target


def correct_kana_typed_as_romaji(text, store, find_readings, max_dist=1.6,
                                 min_len=6, judge=None):
    """
    ローマ字入力のつもりで、かな入力モードのまま打ってしまった文字列を直す。

    かなをキー配列で半角に戻し、それをローマ字として読み直す。
      「もらまにみらみんななすんらのな」
        → 半角に戻す → 「mojinonyuuryoku」
        → ローマ字として読む → 「もじにゅうりょく」

    普通のかな文を壊さないよう、
    「半角に戻したものがローマ字として読め、
      その結果が語彙にある語になる」ことを確認してから採用する。

    戻り値: 補正後のかな文字列。該当しなければ None。
    """
    if not text or len(text) < min_len:
        return None
    # ひらがなだけで構成されていること
    if not all('\u3041' <= c <= '\u3096' for c in text):
        return None

    half, n_conv, n_target = kana_to_halfwidth(text)
    if n_target == 0 or n_conv < n_target:
        return None      # 全ての文字がキーに対応していること

    # 半角に戻したものをローマ字として読む
    kana, r_conv, r_target = romaji_to_kana(half)
    if not kana or r_target == 0:
        return None
    # ローマ字として完全に読めること（読めない文字が残るなら別物）
    if not all('\u3041' <= c <= '\u3096' or c == 'ー' for c in kana):
        return None
    # 元の文字列と同じなら意味がない
    if kana == text:
        return None

    # 読み直した結果が、語彙にある語であること
    if [e for e in store.lookup(kana) if e['count'] >= 2] \
            or makes_sense_as_japanese(kana, store):
        return kana_to_kanji_where_possible(kana, store, judge=judge)

    found = find_readings(kana, store, max_dist=max_dist, max_edits=2)
    for cand_reading, cost, edits in found:
        if edits > 0 and cost / edits > 1.35:
            continue
        if abs(len(cand_reading) - len(kana)) > 1:
            continue
        if makes_sense_as_japanese(cand_reading, store):
            return kana_to_kanji_where_possible(cand_reading, store,
                                                judge=judge)

    return None


# ============================================================
# 全角で入ってしまった半角文字
# ============================================================

def zenkaku_to_hankaku(text):
    """
    全角の英数字・記号を半角に直す。

    かな入力モードで日本語変換がオンのまま打つと、
    半角文字が全角になって入ることがある。
      「md@i(4l)h」と打ったつもりが「ｍｄ＠い（４ｌ）ｈ」
    """
    out = []
    for ch in text:
        code = ord(ch)
        # 全角英数字・記号（！から～まで）
        if 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        elif ch == '\u3000':      # 全角スペース
            out.append(' ')
        else:
            out.append(ch)
    return ''.join(out)


def has_zenkaku_ascii(text):
    """全角の英数字・記号を含むか。"""
    return any(0xFF01 <= ord(ch) <= 0xFF5E for ch in text)


# かな -> ローマ字（1文字かなの逆引き）
# 全角化された入力の中に、ローマ字として確定されたかなが
# 混ざることがあるため、それを半角に戻すのに使う。
KANA_TO_ROMAJI = {}
for _r, _k in sorted(ROMAJI_TO_KANA.items(), key=lambda x: len(x[0])):
    KANA_TO_ROMAJI.setdefault(_k, _r)
# ん は nn に戻す（2026-11-26 案・AI分析 11-25 版 FABLE「全角の英字に混ざったかな」: n に戻すと、次の母音と組んで ｋａんａ が
# かな になっていた。IME が ん にした所は、続く字と組まない）
KANA_TO_ROMAJI['ん'] = 'nn'


def normalize_zenkaku_input(text):
    """
    全角で入ってしまった入力を、半角の並びに戻す。

    かな入力モードで日本語変換をオンのまま打つと、
    打鍵が全角文字やかなとして確定されてしまう。
      「md@i(4l)h」と打ったつもりが「ｍｄ＠い（４ｌ）ｈ」

    全角の英数字・記号は半角に直し、
    かなとして確定してしまった文字はローマ字読みで半角に戻す
    （「い」→「i」）。

    戻り値: 半角に戻した文字列
    """
    text = zenkaku_to_hankaku(text)
    out = []
    for ch in text:
        if '\u3041' <= ch <= '\u3096':
            out.append(KANA_TO_ROMAJI.get(ch, ch))
        else:
            out.append(ch)
    return ''.join(out)


def correct_zenkaku_input(text, store, find_readings, max_dist=1.6,
                          judge=None):
    """
    全角で入ってしまった入力を、半角に戻してから補正する。

    戻り値: 補正後のかな文字列。該当しなければ None。
    """
    if not has_zenkaku_ascii(text):
        return None
    half = normalize_zenkaku_input(text)
    if not half or half == text:
        return None
    # 半角に戻せたら、通常の半角入力として補正する
    fixed = correct_halfwidth(half, store, find_readings, max_dist,
                              judge=judge)
    if fixed:
        return fixed
    return correct_romaji(half, store, find_readings, max_dist, judge=judge,
                          source_keys_text=zenkaku_to_hankaku(text))


# ============================================================
# 変換結果が「日本語として意味を成すか」の判定
# ============================================================

def _explained_ratio(kana, store, min_word_len=2, max_word_len=12, dict_words=False):
    """
    かな列のうち、既知の語と機能語で説明できる割合を返す。

    半角モードで打った文字列は1つの語とは限らず、
    「たんごのつながり」のように複数の語と助詞からなる文になる。
    さらに、実際の文には辞書に無い語も混ざる。

    そこで「全体を隙間なく説明できるか」ではなく
    「どれだけ説明できたか」を割合で返し、
    呼び出し側でしきい値を決められるようにする。

    動的計画法で、各位置までに説明できた文字数の最大を求める。

    戻り値: (説明できた割合, 説明に使えた内容語の最大長)
    """
    n = len(kana)
    if n == 0:
        return 0.0, 0

    # 助詞・助動詞として単独で現れてよい語
    FILLERS = {
        'の', 'を', 'が', 'は', 'に', 'で', 'と', 'も', 'へ', 'や', 'か',
        'ば', 'て', 'た', 'だ', 'な', 'ね', 'よ', 'さ', 'し', 'ら', 'る',
        'から', 'まで', 'より', 'など', 'ので', 'のに', 'けど', 'ても',
        'ます', 'ました', 'ません', 'です', 'でした', 'ない', 'なく',
        'れる', 'られる', 'せる', 'させる', 'たい', 'そう', 'よう',
        'する', 'される', 'された', 'されない', 'しな', 'すること',
        'いる', 'ある', 'なる', 'こと', 'もの', 'ため', 'この', 'その',
        'では', 'には', 'とは', 'かも', 'なら', 'ながら', 'ければ',
        # 指示語・疑問語と、述語の閉じた活用形（項目48-CA・2026-10-11）。
        # どれも文法が決める閉じた類で、内容語の名簿の多寡に左右されない。
        # これが無いと `korehanandesuka`（これはなんですか）や
        # `soudesu`（そうです）が「説明できない」と落ちていた。
        'これ', 'それ', 'あれ', 'どれ', 'ここ', 'そこ', 'あそこ', 'どこ',
        'こちら', 'そちら', 'あちら', 'どちら', 'あの', 'どの', 'こう',
        'どう', 'こんな', 'そんな', 'あんな', 'どんな',
        'なに', 'なん', 'だれ', 'いつ', 'なぜ', 'いくつ', 'いくら',
        'ですか', 'ますか', 'でしょう', 'だろう', 'だった', 'じゃない',
        'ましょう', 'のです', 'んです', 'ください',
        'います', 'いました', 'いない', 'あります', 'ありません',
        'します', 'しました', 'しない', 'した', 'して',
    }

    # covered[i] = 位置 i までで説明できた文字数の最大
    covered = [0] * (n + 1)
    best_content = 0

    for i in range(n):
        # 説明できない文字として1つ進む（覆えた文字は増えない）
        if covered[i] > covered[i + 1]:
            covered[i + 1] = covered[i]
        # 機能語で進む
        for w in FILLERS:
            if kana.startswith(w, i):
                j2 = i + len(w)
                if covered[i] + len(w) > covered[j2]:
                    covered[j2] = covered[i] + len(w)
        # 語彙にある語で進む
        upper = min(max_word_len, n - i)
        for length in range(min_word_len, upper + 1):
            sub = kana[i:i + length]
            if [e for e in store.lookup(sub) if e['count'] >= 2] or (dict_words and _common_dictionary_word(sub)):
                j2 = i + length
                if covered[i] + length > covered[j2]:
                    covered[j2] = covered[i] + length
                if length > best_content:
                    best_content = length

    return covered[n] / n, best_content


COMMON_RANK = 500     # ja_wordfreq の順位（小さいほど身近）。これ以下を身近な語とする


def _common_dictionary_word(sub):
    """そのかなの並びが、辞書（reading_lattice の読みの表）で漢字2字以上の身近な語（ja_wordfreq の順位 COMMON_RANK 以下）の
    読みか。語彙の数（2回以上使った語）だけを見ると、学習の中身で半角の戻しの判定が変わり、身近な語（返事・行動 の類）が
    初めの語彙に無いか1回だけのため、半角のまま打った行が直らなかった（2026-11-22 補正担当）。
    3字以上の並びだけ。CN_HALFWIDTH_DICT_WORDS=0 で前のまま"""
    return _common_dictionary_face(sub) is not None


import threading as _threading
_NO_DICT_FACE = _threading.local()


def _native_accept(kana, store, judge, accept):
    """戻したかなを漢字にした形を、元の行の中で確かめる（native_context_accept）。辞書の表記（_common_dictionary_face）で
    漢字にした形が通らなければ、辞書の表記を使わない前の形でも確かめる（2026-11-24 補正担当、v1.20.0 の検査:
    ローマ字の 前文。shoruiが届きます。 が、辞書の表記の形では IME の確かめに通らず、前は 書類 に戻っていた行が戻らなく
    なった）。前の形は CN_HALFWIDTH_DICT_WORDS=0 と同じ答えなので、前に直った行は直る。CN_HALFWIDTH_NATIVE_OLD_FACE=0 で前のまま"""
    fixed = kana_to_kanji_where_possible(kana, store, judge=judge)
    accepted = accept(fixed)
    if accepted is not None or os.environ.get('CN_HALFWIDTH_NATIVE_OLD_FACE') == '0':
        return accepted
    _NO_DICT_FACE.on = True
    try:
        old = kana_to_kanji_where_possible(kana, store, judge=judge)
    finally:
        _NO_DICT_FACE.on = False
    if old == fixed:
        return None
    return accept(old)


def _common_dictionary_face(sub):
    """_common_dictionary_word の表記（いちばん身近なもの）。無ければ None"""
    if (len(sub) < 3 or os.environ.get('CN_HALFWIDTH_DICT_WORDS') == '0'
            or getattr(_NO_DICT_FACE, 'on', False)):
        return None
    try:
        import ime_reconvert
        import reading_lattice
        reading_lattice.load()
        rows = reading_lattice._table.get(sub, ()) if reading_lattice._table is not None else ()
        faces = sorted({r[0] for r in rows if len(r[0]) >= 2 and all('\u4e00' <= c <= '\u9fff' for c in r[0])
                        and ime_reconvert._rank(r[0]) <= COMMON_RANK}, key=ime_reconvert._rank)
        # 姓・地名など固有名詞だけの表記は採らない（英字の偶然の並びが 姓 に当たる）
        from morphology import dictionary_inflections
        for face in faces:
            if any(not str(r[0]).startswith('名詞,固有名詞') for r in (dictionary_inflections(face) or ())):
                return face
        return None
    except Exception:
        return None


def makes_sense_as_japanese(kana, store, min_ratio=0.6, min_content_len=3, dict_words=False):
    """
    このかな列は、日本語として意味を成すか。

    判断の材料は2つ:
      - 既知の語と機能語で、どれだけ説明できたか（割合）
      - その中に、十分な長さの内容語が含まれているか

    全体を完全に説明できることは求めない。
    実際の文には辞書に無い語が必ず混ざるためで、
    そこまで求めると「はんかくのままにゅうりょく」のような
    正しい文まで弾いてしまう。

    一方で、英単語をかな配列で読んだ偶然の並び
    （hello → くいりりら）は、ほとんど説明できないので
    割合で区別できる。
    """
    if not kana:
        return False
    ratio, content_len = _explained_ratio(kana, store)
    if ratio < min_ratio or content_len < min_content_len:
        # 語彙に無い身近な語（辞書の表記・_common_dictionary_word）で読むときは、句読点を除いた全部を隙間なく
        # 説明できる時だけ（英字・記号の偶然の並びが一部だけ語に当たる形を通さない）。CN_HALFWIDTH_DICT_WORDS=0 で見ない
        core = kana.rstrip('。、．，！？!?')
        if dict_words and core and os.environ.get('CN_HALFWIDTH_DICT_WORDS') != '0':
            r2, c2 = _explained_ratio(core, store, dict_words=True)
            if r2 >= 1.0 and c2 >= min_content_len:
                return True
    if ratio < min_ratio:
        return False
    # 機能語だけで埋まった場合を除くため、
    # 実質的な語が含まれていることを求める
    if content_len >= min_content_len:
        return True
    # **閉じた類だけで隙間なく組める文は、述語で終わるなら日本語**
    # （項目48-CA）。`そうです`・`どうしたのですか` は内容語を持たないが、
    # 指示語・疑問語＋述語の活用で全体が説明でき、文末が述語で閉じる。
    # 英単語が偶然この形に全部読める例は、4かな以上ではまず無い。
    if not (ratio >= 1.0 and len(kana) >= 4
            and kana.endswith(_CLOSED_SENTENCE_ENDINGS)):
        return False
    # 連体詞は名詞を待つ語で、述語の直前には立たない（`そのです` は文でない）。
    for ending in sorted(_CLOSED_SENTENCE_ENDINGS, key=len, reverse=True):
        if kana.endswith(ending):
            head = kana[:-len(ending)]
            # 頭は指示語・疑問語で始まること。`なします`（な＋します）の
            # ように助詞1つと述語だけが残った断片を、文と見ないため。
            return (bool(head) and not head.endswith(_ADNOMINAL_ONLY)
                    and head.startswith(_DEICTIC_HEADS))
    return False


_CLOSED_SENTENCE_ENDINGS = (
    'です', 'ですか', 'ですね', 'ですよ', 'でした', 'でしょう', 'でしょうか',
    'ます', 'ますか', 'ました', 'ません', 'ましょう', 'ください',
    'だった', 'だろう', 'のか', 'んだ',
)
_DEICTIC_HEADS = ('これ', 'それ', 'あれ', 'どれ', 'ここ', 'そこ', 'あそこ', 'どこ',
                  'こちら', 'そちら', 'あちら', 'どちら', 'こう', 'そう', 'ああ',
                  'どう', 'なに', 'なん', 'だれ', 'いつ', 'なぜ', 'いくつ', 'いくら')
_ADNOMINAL_ONLY = ('この', 'その', 'あの', 'どの', 'こんな', 'そんな',
                   'あんな', 'どんな')


# **語の直後にだけ付く、閉じた文法の接尾**（項目48-JE・2026-08-25）。
# うにさんの正解メモ `tepga(4 ⇒ 解析中`。`ちゅう` は語彙に表記が無く
# （1字漢字は20字だけ・`更新したファイル_Opus_20260824.md` §1-5(イ)）、
# 仮に在っても下の「1文字の表記を採らない」門で落ちる。
# そこで**漢字2字以上に変換できた語の直後**に限り、この表の読みを
# 変換する。48-HU「1字を根拠に動かない」とはぶつからない——あちらは
# 「1字の語の**数えた証拠**を根拠にしない」であって、ここは回数を
# 一切見ない**閉じた文法の類**（位置名詞・否定接頭辞と同じ扱い）。
# **載せ過ぎだけが危ない**（48-ID・第2便の `読=とう` の教訓）ので、
# 3かな以上で読みが実質1つに決まるものだけ。広げるときは1つずつ測る。
_BOUND_SUFFIX = {
    'ちゅう': '中',     # 進行・範囲の「〜中」（解析中・変換中・作業中）
}

# 接尾の直後として自然な区切り（この字が続くときだけ変換する。
# ひらがなが続く形は語の途中かもしれない——`ちゅうい`＝注意）
_AFTER_SUFFIX_OK = frozenset('にでのをはもがとへやかね、。')


def _convert_bound_suffix(text, pieces):
    """
    変換できた漢字語の直後の `_BOUND_SUFFIX` を表記にする。

    pieces: (かな始, かな終, 出力始, 出力終, 表記 or None) の並び
            （`kana_to_kanji_where_possible._solve` が作る）。
    戻り値: (変換後の文字列, [(置き換えた範囲), ...])
    """
    kanji = lambda c: '一' <= c <= '鿿'
    spots = []
    for ks, ke, os_, oe, surface in pieces:
        if not surface or len(surface) < 2 \
                or not all(kanji(c) for c in surface):
            continue
        for reading, out in _BOUND_SUFFIX.items():
            n = len(reading)
            if not text.startswith(reading, oe):
                continue
            after = text[oe + n:oe + n + 1]
            if after and ('ぁ' <= after <= 'ゖ') \
                    and after not in _AFTER_SUFFIX_OK:
                continue            # ひらがなが続く＝語の途中かもしれない
            # その範囲が**変換されていないかな**であること
            # （別の語の表記の中を書き換えない）
            if any(sf is not None and not (e2 <= oe or s2 >= oe + n)
                   for _k1, _k2, s2, e2, sf in pieces):
                continue
            spots.append((oe, oe + n, out))
            break
    if not spots:
        return text, []
    spots.sort()
    parts, spans, pos, shift = [], [], 0, 0
    for s, e, out in spots:
        parts.append(text[pos:s])
        spans.append((s + shift, s + shift + len(out)))
        parts.append(out)
        shift += len(out) - (e - s)
        pos = e
    parts.append(text[pos:])
    return ''.join(parts), spans


def kana_to_kanji_where_possible(kana, store, min_word_len=2,
                                 max_word_len=12, judge=None):
    """
    かな列を、語彙にある表記に置き換えられる範囲だけ置き換える。

    半角モードのまま打った文字列は、IMEによる変換を
    一度も経由していない。そのため「ひらがなのまま入力した」という
    意図を読み取ることができず、通常の誤字補正のように
    「ひらがなのまま返す」方針を適用する根拠が無い。
    そこで半角入力から復元した文字列だけは、
    語彙にある表記が分かる範囲で漢字・カタカナに変換する。

    語彙に無い部分（助詞や未登録語）はひらがなのまま残す。
    「たんごのつながり」→「単語のつながり」
    「もじにゅうりょく」→「文字入力」

    judge: 候補を裁く口（項目48-JC・2026-08-25。うにさんの指定
    「**異様ならさらに次の変換候補を追ってもらいます**」・2026-08-24）。
    candidate（変換後の文字列）を受け取り、**異様と見た範囲**
    [(始まり, 終わり), ...] を返す（空なら異様ではない）。
    異様なら、その範囲に重なった**表記の変換を封じて**組み直し、
    異様でない最初の1本を採る（最大4本まで追う）。
    None（既定）ならこれまでどおり最善の1本を返す。

    この区切りは**被覆した文字数だけ**を最大化していて、使用実績を
    見ていない（`買い(30)+脊柱(2) 7/7` が `解析(608) 4/7` に勝つ）。
    費用や回数で割り直す道は、うにさんの指定
    「回数や履歴は、同音異義語にだけ使う」（2026-08-24）で消えた。
    **1本を賢く組むのではなく、裁いて次を追う**（同 (4)）。

    戻り値: 変換後の文字列
    """
    n = len(kana)
    if n == 0:
        return kana

    FILLERS = {
        'の', 'を', 'が', 'は', 'に', 'で', 'と', 'も', 'へ', 'や', 'か',
        'ば', 'て', 'た', 'だ', 'な', 'ね', 'よ', 'さ', 'し', 'ら', 'る',
        'から', 'まで', 'より', 'など', 'ので', 'のに', 'けど', 'ても',
        'ます', 'ました', 'ません', 'です', 'でした', 'ない', 'なく',
        'れる', 'られる', 'せる', 'させる', 'たい', 'そう', 'よう',
        'する', 'される', 'された', 'されない', 'しな', 'すること',
        'いる', 'ある', 'なる', 'こと', 'もの', 'ため', 'この', 'その',
        'では', 'には', 'とは', 'かも', 'なら', 'ながら', 'ければ',
    }

    def _solve(banned):
        """
        区切りを1本組む。banned は封じた語の区間 {(始まり, 終わり)}——
        封じた区間は「語彙の語で進む」道ごと使えない（被覆に数えない）
        ので、経路そのものが別の区切りへ落ちる。

        戻り値: (変換後の文字列,
                 [(かなの始, かなの終, 出力の始, 出力の終, 表記 or None)])
        """
        # dp[i] = (位置iまでに覆えた文字数, 1つ前の位置, 使った表記 or None)
        # None は「1文字そのまま」を意味する。
        NEG = -1
        best_covered = [NEG] * (n + 1)
        back = [None] * (n + 1)
        best_covered[0] = 0

        for i in range(n):
            if best_covered[i] == NEG:
                continue
            # 説明できない1文字として進む（表記変換なし）
            cand = best_covered[i]
            if cand > best_covered[i + 1]:
                best_covered[i + 1] = cand
                back[i + 1] = (i, kana[i], None)

            # 機能語で進む（表記変換なし、ひらがなのまま）
            for w in FILLERS:
                if kana.startswith(w, i):
                    j = i + len(w)
                    cand = best_covered[i] + len(w)
                    if cand > best_covered[j]:
                        best_covered[j] = cand
                        back[j] = (i, w, None)

            # 語彙にある語で進む（表記があれば変換する）
            upper = min(max_word_len, n - i)
            for length in range(min_word_len, upper + 1):
                j = i + length
                if (i, j) in banned:
                    continue
                sub = kana[i:i + length]
                entries = [e for e in store.lookup(sub) if e['count'] >= 2]
                if not entries:
                    # 語彙に無い（か1回だけの）身近な語は辞書の表記で（_common_dictionary_face・CN_HALFWIDTH_DICT_WORDS）
                    face = _common_dictionary_face(sub)
                    if face is None:
                        continue
                    entries = [{'surface': face, 'count': 2}]
                # 表記が1文字だけの候補は避ける。
                # 「した」→「下」のように、活用形の一部が
                # たまたま無関係な単漢字の読みと一致することがあり、
                # 半角入力の変換は文脈を見て判断できないため、
                # 誤って別の意味の語に化けるリスクが高い。
                # 2文字以上の候補があればそちらを使い、
                # 無ければひらがなのまま（変換しない）を選ぶ。
                multi_char = [e for e in entries if len(e['surface']) >= 2]
                surface = multi_char[0]['surface'] if multi_char else None
                cand = best_covered[i] + length
                if cand > best_covered[j]:
                    best_covered[j] = cand
                    back[j] = (i, sub, surface)

        # 経路をたどって組み立てる（出力の位置も一緒に控える——
        # judge が返す範囲を、封じる語の区間へ引き当てるため）
        pos = n
        rev = []
        while pos > 0 and back[pos] is not None:
            prev, original, surface = back[pos]
            rev.append((prev, pos, surface if surface else original,
                        surface))
            pos = prev
        rev.reverse()
        out = []
        pieces = []
        at = 0
        for ks, ke, piece, surface in rev:
            out.append(piece)
            pieces.append((ks, ke, at, at + len(piece), surface))
            at += len(piece)
        return ''.join(out), pieces

    def _finish(text, pieces):
        # 変換できた語の直後の閉じた接尾（ちゅう → 中・項目48-JE）。
        # 変換が異様さを生んだら（judge が範囲を返したら）置かずに戻す。
        new, spans = _convert_bound_suffix(text, pieces)
        if new == text:
            return text
        if judge is not None:
            try:
                odd = judge(new)
            except Exception:
                odd = []
            if any(not (e2 <= s or s2 >= e)
                   for s2, e2 in spans for s, e in odd):
                return text
        return new

    text, pieces = _solve(frozenset())
    if judge is None:
        return _finish(text, pieces)

    # --- 裁いて、駄目なら次の候補を追う（項目48-JC）---
    # 「候補を出す → 異様さで裁く → 駄目なら次を追う」（うにさんの
    # 指定 (4)・2026-08-24）。異様の範囲に重なった**表記の変換**を
    # 封じて組み直す。封じる語が無い（変換していない所が異様）なら、
    # この道からは何も言えないのでそのまま返す。
    banned = set()
    for _ in range(3):
        try:
            odd = judge(text)
        except Exception:
            odd = []
        if not odd:
            break
        newly = {(ks, ke) for ks, ke, os_, oe, surface in pieces
                 if surface is not None
                 and any(not (oe <= s or os_ >= e) for s, e in odd)}
        newly -= banned
        if not newly:
            break
        banned |= newly
        text2, pieces2 = _solve(banned)
        if text2 == text:
            break
        text, pieces = text2, pieces2
    return _finish(text, pieces)


# ============================================================
# かな配列に追う（項目48-KB・かな配列・2026-10-14）
# ============================================================
# 上の表は JIS かなの書き下し。親指シフト（NICOLA）・新JIS を選んだときは
# `kana_layout.halfwidth_tables()` の表に**中身を入れ替える**（辞書そのもの
# は差し替えない——`from halfwidth import HALFWIDTH_TO_KANA` で持った先にも
# 効くように）。JIS に戻せば上の書き下しに戻る。`AMBIGUOUS_KEYS` は
# JIS の ろ／ー の話なのでそのまま。
_JIS_HALFWIDTH_TO_KANA = dict(HALFWIDTH_TO_KANA)
_JIS_SHIFT_TO_KANA = dict(SHIFT_TO_KANA)


def _follow_kana_layout():
    import kana_layout
    tables = kana_layout.halfwidth_tables()
    if tables is None:
        plain, shift = _JIS_HALFWIDTH_TO_KANA, _JIS_SHIFT_TO_KANA
    else:
        plain, shift = tables
    HALFWIDTH_TO_KANA.clear()
    HALFWIDTH_TO_KANA.update(plain)
    SHIFT_TO_KANA.clear()
    SHIFT_TO_KANA.update(shift)
    KANA_TO_HALFWIDTH.clear()
    for _half, _kana in HALFWIDTH_TO_KANA.items():
        KANA_TO_HALFWIDTH.setdefault(_kana, _half)


try:
    import kana_layout as _kana_layout
    _kana_layout.on_kana_layout_change(_follow_kana_layout)
except Exception:
    pass
