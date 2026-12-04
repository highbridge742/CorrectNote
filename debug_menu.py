# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""デバッグメニュー（2026-10-18 うにさん）。補正が始まるまでの待ちと、タブの
ホイールの量・跳ね返り防止の待ちを、その場で縮めて試す窓。

待ちだけを変える。補正の答えは変えない。値は settings.json の
'debug_timings' に、既定と違うものだけを入れる（個人の語彙などには触らない）。

既定は、いまのコードの値（各モジュールの定数・CorrectNoteApp の定数）。
ここに数字を写さない（決めているのは最初の行）。モジュールの定数は、
保存に値があるときだけ書き換え、書き換える前の値を控えて戻す
（試験が定数を patch していても、保存が空なら触らない）。
スライダーの最大は既定、ただし持ち主に `<名前>_MAX` があればそれ（タブの
ホイール・2026-10-18 うにさん）。最小は処理が成り立つ最小値で、その理由を
項目ごとに書く。
"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import importlib
import tkinter as tk

_ZERO_STOPS = ('見に行く繰り返し。0 だと Tk の手が空かなくなり（空回り）、'
               '打鍵の描画と入力が止まる。1ms が下限')
_ZERO_WAITS = '0 でも答えが届くまでは出さない（出すのは答えを待つ）。0 は答えが来しだい出す'
_ZERO_ONCE = '1回きりの予約で繰り返さない。0 でも止まらない（Tk の次の回で走る）'
_ZERO_GUARD = '0 は跳ね返りの防止を切るだけで、処理は止まらない'

