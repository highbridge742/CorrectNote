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
アプリの設定（グローバルホットキーのオン/オフなど）の保存。

decisions.py / choices.py と同じ考え方で、実行時に生成される
JSON ファイルに控える。壊れていても起動を止めない。

既定値は「全てオン」。ユーザーが明示的に切ったときだけ記録する
（設定ファイルが無い・壊れている場合は、既定値＝オンで動く）。

**一時解除はここに保存しない。**
簡易入力ウィンドウからの「一時的に解除」は、その回の起動中だけ
効く措置であり、アプリを閉じれば元に戻る（app.py が持つ）。
ここに書いてしまうと次回起動時にも解除されたままになり、
「一時的」ではなくなる。
"""

import json
import os

# 画面レイアウトの選択肢と、画面に出す名前。
# メニューの表示もここを参照して、表記をばらけさせない。
LAYOUT_SPLIT = 'split'
LAYOUT_UNIFIED = 'unified'
LAYOUT_LABELS = {
    LAYOUT_SPLIT: '入力エリアと補正エリアを左右に並べる',
    LAYOUT_UNIFIED: '入力と補正をひとつのエリアにまとめる',
}
LAYOUT_CHOICES = tuple(LAYOUT_LABELS)

# 入力方式（かな打ち / ローマ字打ち）。
# 打ち間違いの検査方向がこれで変わる。かな打ちなら JIS かな配列の
# 隣接キー、ローマ字打ちなら QWERTY の隣接キーで「元の打鍵」を推測する
# （「ほ」と「ご」は、かな配列では遠いが、ローマ字では h/g の隣）。
INPUT_KANA = 'kana'
INPUT_ROMAJI = 'romaji'
INPUT_METHOD_LABELS = {
    INPUT_KANA: 'かな入力（JISかな配列で打つ）',
    INPUT_ROMAJI: 'ローマ字入力（QWERTYで打つ）',
}
INPUT_METHOD_CHOICES = tuple(INPUT_METHOD_LABELS)

# キーボードの配列と形（項目48-KB・2026-10-14・うにさんの指定
# 「オプションにキーボード配列を追加して、QWERTY以外や、他に配列が変わる
#   もの、左右で分割されたキーボードなどの選択を用意してください。
#   これは隣接キーに影響します」）。
# 配列はローマ字入力・英字の隣接キーに、形（左右分割・格子）はかな入力の
# 隣接キーにも効く。表と意味は keyboard_layout.py。名前は同じものを使う。
KEYBOARD_LAYOUT_LABELS = {
    'qwerty_jis': 'QWERTY（日本語配列・JIS）',
    'qwerty_us': 'QWERTY（英語配列・US）',
    'dvorak': 'Dvorak',
    'colemak': 'Colemak',
    'colemak_dh': 'Colemak-DH',
    'workman': 'Workman',
    'eucalyn': 'Eucalyn',
    'azerty': 'AZERTY（フランス語）',
    'qwertz': 'QWERTZ（ドイツ語）',
    'custom': 'その他（段を文字で指定）…',
}
KEYBOARD_LAYOUT_CHOICES = tuple(KEYBOARD_LAYOUT_LABELS)
KEYBOARD_SHAPE_LABELS = {
    'standard': '標準（段が少しずつずれている）',
    'split': '左右に分割（段ずれあり）',
    'ortho': '格子（縦横まっすぐに並ぶ）',
    'split_ortho': '左右に分割・格子',
}
KEYBOARD_SHAPE_CHOICES = tuple(KEYBOARD_SHAPE_LABELS)
# かな入力の配列（項目48-KB・かな配列・2026-10-14。うにさんがカードで
# 「用意する」）。かな入力の隣接キーに効く。表と意味は kana_layout.py。
KANA_LAYOUT_LABELS = {
    'jis': 'JISかな（標準）',
    'nicola': '親指シフト（NICOLA）',
    'shin_jis': '新JIS配列',
}
KANA_LAYOUT_CHOICES = tuple(KANA_LAYOUT_LABELS)

MEMORY_LOW = 'low'
MEMORY_MID = 'mid'
MEMORY_HIGH = 'high'
# 2026-10-14 うにさん「低・中・高の3段階にし、低は700MB、中は1400、高は2100
# （上限）。デフォルトは高」。2026-10-20 うにさんの指定で既定を中に（PC が落ちる件の
# 安全策の1つ）。中身は memory_usage.py の頭に書いてある。
MEMORY_LABELS = {MEMORY_LOW: '低（解析は遅い）',
                 MEMORY_MID: '中',
                 MEMORY_HIGH: '高（速い）'}
MEMORY_CHOICES = tuple(MEMORY_LABELS)

# 外見（2026-10-14〜15 うにさん「このアプリについての中に、外見のメニューを
# 追加し、アプリ全体のテーマを切り替える」）。名前・配色・絵は appearance.py。
# **`dark_mode` は配色から決まる**（ダーク系の配色なら真）。読み込むとき
# `theme` の無い古いファイルは、`dark_mode` から配色を決める（下の load）。
# `theme_light` / `theme_dark` は「ダークモード」の切り替えで戻る先。
from appearance import (THEME_ORDER as THEME_CHOICES, DARK_THEMES, LIGHT_THEMES,
                        DECOR_ORDER as DECOR_CHOICES,
                        STRENGTH_ORDER as DECOR_STRENGTH_CHOICES,
                        DEFAULT_DECOR, DEFAULT_STRENGTH)

# 本文の字の初期設定（2026-10-31 うにさん「デフォルトをNoto Serifに変更する」。前は Yu Mincho）
# 2026-11-01 うにさん「フォントサイズのデフォルトを11に変更」（前は 10。古い設定の 10 は版4で 11 へ移す）
DEFAULT_EDITOR_FONT = ('Noto Serif', 11)
OLD_EDITOR_FONT_SIZE = 10
# 2026-11-01 うにさん（2度目）「フォントのデフォルトサイズを12」（版6で 11 → 12 へ移す）
DEFAULT_EDITOR_FONT = ('Noto Serif', 12)
V5_EDITOR_FONT_SIZE = 11
FONT_SIZE_MIN = 6
FONT_SIZE_MAX = 96


def editor_font(family, size):
    """保存値が壊れていても本文の字を使える範囲に保つ。"""
    if not isinstance(family, str) or not family.strip() or len(family) > 200:
        family = DEFAULT_EDITOR_FONT[0]
    if type(size) is not int or not FONT_SIZE_MIN <= size <= FONT_SIZE_MAX:
        size = DEFAULT_EDITOR_FONT[1]
    return family, size


# 2: 数詞を1.2倍・緑（とても明るい）、記号を黄（とても明るい）にした。
# 3: 名詞を1.1倍・緑（ごく明るい）、英字と記号をグレー（明るい）にし、
#    ライトモードの色を別に持つようにした（2026-10-13 うにさん）。
# 4: 助詞と前置詞を別の項目にし、助詞を0.9倍・前置詞を1.0倍・その他英字を1.1倍で藍（とても明るい）・冠詞を
#    0.9倍にした。本文の字の大きさの初期値も 10 → 11（2026-11-01 うにさん）。
# 5: 複合の助詞（によって・について・として・における: janome の 連語）を別の項目「助詞（複合）」にし、
#    1.0倍・助詞と同じ色にした（2026-11-01 うにさん）。
# 6: 品詞の倍率を、本文の字12に対して内容語1.0・機能語や記号0.8〜0.9 の形にした（画像のとおり・2026-11-01 うにさん）。
POS_FONT_DEFAULTS_VERSION = '6'
# 版5の倍率の初期値（版6で、これのままだった品詞だけ新しい初期値へ移す）
POS_FONT_DEFAULTS_V5 = {'名詞': 1.1, '名詞（サ変）': 1.0, '数詞': 1.2, '英字': 1.1, '動詞': 1.1, '形容詞': 1.1,
                        '形容動詞': 1.0, '副詞': 1.1, '連体詞': 1.0, '接続詞': 1.0, '感動詞': 1.0, '助詞': 0.9,
                        '助動詞': 1.1, '接頭詞': 1.0, '記号': 1.0, 'フィラー': 1.4, 'その他': 1.0, '冠詞': 0.9,
                        '代名詞': 1.2, '前置詞': 1.0, '助詞（複合）': 1.0}
# 2: 印を一度オフにした（重かった）。3: Ctrl を押している間だけ出る下線に
# なったので、一度オンに戻した（2026-10-12 うにさん）。
CTRL_BOUNDARIES_DEFAULTS_VERSION = '3'
# 2: the debug menu's two waits (ime_quiet・key_quiet) default to 40ms (2026-10-23 うにさん「このデフォルトを
#    画像のとおりにする。アップデート適用前に、変更前のデフォルトに設定している場合は、新しいデフォルトに変更する」).
#    A file from before keeps a value the user chose, and lets one set to the old default (100 / 300) go.
DEBUG_TIMINGS_DEFAULTS_VERSION = '2'
DEBUG_TIMINGS_OLD_DEFAULTS = {'ime_quiet': 100, 'key_quiet': 300, 'quick_quiet': 250}   # quick_quiet: 「簡易入力の待ちも250から40にする」


DEFAULTS = {
    # 画面の表示言語（ui_lang.LANGUAGES・Language メニュー）
    # （空＝まだ選んでいない。起動のたびに Windows の表示言語で決める。選ぶと 'ja'/'en'）
    'language': '',
    # 高は先読みと解析子を保持。低は完了後の待機中に解放する。
    'memory_usage': MEMORY_MID,
    # Ctrl＋左右で止まる場所の印。Ctrl を押している間だけ出る（既定オン）。
    'show_ctrl_boundaries': True,
    # Ctrl＋左右の印をカーソルのある行だけに出す（既定オン）。オフで全行。
    # 以前の 'ctrl_boundaries_all_rows'（逆の意味）は load() で読み替える。
    'ctrl_boundaries_cursor_row_only': True,
    'toolbar_order': [],
    'toolbar_hidden': [],
    'recent_files': [],
    'wheel_inertia': True,
    'right_drag_inertia': True,
    # スクロールの記録（scroll_trace・既定は入り・2026-11-07 うにさん）。デバッグメニューで切ると False（次の起動も切り）
    'scroll_trace': True,
    'bulk_insert_text': '',
    'bulk_insert_direction': 'start',
    'bulk_insert_distance': '0',
    # Ctrl+Insert で簡易入力ウィンドウを開く
    'hotkey_insert_enabled': True,
    # Ctrl+Shift+- で簡易入力ウィンドウを開く
    'hotkey_minus_enabled': True,
    # Ctrl+Alt+Insert / Ctrl+Alt+Shift+- で単語帳をオン・オフ（2026-10-19）
    'hotkey_wordbook_enabled': True,
    # 簡易入力ウィンドウに、呼び出したホットキーについての
    # 説明文を出すかどうか（一時解除ボタン自体は説明文とは別に常に出す）
    'show_quick_hint': True,
    # 簡易入力を閉じたら、開く前の別アプリの入力欄へフォーカスを戻し、
    # 閉じた文を貼り付ける（2026-10-14 うにさん。古い設定でも既定オン）。
    'quick_paste_back': True,
    # 簡易入力を閉じたら、閉じた文をクリップボードに入れる（2026-10-16 うにさん。
    # 古い設定でも既定オン）。オフでも元の入力欄への貼り付けはする
    # （そのときだけ貸して、もとの中身へ戻す。clipboard_keep）。
    'quick_close_clipboard': True,
    # 単語帳の語を押したら、クリップボードに入れる（2026-10-16 うにさん。既定オン）。
    # オフでも直前の入力欄へは入れる（ほかのアプリへは貸して戻す）。
    'word_book_clipboard': True,
    'capslock_backspace_enabled': True,
    'insert_quote_enabled': True,
    # 字を選んで F3 を押したら、既定のブラウザで Google 検索（選んでいなければ今までどおり Enter）と、
    # その前に確かめるか（2026-10-31 うにさん。どちらも既定オン・f3_search.py）
    'f3_search': True,
    'f3_search_confirm': True,
    # 行の末尾で候補を自動で出す・オンマウスで候補を出す（2026-11-21 うにさん・どちらも既定オン・auto_candidates.py）
    'f5_auto_line_end': True,
    'hover_candidates': True,
    # オンマウスで候補を出すのは入力カーソルの近くに限定（2026-11-23 うにさん・既定オフ・上下の行数はデバッグメニュー）
    'hover_near_cursor': False,
    # F5 の予測の行頭・文末の候補を利用者が並べたもの（2026-11-20 うにさん・f5_predict.LIST_NAMES の名前 → 字の並び）。
    # 空なら既定の並び（打つ手間の多い順）
    'f5_predict_lists': {},
    # ダークモード。既定はオフ（既存の見た目を変えないため）
    'dark_mode': False,
    # 外見（配色・装飾・装飾の濃さ）。配色の既定は今までと同じ（標準のライト）。
    # 装飾の既定は 波・薄い（うにさん 2026-10-15。appearance.DEFAULT_DECOR）。
    'theme': 'light',
    'theme_light': 'light',
    'theme_dark': 'dark',
    'decor': DEFAULT_DECOR,
    'decor_strength': DEFAULT_STRENGTH,
    # 全角モードの装飾・濃さ（2026-11-24・app._saved_decor_full）。'same' は半角（decor・decor_strength）と同じ
    'decor_full': 'same',
    'decor_strength_full': 'same',
    'editor_font_family': DEFAULT_EDITOR_FONT[0],
    'editor_font_size': DEFAULT_EDITOR_FONT[1],
    # フォントのお気に入り（ピン・2026-10-30 うにさん）。フォントの一覧の上に並べる名前。初めから付けておくのは
    # うにさんの選んだ11（2026-10-31・画像のとおり。並びは一覧の順）。その PC に無いフォントは一覧に出ない
    'font_favorites': ['メイリオ', 'UD デジタル 教科書体 NP', 'HGP明朝E', 'HG創英角ﾎﾟｯﾌﾟ体', '游ゴシック Medium',
                       'Noto Serif', 'Meiryo UI', '游明朝', 'Noto Sans JP', 'HGPｺﾞｼｯｸE', 'HGS創英ﾌﾟﾚｾﾞﾝｽEB'],
    # 品詞ごとの表示倍率。本文と補正欄の文字サイズだけに使い、
    # 入力文字・補正結果・解析内容は変えない。
    'pos_font_multipliers': {
        '名詞': 1.0, '名詞（サ変）': 0.9, '数詞': 1.1, '英字': 1.0, '動詞': 1.0,
        '形容詞': 1.0, '形容動詞': 0.9,
        '副詞': 1.0, '連体詞': 0.9, '接続詞': 0.9, '感動詞': 0.9,
        '助詞': 0.8, '助動詞': 1.0, '接頭詞': 0.9, '記号': 0.9,
        'フィラー': 1.3, 'その他': 0.9, '冠詞': 0.8, '代名詞': 1.1, '前置詞': 0.9, '助詞（複合）': 0.9,
    },
    # 品詞ごとの文字色（ダークモード）。空文字は色を変えない。書かれて
    # いない品詞は pos_font.POS_COLOR_DEFAULTS（名詞・数詞は緑、英字・
    # 記号はグレー）になる。
    'pos_font_colors': {},
    # ライトモードの文字色。別に持つ（2026-10-13 うにさん）。書かれて
    # いない品詞は pos_font.POS_COLOR_DEFAULTS_LIGHT（名詞は青緑など）。
    'pos_font_colors_light': {},
    # 品詞の初期値の版。これより古い設定ファイルは、初期値のままだった
    # 品詞だけ load() で新しい初期値へ移す。
    'pos_font_defaults': POS_FONT_DEFAULTS_VERSION,
    # Ctrl＋左右の印の初期値の版。これより古い設定ファイルは、印を一度
    # オフにする（それまでは既定オンで保存されていた）。
    'ctrl_boundaries_defaults': CTRL_BOUNDARIES_DEFAULTS_VERSION,
    # 画面のレイアウト。
    #   'split'   入力エリアと補正エリアを左右に並べる（従来どおり・既定）
    #   'unified' 入力と補正をひとつのエリアにまとめる
    # 真偽値ではなく文字列なので、load() の bool 判定とは別に扱う。
    'layout': 'split',
    # 入力方式。既定はローマ字入力（2026-08-09 変更。うにさん指定）
    'input_method': 'romaji',
    # 入力方式を IME から自動判定する（Windowsのみ）。
    # 打鍵のたびに IME の変換モード（ローマ字/かな）を確かめ、
    # メニューの選択と補正の検査方向を自動で切り替える。
    # ペーストは判定できないので、その場合は現在の設定のまま。
    'input_method_auto': True,
    # キーボードの配列と形（項目48-KB・2026-10-14）。既定は QWERTY（JIS）・
    # 標準の形で、今までと同じ隣接キー。'custom' のときは
    # keyboard_custom_rows の段（`qwertyuiop|asdfghjkl|zxcvbnm` の形。
    # 段は | で区切る）を使う。
    'keyboard_layout': 'qwerty_jis',
    'keyboard_shape': 'standard',
    'keyboard_custom_rows': '',
    # かな入力の配列（JIS・親指シフト・新JIS）。既定は JIS で今までどおり。
    'kana_layout': 'jis',
    # ローマ字の読み方（nn など）を IME に合わせる（2026-11-27 うにさん・romaji_ime）。auto は今の IME を見て決める
    'romaji_ime': 'auto',
    # 検索ダイアログのチェックボックス。
    # 一度設定したら、同じ検索中はもちろん、次にアプリを
    # 開き直したときも同じ条件で検索できるようにする
    # （実機からの要望。正規表現は既定でオフ——2026-10-20 うにさん「正規表現のチェックがデフォルトオンなら、
    # デフォルトオフにする」。以前は既定でオン）。
    # OSのタイトルバーを隠す（Windows）。最上部の水色の枠
    # （アクセントカラーの帯）ごと無くしたい、といううにさんの
    # 指定で既定オン（2026-08-09）。表示メニューで戻せる。
    'hide_titlebar': True,
    # 不自然な文字列を紫で見せる（項目48-IZ・うにさんの指定・
    # 2026-08-23「**デフォルトオン**」）。
    #
    # **`show_unsure`（判断に迷った箇所）は無くした。** 直し方が
    # 決められないだけの箇所に色を付けても役に立たない、という
    # 指摘（2026-08-09）で既定オフのまま置いてあったもの。紫は
    # **異様さの印**（`oddness.py`）ひとつの意味に絞る。
    # 古い設定ファイルに `show_unsure` が残っていても、読む側が
    # 無いので黙って無視される。
    'show_odd': True,
    # 目に見えない空白（半角・全角・タブ）を見せる（項目48-IF・
    # うにさんの指定・2026-08-21「**デフォルトはオン**」）。
    'show_whitespace': True,
    # 補正候補の一番下に**品詞の判定**を出す（項目48-MD・
    # うにさんの指定・2026-08-31「**デフォルトオフ**」）。
    #
    #   「オンにすると、候補欄の一番下に『－ 品詞判定 －』の項目が
    #     増え、選択範囲の単語が何の品詞に判定されたかを書く。
    #     このメニューがオンになると、**まったく候補がない単語に
    #     対しても補正候補を出し**、その場合は『－ 品詞判定 －』の
    #     項目だけが見える」
    #
    # **なかなか進まない開発を分析するため**の窓（うにさんの言葉）。
    # 補正の答えには一切影響しない（画面に出す言葉だけ）。
    'show_pos_info': False,
    # 補正候補に**補正の根拠**を出す（項目48-MD・同じ指定。
    # 「メニューのさらにそのひとつ下」・**デフォルトオフ**）。
    # `show_pos_info` が入っていないと出す場所が無いので、
    # 画面側は品詞判定と一緒のときだけ並べる。
    'show_reason_info': False,
    'find_match_case': False,
    'find_whole_word': False,
    'find_regex': False,
    'find_wrap': True,
    # 語彙の一回きりの手入れ（活用の途中の形の使用実績の取り消し）を
    # 実施済みか。過去の自動学習が、編集のたびにメモ全文を再学習して
    # 使用回数を水増ししていた（2026-08-09 修正）。その名残で
    # 「分から」「使え」のような活用の断片が「使用実績のある語」に
    # なっており、補正の当て先として誤爆を量産するため、初回起動時に
    # 一度だけ count を実績なし（1）へ戻す。実施したらこの印を立て、
    # 二度は行わない（ユーザーが今後本当に使った実績を消さないため）。
    'vocab_repair_fragments_done': False,
    # 手入れの第2版。第1版は連用形（打ち・入れ）まで取り消す誤りが
    # あったため、基準を直した版（連用形は残す）で改めて一度だけ
    # 実施する。復元（vocabulary_restore.json）とあわせて app.py 参照。
    'vocab_repair_fragments_v2_done': False,
    # 統合表示のとき、補正をメモ欄へ自動で反映するか
    # （うにさんの指定・2026-08-10。既定はオン）。
    # 分割表示では補正欄が別にあるので、この設定は効かない。
    'unified_autofix': True,
    # 簡易入力の欄の中へ、補正を自動で反映するか
    # （うにさんの指定・2026-08-30・項目48-LR）。
    # **既定はオン**（うにさんの指定・2026-08-30・項目48-LX。
    # 入れた当日は「書いている途中の文字が動く」ことを警戒して
    # オフで置いたが、実機で使って問題が無かったため既定を上げた）。
    # 統合表示の `unified_autofix` と揃う形。切りたい人は
    # 表示メニューの「簡易入力で、補正を自動で反映する」で外せる。
    'quick_autofix': True,
    # 同梱の説明書を exe と同じフォルダへ書き出したか。
    # 真偽値ではなく**書き出したファイル名**を入れる。説明書の版が
    # 上がって名前が変われば、印と一致しなくなるので新しい版が
    # 書き出される（app.py の MANUAL_FILENAME / _extract_manual）。
    'manual_extracted': '',
    # デバッグメニューで縮めた待ち（2026-10-18 うにさん）。既定と違うものだけ
    # 入れる（鍵→ms など）。読むときに debug_menu.normalize で範囲の外を捨てる。
    'debug_timings': {},
    # デバッグメニューの既定の版（上の DEBUG_TIMINGS_DEFAULTS_VERSION）
    'debug_timings_defaults': DEBUG_TIMINGS_DEFAULTS_VERSION,
    # デバッグメニュー「候補の何回目で採ったかを集計」（respell_stats・2026-11-10 うにさん「デフォルトはオフ」）
    'debug_respell_stats': False,
    # 削除の記録（deletion_log.txt・2026-11-14 既定はオフ）。2026-11-17 にデバッグメニューの項目を外したので、
    # この値はもう見ない（CN_DELETION_LOG=1 の時だけ記録する）。保存済みの設定を読めるように名前だけ残す
    'debug_deletion_log': False,
    # デバッグメニュー「補正の段の使われ方を数える」（usage_counts・2026-11-20 うにさん「既定オフ。オフの間は数えない」）
    'debug_usage_counts': False,
    # 俯瞰（右ダブルクリック）の速い形・試作（overview_fast・2026-11-20 うにさん「作りを変えて試す」。既定は試作の方）
    'overview_fast': True,
}

# 古い設定ファイルからの読み替え。
# 以前は 2つ目のホットキーを「Ctrl+=」として 'equals' と呼んでいたが、
# JIS配列で実際に打つ組み合わせに合わせて 'minus'（Ctrl+Shift+-）に
# 改めた。既に「オフにする」と決めた人の意思を消さないよう、
# 古い名前で保存された値があればそのまま引き継ぐ。
_RENAMED = {
    'hotkey_equals_enabled': 'hotkey_minus_enabled',
}


class Settings:
    def __init__(self, path=None):
        self.path = path
        self.values = dict(DEFAULTS)
        if path and os.path.exists(path):
            self.load()

    def get(self, key):
        return self.values.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.values[key] = value

    def save(self, path=None):
        path = path or self.path
        if not path:
            return
        try:
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(self.values, f, ensure_ascii=False, indent=1)
            os.replace(tmp, path)
        except Exception:
            pass    # 保存できなくても既定値で動くので致命的ではない

    def load(self, path=None):
        path = path or self.path
        if not path or not os.path.exists(path):
            return
        try:
            # 壊れていたら元のファイルを別名で残してから既定値で動く（次の保存で消えないように）・BOM 付きも読む
            # （json_keep・CN_KEEP_BROKEN_JSON・CN_READ_JSON_BOM・2026-11-25）
            import json_keep
            data, _state = json_keep.read(path, want=dict)
        except Exception:
            return    # 壊れていても既定値のまま動く
        if not isinstance(data, dict):
            return
        # 先に古い名前を読む。同じファイルに新旧が両方あれば、
        # あとから読む新しい名前のほうが優先される。
        for old, new in _RENAMED.items():
            if old in data and isinstance(data[old], bool):
                self.values[new] = data[old]
        # 「すべての行に示す」は「カーソルのある行だけ」に反転した（2026-10-12）。
        if isinstance(data.get('ctrl_boundaries_all_rows'), bool):
            self.values['ctrl_boundaries_cursor_row_only'] = not data['ctrl_boundaries_all_rows']
        # 受け入れる値の一覧を持つ設定（真偽値ではないもの）。
        # ここに無い値が書かれていたら、既定値のまま動かす。
        allowed = {'layout': LAYOUT_CHOICES,
                   'input_method': INPUT_METHOD_CHOICES,
                   'keyboard_layout': KEYBOARD_LAYOUT_CHOICES,
                   'keyboard_shape': KEYBOARD_SHAPE_CHOICES,
                   'kana_layout': KANA_LAYOUT_CHOICES,
                   'romaji_ime': ('auto', 'ms_ime', 'google', 'atok'),
                   'memory_usage': MEMORY_CHOICES,
                   'theme': THEME_CHOICES,
                   'theme_light': LIGHT_THEMES,
                   'theme_dark': DARK_THEMES,
                   'decor': DECOR_CHOICES,
                   'decor_strength': DECOR_STRENGTH_CHOICES,
                   'decor_full': ('same',) + tuple(DECOR_CHOICES),
                   'decor_strength_full': ('same',) + tuple(DECOR_STRENGTH_CHOICES),
                   'language': ('', 'ja', 'en')}

        for key, default in DEFAULTS.items():
            if key not in data:
                continue
            value = data[key]
            # 既定値と同じ型で、決められた値のときだけ受け入れる。
            # 壊れた・古い形式の値で動きが変わらないようにする。
            if isinstance(default, bool):
                if isinstance(value, bool):
                    self.values[key] = value
            elif key in ('toolbar_order', 'toolbar_hidden', 'font_favorites'):
                if isinstance(value, list):
                    self.values[key] = [item for item in value if isinstance(item, str)][:100]
            elif key == 'f5_predict_lists':
                if isinstance(value, dict):
                    self.values[key] = {k: [x for x in v if isinstance(x, str) and x][:40]
                                        for k, v in value.items()
                                        if k in ('head_wide', 'head_narrow', 'end_wide', 'end_narrow')
                                        and isinstance(v, list)}
            elif key == 'recent_files':
                from recent_files import normalized
                self.values[key] = normalized(value)
            elif key == 'editor_font_family':
                self.values[key] = editor_font(value, DEFAULT_EDITOR_FONT[1])[0]
            elif key == 'editor_font_size':
                self.values[key] = editor_font(DEFAULT_EDITOR_FONT[0], value)[1]
            elif key == 'pos_font_multipliers':
                from pos_font import normalize_multipliers
                self.values[key] = normalize_multipliers(value)
            elif key in ('pos_font_colors', 'pos_font_colors_light'):
                from pos_font import normalize_colors
                self.values[key] = normalize_colors(
                    value, key == 'pos_font_colors')
            elif key == 'debug_timings':
                # 鍵だけ選んでおく（範囲は当てるときに debug_menu が見る）。
                # 壊れていれば空（＝すべて既定）。
                if isinstance(value, dict):
                    self.values[key] = {k: v for k, v in value.items()
                                        if isinstance(k, str) and type(v) is int}
            elif key in allowed:
                if value in allowed[key]:
                    self.values[key] = value
            elif key in ('pos_font_defaults', 'ctrl_boundaries_defaults', 'debug_timings_defaults'):
                continue    # 下で古い初期値を移してから新しい版にする
            elif isinstance(default, str):
                # 決められた候補を持たない文字列の設定
                # （説明書を書き出した印など）。文字列でありさえ
                # すれば受け入れる。
                if isinstance(value, str):
                    self.values[key] = value
        if data.get('pos_font_defaults') != POS_FONT_DEFAULTS_VERSION:
            _move_to_new_pos_defaults(self.values, data)
        if data.get('debug_timings_defaults') != DEBUG_TIMINGS_DEFAULTS_VERSION:
            # Once: a wait left at the old default goes to the new one (by leaving the saved value out)
            timings = dict(self.values.get('debug_timings') or {})
            for key, old in DEBUG_TIMINGS_OLD_DEFAULTS.items():
                if timings.get(key) == old:
                    timings.pop(key)
            self.values['debug_timings'] = timings
            self.values['debug_timings_defaults'] = DEBUG_TIMINGS_DEFAULTS_VERSION
        if data.get('ctrl_boundaries_defaults') != CTRL_BOUNDARIES_DEFAULTS_VERSION:
            # 印は Ctrl を押している間だけになったので一度オンにする
            # （2026-10-12 うにさん）。あとでオフにした人の設定は、新しい
            # 版で保存されるのでそのまま残る。
            self.values['show_ctrl_boundaries'] = True
            self.values['ctrl_boundaries_defaults'] = CTRL_BOUNDARIES_DEFAULTS_VERSION
        # 外見より前のファイル（`theme` が無い）は、ダークモードから配色を決める。
        # あれば配色が勝つ（`dark_mode` は配色から決まる）。
        if data.get('theme') not in THEME_CHOICES:
            self.values['theme'] = 'dark' if self.values.get('dark_mode') else 'light'
        theme = self.values['theme']
        self.values['dark_mode'] = theme in DARK_THEMES
        self.values['theme_dark' if theme in DARK_THEMES else 'theme_light'] = theme


def _move_to_new_pos_defaults(values, data):
    """古い版の初期値のままだった品詞だけ、今の初期値にする。

    版1では数詞が1.0倍、文字色はすべて空（変えない）だった。
    版2では名詞が1.0倍・色なし、記号が黄（とても明るい）、英字が色なし
    で、ライトモードの色はダークの色の濃さを反転して出していた。
    利用者が選び直した値はそのまま残す（ライトでは反転した色として）。"""
    from pos_font import (POS_FONT_DEFAULTS, POS_COLOR_DEFAULTS,
                          POS_COLOR_DEFAULTS_LIGHT, POS_CATEGORIES,
                          normalize_colors, palette_color, display_color)
    version = data.get('pos_font_defaults')
    if version == '5':
        _move_to_pos_defaults_6(values, data)
        values['pos_font_defaults'] = POS_FONT_DEFAULTS_VERSION
        return
    if version == '4':
        _move_to_pos_defaults_5(values, data)
        _move_to_pos_defaults_6(values, data)
        values['pos_font_defaults'] = POS_FONT_DEFAULTS_VERSION
        return
    if version == '3':
        _move_to_pos_defaults_4(values, data)
        _move_to_pos_defaults_5(values, data)
        _move_to_pos_defaults_6(values, data)
        values['pos_font_defaults'] = POS_FONT_DEFAULTS_VERSION
        return
    multipliers = dict(values.get('pos_font_multipliers') or {})
    old_colors = {key: '' for key in POS_CATEGORIES}
    if version == '2':
        old_colors.update({'数詞': palette_color('緑', 'とても明るい'),
                           '記号': palette_color('黄', 'とても明るい')})
    else:
        if multipliers.get('数詞') == 1.0:
            multipliers['数詞'] = POS_FONT_DEFAULTS['数詞']
    if multipliers.get('名詞') == 1.0:
        multipliers['名詞'] = POS_FONT_DEFAULTS['名詞']
    values['pos_font_multipliers'] = multipliers
    saved = data.get('pos_font_colors')
    saved = saved if isinstance(saved, dict) else {}
    colors = normalize_colors(saved)
    light = normalize_colors(None, False)
    for key in POS_CATEGORIES:
        if key == '冠詞' and key not in saved:
            # 冠詞 had no row of its own: it keeps what 連体詞 had, in both modes (2026-10-26)
            colors[key], light[key] = colors['連体詞'], light['連体詞']
            continue
        if key not in saved or colors[key] == old_colors[key]:
            colors[key] = POS_COLOR_DEFAULTS[key]
        elif colors[key] == POS_COLOR_DEFAULTS[key]:
            # 選んであった色が新しいダークの初期値と同じなら、ライトも
            # 新しい初期値にする（うにさんの設定は名詞＝緑・ごく明るい、
            # 英字・記号＝グレー・明るいを選んであり、反転だと名詞が
            # 緑・濃い、英字・記号がグレー・中間になってしまう）。
            pass
        else:
            # 選び直してあった色。ライトでは今まで見えていた色のまま。
            light[key] = display_color(colors[key], False)
    values['pos_font_colors'] = colors
    if not isinstance(data.get('pos_font_colors_light'), dict):
        values['pos_font_colors_light'] = light
    _move_to_pos_defaults_4(values, data)
    _move_to_pos_defaults_5(values, data)
    _move_to_pos_defaults_6(values, data)
    values['pos_font_defaults'] = POS_FONT_DEFAULTS_VERSION


def _move_to_pos_defaults_6(values, data):
    """版5の初期値のままだった倍率と本文の字の大きさ（11）だけ、版6の初期値にする（2026-11-01 うにさん・画像のとおり）。
    選び直した値は残す。色は変えない。"""
    from pos_font import POS_FONT_DEFAULTS
    multipliers = dict(values.get('pos_font_multipliers') or {})
    for key, old in POS_FONT_DEFAULTS_V5.items():
        if multipliers.get(key, old) == old:
            multipliers[key] = POS_FONT_DEFAULTS[key]
    values['pos_font_multipliers'] = multipliers
    if values.get('editor_font_size', V5_EDITOR_FONT_SIZE) == V5_EDITOR_FONT_SIZE:
        values['editor_font_size'] = DEFAULT_EDITOR_FONT[1]


def _move_to_pos_defaults_5(values, data):
    """版4までの設定に「助詞（複合）」を足す。今までは助詞の行で塗っていたので、助詞の色を選び直してあった
    ならそれを引き継ぐ。大きさは既定の 1.0倍（小さくしないための項目・2026-11-01 うにさん）。"""
    from pos_font import POS_FONT_DEFAULTS, COMPOUND_PARTICLE
    saved = data.get('pos_font_multipliers')
    saved = saved if isinstance(saved, dict) else {}
    multipliers = dict(values.get('pos_font_multipliers') or {})
    if COMPOUND_PARTICLE not in saved:
        multipliers[COMPOUND_PARTICLE] = POS_FONT_DEFAULTS[COMPOUND_PARTICLE]
    values['pos_font_multipliers'] = multipliers
    for name in ('pos_font_colors', 'pos_font_colors_light'):
        colors = values.get(name)
        kept = data.get(name)
        kept = kept if isinstance(kept, dict) else {}
        if isinstance(colors, dict) and COMPOUND_PARTICLE not in kept and kept.get('助詞'):
            colors = dict(colors)
            colors[COMPOUND_PARTICLE] = kept['助詞']
            values[name] = colors


def _move_to_pos_defaults_4(values, data):
    """版3までの初期値のままだった所だけ、版4の初期値にする（2026-11-01 うにさん）。

    助詞 1.0 → 0.9・その他英字 1.0 → 1.1・冠詞 1.0 → 0.9、その他英字の色 グレー・明るい（ライト: やや濃い）→
    藍・とても明るい（ライト: やや濃い）、本文の字の大きさ 10 → 11。前置詞は今まで助詞の行で塗っていたので、
    助詞を選び直してあった（大きさ・色）ならそれを引き継ぎ、そうでなければ前置詞の初期値。選び直した値は残す。"""
    from pos_font import (POS_FONT_DEFAULTS, POS_COLOR_DEFAULTS, POS_COLOR_DEFAULTS_LIGHT, PREPOSITION,
                          palette_color)
    saved = data.get('pos_font_multipliers')
    saved = saved if isinstance(saved, dict) else {}
    multipliers = dict(values.get('pos_font_multipliers') or {})
    particle = multipliers.get('助詞', 1.0)
    if PREPOSITION not in saved:
        multipliers[PREPOSITION] = particle if particle != 1.0 else POS_FONT_DEFAULTS[PREPOSITION]
    article = multipliers.get('冠詞', multipliers.get('連体詞', 1.0))
    for key, old in (('助詞', particle), ('英字', multipliers.get('英字', 1.0)), ('冠詞', article)):
        if old == 1.0:
            multipliers[key] = POS_FONT_DEFAULTS[key]
    values['pos_font_multipliers'] = multipliers
    for name, defaults, old in (('pos_font_colors', POS_COLOR_DEFAULTS, palette_color('グレー', '明るい')),
                                ('pos_font_colors_light', POS_COLOR_DEFAULTS_LIGHT,
                                 palette_color('グレー', 'やや濃い'))):
        colors = values.get(name)
        if not isinstance(colors, dict):
            continue
        colors = dict(colors)
        if colors.get('英字', old) == old:
            colors['英字'] = defaults['英字']
        kept = data.get(name)
        kept = kept if isinstance(kept, dict) else {}
        if PREPOSITION not in kept and kept.get('助詞'):
            colors[PREPOSITION] = kept['助詞']
        values[name] = colors
    if data.get('editor_font_size', OLD_EDITOR_FONT_SIZE) == OLD_EDITOR_FONT_SIZE:
        values['editor_font_size'] = DEFAULT_EDITOR_FONT[1]


def active_hotkeys(settings):
    """
    設定から、実際に登録すべきホットキーの一覧を返す。

    戻り値: [(名前, 組み合わせの説明), ...] 例: [('insert', 'Ctrl+Insert')]
    ホットキー登録処理（hotkeys.py）とは独立して、
    「どれを有効にするか」の判断だけを切り出してある。
    tkinter や OS のフック抜きでテストできるようにするため。

    なお、ここが返すのは「設定として有効か」であって、
    その回の起動中だけの一時解除は含まない（app.py が重ねて判断する）。
    """
    out = []
    if settings.get('hotkey_insert_enabled'):
        out.append(('insert', 'Ctrl+Insert'))
    if settings.get('hotkey_minus_enabled'):
        out.append(('minus', 'Ctrl+Shift+-'))
    if settings.get('hotkey_wordbook_enabled'):
        out.append(('wordbook', 'Ctrl+Alt+Insert / Ctrl+Alt+Shift+-'))
    return out


def effective_hotkeys(settings, suspended=()):
    """
    設定と一時解除を重ねて、実際に登録すべき名前の集合を返す。

    suspended: この起動の間だけ解除されている名前の集まり。

    「設定でオン」かつ「一時解除されていない」ものだけが有効。
    判断をこの1箇所に集めておくと、画面（tkinter）抜きで
    検証できる。app.py 側はこの結果をそのまま登録に流すだけにする。
    """
    suspended = set(suspended or ())
    return {name for name, _label in active_hotkeys(settings)
            if name not in suspended}