# (鍵, 名前, 持ち主, 名前, 単位, 最小, 最小の理由)
#   持ち主 'app' は CorrectNoteApp の定数（その窓のインスタンスへ当てる）。
#   それ以外はモジュール名（モジュールの定数へ当てる。読む側は呼ぶたびに引く）。
ITEMS = (
    ('ime_quiet', 'IME の確定から、補正を出すまでの待ち',
     'analysis_input', 'DISPLAY_QUIET_IME_MS', 'ms', 0, _ZERO_WAITS),
    ('key_quiet', '1字打ってから、補正を出すまでの待ち',
     'analysis_input', 'DISPLAY_QUIET_MS', 'ms', 0,
     _ZERO_WAITS + '（統合表示の自動反映では、打っている途中の語に入ることがある）'),
    ('busy_gap', '入力中に他の行の補正結果を認識する間隔',
     'app', 'ANALYZE_BUSY_GAP_MS', 'ms', 1, _ZERO_STOPS),
    ('poll', '補正結果を反映する間隔（入力中は無効）',
     'app', 'ANALYZE_POLL_MS', 'ms', 1, _ZERO_STOPS),
    ('busy_window', '最後の操作から、入力中とみなす長さ',
     'app', 'ANALYZE_BUSY_WINDOW_MS', 'ms', 0,
     '0 は「入力中とみなさない」だけで、処理は止まらない'),
    ('paint_gap', '見えている行の補正を、途中で出す間隔',
     'app', 'ANALYZE_PAINT_GAP_MS', 'ms', 0,
     '0 は行が片付くたびに出す（描き直しが増えるだけで、止まらない）'),
    ('follow_gap', '打った行を出したあと、周りの行を出す間隔',
     'app', 'ANALYZE_TYPED_FOLLOW_GAP_MS', 'ms', 0,
     '0 は行が片付くたびに出す（描き直しが増えるだけで、止まらない）'),
    ('ime_poll_active', 'IME の変換中を見張る間隔',
     'app', '_IME_POLL_ACTIVE_MS', 'ms', 1, _ZERO_STOPS),
    ('ime_poll_idle', 'IME の変換が始まったかを見張る間隔',
     'app', '_IME_POLL_IDLE_MS', 'ms', 1, _ZERO_STOPS),
    ('bg_gap', '裏のタブの補正を始めるまで',
     'app', 'ANALYZE_BG_GAP_MS', 'ms', 0,
     _ZERO_ONCE + '。そのあとの繰り返しには別の下限（25ms）がある'),
    ('quick_quiet', '簡易入力：打ってから、補正を出すまでの待ち',
     'quick_analysis', 'DISPLAY_QUIET_MS', 'ms', 0, _ZERO_WAITS),
    ('tab_wheel_step', 'タブを切り替えるホイールの量（1目盛り＝120）',
     'app', 'TAB_WHEEL_STEP', '', 1,
     '0 だと量を貯めずに毎回切り替わり、1 と同じになる（量0の知らせは先に捨てる）。1 が下限'),
    ('tab_wheel_same', 'タブを切り替えたあと、同じ向きを受け付けるまで',
     'app', 'TAB_WHEEL_SAME_MS', 'ms', 0, _ZERO_GUARD),
    ('tab_wheel_reverse', 'タブを切り替えたあと、逆向きを無視する間',
     'app', 'TAB_WHEEL_REVERSE_MS', 'ms', 0, _ZERO_GUARD),
    # 「右ボタンを離したあと、逆向きを無視する間」（tab_wheel_release）は外した
    # （2026-10-19 うにさん。離したあとも上の「逆向き」で抑える）。保存に残った鍵は
    # normalize が読み飛ばす。
    # 表示の倍率（2026-10-23 うにさん。待ちではないが、ここで試して決める）
    ('copy_emphasis', 'コピーした範囲（行の一部だけのとき）の文字の大きさ',
     'app', 'COPY_EMPHASIS_PERCENT', '%', 100, '100％は元の大きさ（大きくしない）。それより小さくはしない'),
    # 再入力変換で開いている範囲（2026-11-23 うにさん「再入力変換中の範囲を、フォントサイズ1.4倍にして、パラメータに出す」）
    ('reinput_emphasis', '再入力変換で開いている範囲の文字の大きさ',
     'app', 'REINPUT_EMPHASIS_PERCENT', '%', 100, '100％は元の大きさ（大きくしない）。それより小さくはしない'),
    ('find_emphasis', '検索の窓が出ている間の、見つかった文字の大きさ',
     'app', 'FIND_EMPHASIS_PERCENT', '%', 100, '100％は元の大きさ（大きくしない）。それより小さくはしない'),
    ('copy_frame_scale', 'コピーした範囲の白い枠：縮み始める大きさ',
     'app', 'COPY_FRAME_START_PERCENT', '%', 100, '100％は縮まない（はじめから本来の大きさ）'),
    ('copy_frame_ms', 'コピーした範囲の白い枠：本来の大きさへ縮むまで',
     'app', 'COPY_FRAME_MS', 'ms', 0, '0 は縮む動きなしで、すぐ本来の大きさに出す'),
    ('copy_frame_width', 'コピーした範囲の白い枠：線の太さ',
     'app', 'COPY_FRAME_WIDTH', 'px', 1, '0 だと線が見えない。1px が下限'),
    ('quote_tint', '引用モードの間の、メモ欄・簡易入力の地の色の濃さ',
     'app', 'QUOTE_TINT_PERCENT', '%', 0, '0 は地の色を変えない（ボタンの色だけ）'),
    # タブのバックアップ（2026-10-23 うにさん「1タブにつき残す数はパラメータ（既定5、0〜20、0なら作らない）」）
    ('backup_keep', 'タブのバックアップを、1タブにつき残す数',
     'app', 'BACKUP_KEEP', '件', 0, '0 はバックアップを作らない'),
    # 手動のバックアップ（2026-10-23 うにさん「n の既定は5、範囲は0〜20。0なら項目を灰色に」）
    ('backup_manual_keep', '手動のバックアップを、1タブにつき残す数',
     'app', 'BACKUP_MANUAL_KEEP', '件', 0, '0 はファイルメニューの「手動でバックアップを作成」を灰色にする'),
    # 紫の所の読み直しで候補を補正に通す回数の上限（2026-11-10 うにさん「11回という回数をパラメータに出す」）。
    # 本体の odd_respell.ATTEMPT_LIMIT に当て、解析の子へは頼むたびに渡す（analysis_worker.respell_setting）。
    # これだけは補正の答えが変わりうる（少なくすると、後ろの候補を試さない）
    ('respell_attempts', '紫の所の読み直し：候補を補正に通す回数の上限',
     'odd_respell', 'ATTEMPT_LIMIT', '回', 0,
     '0 は上限なし。少なくすると速くなるが、後ろの候補で直る行は直らなくなる（答えが変わる）。'
     '既定の 8 は 2026-11-13 うにさんの指定（11-10 の 6 から上げた）'),
    # タブの名前を切る時の、いちばん短い幅（2026-11-16 うにさん「文字数の下限は全角6文字、半角のみなら12文字。デバッグ
    # パラメータに出して」）。全角＝2・半角＝1 で数える。全部のタブが窓に収まらない時だけ切る（tab_label）
    ('tab_name_min', 'タブの名前を切る時の、いちばん短い幅（全角1字＝2・半角1字＝1）',
     'tab_label', 'MIN_WIDTH', '', 2, '全角1字（幅2）より短くはしない'),
    # タイトルと目次の字の大きさ（2026-11-16 うにさん）。変えたらその場で付け直す（apply の終わり・refresh_sizes）
    ('title_size', 'タイトルの字の大きさ',
     'title_toc', 'TITLE_SIZE', 'pt', 8, '8pt より小さくはしない（本文より小さい題は読みにくい）'),
    ('toc_size', '目次の字の大きさ（0 は本文の字の大きさから決める）',
     'title_toc', 'TOC_POINT', 'pt', 0, '0 は今の決め方（本文の字の 0.85 倍＋1・9〜12pt）'),
    # 長押しで語を選ぶまでの時間（2026-11-18 うにさん・drag_move）
    ('long_press', '長押しで語を選ぶまでの時間',
     'drag_move', 'LONGPRESS_MS', 'ms', 100, '100ms より短いと、ふつうのクリックで選んでしまう'),
    ('drag_edge', '選んだ範囲の端で、掴まずに今までのクリックにする幅',
     'drag_move', 'EDGE_PX', 'px', 1, '字の幅の 1/4 より広くはしない'),
    # ドラッグで移す間、欄の上端・下端で送り続ける（2026-11-20 うにさん）
    ('drag_scroll_band', 'ドラッグで移す時に、端で送り続ける帯の幅（0 は1行の高さ）',
     'drag_move', 'AUTOSCROLL_BAND_PX', 'px', 0, '0 は本文の字の1行の高さ'),
    ('drag_scroll_ms', 'ドラッグで移す時に、端で送る間隔',
     'drag_move', 'AUTOSCROLL_MS', 'ms', 10, '10ms より短くはしない'),
    # オンマウスの候補を入力カーソルの近くに限定する時の上下の行数（2026-11-23 うにさん「デフォルトを10。上限は100」）。
    # 効くのはオプションの「オンマウスで候補を出すのは入力カーソルの近くに限定」がオンの時だけ
    ('hover_near_rows', 'オンマウスで候補を出す範囲：入力カーソルの上下の行数（近くに限定がオンの時）',
     'auto_candidates', 'HOVER_NEAR_ROWS', '行', 0, '0 は入力カーソルの行だけ'),
    # ルーラーと最終行の下の二重罫線の太さ（2026-11-20 うにさん「見えにくい」）
    ('ruler_width', 'ルーラーの線の太さ',
     'editor_guides', 'RULER_WIDTH', 'px', 1, '目次と本文の境目の線は約3px'),
    ('end_rule_width', '最終行の下の二重罫線：線の太さ',
     'app', 'END_RULE_WIDTH', 'px', 1, ''),
    ('end_rule_gap', '最終行の下の二重罫線：2本の間',
     'app', 'END_RULE_GAP', 'px', 0, ''),
    # 俯瞰でブックマークのある行の字（2026-11-20 うにさん「縮小時に、ブックマークがある行は、一回り大きく」）
    ('overview_bookmark', '俯瞰でブックマークのある行の字の大きさ',
     'overview_fast', 'BOOKMARK_SIZE', 'pt', 5, '俯瞰の字は 5pt'),
    # タイピング検査（2026-11-24 23:33Z うにさん「以下をパラメータに出して」）。次の文から効く
    ('typing_per_kana', 'タイピング検査：制限時間（かな1字あたり）',
     'typing_check', 'TIMER_PER_KANA_MS', 'ms', 200, '0.6秒＝600ms'),
    ('typing_show_after', 'タイピング検査：決定の後、入力文を出すまでの待ち',
     'typing_check', 'SHOW_TYPED_AFTER_MS', 'ms', 0, ''),
    ('typing_please', 'タイピング検査：次の文が出た時の「どうぞ」の絵の長さ',
     'typing_check', 'PLEASE_MS', 'ms', 0, ''),
    # 決定後の時間（2026-11-29 03:45Z うにさん「どちらも上限を4000」）。上限は typing_check の *_MAX
    ('typing_score_after', 'タイピング検査：決定の後、スコアを足すまでの待ち',
     'typing_check', 'SCORE_ADD_DELAY_MS', 'ms', 0, '0 は補正の答えが来たらすぐ'),
    ('typing_hold_typed', 'タイピング検査：入力文を出してから次の例題までの時間',
     'typing_check', 'HOLD2_MS', 'ms', 0, ''),
)
# 持ち主に `<名前>_MAX` が無い項目の上限（既定が 0＝上限なしの項目は、既定を上限にできない）
_MAX = {'respell_attempts': 30}
# コードの定数ではなく、ここで決める既定（2026-11-10 うにさん「6で進めて」）。この項目は、保存に無くても
# いつも当てる（apply）。持ち主の定数の既定が別の値でも、本体と子へ渡る値（analysis_worker.respell_setting）は
# いつもこの値か保存した値になる
# 2026-11-13 うにさん「手のずれの優先度を下げて、回数は増やしてもいいが抑えてください」を受けて 6→8
_DEFAULT = {'respell_attempts': 8}
KEYS = tuple(item[0] for item in ITEMS)
# 窓の見出し（その鍵の項目の前に出す・2026-10-18 うにさん）。2つ目からは前に1行あける。
# 打鍵から計算を始めるまで・下準備と打った行を見に行く間隔（1ms／5ms）の4項目は、
# うにさんの指定で窓から外した（コードの値はそのまま）。
SECTIONS = (('ime_quiet', '【解析】'), ('tab_wheel_step', '【タブ移動】'), ('copy_emphasis', '【表示】'),
            ('backup_keep', '【保存】'), ('respell_attempts', '【紫の所の読み直し】'),
            ('tab_name_min', '【タブの名前】'), ('title_size', '【タイトルと目次】'), ('long_press', '【マウス】'),
            ('ruler_width', '【線】'), ('typing_per_kana', '【タイピング検査】'))
_BY_KEY = {item[0]: item for item in ITEMS}
_ORIGINAL = {}   # 書き換えたモジュールの定数の、書き換える前の値


def _owner(owner, app=None):
    if owner == 'app':
        if app is not None:
            return type(app)
        import sys
        # exe では app.py が __main__ として動く。もう一度 import しない。
        for name in ('app', '__main__'):
            module = sys.modules.get(name)
            if module is not None and hasattr(module, 'CorrectNoteApp'):
                return module.CorrectNoteApp
        return importlib.import_module('app').CorrectNoteApp
    return importlib.import_module(owner)


def default(key, app=None):
    """コードに書いてある値（窓の値は、クラスの定数を見る）。"""
    _, _, owner, name, _, _, _ = _BY_KEY[key]
    if key in _DEFAULT:
        return _DEFAULT[key]
    if key in _ORIGINAL:
        return _ORIGINAL[key]
    return int(getattr(_owner(owner, app), name))


def minimum(key):
    return _BY_KEY[key][5]


def maximum(key, app=None):
    """スライダーの上限。持ち主に `<名前>_MAX` があればそれ、無ければ既定。"""
    _, _, owner, name, _, _, _ = _BY_KEY[key]
    if key in _MAX:
        return _MAX[key]
    high = getattr(_owner(owner, app), name + '_MAX', None)
    return default(key, app) if high is None else int(high)


def clamp(key, value, app=None):
    return max(minimum(key), min(maximum(key, app), int(value)))


def parse(key, text, app=None):
    """入力欄の文字を値にする。数でなければ None（受け付けない）、範囲の外は丸める。"""
    try:
        value = int(str(text).strip())
    except (TypeError, ValueError):
        return None
    return clamp(key, value, app)


def normalize(saved, app=None):
    """保存された値のうち、知っている鍵で、整数で、範囲の中のものだけ残す。
    既定と同じ値は残さない（既定に戻したのと同じ）。"""
    out = {}
    if not isinstance(saved, dict):
        return out
    for key, value in saved.items():
        if key not in _BY_KEY or type(value) is not int:
            continue
        try:
            low, high = minimum(key), maximum(key, app)
            usual = default(key, app)
        except Exception:
            continue
        if low <= value <= high and value != usual:
            out[key] = value
    return out


def values(app):
    saved = normalize(app.settings.get('debug_timings'), app)
    return {key: saved.get(key, default(key, app)) for key in KEYS}


def apply(app, saved=None):
    """全部の項目を当てる（保存に無いものは既定へ戻す）。"""
    saved = normalize(app.settings.get('debug_timings') if saved is None else saved, app)
    for key in KEYS:
        _, _, owner, name, _, _, _ = _BY_KEY[key]
        if owner == 'app':
            if key in saved:
                setattr(app, name, saved[key])
            else:
                app.__dict__.pop(name, None)
            continue
        if key in _DEFAULT:
            # 既定をここで決める項目は、保存に無くても当てる（持ち主の定数の既定と食い違わないように）
            module = _owner(owner)
            _ORIGINAL.setdefault(key, int(getattr(module, name)))
            setattr(module, name, saved.get(key, _DEFAULT[key]))
            continue
        if key not in saved and key not in _ORIGINAL:
            continue        # 変えていない項目のモジュールは読み込まない（起動を重くしない）
        module = _owner(owner)
        if key in saved:
            _ORIGINAL.setdefault(key, int(getattr(module, name)))
            setattr(module, name, saved[key])
        elif key in _ORIGINAL:
            setattr(module, name, _ORIGINAL.pop(key))
    # タイトル・目次の字の大きさ・タブの名前の下限は、その場で付け直す（2026-11-16）
    toc = getattr(app, '_title_toc', None)
    if toc is not None and hasattr(toc, 'refresh_sizes'):
        try:
            toc.refresh_sizes()
        except Exception:
            _quiet('debug_menu.apply#1')
    fit = getattr(app, '_queue_tab_fit', None)
    if fit is not None and getattr(app, '_tab_widgets', None):
        try:
            app._tab_char_limit = None
            fit()
        except Exception:
            _quiet('debug_menu.apply#2')


def set_value(app, key, value, save=True):
    """1項目を変えて、すぐ当てる。既定と同じなら保存から外す。"""
    value = clamp(key, value, app)
    try:
        before = normalize(app.settings.get('debug_timings'), app).get(key, default(key, app))
    except Exception:
        before = None
    saved = normalize(app.settings.get('debug_timings'), app)
    if value == default(key, app):
        saved.pop(key, None)
    else:
        saved[key] = value
    # DEFAULTS の {} を共有しないよう、いつも新しい辞書を入れる
    app.settings.set('debug_timings', dict(saved))
    apply(app, saved)
    if save:
        app.settings.save()
    try:        # バックアップの数を0件にした: 今あるバックアップも消すか確かめる（backup_purge・CN_BACKUP_ZERO_PURGE）
        import backup_purge
        backup_purge.changed(app, key, before, value)
    except Exception:
        _quiet('debug_menu.set_value#1')
    return value


def slider_drag_on(environ=None):
    """スライダーの溝を押したら、つまみをそこへ動かしてそのまま引ける形（CN_DEBUG_SLIDER_DRAG=0 で前の形）。"""
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_DEBUG_SLIDER_DRAG') != '0'


def no_reset_close_on(environ=None):
    """下の「すべてデフォルトに戻す」「閉じる」を出さない（2026-11-23 うにさん・窓の×で閉じる）。
    CN_DEBUG_NO_RESET_CLOSE=0 で前の形。"""
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_DEBUG_NO_RESET_CLOSE') != '0'


def jump_and_drag(event):
    """溝（つまみの外）を押した時: Tk の Windows の作りでは1目盛り動くだけで、そのまま横へ引いても動かなかった
    （2026-11-23 うにさん「デバッグのスライダーが動かしづらくなった。クリックしてすぐ左右にドラッグしても動かない」）。
    押した所の値へつまみを動かし、つまみを押したのと同じ形で引き始める。つまみの上を押した時は今までどおり。"""
    w = event.widget
    try:
        if str(w.cget('state')) == 'disabled' or str(w.identify(event.x, event.y)) == 'slider':
            return None
        w.set(float(w.tk.call(w._w, 'get', event.x, event.y)))
        w.update_idletasks()
        w.tk.call('tk::ScaleButtonDown', w._w, event.x, event.y)
    except tk.TclError:
        return None
    return 'break'


# 窓の高さ（2026-11-23 うにさん「デバッグメニューの上にボタンが入った分、パラメータが縦に狭いので、ウインドウを縦に広げて。
# 最小化ボタンも付ける」）。前は 640x620 で transient（Windows では transient の窓に最小化ボタンが出ない）。
# 新しい既定は 880。本体のあるモニターの作業領域（タスクバーを除く）の高さから枠のぶんを引いた所で上限。
# CN_DEBUG_WINDOW_TALLER=0 で前の形
OLD_HEIGHT = 620
WINDOW_HEIGHT = 880


def taller_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_DEBUG_WINDOW_TALLER') != '0'


def window_height(app, height=None):
    """窓の中身の高さ（作業領域に収まる所まで・前の既定より小さくはしない）。"""
    import sys
    height = WINDOW_HEIGHT if height is None else int(height)
    root = getattr(app, 'root', None)
    limit = None
    mod = sys.modules.get(type(app).__module__)
    try:
        area = mod.monitor_work_area(root.winfo_rootx() + root.winfo_width() // 2,
                                     root.winfo_rooty() + root.winfo_height() // 2)
        frame = mod.window_frame_size(root)
        if area:
            limit = area[3] - area[1] - frame[1]
    except Exception:
        limit = None
    if limit is None:
        try:
            limit = root.winfo_screenheight() - 80
        except Exception:
            limit = height
    return max(min(height, int(limit)), min(OLD_HEIGHT, int(limit)))


def open_window(app, colors=None):
    """項目ごとに 名前・数値の欄・スライダー・「デフォルトに戻す」を並べた窓。"""
    colors = dict(colors or {})
    bg = colors.get('bg', '#f6f4ee')
    ink = colors.get('ink', '#1c2b2d')
    muted = colors.get('muted', '#8a8577')
    panel = colors.get('panel', bg)
    old = getattr(app, '_debug_window', None)
    if old is not None:
        try:
            if old.winfo_exists():
                old.deiconify()
                old.lift()
                old.focus_set()
                return old
        except tk.TclError:
            pass
    dlg = tk.Toplevel(app.root)
    app._debug_window = dlg
    dlg.title('デバッグメニュー')
    dlg.configure(bg=bg)
    taller = taller_on()
    if not taller:
        try:
            dlg.transient(app.root)
        except tk.TclError:
            pass
    place = getattr(app, '_place_dialog', None)
    if place is not None:
        place(dlg, 640, window_height(app) if taller else OLD_HEIGHT)
    tk.Label(dlg, text='補正が始まるまでの待ち（とタブのホイール・表示の倍率）を、その場で変えて試せます。'
             '待ちの最大はおおむね今の既定です。補正の答えは変わりません。',
             bg=bg, fg=ink, justify='left', wraplength=600,
             font=('Yu Gothic UI', 9)).pack(anchor='w', padx=12, pady=(10, 6))
    # 補正の段の使われ方（usage_counts・2026-10-24）
    # 2026-11-20 うにさん「他の記録の項目と同じ形のチェックボックスを付ける（既定オフ。オフの間は数えない＝処理を軽く）」
    usage_on = tk.BooleanVar(master=dlg, value=bool(app.settings.get('debug_usage_counts')))
    usage_row = tk.Frame(dlg, bg=bg)
    usage_row.pack(anchor='w', padx=12, pady=(0, 6))
    tk.Checkbutton(usage_row, text='補正の段の使われ方を数える（オフの間は数えない）',
                   variable=usage_on, command=lambda: choose_usage_counts(app, usage_on.get()),
                   bg=bg, fg=ink, selectcolor=panel, activebackground=bg,
                   font=('Yu Gothic UI', 9)).pack(side='left')
    tk.Button(usage_row, text='補正の段の使われ方…', command=lambda: open_usage_window(app, colors)).pack(
        side='left', padx=(8, 0))
    dlg._usage_on = usage_on
    # 俯瞰の速い形の項目は外した（2026-11-23 うにさん「デバッグメニューから俯瞰の項目を削除し、チェックオンとして以降処理します」）。
    # いつも速い形（overview_fast.enabled）。CN_OVERVIEW_FAST=0 の時だけ今の形
    # 候補の何回目で採ったかの集計（2026-11-10 うにさん「チェックボックスを用意。デフォルトはオフ」）
    import respell_stats
    rank_on = tk.BooleanVar(master=dlg, value=bool(app.settings.get(respell_stats.SETTING)))
    rank_row = tk.Frame(dlg, bg=bg)
    rank_row.pack(anchor='w', padx=12, pady=(0, 6))
    tk.Checkbutton(rank_row, text='候補の何回目で採ったかを集計（8回目以降で採った行は元の行も残す）',
                   variable=rank_on, command=lambda: choose_rank_stats(app, rank_on.get()),
                   bg=bg, fg=ink, selectcolor=panel, activebackground=bg,
                   font=('Yu Gothic UI', 9)).pack(side='left')
    tk.Button(rank_row, text='集計を見る…', command=lambda: open_rank_window(app, colors)).pack(
        side='left', padx=(8, 0))
    dlg._rank_on = rank_on
    # F5 の予測の記号の並べ方（打つ手間の表・f5_predict.EFFORT）。2026-11-21 うにさん「自動で並べ替えはしないので、ボタンと
    # 判定は不要です」: ボタンを外した。CN_F5_FIXED_ORDER=0 で前の形（ボタンを出す）
    import f5_predict
    if not f5_predict.fixed_order():
        tk.Button(dlg, text='F5 予測の記号の手間…', command=lambda: open_f5_effort_window(app, colors)).pack(
            anchor='w', padx=12, pady=(0, 6))
    # 行の状態（字の中身は出さない・読むだけ・row_state・2026-11-20）。CN_ROW_STATE_TOOL=0 で出さない
    import row_state
    if row_state.enabled():
        tk.Button(dlg, text='行の状態…', command=lambda: row_state.open_window(app, colors)).pack(
            anchor='w', padx=12, pady=(0, 6))
    # タイピング検査（typing_check・2026-11-24 うにさん「デバッグ用に、タイピング検査を追加」）。CN_TYPING_CHECK=0 で出さない
    import typing_check
    if typing_check.enabled():
        dlg._typing_check_button = tk.Button(dlg, text='タイピング検査…',
                                             command=lambda: typing_check.open_window(app, colors))
        dlg._typing_check_button.pack(anchor='w', padx=12, pady=(0, 6))
    # 削除の記録（deletion_log.txt）の項目は外した（2026-11-17 うにさん「直近で起きていないので、項目を外してください」）。
    # 記録は CN_DELETION_LOG=1 の時だけ（app._deletion_log_on）
    # 解析の記録（項目48-LO・メモリの中の最新40件）。2026-11-09 うにさん「再解析のデバッグは一旦外したまま……一旦外して」：
    # 窓のボタンは CN_DEBUG_TOOLS=1 の時だけ出す（記録そのものはメモリの中だけで、そのまま取っている）
    import os as _os_trace
    import sys as _sys_trace
    # 2026-11-14 うにさん「全体に再解析が入るチェックを開発側に適用して」: 開発版（frozen でない時）では CN_DEBUG_TOOLS に
    # 関わらず出す。EXE・Store 版は今のまま CN_DEBUG_TOOLS=1 の時だけ
    if _os_trace.environ.get('CN_DEBUG_TOOLS') == '1' or not getattr(_sys_trace, 'frozen', False):
        tk.Button(dlg, text='解析の記録…', command=lambda: open_trace_window(app, colors)).pack(
            anchor='w', padx=12, pady=(0, 6))
    # スクロールの記録（2026-11-07・本文の欄の一番上の行が変わった時の行番号と関数の名前だけ。本文は残さない）。
    # 2026-11-09 うにさん「外すのは、デバッグの中のスクロール項目だけ」：CN_DEBUG_TOOLS=1 の時だけ出す
    import os as _os
    import scroll_trace
    trace_on = tk.BooleanVar(master=dlg, value=scroll_trace.enabled(app))

    def toggle_trace():
        if not scroll_trace.choose(app, trace_on.get()) and trace_on.get():
            trace_on.set(False)
    if _os.environ.get('CN_DEBUG_TOOLS') == '1':
      tk.Checkbutton(dlg, text='スクロールの記録を取る（tools_local\\scroll_trace に行番号と関数の名前だけ・切ると次の起動も切り）',
                   variable=trace_on, command=toggle_trace, bg=bg, fg=ink, selectcolor=panel,
                   activebackground=bg, font=('Yu Gothic UI', 9)).pack(anchor='w', padx=12, pady=(0, 6))
    outer = tk.Frame(dlg, bg=bg)
    outer.pack(fill='both', expand=True, padx=(12, 0), pady=(0, 6))
    canvas = tk.Canvas(outer, bg=bg, highlightthickness=0)
    bar = tk.Scrollbar(outer, orient='vertical', command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    canvas.pack(side='left', fill='both', expand=True)
    body = tk.Frame(canvas, bg=bg)
    canvas.create_window((0, 0), window=body, anchor='nw')
    body.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))

    def wheel(event):
        try:
            canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        except tk.TclError:
            pass
        return 'break'
    dlg.bind('<MouseWheel>', wheel)
    current = values(app)
    rows = {}
    pending = [None]

    def save_now():
        pending[0] = None
        app.settings.save()

    def save_soon():
        # スライダーを引いている間に何度も書かない（当てるのは、すぐ）
        if pending[0] is not None:
            try:
                dlg.after_cancel(pending[0])
            except tk.TclError:
                pass
        pending[0] = dlg.after(400, save_now)
    headings = dict(SECTIONS)
    row = 0
    for key, label, _owner_name, _name, unit, low, reason in ITEMS:
        if key in headings:
            tk.Label(body, text=headings[key], bg=bg, fg=ink,
                     font=('Yu Gothic UI', 11, 'bold')).grid(
                         row=row, column=0, sticky='w', pady=((0 if row == 0 else 18), 6))
            row += 1
        high = maximum(key, app)
        usual = default(key, app)
        frame = tk.Frame(body, bg=bg)
        frame.grid(row=row, column=0, sticky='ew', pady=(0, 8))
        row += 1
        span = '%d〜%d%s（既定 %d%s）' % (low, high, unit, usual, unit)
        tk.Label(frame, text=label, bg=bg, fg=ink,
                 font=('Yu Gothic UI', 10, 'bold')).grid(row=0, column=0, columnspan=4, sticky='w')
        text = tk.StringVar(master=dlg, value=str(current[key]))
        number = tk.IntVar(master=dlg, value=current[key])
        fixed = low >= high
        entry = tk.Entry(frame, textvariable=text, width=7, bg=panel, fg=ink,
                         justify='right', relief='flat', highlightthickness=1)
        entry.grid(row=1, column=0, sticky='w', padx=(0, 6))
        scale = tk.Scale(frame, from_=low, to=high if not fixed else low + 1, orient='horizontal',
                         variable=number, showvalue=False, length=300, resolution=1,
                         bg=bg, fg=ink, highlightthickness=0, troughcolor=panel)
        scale.grid(row=1, column=1, sticky='w')
        button = tk.Button(frame, text='デフォルトに戻す')
        button.grid(row=1, column=2, sticky='w', padx=(8, 0))
        tk.Label(frame, text=span, bg=bg, fg=muted,
                 font=('Yu Gothic UI', 8)).grid(row=1, column=3, sticky='w', padx=(8, 0))
        tk.Label(frame, text='最小の理由：' + reason, bg=bg, fg=muted, justify='left',
                 wraplength=600, font=('Yu Gothic UI', 8)).grid(
                     row=2, column=0, columnspan=4, sticky='w')
        if fixed:
            entry.configure(state='disabled')
            scale.configure(state='disabled')
        rows[key] = dict(text=text, number=number, entry=entry, scale=scale, button=button)

        def commit(value, key=key, text=text, number=number):
            value = set_value(app, key, value, save=False)
            save_soon()
            text.set(str(value))
            if number.get() != value:
                number.set(value)
            return value

        # commit は既定の引数で縛る（ループの最後の行のものを呼ばないように）
        def from_scale(raw, commit=commit):
            try:
                commit(int(float(raw)))
            except (TypeError, ValueError, tk.TclError):
                pass

        def from_entry(event=None, key=key, text=text, commit=commit):
            value = parse(key, text.get(), app)
            if value is None:
                # 数でなければ受け付けない（いまの値へ戻す）
                text.set(str(values(app)[key]))
                return 'break'
            commit(value)
            return 'break'

        def reset(key=key, commit=commit):
            commit(default(key, app))
        scale.configure(command=from_scale)
        if slider_drag_on() and not fixed:
            scale.bind('<ButtonPress-1>', jump_and_drag)
        entry.bind('<Return>', from_entry)
        entry.bind('<FocusOut>', from_entry)
        button.configure(command=reset)
        rows[key]['reset'] = reset
        rows[key]['from_entry'] = from_entry

    def reset_all():
        for key in KEYS:
            rows[key]['reset']()
    if not no_reset_close_on():
        foot = tk.Frame(dlg, bg=bg)
        foot.pack(fill='x', padx=12, pady=(0, 10))
        tk.Button(foot, text='すべてデフォルトに戻す', command=reset_all).pack(side='left')
        tk.Button(foot, text='閉じる', command=dlg.destroy).pack(side='right')

    def forget(event=None):
        if event is None or event.widget is dlg:
            if pending[0] is not None:
                try:
                    dlg.after_cancel(pending[0])
                except tk.TclError:
                    pass
                save_now()
            if getattr(app, '_debug_window', None) is dlg:
                app._debug_window = None
    dlg.bind('<Destroy>', forget, add='+')
    dlg._debug_rows = rows
    dlg._debug_reset_all = reset_all
    return dlg


USAGE_HEADINGS = ('効果があった段', '使われたが効果がなかった段', '使われていない段')


def usage_text():
    """usage_counts.table() の3つの分け方を、窓に出す文にする（段の名前と数だけ）。"""
    import usage_counts
    try:
        usage_counts.install()          # 呼ばれていない段も名前で並ぶように（答えは変えない）
    except Exception:
        _quiet('debug_menu.usage_text#1')
    parts = ['数える単位は1行（同じ行で何度呼ばれても1回）。called＝呼ばれた行・used＝働いた行・'
             'effect＝その直しが答えに残った行。']
    for heading, rows in zip(USAGE_HEADINGS, usage_counts.table()):
        parts.append('')
        parts.append('【%s】 %d' % (heading, len(rows)))
        for name, called, used, effect in rows:
            parts.append('  %-48s called %7d  used %7d  effect %7d' % (name, called, used, effect))
    return '\n'.join(parts)


def trace_text(app):
    """解析の記録（app._analyze_trace）。時刻・きっかけ・行数・理由の分類だけで、本文は入らない。"""
    rows = getattr(app, '_analyze_trace', None) or []
    return '\n'.join(rows) if rows else '記録はまだありません。'


def open_trace_window(app, colors=None):
    """解析の記録を見るだけの窓（2026-11-05「全体に未解析の印」が出た時に、理由を見るため）。"""
    colors = dict(colors or {})
    bg = colors.get('bg', '#f6f4ee')
    ink = colors.get('ink', '#1c2b2d')
    panel = colors.get('panel', bg)
    old = getattr(app, '_trace_window', None)
    if old is not None:
        try:
            if old.winfo_exists():
                old.destroy()
        except tk.TclError:
            pass
    dlg = tk.Toplevel(app.root)
    app._trace_window = dlg
    dlg.title('解析の記録')
    dlg.configure(bg=bg)
    place = getattr(app, '_place_dialog', None)
    if place is not None:
        place(dlg, 760, 420)
    bar = tk.Scrollbar(dlg)
    bar.pack(side='right', fill='y')
    text = tk.Text(dlg, bg=panel, fg=ink, relief='flat', wrap='none', font=('Consolas', 9),
                   yscrollcommand=bar.set)
    bar.configure(command=text.yview)
    text.pack(side='left', fill='both', expand=True)
    text.insert('1.0', trace_text(app))
    text.see('end')
    text.configure(state='disabled')
    dlg._trace_text = text
    return dlg


def choose_rank_stats(app, on):
    """集計のオン・オフ（設定に残す。本体の odd_respell に当て、子へは頼むたびに渡る）。"""
    import respell_stats
    app.settings.set(respell_stats.SETTING, bool(on))
    try:
        app.settings.save()
    except Exception:
        _quiet('debug_menu.choose_rank_stats#1')
    import odd_respell
    odd_respell.set_rank_stats(bool(on))


def open_rank_window(app, colors=None):
    """候補の何回目で採ったか（rank・tried の表と、8回目以降の行の一覧）を見る窓。「消す」で集計を空にする。"""
    import respell_stats
    colors = dict(colors or {})
    bg = colors.get('bg', '#f6f4ee')
    ink = colors.get('ink', '#1c2b2d')
    panel = colors.get('panel', bg)
    old = getattr(app, '_rank_window', None)
    if old is not None:
        try:
            if old.winfo_exists():
                old.destroy()
        except tk.TclError:
            pass
    dlg = tk.Toplevel(app.root)
    app._rank_window = dlg
    dlg.title('候補の何回目で採ったか')
    dlg.configure(bg=bg)
    place = getattr(app, '_place_dialog', None)
    if place is not None:
        place(dlg, 760, 560)
    foot = tk.Frame(dlg, bg=bg)
    foot.pack(side='bottom', fill='x', padx=12, pady=(4, 10))
    bar = tk.Scrollbar(dlg)
    bar.pack(side='right', fill='y')
    text = tk.Text(dlg, bg=panel, fg=ink, relief='flat', wrap='none', font=('Consolas', 9),
                   yscrollcommand=bar.set)
    bar.configure(command=text.yview)
    text.pack(side='left', fill='both', expand=True)

    def show():
        respell_stats.take_local()
        text.configure(state='normal')
        text.delete('1.0', 'end')
        text.insert('1.0', respell_stats.text())
        text.configure(state='disabled')

    def wipe():
        respell_stats.take_local()
        respell_stats.clear()
        save = getattr(app, '_save_respell_stats', None)
        if save is not None:
            save()
        show()
    tk.Button(foot, text='更新', command=show).pack(side='left')
    tk.Button(foot, text='集計を消す', command=wipe).pack(side='left', padx=(8, 0))
    tk.Button(foot, text='閉じる', command=dlg.destroy).pack(side='right')
    show()
    dlg._rank_text = text
    dlg._rank_wipe = wipe
    return dlg


def choose_usage_counts(app, on):
    """補正の段の使われ方を数えるか（設定 debug_usage_counts に保存・本体の usage_counts.ON。子は頼みに載せて渡す）。"""
    try:
        app.settings.set('debug_usage_counts', bool(on))
        app.settings.save()
    except Exception:
        _quiet('debug_menu.choose_usage_counts#1')
    try:
        import usage_counts
        usage_counts.ON = bool(on)
    except Exception:
        _quiet('debug_menu.choose_usage_counts#2')


def reset_usage_counts(app):
    """数えた分を 0 に戻す（メモリの数と、書き出した数のファイル）。"""
    try:
        import usage_counts
        usage_counts.reset()
    except Exception:
        _quiet('debug_menu.reset_usage_counts#1')
    try:
        import os
        import app as app_module
        path = getattr(app_module, 'USAGE_COUNTS_FILE', None)
        if path and os.path.exists(path):
            os.remove(path)
        app._usage_saved = None
    except Exception:
        _quiet('debug_menu.reset_usage_counts#2')


def open_f5_effort_window(app, colors=None):
    """F5 の予測の記号を並べる手間の表（f5_predict.EFFORT）を見るだけの窓。"""
    import f5_predict
    colors = dict(colors or {})
    bg = colors.get('bg', '#f6f4ee')
    ink = colors.get('ink', '#1c2b2d')
    panel = colors.get('panel', bg)
    dlg = tk.Toplevel(app.root)
    dlg.title('F5 予測の記号の手間')
    dlg.configure(bg=bg)
    place = getattr(app, '_place_dialog', None)
    if place is not None:
        place(dlg, 720, 260)
    text = tk.Text(dlg, bg=panel, fg=ink, relief='flat', wrap='word', font=('Yu Gothic UI', 10), height=10)
    text.pack(fill='both', expand=True, padx=8, pady=8)
    text.insert('1.0', f5_predict.effort_text())
    text.configure(state='disabled')
    dlg._f5_text = text
    return dlg


def open_usage_window(app, colors=None):
    """補正の段の使われ方（usage_counts.table）を見るだけの窓。"""
    colors = dict(colors or {})
    bg = colors.get('bg', '#f6f4ee')
    ink = colors.get('ink', '#1c2b2d')
    panel = colors.get('panel', bg)
    old = getattr(app, '_usage_window', None)
    if old is not None:
        try:
            if old.winfo_exists():
                old.destroy()
        except tk.TclError:
            pass
    dlg = tk.Toplevel(app.root)
    app._usage_window = dlg
    dlg.title('補正の段の使われ方')
    dlg.configure(bg=bg)
    place = getattr(app, '_place_dialog', None)
    if place is not None:
        place(dlg, 760, 620)
    def reset():
        reset_usage_counts(app)
        text.configure(state='normal')
        text.delete('1.0', 'end')
        text.insert('1.0', usage_text())
        text.configure(state='disabled')
    top = tk.Frame(dlg, bg=bg)
    top.pack(side='top', fill='x')
    dlg._usage_reset = tk.Button(top, text='リセット（数えた分を0に戻す）', command=reset)
    dlg._usage_reset.pack(side='left', padx=8, pady=6)
    bar = tk.Scrollbar(dlg)
    bar.pack(side='right', fill='y')
    text = tk.Text(dlg, bg=panel, fg=ink, relief='flat', wrap='none', font=('Consolas', 9),
                   yscrollcommand=bar.set)
    bar.configure(command=text.yview)
    text.pack(side='left', fill='both', expand=True)
    text.insert('1.0', usage_text())
    text.configure(state='disabled')
    dlg._usage_text = text
    return dlg
