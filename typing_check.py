# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""タイピング検査（デバッグ用・2026-11-24 うにさん「デバッグ用に、タイピング検査を追加。別ウインドウで開き、用意したサンプル文を
ランダムに出し、これをこちらで打つ。サンプル文は1行のみ。入力してエンターを押すと改行ではなく決定として次の文に切り替える。
スキップボタンも付ける。決定したら、その文は正しく補正されて本来の文になるかどうかを確認し、入力情報を今後の補正に役立てる」
「完走しなくても情報を残す。完走はなくエンドレスに続ける」）。

・お手本（typing_check_samples.txt の1行1文）を混ぜた順に出し続ける。全部出たら混ぜ直す（同じ文は続けない）。終わりは無い
・1行の入力欄。Enter は決定（改行は入らない）。IME の変換中の Enter は IME の確定に使い、決定にしない
・決定: 打った行を本体と同じ補正（解析の子・kind='quick'）に通す。本体の主スレッドでは待たない（時計で見に行く）。答えの前に
  次の文を打ち始められる。答えは窓の下に小さく出す（一致／不一致・補正後の文・紫の所）
・記録（typing_check/log.jsonl に1行ずつ足すだけ。書くたびに flush）: 決定・スキップ・打ちかけで閉じた（途中）・補正の答え
・IME の確定（表記と読み）と、その確定の打鍵（stroke_keys）を、本体のメモ欄と同じ形（analysis_work.Document の occurrences）で
  補正に渡し、記録にも残す。押したキーは押した・離した順に（時刻・keysym・keycode）
CN_TYPING_CHECK=0 でデバッグメニューにボタンを出さない。"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import json
import re
import os
import random
import sys
import time
import tkinter as tk

SAMPLES_NAME = 'typing_check_samples.txt'
LOG_DIR = 'typing_check'
LOG_NAME = 'log.jsonl'
POLL_MS = 60
TICK_MS = 50


DETAIL_VERSION = 2


def detail_on(environ=None):
    """記録に紫の理由・直しの理由・確定ごとの打鍵を足す（2026-11-24）。CN_TYPING_CHECK_DETAIL=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_DETAIL') != '0'


def _plain(value):
    """答えの項目を JSON にできる形に（tuple は list・ほかの物は文字列）。"""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [_plain(v) if isinstance(v, (list, tuple, dict)) else _scalar(v) for v in value]
    if isinstance(value, dict):
        return {str(k): (_plain(v) if isinstance(v, (list, tuple, dict)) else _scalar(v)) for k, v in value.items()}
    return _scalar(value)


def _scalar(v):
    return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)


# キャラの絵（2026-11-24 うにさん「GPTに描いてもらいましたがこのキャラを賑やかしように。天使のわっかを忘れたので、それを
# 加えたり、アレンジしてよいです。中性的なキャラで、文を決定した時に、ええっという表情に切り替え、次の出題でどうぞのような
# ポーズの絵に切り替え、そのあと標準のポーズに戻す」）。アプリのフォルダ（EXE は EXE のフォルダ）の typing_check_art に
# chara_normal・chara_surprised・chara_please（.png・.gif。Pillow があれば .jpg も）を置くと使う。読み込みと縮小は窓を
# 開いた時に1回だけ（打つたびには作り直さない）。ええっ・どうぞの絵が無い時は、標準の絵の上に吹き出し（！？・どうぞ）を
# 重ね、ええっは小さく揺らす。標準の絵に輪が無い時のため、頭の上に金色の輪を重ねる（CN_TYPING_CHECK_HALO=0 で重ねない・
# 位置と大きさは CN_TYPING_CHECK_HALO_POS="x,y,幅,高さ"（絵の幅・高さに対する割合）で直せる）。絵が1枚も無ければ場所を出さない。
# CN_TYPING_CHECK_CHARA=0 で前の形
ART_DIR = 'typing_check_art'
CHARA_NAMES = ('normal', 'surprised', 'please', 'start', 'waiting', 'bind')
CHARA_MAX_H = 220
# 絵の場所（2026-11-24 15:10Z うにさん「問題文の上に横長で配置してください。1024*512で。引き延ばしたり縮めない」）。
# 絵はそのままの大きさで場所の中央に置き、はみ出す分は切れ、足りない分は地の色。CN_TYPING_CHECK_ART_TOP=0 で前の形（右・縮める）
# 15:14Z うにさん「大きすぎたので512*256で」: 場所を 512×256 に
ART_W, ART_H = 512, 256


def art_top_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_ART_TOP') != '0'
SURPRISED_MS = 900
PLEASE_MS = 2100        # 11-29 06:35Z うにさん「検査のデフォルトを画像のとおりにする」（前は 1200）
PLEASE_MS_MAX = 5000            # デバッグのパラメータの上限（23:33Z うにさん「例題更新時のchara_pleaseを表示する長さ」）
HALO = (0.5, 0.07, 0.24, 0.05)
HALO_COLOR = '#e8c547'


def chara_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_CHARA') != '0'


def art_dir():
    base = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else app_folder()
    beside = os.path.join(base, ART_DIR)
    # EXE の中に束ねた絵も見る（2026-12-04 16:48Z うにさん「直す」・R-20261205-01）。EXE の隣にあればそちらが先
    # （差し替えられる）。どちらにも無ければ今どおり隣のパス（絵の場所を出さないだけ）。CN_TYPING_ART_BUNDLED=0 で前の形
    if (getattr(sys, 'frozen', False) and os.environ.get('CN_TYPING_ART_BUNDLED') != '0'
            and not os.path.isdir(beside)):
        inside = os.path.join(getattr(sys, '_MEIPASS', '') or base, ART_DIR)
        if os.path.isdir(inside):
            return inside
    return beside


def halo_spec(environ=None):
    environ = os.environ if environ is None else environ
    # 天使の輪は既定で重ねない（2026-11-24 15:10Z うにさん「天使の輪は重ねない」）。CN_TYPING_CHECK_HALO=1 で重ねる
    if environ.get('CN_TYPING_CHECK_HALO') != '1':
        return None
    raw = environ.get('CN_TYPING_CHECK_HALO_POS')
    if raw:
        try:
            got = tuple(float(x) for x in raw.split(','))
            if len(got) == 4:
                return got
        except ValueError:
            pass
    return HALO


def _load_image(master, path):
    """PNG・GIF は Tk の PhotoImage で。JPEG は Pillow があれば。読めなければ None。"""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in ('.png', '.gif'):
            return tk.PhotoImage(master=master, file=path)
        if ext in ('.jpg', '.jpeg'):
            from PIL import Image, ImageTk
            return ImageTk.PhotoImage(Image.open(path), master=master)
    except Exception:
        return None
    return None


class Chara:
    """窓の右の絵。show(状態) は絵を差し替えるだけ（読み込み・縮小は作る時に1回）。"""

    def __init__(self, win, root, folder=None):
        self.win, self.root = win, root
        self.folder = folder or art_dir()
        self.images = {}
        self.loads = 0
        self.jobs = []
        self.shake_job = None
        self.state = None
        self.bubble = []
        self.halo = None
        for name in CHARA_NAMES:
            for ext in ('.png', '.gif', '.jpg', '.jpeg'):
                path = os.path.join(self.folder, 'chara_%s%s' % (name, ext))
                if os.path.isfile(path):
                    image = _load_image(win, path)
                    self.loads += 1
                    if image is not None:
                        self.images[name] = image if art_top_on() else self._fit(image)
                        break
        self.ready = 'normal' in self.images
        if not self.ready:
            return
        w, h = self.images['normal'].width(), self.images['normal'].height()
        self.top = art_top_on()
        if self.top:
            w, h = ART_W, ART_H                  # 場所の大きさ（絵はそのままの大きさで中央に）
        self.size = (w, h)
        self.canvas = tk.Canvas(win, width=w, height=h, highlightthickness=0, bd=0, bg=str(win.cget('bg')))
        if self.top:
            self.canvas.pack(side='top', anchor='center', pady=(10, 0))
            self.origin = (w / 2, h / 2)
            self.picture = self.canvas.create_image(w / 2, h / 2, anchor='center', image=self.images['normal'])
        else:
            self.canvas.pack(side='right', anchor='n', padx=(0, 12), pady=10)
            self.origin = (0, 0)
            self.picture = self.canvas.create_image(0, 0, anchor='nw', image=self.images['normal'])
        halo = halo_spec()
        if halo is not None:
            x, y, hw, hh = halo
            self.halo = self.canvas.create_oval((x - hw / 2) * w, (y - hh / 2) * h, (x + hw / 2) * w, (y + hh / 2) * h,
                                                outline=HALO_COLOR, width=3)

    def _fit(self, image):
        """高さ CHARA_MAX_H に収まるよう、整数分の1に縮める（Tk の subsample・作る時に1回だけ）。"""
        h = image.height()
        if h > CHARA_MAX_H and hasattr(image, 'subsample'):
            k = -(-h // CHARA_MAX_H)
            image = image.subsample(k, k)
        return image

    def _clear_bubble(self):
        for item in self.bubble:
            try:
                self.canvas.delete(item)
            except tk.TclError:
                pass
        self.bubble = []

    def show(self, state):
        if not self.ready:
            return
        self.state = state
        self._clear_bubble()
        self._stop_shake()
        image = self.images.get(state)
        try:
            self.canvas.coords(self.picture, *self.origin)
            self.canvas.itemconfigure(self.picture, image=image or self.images['normal'])
            if image is None and state in ('surprised', 'please'):
                w, h = self.size
                text = '！？' if state == 'surprised' else _tr('どうぞ')
                bx, by = w * 0.06, h * 0.06
                box = self.canvas.create_rectangle(bx, by, bx + 80, by + 30, fill='#ffffff', outline='#555555', width=2)
                label = self.canvas.create_text(bx + 40, by + 15, text=text, font=('Yu Gothic UI', 12, 'bold'),
                                                fill='#333333')
                self.bubble = [box, label]
                if state == 'surprised':
                    self._shake(6)
        except tk.TclError:
            pass

    def _shake(self, left):
        self.shake_job = None
        try:
            x0, y0 = self.origin
            if left <= 0:
                self.canvas.coords(self.picture, x0, y0)
                return
            self.canvas.coords(self.picture, x0 + (3 if left % 2 else -3), y0)
            self.shake_job = self.root.after(60, lambda: self._shake(left - 1))
        except tk.TclError:
            pass

    def _stop_shake(self):
        if self.shake_job is not None:
            try:
                self.root.after_cancel(self.shake_job)
            except tk.TclError:
                pass
            self.shake_job = None

    def sequence(self, *steps):
        """(状態, 次までの ms) を順に。最後の ms は None。"""
        self._cancel_jobs()
        self.busy_until = time.monotonic() + sum(ms for _s, ms in steps if ms) / 1000.0
        at = 0
        for state, ms in steps:
            if at == 0:
                self.show(state)
            else:
                self.jobs.append(self.root.after(at, lambda st=state: self.show(st)))
            if ms is None:
                break
            at += ms

    def _cancel_jobs(self):
        for job in self.jobs:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass
        self.jobs = []

    def stop(self):
        self._cancel_jobs()
        self._stop_shake()


PROGRESS_GRAY = '#9a9a9a'
WIN_W = 512


def narrow_on(environ=None):
    """窓の横幅を 512 に（15:30Z うにさん）。CN_TYPING_CHECK_NARROW=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_NARROW') != '0'


def copy_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_COPY') != '0'


def _keys_of(strokes):
    """確定の打鍵 [[キー, ms], ...] をキーの並びに（字でないキーは・）。"""
    out = []
    for item in strokes or ():
        key = item[0] if isinstance(item, (list, tuple)) and item else item
        out.append(str(key) if key else '・')
    return ''.join(out)


def format_records_v1(records):
    """記録の行を、貼って読みやすい文の形に。(文字, 文の数)。押しと離しの全キー（keys）は入れない。"""
    results = {r.get('id'): r for r in records if r.get('kind') == 'result'}
    lines = []
    n = 0
    for r in records:
        kind = r.get('kind')
        if kind == 'result':
            continue
        n += 1
        res = results.get(r.get('id'))
        if kind == 'skip':
            state = 'スキップ'
        elif kind == 'partial':
            state = '途中'
        elif res is None:
            state = '答え待ち'
        elif res.get('error'):
            state = '補正できず'
        else:
            state = '一致' if res.get('match') else '不一致'
        lines.append('%d. [%s] お手本：%s' % (n, state, r.get('sample', '')))
        lines.append('   打った：%s' % (r.get('typed', '')))
        if res is not None and not res.get('error'):
            lines.append('   補正後：%s（%s秒）' % (res.get('corrected') or '', res.get('seconds', '')))
            typed = res.get('typed') or r.get('typed') or ''
            reasons = []
            for item in res.get('odd_reasons') or ():
                try:
                    a, b = int(item[0]), int(item[1])
                except Exception:
                    continue
                why = '・'.join(str(x) for x in item[2:] if x not in (None, ''))
                reasons.append('%s(%d-%d)%s' % (typed[a:b], a, b, ' ' + why if why else ''))
            if not reasons:
                for a, b in res.get('purple') or ():
                    reasons.append('%s(%d-%d)' % (typed[a:b], a, b))
            if reasons:
                lines.append('   紫：' + ' ／ '.join(reasons))
            fixes = []
            for d in res.get('details') or ():
                if isinstance(d, (list, tuple)) and len(d) >= 2:
                    fixes.append('%s→%s%s' % (d[0], d[1], '（%s）' % d[2] if len(d) > 2 and d[2] else ''))
            if fixes:
                lines.append('   直し：' + ' ／ '.join(fixes))
        commits = []
        for rd in r.get('readings') or ():
            keys = _keys_of(rd.get('strokes'))
            commits.append('%s(%s)%s' % (rd.get('surface', ''), rd.get('reading', ''), ' [%s]' % keys if keys else ''))
        if commits:
            lines.append('   確定：' + ' ／ '.join(commits))
        if r.get('input_method'):
            lines.append('   入力：%s' % r.get('input_method'))
        lines.append('')
    return chr(10).join(lines).rstrip() + chr(10), n


def to_hira(text):
    """片仮名を平仮名に（ほかの字はそのまま）。"""
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in (text or ''))


def sample_reading(sample):
    """お手本の読み（平仮名）。形態素の読み（読みの無い字・記号・数字はそのまま）。"""
    try:
        from morphology import tokenize
        out = []
        for t in tokenize(sample or ''):
            surface = t.surface or ''
            reading = t.reading if getattr(t, 'has_reading', True) else ''
            out.append(to_hira(reading) if reading and any(ord(c) > 0x3000 for c in surface)
                       and not all(c in '、。，．！？「」（）' for c in surface) else to_hira(surface))
        return ''.join(out)
    except Exception:
        return to_hira(sample or '')


def typed_kana(typed, readings):
    """打った平仮名: 確定ごとの読み（readings）と、確定でない字をつなぐ。片仮名は平仮名に。"""
    typed = typed or ''
    spans = sorted(((int(r['start']), int(r['end']), r.get('reading') or '') for r in readings or ()
                    if 'start' in r and 'end' in r), key=lambda x: x[0])
    out = []
    at = 0
    for start, end, reading in spans:
        if start < at or end > len(typed):
            continue
        out.append(_loose_kana(typed[at:start]))
        out.append(to_hira(reading) if reading else _loose_kana(typed[start:end]))
        at = end
    out.append(_loose_kana(typed[at:]))
    return ''.join(out)


_KANJI_RE = re.compile(r'[\u4e00-\u9fff々]')


def _loose_kana(text):
    """確定の読みが無い所の平仮名。漢字が混ざっていれば形態素の読み（確定が取れなかった漢字・2026-11-25 うにさん
    「上から2つ目は、変換の不一致だと思うが何が違う？」: 5分ほどの の確定が記録に無く、分 が漢字のまま比べられていた）。
    CN_TYPING_CHECK_LOOSE_KANA=0 で前の形（そのまま）"""
    if not text:
        return ''
    if os.environ.get('CN_TYPING_CHECK_LOOSE_KANA') != '0' and _KANJI_RE.search(text):
        return sample_reading(text)
    return to_hira(text)


def keep_commits_on(environ=None):
    """本体の Document が受け取らなかった確定（読みに数字が混ざる等）も記録に残す（2026-11-25）。
    CN_TYPING_CHECK_KEEP_COMMITS=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_KEEP_COMMITS') != '0'


_ZEN_DIGITS = str.maketrans('０１２３４５６７８９', '0123456789')


def same_text(a, b):
    """一致の判定。数字は半角・全角を同じとする（2026-11-29 14:10Z うにさん「数字は半角でも全角でも一致とします。3は３でもよい」）。
    0〜9 と ０〜９ だけを同じ物として比べる（記号・英字はそのまま）。CN_TYPING_CHECK_DIGITS=0 で前の形（字のまま）。
    試験: tests_typing_check_digits_20261129"""
    a = drop_extra_period(a, b)
    if os.environ.get('CN_TYPING_CHECK_DIGITS') == '0':
        return a == b
    return (a or '').translate(_ZEN_DIGITS) == (b or '').translate(_ZEN_DIGITS)


_PERIODS = ('。', '｡')


def drop_extra_period(typed, sample):
    """例文の末尾に「。」が無く、打った文の末尾に「。」（全角・半角の ｡）が1つだけ付いている時は、それを外す（2026-11-29 14:55Z
    うにさん「末尾に句点がない例文に対して、句点を付けてしまっても一致とする」）。例文に句点がある時・2つ以上の時はそのまま。
    CN_TYPING_CHECK_EXTRA_PERIOD=0 で前の形。試験: tests_typing_check_period_prefetch_20261129"""
    if os.environ.get('CN_TYPING_CHECK_EXTRA_PERIOD') == '0' or not typed or not sample:
        return typed
    if sample.rstrip()[-1:] in _PERIODS:
        return typed
    body = typed.rstrip()
    if body[-1:] in _PERIODS and body[-2:-1] not in _PERIODS:
        return body[:-1]
    return typed


def _kana_norm(text):
    import unicodedata
    text = unicodedata.normalize('NFKC', text or '') if os.environ.get('CN_TYPING_CHECK_LOOSE_KANA') != '0' else text
    return ''.join(c for c in to_hira(text) if not c.isspace())


_DIGIT_KANA = {0: ('ぜろ', 'れい'), 1: ('いち',), 2: ('に',), 3: ('さん',), 4: ('よん', 'し'), 5: ('ご',), 6: ('ろく',),
               7: ('なな', 'しち'), 8: ('はち',), 9: ('きゅう', 'く')}


# 制限時間（2026-11-24 16:15Z うにさん「制限時間を付ける。ただしタイムアップしても次には進まない。例文のひらがな文字数*0.7秒を
# 制限時間として、イラストの右側にカウントを表示する。小数点以下第1位まで。1文字目を打ったらカウントが始まり、最後に決定したら
# タイマーと例題を非表示にして、代わりに入力した文を表示する。これを1秒止めて待ち、次の文に進む」）。CN_TYPING_CHECK_TIMER=0 で前の形
TIMER_PER_KANA = 0.7
# かな1字あたりの秒をミリ秒で（デバッグのパラメータ・23:33Z うにさんの指定で 0.6 秒に）。CN_TYPING_CHECK_PARAMS=0 で前の形（0.7）
TIMER_PER_KANA_MS = 555        # 11-29 06:35Z うにさんの画像の値（前は 600）
TIMER_PER_KANA_MS_MAX = 2000
TIMER_TICK_MS = 100
HOLD_MS = 1000
# 16:54Z うにさんの追加（CN_TYPING_CHECK_CHARA2・既定オン・=0 で前の形）:
# タイマーは0で隠す・絵の右下・開いた時は chara_start・切り替えキーでは始めない・待ちは2秒・決定でお手本を消して0.3秒後に
# 1行下へ打った文・13秒キーが無ければ chara_waiting・短い決定（5字以上少ない）が3回続いたら chara_bind（2字以内で解ける）
HOLD2_MS = 3000        # 11-29 06:35Z うにさんの画像の値（前は 2000）
# 決定後の時間（11-29 03:45Z うにさん「決定後、スコアを加算するタイミングをパラメータにする。決定後、入力文を表示してから
# 次の例題に行く時間をパラメータにする。どちらも上限を4000」）。デバッグのパラメータ（debug_menu の typing_score_after・
# typing_hold_typed）で変えられる。ここを書き換えてもよい（ミリ秒・0〜4000 に収める）
#   HOLD2_MS:            入力文を出してから次の例題まで（既定 3000・11-29 06:35Z）
#   SCORE_ADD_DELAY_MS:  決定してから「累計／今回」の数字が増えるまで（既定 2700・11-29 06:35Z。0＝補正の答えが来たらすぐ）
HOLD2_MS_MAX = 4000
SCORE_ADD_DELAY_MS = 2700        # 11-29 06:35Z うにさんの画像の値（前は 0）
SCORE_ADD_DELAY_MS_MAX = 4000


def _ms_in_range(value, high=4000):
    try:
        return max(0, min(int(high), int(value)))
    except (TypeError, ValueError):
        return 0


def score_add_delay_ms():
    return _ms_in_range(SCORE_ADD_DELAY_MS, SCORE_ADD_DELAY_MS_MAX)


def hold_typed_ms():
    return _ms_in_range(HOLD2_MS, HOLD2_MS_MAX)
SHOW_TYPED_AFTER_MS = 1200        # 11-29 06:35Z うにさんの画像の値（前は 300）
SHOW_TYPED_AFTER_MS_MAX = 2000
WAITING_S = 18.0        # 11-29 03:39Z うにさん「chara_waitingが出る待ち時間を5秒増やす」（前は 13.0）
SHORT_BY = 5
SHORT_RUN = 3
UNBIND_WITHIN = 2
NO_START_KEYSYMS = frozenset(('Kanji', 'Zenkaku_Hankaku', 'Zenkaku', 'Hankaku', 'Hiragana_Katakana', 'Hiragana', 'Katakana',
                              'Eisu_toggle', 'Eisu_Shift', 'Henkan', 'Henkan_Mode', 'Muhenkan', 'Romaji', 'Kana_Lock',
                              'Shift_L', 'Shift_R', 'Control_L', 'Control_R', 'Alt_L', 'Alt_R', 'Win_L', 'Win_R',
                              'Super_L', 'Super_R', 'Meta_L', 'Meta_R', 'Caps_Lock', 'Return', 'KP_Enter'))
NO_START_KEYCODES = frozenset((0x10, 0x11, 0x12, 0x14, 0x19, 0x15, 0x1C, 0x1D, 0x5B, 0x5C, 0xF0, 0xF2, 0xF3, 0xF4, 0x0D,
                               0xF1, 0xF5, 0xF6, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5))
# 23:33Z うにさん「半角/全角でタイマーが動きはじめました」: 半角／全角キーの押しは IME が受けるので、Tk には keysym '??'・
# keycode 229（VK_PROCESSKEY）で届き、ふつうの字のキーの押しと見分けられない（離しは 243/244 で届く・記録で確かめた）。
# 229 の押しでは始めず、離しのキー（243/244 など切り替えキーなら始めない）で決める。CN_TYPING_CHECK_KEY_FIX=0 で前の形
PROCESS_KEY = 229


def key_fix_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_KEY_FIX') != '0'


def paste_on(environ=None):
    """入力文を一部でもペーストで入れた決定は、一致でも不一致として採点し、決定時の絵を chara_waiting（3回続けたら3回目から
    chara_bind）にする（2026-12-01 00:01Z うにさん）。判定はペーストのコマンド（Ctrl+V・Shift+Insert・<<Paste>>）で、IME の確定
    （予測変換を含む）は数えない。結果をコピーには本当の一致かどうかとペーストありを書く。=0 で前の形。
    試験: tests_typing_check_paste_20261201"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_PASTE') != '0'


PASTE_BIND_RUN = 3          # ペーストありの決定がこの回数続いたら、その回から決定時の絵を chara_bind
_VK_V, _VK_INSERT = 0x56, 0x2D


def is_paste_key(event):
    """Ctrl+V・Shift+Insert の押し（字の種類はキーの番号で見る。かな入力でも同じ）。"""
    try:
        state = int(getattr(event, 'state', 0) or 0)
        code = int(getattr(event, 'keycode', 0) or 0)
    except (TypeError, ValueError):
        return False
    sym = str(getattr(event, 'keysym', ''))
    if state & 0x4 and not state & 0x20000 and (code == _VK_V or sym in ('v', 'V')):     # Ctrl（Alt＝AltGr は除く）
        return True
    return bool(state & 0x1 and (code == _VK_INSERT or sym == 'Insert'))


def chara2_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_CHARA2') != '0'


def starts_typing(keysym, keycode):
    """このキーで1字目と見る（タイマーを始める・start の絵から替える）か。半角／全角・英数・かな・変換・修飾だけは見ない。"""
    if keysym in NO_START_KEYSYMS:
        return False
    try:
        return int(keycode or 0) not in NO_START_KEYCODES
    except (TypeError, ValueError):
        return True
TIMER_UP_COLOR = '#e0443e'
TIMER_DONE_COLOR = '#f5c518'        # 決定でタイマーを止めた時の数字（11-29 03:19Z うにさん「タイマーの数字を黄色にする」）
# 時計とハートの印（11-29 03:39Z うにさん）。Tk 8.6 の絵文字は色が付かず字によっては白黒の箱になるので、Canvas の丸と線で描く
TIMER_WIDEST = '88.8'               # 時計の場所を決める一番広い数字（数字は右の端をそろえる）
CLOCK_R = 8
CLOCK_FACE = '#5aa9e6'
HEART_COLOR = '#e8467c'


def draw_clock(canvas, cx, cy, hands, tag='clock'):
    r = CLOCK_R
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=CLOCK_FACE, width=2, tags=(tag,))
    canvas.create_line(cx, cy, cx, cy - r + 3, fill=hands, width=2, capstyle='round', tags=(tag,))
    canvas.create_line(cx, cy, cx + r - 3, cy, fill=hands, width=2, capstyle='round', tags=(tag,))
    canvas.create_line(cx - 3, cy - r - 3, cx + 3, cy - r - 3, fill=CLOCK_FACE, width=2, tags=(tag,))   # 上のつまみ


def draw_heart(canvas, x, y, size=14, tag='heart'):
    """左上 (x, y)・幅 size の塗ったハート。"""
    s = size
    r = s / 4.0
    canvas.create_oval(x, y, x + 2 * r + 1, y + 2 * r + 1, fill=HEART_COLOR, outline='', tags=(tag,))
    canvas.create_oval(x + 2 * r - 1, y, x + 4 * r, y + 2 * r + 1, fill=HEART_COLOR, outline='', tags=(tag,))
    canvas.create_polygon(x + 0.3, y + r + 1, x + 4 * r - 0.3, y + r + 1, x + 2 * r, y + s * 0.9,
                          fill=HEART_COLOR, outline='', tags=(tag,))

# スコア（11-29 03:19Z うにさん「一致した時は、残り時間*5＋例題の文字数*3」「変換の不一致では、残り時間*4＋例題の文字数*2」
# 「文字数は漢字も句読点も1文字」）。残り時間はタイマーの表示と同じ小数1桁。読みも違う不一致・補正できない時は0
SCORE_RULES = {'match': (5, 3), 'conversion_mismatch': (4, 2)}


# 例題の品詞ごとの字の大きさ・色（11-29 06:35Z うにさん「例題に、品詞ごとのフォントサイズとカラーを適用する」）。本体の
# 補正欄と同じ設定（pos_font_multipliers・pos_font_colors／_light）。品詞判定は検査の子（kind='plans'・本体の子とは別）に頼む
HINT_TEXT = '上の例文をタイピングしてエンターを押してください。'


def pos_tag(major):
    from pos_font import POS_CATEGORIES
    return 'tc_pos_%d' % POS_CATEGORIES.index(major)


def pos_styles(settings, base=('Yu Gothic UI', 14)):
    """{品詞: (字 or None, 色 or None)}（倍率が 1 で色も無い品詞は入れない）。"""
    from pos_font import POS_CATEGORIES, normalize_multipliers, current_colors, font_size
    try:
        multipliers = normalize_multipliers(settings.get('pos_font_multipliers') if settings is not None else None)
        colors = current_colors(settings)
    except Exception:
        return {}
    out = {}
    for major in POS_CATEGORIES:
        m = multipliers.get(major, 1.0)
        font = (base[0], font_size(base[1], m)) if m != 1.0 else None
        color = colors.get(major) or None
        if font or color:
            out[major] = (font, color)
    return out


SCORE_NAME = 'score_total.json'


def buttons_up_on(environ=None):
    """スキップと記録をコピーを累計の行（1行上）の左端に置くか（11-29 15:30Z うにさん）。=0 で前の形（一番下の行）。
    試験: tests_typing_check_score_layout2_20261130"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_BUTTONS_UP') != '0'


def score_layout2_on(environ=None):
    """スコアの新しい出し方（2026-11-29 15:15Z うにさん・累計の行を1行上の右端・その下に打った文字列と（♥ +M）・決定とスキップの数は
    出さない）。CN_TYPING_CHECK_SCORE_LAYOUT2=0 で前の形。試験: tests_typing_check_score_layout2_20261130"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_SCORE_LAYOUT2') != '0'


def score_keep_on(environ=None):
    """累計スコアをアプリを閉じても残すか（2026-11-29 06:20Z うにさん「タイピング検査の累計スコアは、アプリを閉じても保存して
    次回引き継ぐ」）。CN_TYPING_CHECK_SCORE_KEEP=0 で前の形（窓を閉じるまで）。試験: tests_typing_check_score_keep_20261129"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_SCORE_KEEP') != '0'


def score_path(log):
    """記録（log.jsonl）と同じフォルダの score_total.json（累計だけ・log.jsonl とは別）。"""
    return os.path.join(os.path.dirname(getattr(log, 'path', None) or log_path()), SCORE_NAME)


def load_score_total(log):
    """前の累計。無い・壊れている・残さない形なら 0。"""
    if not score_keep_on():
        return 0
    try:
        with open(score_path(log), encoding='utf-8') as f:
            total = json.load(f).get('total')
        return int(total) if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else 0
    except Exception:
        return 0


_SCORE_LOCK = None
_SCORE_LATEST = {}


def save_score_total(log, total):
    """累計を書く（裏の糸・丸ごと置き換える）。新しい値ほど後に書くので、古い値で上書きしない。"""
    if not score_keep_on():
        return
    global _SCORE_LOCK
    import threading
    if _SCORE_LOCK is None:
        _SCORE_LOCK = threading.Lock()
    path = score_path(log)
    _SCORE_LATEST[path] = int(total)

    def write():
        with _SCORE_LOCK:
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                tmp = path + '.tmp'
                with open(tmp, 'w', encoding='utf-8') as f:
                    json.dump({'total': _SCORE_LATEST[path]}, f)     # 書く時の一番新しい値
                os.replace(tmp, path)
            except Exception:
                _quiet('typing_check.save_score_total#1')
    threading.Thread(target=write, name='typing-score-save', daemon=True).start()


def partial_score(sample, typed):
    """読みも違う不一致の時のスコア（2026-11-29 15:34Z うにさん「不一致の時、例文と頭から一致するまでの文字列＋末尾から数えて一致
    するまでの文字列　をスコアとする」）。頭から同じ字が続く字数＋末尾から同じ字が続く字数（同じ字を二重に数えない・例文の字数まで）。
    比べ方は一致の判定と同じ（数字の全角・半角は同じ・例文に句点が無い時の末尾の「。」は外す）。残り時間は掛けない。
    CN_TYPING_CHECK_PARTIAL_SCORE=0 で前の形（0点）。試験: tests_typing_check_partial_score_20261130"""
    a = (sample or '').translate(_ZEN_DIGITS)
    b = (drop_extra_period(typed or '', sample or '') or '').translate(_ZEN_DIGITS)
    head = 0
    while head < min(len(a), len(b)) and a[head] == b[head]:
        head += 1
    tail = 0
    while tail < min(len(a), len(b)) - head and a[-1 - tail] == b[-1 - tail]:
        tail += 1
    return min(len(a), head + tail)


def score_for(verdict, left, sample):
    rule = SCORE_RULES.get(verdict)
    if rule is None:
        return 0
    left = round(max(0.0, float(left or 0.0)), 1)
    return int(round(left * rule[0] + len(sample or '') * rule[1]))


def timer_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_TIMER') != '0'


def timer_kana_count(sample):
    """制限時間の字数: お手本の読みのかなの字数（句読点・記号・空白は数えない。数字は読みの字数。小さい字・長音も1字）。"""
    reading = sample_reading(sample)
    import unicodedata
    reading = unicodedata.normalize('NFKC', reading)
    reading = re.sub(r'[0-9]+', lambda m: (number_readings(int(m.group()))[:1] or [m.group()])[0], reading)
    return sum(1 for c in to_hira(reading) if 'ぁ' <= c <= 'ゖ' or c == 'ー')


def time_limit(sample):
    per = TIMER_PER_KANA if os.environ.get('CN_TYPING_CHECK_PARAMS') == '0' else TIMER_PER_KANA_MS / 1000.0
    return round(timer_kana_count(sample) * per, 1)


def number_readings(n):
    """数の読み（平仮名・よくある形だけ。百・千の濁りは清音にそろえて比べるので、ひゃく・せん で持つ）。"""
    if n in _DIGIT_KANA:
        return list(_DIGIT_KANA[n])
    if n >= 100000000 or n < 0:
        return []
    out = ''
    for unit, name in ((10000, 'まん'), (1000, 'せん'), (100, 'ひゃく'), (10, 'じゅう')):
        q, n = divmod(n, unit)
        if q:
            head = number_readings(q)[0] if unit == 10000 else ('' if q == 1 else _DIGIT_KANA[q][0])
            out += head + name
    if n:
        out += _DIGIT_KANA[n][0]
    return [out]


def _seion(text):
    """濁音・半濁音を清音に（ふん/ぷん・ほん/ぼん/ぽん を同じと見る・2026-11-25）。"""
    import unicodedata
    return unicodedata.normalize('NFC', ''.join(c for c in unicodedata.normalize('NFD', text or '')
                                                if c not in '\u3099\u309a'))


# 読みが複数ありうる語（2026-11-25・今年 ことし/こんねん、明日 あした/あす、一日 いちにち/ついたち）。お手本の語ごとの別の読みは、
# 同梱の読みの表から作った小さな表（READINGS_NAME・tools_local\make_typing_check_readings.py で作る）だけを読む（本体で大きな
# 表を読ませない）。表に無い語は形態素の読み1つ。語ごとの読みの候補を、打った平仮名に左から当てる（届く位置の集まりで進めるので
# 組み合わせは増えない・1語の候補は ALT_MAX まで）。当たった読みを返す。CN_TYPING_CHECK_ALT_READINGS=0 で前の形（読み1つ）
READINGS_NAME = 'typing_check_readings.json'
ALT_MAX = 6
_ALT_TABLE = [None]


def alt_readings_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_ALT_READINGS') != '0'


def alt_table():
    if _ALT_TABLE[0] is None:
        try:
            with open(os.path.join(app_folder(), READINGS_NAME), encoding='utf-8') as f:
                _ALT_TABLE[0] = dict(json.load(f).get('readings') or {})
        except Exception:
            _ALT_TABLE[0] = {}
    return _ALT_TABLE[0]


def _token_options(sample):
    """お手本の語ごとの (表記, [読みの候補]) と、隣の語とつないだ表記の候補（i から2語）。"""
    from morphology import tokenize
    table = alt_table() if alt_readings_on() else {}
    tokens = [t for t in tokenize(sample or '') if t.surface]
    words = []
    for t in tokens:
        surface = t.surface
        reading = t.reading if getattr(t, 'has_reading', True) else ''
        primary = (to_hira(reading) if reading and any(ord(c) > 0x3000 for c in surface)
                   and not all(c in '、。，．！？「」（）' for c in surface) else to_hira(surface))
        options = [primary] + [r for r in table.get(surface, ()) if r != primary]
        if os.environ.get('CN_TYPING_CHECK_LOOSE_KANA') != '0':
            import unicodedata
            digits = unicodedata.normalize('NFKC', surface)
            if digits.isdigit():
                # 数字は、数字のままでも読みでも当てる（5分 を 5ふん とも ごふん とも打つ・2026-11-25）
                options = [digits] + [r for r in number_readings(int(digits)) if r != digits]
        words.append((surface, options[:ALT_MAX]))
    return words, table


def match_reading(sample, typed):
    """打った平仮名（typed）が、お手本の読みのどれかに当たるか。当たれば当たった読み、無ければ None。"""
    target = _kana_norm(typed)
    try:
        words, table = _token_options(sample)
    except Exception:
        reading = _kana_norm(sample_reading(sample))
        return reading if reading == target else None
    n = len(words)
    # reach[i] = {打った平仮名の位置: その位置までの読み}（i 語まで当てた所）
    reach = [dict() for _ in range(n + 1)]
    reach[0][0] = ''
    for i in range(n):
        if not reach[i]:
            continue
        steps = [(1, words[i][1])]
        if i + 1 < n:
            joined = words[i][0] + words[i + 1][0]
            if joined in table:
                steps.append((2, list(table[joined])[:ALT_MAX]))
        for width, options in steps:
            for at, so_far in list(reach[i].items()):
                for option in options:
                    norm = _kana_norm(option)
                    if target.startswith(norm, at) and (at + len(norm)) not in reach[i + width]:
                        reach[i + width][at + len(norm)] = so_far + norm
    got = reach[n].get(len(target))
    if got is None and os.environ.get('CN_TYPING_CHECK_LOOSE_KANA') != '0':
        # 濁音・半濁音の揺れ（5分 ごふん/ごぷん など）: 清音にそろえて、もう一度だけ当てる
        plain = _seion(target)
        reach2 = [dict() for _ in range(n + 1)]
        reach2[0][0] = ''
        for i in range(n):
            for at, so_far in list(reach2[i].items()):
                options = list(words[i][1])
                widths = [(1, options)]
                if i + 1 < n and (words[i][0] + words[i + 1][0]) in table:
                    widths.append((2, list(table[words[i][0] + words[i + 1][0]])[:ALT_MAX]))
                for width, opts in widths:
                    for option in opts:
                        norm = _seion(_kana_norm(option))
                        if plain.startswith(norm, at) and (at + len(norm)) not in reach2[i + width]:
                            reach2[i + width][at + len(norm)] = so_far + _kana_norm(option)
        got = reach2[n].get(len(plain))
    return got


VERDICT_LABELS = {'match': '一致', 'conversion_mismatch': '変換の不一致', 'mismatch': '不一致'}


def format_records(records):
    """記録を貼って読む形に（2026-11-24 15:30Z うにさん「コピーボタンはこの形式で書いてください」）。(文字, 文の数)。
    1行目「番号. [判定] 入力の方式/秒（最初のキーから決定まで）」、2行目お手本、一致でない時だけ3行目に打った文。文の間は1行空ける。
    補正後・紫・直し・確定の読みと打鍵は書かない（記録 log.jsonl には残る）。CN_TYPING_CHECK_COPY_V1=1 で前の形"""
    if os.environ.get('CN_TYPING_CHECK_COPY_V1') == '1':
        return format_records_v1(records)
    results = {r.get('id'): r for r in records if r.get('kind') == 'result'}
    blocks = []
    n = 0
    for r in records:
        kind = r.get('kind')
        if kind == 'result':
            continue
        n += 1
        res = results.get(r.get('id'))
        if kind == 'skip':
            state = 'スキップ'
        elif kind == 'partial':
            state = '途中'
        elif res is None:
            state = '答え待ち'
        elif res.get('error'):
            state = '補正できず'
        else:
            state = VERDICT_LABELS.get(res.get('verdict')) or ('一致' if res.get('match') else '不一致')
        shown = state
        if r.get('pasted') and kind == 'decide':
            shown += '・ペースト'                 # 判定は本当のまま、ペーストありを書き足す（2026-12-01 うにさん）
        seconds = r.get('typing_seconds')
        head = '%d. [%s] %s' % (n, shown, r.get('input_method') or '')
        if seconds is not None:
            head += '/%.2f秒' % float(seconds)
        lines = [head, r.get('sample', '')]
        if state != '一致':
            lines.append(r.get('typed', ''))
        blocks.append(chr(10).join(lines))
    return (chr(10) * 2).join(blocks) + chr(10), n


# 窓の色を本体の今の配色から取る（2026-11-24 うにさん「例文がありません」・ダーク系でお手本の字が地の色に埋もれ、ボタン・答えの
# 帯だけ明るい灰色で浮いていた）。地は配色の BG、まだ打っていない字は INK、打った分は INK と BG の間の色（地とのコントラスト比
# GRAY_MIN_CONTRAST 以上・INK とも違う色）。窓を開いた時の配色で塗る（配色を替えたら窓を開き直す）。CN_TYPING_CHECK_THEME=0 で前の形
GRAY_MIN_CONTRAST = 2.0


def theme_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_THEME') != '0'


def _rgb(color):
    color = color.lstrip('#')
    if len(color) == 3:
        color = ''.join(c * 2 for c in color)
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def _luminance(color):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a, b, t):
    """a から b へ t の割合で寄せた色。"""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def gray_between(fg, bg):
    """打った分の色: fg と bg の中間から始め、地とのコントラストが足りなければ fg へ寄せる。"""
    t = 0.5
    color = mix(bg, fg, t)
    while contrast(color, bg) < GRAY_MIN_CONTRAST and t < 0.9:
        t += 0.05
        color = mix(bg, fg, t)
    return color


def palette(app, colors=None):
    """本体の今の配色（app のモジュールの BG・INK・MUTED）。取れなければ colors（デバッグメニューが渡す色）・既定。"""
    mod = sys.modules.get(type(app).__module__) if app is not None else None
    colors = colors or {}
    bg = getattr(mod, 'BG', None) or colors.get('bg') or '#f6f4ee'
    fg = getattr(mod, 'INK', None) or colors.get('ink') or '#1c2b2d'
    muted = getattr(mod, 'MUTED', None) or colors.get('muted') or mix(bg, fg, 0.6)
    try:
        dark = _luminance(bg) < 0.5
        gray = gray_between(fg, bg)
    except Exception:
        dark, gray = False, PROGRESS_GRAY
    good, bad = (('#6fd08a', '#ff8a80') if dark else ('#1a7f37', '#b3261e'))
    return dict(bg=bg, fg=fg, muted=muted, gray=gray, good=good, bad=bad, dark=dark)
SEPARATORS = '、，。'


def progress_on(environ=None):
    """お手本を打った字数ぶん左から灰色に（2026-11-24 うにさん）。CN_TYPING_CHECK_PROGRESS=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_PROGRESS') != '0'


def hide_input_on(environ=None):
    """入力欄を見えなくする（焦点・キー・IME はそのまま）。CN_TYPING_CHECK_HIDE_INPUT=0 で前の形。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK_HIDE_INPUT') != '0'


def gray_count(sample, typed):
    """お手本の左から灰色にする字数（2026-11-24 うにさん「入力した文字に応じて、問題文を左からグレー文字にする。文字の一致は
    見ない。読点があったらそこで足並みを合わせる」）。打った文の読点・句点（、，。）の数を k として、お手本の k 個目の区切りの
    直後から、打った文の最後の区切りの後の字数ぶん進める。次の区切りの手前で止める（はみ出さない）。"""
    sample = sample or ''
    typed = typed or ''
    seps = [i for i, ch in enumerate(sample) if ch in SEPARATORS]
    k = sum(1 for ch in typed if ch in SEPARATORS)
    if k == 0:
        start = 0
    elif k - 1 < len(seps):
        start = seps[k - 1] + 1
    else:
        return len(sample)
    last = max((i for i, ch in enumerate(typed) if ch in SEPARATORS), default=-1)
    after = len(typed) - last - 1
    stop = seps[k] if k < len(seps) else len(sample)
    return min(start + after, stop) if after > 0 else start


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_TYPING_CHECK') != '0'


def app_folder():
    return os.path.dirname(os.path.abspath(__file__))


def log_path():
    """記録の置き場。開発版はアプリのフォルダの typing_check\\log.jsonl。EXE（Store 版を含む）はアプリのフォルダに書けない
    ことがあるので、保存の場所（savedata_dir）の typing_check\\log.jsonl。"""
    folder = app_folder()
    if getattr(sys, 'frozen', False):
        try:
            from paths import savedata_dir
            folder = savedata_dir()
        except Exception:
            _quiet('typing_check.log_path#1')
    return os.path.join(folder, LOG_DIR, LOG_NAME)


def load_samples(path=None):
    path = path or os.path.join(app_folder(), SAMPLES_NAME)
    try:
        with open(path, encoding='utf-8') as f:
            lines = [l.strip() for l in f.read().splitlines()]
    except OSError:
        lines = []
    return [l for l in lines if l and not l.startswith('#')]


class SampleBag:
    """混ぜた順に出し続ける。全部出たら混ぜ直す。直前と同じ文は続けない（終わりは無い）。"""

    def __init__(self, samples, rng=None):
        self.samples = list(dict.fromkeys(samples))
        self.rng = rng or random.Random()
        self.bag = []
        self.last = None
        self.rounds = 0

    def _fill(self):
        if not self.bag:
            self.bag = list(self.samples)
            self.rng.shuffle(self.bag)
            self.rounds += 1
            if len(self.bag) > 1 and self.bag[-1] == self.last:
                self.bag[0], self.bag[-1] = self.bag[-1], self.bag[0]

    def next(self):
        if not self.samples:
            return ''
        self._fill()
        got = self.bag.pop()
        self.last = got
        return got

    def peek(self):
        """次に出す文（出さない）。品詞判定を先に頼むため（11-29 06:35Z）。"""
        if not self.samples:
            return ''
        self._fill()
        return self.bag[-1]


class Log:
    """1行ずつ足すだけ（消さない・番号を振り直さない）。書くたびに flush（窓を閉じても・アプリが落ちても残る）。"""

    def __init__(self, path=None):
        self.path = path or log_path()

    def add(self, record):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
            return True
        except Exception:
            return False


def _spans(result, key):
    out = []
    for span in (result or {}).get(key) or ():
        try:
            out.append([int(span[0]), int(span[1])])
        except Exception:
            _quiet('typing_check._spans#1')
    return out


class TypingCheck:
    def __init__(self, app, colors=None, log=None, samples=None, rng=None):
        self.app = app
        self.root = app.root
        self.log = log or Log()
        self.bag = SampleBag(samples if samples is not None else load_samples(), rng)
        self.session = '%d-%d' % (int(time.time()), os.getpid())
        self.serial = 0
        self.closed = False
        self.jobs = []                  # 子に頼む順（1つずつ頼む: 子は新しい頼みで古い頼みを捨てる）
        self.current = None             # 子に頼んでいる1つ
        self.plan_jobs = []             # 例題の品詞判定の頼み（補正の頼みの後に回す・11-29 06:35Z）
        self.pos_plans = {}             # 例題 → 品詞の範囲 [(品詞, 始め, 終わり)]
        self.hint = None
        self._pos_styles = {}
        self._line1_font = None
        self.worker = None
        self.worker_state = None
        self.poll_job = None
        self.tick_job = None
        self.results = []               # 出した答え（試験・窓の下の表示）
        self.session_records = []       # この窓を開いてから記録に足した行（記録をコピー・CN_TYPING_CHECK_COPY）
        self._copy_shift = False
        self._count_job = None
        self.keys = []
        self.commit_keys = {}           # (始め, 終わり, 表記) → (確定の打鍵, 分けられなかったか)・記録だけに使う
        self.loose_commits = {}         # 本体の Document が受け取らなかった確定 (始め, 終わり, 表記) → 読み
        self.t0 = time.monotonic()
        self.t0p = time.perf_counter()
        self.win = tk.Toplevel(self.root)
        self.win.title(_tr('タイピング検査'))
        self.narrow = narrow_on()
        if self.narrow:
            self.win.minsize(WIN_W, 200)        # 15:30Z うにさん「検査ウインドウの横幅を512にする」
        else:
            self.win.geometry('760x260')
            self.win.minsize(420, 200)
        self.win.protocol('WM_DELETE_WINDOW', self.close)
        self.pal = palette(app, colors) if theme_on() else None
        bg = self.pal['bg'] if self.pal else (colors or {}).get('bg')
        if bg:
            try:
                self.win.configure(bg=bg)
            except tk.TclError:
                pass
        self.chara = None
        if chara_on():
            try:
                self.chara = Chara(self.win, self.root)
            except Exception:
                self.chara = None
            if self.chara is not None and not self.chara.ready:
                self.chara = None
            if self.chara is not None:
                w, h = self.chara.size
                if self.narrow:
                    pass                                 # 幅 512・高さは中身に合わせる（下で決める）
                elif self.chara.top:
                    # 絵の場所・お手本・入力・帯が全部入る大きさ。画面より大きい時は画面に入る大きさ
                    want_w, want_h = max(760, w + 40), h + 260
                    try:
                        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
                    except tk.TclError:
                        sw, sh = want_w, want_h
                    self.win.geometry('%dx%d' % (min(want_w, sw - 40), min(want_h, sh - 80)))
                    self.win.minsize(min(want_w, sw - 40) // 2, min(want_h, sh - 80) // 2)
                else:
                    self.win.geometry('%dx%d' % (760 + w + 20, max(260, h + 30)))
        self.progress = progress_on()
        if self.progress:
            # お手本を左から灰色にするので、字ごとに色を付けられる Text（読むだけ・CN_TYPING_CHECK_PROGRESS）
            win_bg = str(self.win.cget('bg'))
            self.model = tk.Text(self.win, height=3 if narrow_on() else 2, wrap='char', font=('Yu Gothic UI', 14), bd=0,
                                 highlightthickness=0, bg=win_bg, cursor='arrow', takefocus=0)
            self.model.tag_configure('done', foreground=self.pal['gray'] if self.pal else PROGRESS_GRAY)
            if self.pal:
                self.model.configure(fg=self.pal['fg'])
            self.model.configure(state='disabled')
        else:
            self.model = tk.Label(self.win, text='', font=('Yu Gothic UI', 14), anchor='w', justify='left',
                                  wraplength=720)
        self.model.pack(fill='x', padx=14, pady=(14, 6))
        self.text = tk.Text(self.win, height=1, wrap='none', font=('Yu Gothic UI', 14), undo=True)
        self.hidden_input = hide_input_on()
        if self.hidden_input:
            # 入力欄を隠す（2026-11-24 うにさん「入力欄を隠す」・CN_TYPING_CHECK_HIDE_INPUT）。外へ出すと IME が効かないこと
            # があるので、欄は窓の中（お手本のすぐ下）に置いたまま、幅・高さを最小・字も地も入力カーソルも窓の地の色にする。
            # IME の変換の窓は入力カーソルの所＝お手本のすぐ下に出る。焦点・キー・IME の受け取りは今までどおり
            win_bg = str(self.win.cget('bg'))
            self.text.configure(width=1, height=1, bd=0, highlightthickness=0, padx=0, pady=0, bg=win_bg,
                                fg=win_bg, insertbackground=win_bg, insertwidth=1, selectbackground=win_bg,
                                selectforeground=win_bg, font=('Yu Gothic UI', 2))
            # 変換中の字はこの欄の所から下へ描く（ime_self_draw）。この欄は、決定後に打った文が出るお手本の2行目と同じ高さに
            # 置く（11-29 03:39Z うにさん「文字を確定する位置と、決定後に回答が出る位置の縦の位置を合わせる。すると余白が
            # できるので、2行分ほどウインドウの縦幅を縮める」）。お手本の欄は3行あるので、ボタンに重ならない（03:19Z「確定前の
            # 文字が出る位置がボタンに重なっている」）。お手本が字の欄でない形（CN_TYPING_CHECK_PROGRESS=0）は、お手本の下に
            # 2行分の空きを取る
            # 例題の品詞の一番大きい字（11-29 06:35Z）: その行の高さの下に置く（決定後の回答の行も同じ高さにする）
            self._pos_styles = pos_styles(getattr(app, 'settings', None)) if self.progress else {}
            sizes = [f[1] for f, _c in self._pos_styles.values() if f]
            self._line1_font = ('Yu Gothic UI', max(sizes)) if sizes and max(sizes) > 14 else None
            try:
                import tkinter.font as tkfont
                line = int(tkfont.Font(root=self.root, font=self._line1_font or ('Yu Gothic UI', 14)).metrics('linespace'))
                base_line = int(tkfont.Font(root=self.root, font=('Yu Gothic UI', 14)).metrics('linespace'))
            except Exception:
                line = base_line = 25
            if self.progress and line > base_line:
                # 1行目が大きい字の分だけ2行目が下がる: お手本の欄の下にその分を足し、変換中の字の2行分をボタンの上に保つ
                self.model.pack_configure(pady=(14, 6 + line - base_line))
            if self.progress:
                try:
                    top = int(float(self.model.cget('pady'))) + int(float(self.model.cget('bd')))
                except (tk.TclError, ValueError):
                    top = 1
                self.text.place(in_=self.model, x=0, y=top + line)
                self.text.lower(self.model)         # お手本の下に隠す（2行目の頭の字を欠かない）。焦点・IME はそのまま
                # 1問目だけの案内（11-29 06:35Z うにさん「1問目のときだけ、入力欄にグレー文字で、上の例文をタイピングして
                # エンターを押してください。と書き、入力をはじめたら消す」）。変換中の字と同じ所・中央
                self.hint = tk.Label(self.win, text=_tr(HINT_TEXT), font=('Yu Gothic UI', 11), bg=win_bg,
                                     fg=self.pal['gray'] if self.pal else PROGRESS_GRAY, bd=0, padx=0, pady=0)
                self._hint_y = top + line
            else:
                self.text.pack(anchor='w', padx=14, pady=(0, 2 * (line + 3) + 4))
            # IME の変換中の字は、お手本の字・色で、お手本のすぐ下（この欄の所）に描く（ime_self_draw）
            self.text._cn_ime_draw = {'font': ('Yu Gothic UI', 14), 'fg': self.pal['fg'] if self.pal else str(self.model.cget('fg')),
                                      'bg': win_bg, 'area': self.model, 'center': True}   # 中央に（11-29 06:35Z）
        else:
            self.text.pack(fill='x', padx=14, pady=(0, 8))
        try:        # 変換中の字をアプリが描く（ime_self_draw・CN_IME_SELF_DRAW・入っていなければ何もしない）
            import ime_self_draw
            ime_self_draw.attach(app, self.win)
        except Exception:
            _quiet('typing_check.TypingCheck.__init__#1')
        self.layout2 = score_layout2_on()
        self.buttons_up = self.layout2 and buttons_up_on()
        score_row = None
        if self.layout2:
            score_row = tk.Frame(self.win, bg=str(self.win.cget('bg')))
            score_row.pack(fill='x', padx=14)
        foot = tk.Frame(self.win, bg=str(self.win.cget('bg')))
        foot.pack(fill='x', padx=14)
        # ボタンは累計の行（1行上）の左端に左詰めで（11-29 15:30Z うにさん「スキップボタンを1行上に移し、スキップと記録をコピー
        # ボタンを左詰めで置く」・CN_TYPING_CHECK_BUTTONS_UP=0 で前の形＝一番下の行）
        buttons = score_row if self.buttons_up else foot
        self.skip_button = tk.Button(buttons, text=_tr('スキップ'), command=self.skip)
        self.skip_button.pack(side='left')
        self.copy_button = None
        if copy_on():
            # 記録をコピー（2026-11-24 うにさん「タイピングの記録をコピーできるようにしてください」）。Shift を押しながらで
            # log.jsonl の行のまま（JSON）。CN_TYPING_CHECK_COPY=0 で出さない
            self.copy_button = tk.Button(buttons, text=_tr('記録をコピー'), command=self.copy_log)
            self.copy_button.pack(side='left', padx=(8, 0))
            self.copy_button.bind('<ButtonPress-1>', lambda e: setattr(self, '_copy_shift', bool(int(e.state) & 0x1)),
                                  add=True)
        # スコア（右下・「累計 N（今回 +M）」・11-29 03:19Z うにさん）。累計はこの窓を閉じるまで
        self.score_total = load_score_total(self.log)      # 前の続き（11-29 06:20Z・CN_TYPING_CHECK_SCORE_KEEP）
        # 累計の右にハート（11-29 03:39Z うにさん「累計の右に、ハートのアイコンを出す。絵文字でもよい」）
        foot_bg = self.pal['bg'] if self.pal else str(self.win.cget('bg'))
        self.gain_frame = self.gain_text = self.gain_heart = self.gain_points = self.gain_open = None
        if self.layout2:
            # 11-29 15:15Z うにさん「ハートのアイコンは、累計の文字の右に置く。累計だけ1行上にずらし、右揃えで右端に置く。／今回の
            # 獲得スコアは、累計の下に置き、括弧を外して、採点時の入力した文字列を書き、その右に（ハートのアイコン +点数）と括弧に
            # 括って書く。」
            score_row.configure(bg=foot_bg)
            # 並びは「累計♥ N」（11-29 15:24Z うにさん「累計・ハート・スコア　とする。累計とハートの間にはスペースを入れない」）
            self.score_label = tk.Label(score_row, text='%d' % self.score_total, font=('Yu Gothic UI', 11, 'bold'),
                                        anchor='e', bg=foot_bg, padx=0)
            self.score_label.pack(side='right', padx=(4, 0))
            self.score_heart = tk.Canvas(score_row, width=15, height=18, bg=foot_bg, highlightthickness=0)
            draw_heart(self.score_heart, 0, 3)
            self.score_heart.pack(side='right')
            self.score_word = tk.Label(score_row, text=_tr('累計'), font=('Yu Gothic UI', 11, 'bold'), anchor='e', bg=foot_bg,
                                       padx=0)
            self.score_word.pack(side='right')
            gain_font = ('Yu Gothic UI', 10)
            self.gain_frame = tk.Frame(foot, bg=foot_bg)
            self.gain_points = tk.Label(self.gain_frame, text='', font=gain_font, bg=foot_bg, padx=0)
            self.gain_points.pack(side='right')
            self.gain_heart = tk.Canvas(self.gain_frame, width=16, height=16, bg=foot_bg, highlightthickness=0)
            draw_heart(self.gain_heart, 1, 2, size=13)
            self.gain_heart.pack(side='right')
            self.gain_open = tk.Label(self.gain_frame, text='（', font=gain_font, bg=foot_bg, padx=0)
            self.gain_open.pack(side='right')
            self.gain_text = tk.Label(self.gain_frame, text='', font=gain_font, bg=foot_bg, padx=0, anchor='e')
            self.gain_text.pack(side='right')
            if self.buttons_up:
                # 一番下の行は、はじめから高さを取っておく（窓の高さは開いた時に決まるので、後から出すと下が切れた）。
                # 最初の採点までは括弧とハートを隠す
                self.gain_open.configure(text='')
                self.gain_heart.itemconfigure('heart', state='hidden')
                self.gain_frame.pack(side='right')
        else:
            self.score_heart = tk.Canvas(foot, width=18, height=18, bg=foot_bg, highlightthickness=0)
            draw_heart(self.score_heart, 2, 3)
            self.score_heart.pack(side='right')
            self.score_label = tk.Label(foot, text=_tr('累計 %d') % self.score_total, font=('Yu Gothic UI', 11, 'bold'), anchor='e')
            self.score_label.pack(side='right')
        if self.buttons_up:
            # 「コピーしました」の知らせはボタンの右（一番下の行は打った文字列と（♥ +点数）だけにする）
            self.count_label = tk.Label(score_row, text='', font=('Yu Gothic UI', 9), anchor='w')
            self.count_label.pack(side='left', padx=(8, 0))
        else:
            self.count_label = tk.Label(foot, text='', font=('Yu Gothic UI', 9), anchor='e')
            self.count_label.pack(side='right', padx=(0, 10))
        self.answer = tk.Label(self.win, text='', font=('Yu Gothic UI', 9), anchor='w', justify='left',
                               wraplength=WIN_W - 30 if narrow_on() else 720)
        if self.pal:
            # 窓の中の帯（ボタン・数・答え）も同じ配色に（ダーク系で明るい灰色の帯が浮いていた・2026-11-24）
            pal = self.pal
            self.skip_button.configure(bg=pal['bg'], fg=pal['fg'], activebackground=pal['bg'], activeforeground=pal['fg'],
                                       relief='groove', highlightbackground=pal['bg'])
            self.count_label.configure(bg=pal['bg'], fg=pal['muted'])
            self.score_label.configure(bg=pal['bg'], fg=pal['fg'])
            for w in (self.gain_text, self.gain_open, self.gain_points, getattr(self, 'score_word', None)):
                if w is not None:
                    w.configure(bg=pal['bg'], fg=pal['fg'])
            self.answer.configure(bg=pal['bg'], fg=pal['fg'])
        # 左下の答え（一致／不一致）は窓に出さない（11-29 03:19Z うにさん「左下に出る一致と不一致の表示を消す」）。字は今まで通り
        # 入れておく（記録・試験が読む）。下の余白だけ残す
        tk.Frame(self.win, height=10, bg=str(self.win.cget('bg'))).pack(fill='x')
        if self.hidden_input:
            for w in (self.win, self.model, self.answer, self.count_label):
                w.bind('<Button-1>', lambda e: self.text.focus_set(), add=True)    # 窓を押したら入力欄へ
        self.bound = False
        self.short_count = 0
        self.last_key_at = time.monotonic()
        self.waiting_job = None
        if self.chara is not None:
            self.chara.show('start' if chara2_on() else 'normal')     # 開いた時は chara_start（16:54Z）
            if chara2_on():
                self.waiting_job = self.root.after(500, self._waiting_tick)
        self.text.bind('<Return>', self._on_return)
        self.text.bind('<KP_Enter>', self._on_return)
        self.text.bind('<KeyPress>', self._key_down, add=True)
        self.text.bind('<KeyRelease>', self._key_up, add=True)
        self.pasted = False
        self.paste_run = 0
        if paste_on():
            for name in ('<<Paste>>', '<<PasteSelection>>'):      # 右クリック・編集メニューの貼り付けもこの出来事
                self.text.bind(name, self._mark_paste, add=True)
        self._start_readings()
        self.decided = 0
        self.skipped = 0
        self.timer = timer_on()
        self.holding = False
        self.hold_job = None
        self.timer_job = None
        self.timer_start = None
        self.timer_up = False
        self.timer_item = None
        self.timer_label = None
        self.timer_clock = None
        if self.timer:
            self._make_timer()
        self.next_sample()
        self._ask_plan(self.sample)            # 1問目の品詞判定は開いた時にすぐ頼む
        self._show_hint(True)
        if self.narrow:
            try:
                self.model.configure(width=1)            # 幅は窓で決める（Text の既定の80字で広がらない）
                self.win.update_idletasks()
                self.win.geometry('%dx%d' % (WIN_W, self.win.winfo_reqheight()))
            except tk.TclError:
                pass
        self.text.focus_set()
        self._tick()

    # ---- お手本 --------------------------------------------------------------------------------
    def next_sample(self):
        self._show_hint(False)
        self.sample = self.bag.next()
        if self.progress:
            self.model.configure(state='normal')
            self.model.delete('1.0', 'end')
            self.model.insert('1.0', self.sample)
            self.model.configure(state='disabled')
            self._gray = 0
            self._paint_pos()
            if os.environ.get('CN_TYPING_CHECK_PREFETCH_ON_SHOW') != '0':
                # 次の例文の品詞判定は、例文を出した時（打ち始める前）に頼む。スキップ・時間切れでも次の文が塗られて出る（2026-11-29
                # 14:55Z うにさん「スキップすると次の例文に品詞フォントが適用されない。決定しない場合も次の文の判定を進めておく」）
                try:
                    self._ask_plan(self.sample)         # 今の文が先（まだ判定が無ければ）
                    self._ask_plan(self.bag.peek())
                except Exception:
                    _quiet('typing_check.TypingCheck.next_sample#plan')
        else:
            self.model.config(text=_raw(self.sample))         # 打つ文そのもの（訳さない）
        self._clear_input()
        if getattr(self, 'timer', False):
            self._timer_reset()

    # ---- 制限時間 ------------------------------------------------------------------------------
    def _make_timer(self):
        fg = self.pal['fg'] if self.pal else '#1c2b2d'
        bg = self.pal['bg'] if self.pal else str(self.win.cget('bg'))
        self.timer_fg = fg
        if self.chara is not None:
            c = self.chara.canvas
            w = int(c.cget('width'))
            h = int(c.cget('height'))
            top = h - 34 if chara2_on() else 4        # 16:54Z うにさん「タイマーの位置を、イラストの右下にする」
            # 数字の左に時計（11-29 03:39Z うにさん「タイマーの数字の左に、時計のアイコンを出す。絵文字でもよい。タイマーの桁が
            # 下がってもずれないように」）。数字は右の端をそろえ、時計は一番広い数字の左に固定する
            font = ('Yu Gothic UI', 16, 'bold')
            try:
                import tkinter.font as tkfont
                widest = int(tkfont.Font(root=self.root, font=font).measure(TIMER_WIDEST))
            except Exception:
                widest = 52
            right = w - 10
            cx = right - widest - 6 - CLOCK_R
            self.timer_box = c.create_rectangle(cx - CLOCK_R - 6, top, w - 4, top + 30, fill=bg, outline='')
            self.timer_item = c.create_text(right, top + 15, anchor='e', text='', font=font, fill=fg)
            draw_clock(c, cx, top + 15, fg)
            self.timer_clock = None
        else:
            row = tk.Frame(self.win, bg=bg)
            row.pack(fill='x', padx=14, before=self.model)
            self.timer_label = tk.Label(row, text='', font=('Yu Gothic UI', 16, 'bold'), anchor='e', bg=bg, fg=fg,
                                        width=len(TIMER_WIDEST))
            self.timer_label.pack(side='right')
            self.timer_clock = tk.Canvas(row, width=2 * CLOCK_R + 4, height=2 * CLOCK_R + 4, bg=bg, highlightthickness=0)
            self.timer_clock.pack(side='right')
            draw_clock(self.timer_clock, CLOCK_R + 2, CLOCK_R + 2, fg)

    def _show_timer(self, seconds, up=False, hidden=False, done=False):
        text = '' if hidden else '%.1f' % max(0.0, seconds)
        color = TIMER_DONE_COLOR if done else (TIMER_UP_COLOR if up else getattr(self, 'timer_fg', '#1c2b2d'))
        try:
            if self.timer_item is not None:
                c = self.chara.canvas
                c.itemconfigure(self.timer_item, text=text, fill=color)
                c.itemconfigure(self.timer_box, state='hidden' if hidden else 'normal')
                c.itemconfigure('clock', state='hidden' if hidden else 'normal')
            elif self.timer_label is not None:
                self.timer_label.configure(text=text, fg=color)
        except tk.TclError:
            pass
        self.timer_text = text

    def _timer_reset(self):
        if not self.timer:
            return
        self._cancel_timer()
        self.limit = time_limit(self.sample)
        self.timer_start = None
        self.timer_up = False
        self._show_timer(self.limit)

    def _timer_begin(self):
        if not self.timer or self.timer_start is not None or self.holding:
            return
        self.timer_start = time.monotonic()
        self._timer_tick()

    def _timer_tick(self):
        self.timer_job = None
        if self.closed or self.timer_start is None or self.holding:
            return
        left = self.limit - (time.monotonic() - self.timer_start)
        if left <= 0:
            self.timer_up = True
            if chara2_on():
                self._show_timer(0.0, hidden=True)   # 0 になったら隠す（16:54Z）。次へは進まない
            else:
                self._show_timer(0.0, up=True)        # 0.0 で止める・赤く（次へは進まない）
            return
        self._show_timer(left)
        try:
            self.timer_job = self.root.after(TIMER_TICK_MS, self._timer_tick)
        except tk.TclError:
            self.timer_job = None

    def _timer_left(self):
        """今の残り秒（表示と同じ小数1桁）。タイマーが無ければ None、始まる前は満の値、時間切れは 0.0。"""
        if not getattr(self, 'timer', False):
            return None
        limit = float(getattr(self, 'limit', 0.0) or 0.0)
        if self.timer_up:
            return 0.0
        if self.timer_start is None:
            return round(limit, 1)
        return round(max(0.0, limit - (time.monotonic() - self.timer_start)), 1)

    def _cancel_timer(self):
        if getattr(self, 'timer_job', None) is not None:
            try:
                self.root.after_cancel(self.timer_job)
            except tk.TclError:
                pass
            self.timer_job = None

    def _timer_fields(self):
        out = {}
        if self.timer:
            out.update(time_limit=getattr(self, 'limit', None), time_up=bool(self.timer_up))
        if chara2_on():
            out.update(chara=(self.chara.state if self.chara is not None else None), bind_count=self.short_count)
        return out

    def _count_short(self, typed):
        """短い決定（お手本より SHORT_BY 字以上少ない）を数え、SHORT_RUN 回続いたら chara_bind。UNBIND_WITHIN 字以内の決定で解く。
        3〜4字少ない決定は数をそのままにする。"""
        short_by = len(self.sample) - len(typed)
        if short_by >= SHORT_BY:
            self.short_count += 1
            if self.short_count >= SHORT_RUN and not self.bound:
                self.bound = True
                if self.chara is not None:
                    self.chara.stop()
                    self.chara.show('bind')
        elif short_by <= UNBIND_WITHIN:
            self.short_count = 0
            if self.bound:
                self.bound = False                      # 解けた: いつもの流れ（ええっ→どうぞ→標準）に戻す

    def _waiting_tick(self):
        self.waiting_job = None
        if self.closed:
            return
        if (self.chara is not None and not self.bound and not self.holding and self.chara.state == 'normal'
                and time.monotonic() >= getattr(self.chara, 'busy_until', 0.0)
                and time.monotonic() - self.last_key_at >= WAITING_S):
            self.chara.show('waiting')               # 13秒キーを押さなければ
        try:
            self.waiting_job = self.root.after(500, self._waiting_tick)
        except tk.TclError:
            self.waiting_job = None

    def _hold_then_next(self, typed):
        """決定: タイマーとお手本を隠して打った文を出し、HOLD_MS 止めてから次の文へ。止めの間のキーは受け付けない。"""
        self.holding = True
        self._cancel_timer()
        left = getattr(self, 'decided_left', None)
        if left is None:
            self._show_timer(0, hidden=True)
        else:
            # 止めて、その時の残り秒を黄色で出したまま（11-29 03:19Z うにさん「確定時にタイマーは表示を残して、タイマーを止め、
            # タイマーの数字を黄色にする」）。次の文で満の値・いつもの色に戻る
            self._show_timer(left, done=True)
        if chara2_on():
            # 16:54Z: タイマーとお手本を消し（タイマーは 11-29 から残す）、0.3秒待ってから、お手本があった行の1行下に打った文を出し、2秒止める
            self._set_model('')
            try:
                self.hold_job = self.root.after(SHOW_TYPED_AFTER_MS, lambda: self._show_typed_below(typed))
            except tk.TclError:
                self._show_typed_below(typed)
            return
        try:
            if self.progress:
                self.model.configure(state='normal')
                self.model.delete('1.0', 'end')
                self.model.insert('1.0', typed)
                self.model.configure(state='disabled')
                self._center_answer('1.0')
            else:
                self.model.config(text=_raw(typed))
        except tk.TclError:
            pass
        try:
            self.hold_job = self.root.after(HOLD_MS, self._end_hold)
        except tk.TclError:
            self._end_hold()

    def _set_model(self, text):
        try:
            if self.progress:
                self.model.configure(state='normal')
                self.model.delete('1.0', 'end')
                self.model.insert('1.0', text)
                self.model.configure(state='disabled')
            else:
                self.model.config(text=_raw(text))
        except tk.TclError:
            pass

    def _center_answer(self, start):
        """決定後に出した入力文（start から終わりまで）を欄の幅の中央に（2026-11-29 14:46Z うにさん「決定時、表示する入力文も
        センタリングする。」・折り返した行もそれぞれ中央）。CN_TYPING_CHECK_ANSWER_CENTER=0 で前の形（左から）。
        試験: tests_typing_check_answer_center_20261129"""
        if not self.progress or os.environ.get('CN_TYPING_CHECK_ANSWER_CENTER') == '0':
            return
        try:
            self.model.tag_configure('tc_answer', justify='center')
            self.model.tag_add('tc_answer', start, 'end')
        except tk.TclError:
            pass

    def _show_typed_below(self, typed):
        self.hold_job = None
        if self.closed:
            return
        self._set_model(chr(10) + typed)             # お手本の行は空けて、その1行下
        if self.progress and getattr(self, '_line1_font', None):
            try:        # 空けた1行目を例題の一番大きい字の高さに（変換中の字と同じ高さに回答を出す・11-29 06:35Z）
                self.model.tag_configure('tc_line1', font=self._line1_font)
                self.model.tag_add('tc_line1', '1.0', '2.0')
            except tk.TclError:
                pass
        self._center_answer('2.0')
        try:
            self.hold_job = self.root.after(hold_typed_ms(), self._end_hold)
        except tk.TclError:
            self._end_hold()

    def _end_hold(self):
        self.hold_job = None
        if self.closed:
            return
        self.holding = False
        self.next_sample()
        try:
            self.text.focus_set()
        except tk.TclError:
            pass

    def _clear_input(self):
        self.text.delete('1.0', 'end')
        try:
            self.text.edit_reset()
        except tk.TclError:
            pass
        self.keys = []
        self.commit_keys = {}
        self.loose_commits = {}
        self.pasted = False                     # ペーストの印は文ごと
        self.t0 = time.monotonic()
        self.t0p = time.perf_counter()
        if self.doc is not None:
            self.doc.update('', discard_readings=True, edited=True)
        if self.strokes is not None:
            try:
                self.strokes.clock.take()
            except Exception:
                _quiet('typing_check.TypingCheck._clear_input#1')

    # ---- IME の確定と打鍵（本体のメモ欄と同じ形）-----------------------------------------------------
    def _start_readings(self):
        self.doc = None
        self.events = None
        self.strokes = None
        try:
            from analysis_work import Document, observe_text
            self.doc = Document(self.text, '')
            observe_text(self.text, on_edit=self._edited)
        except Exception:
            self.doc = None
        try:
            from ime_events import ResultEvents
            self.events = ResultEvents(self.win.winfo_id())
            self.events.ranges.set_owner(self.text)
        except Exception:
            self.events = None
        try:
            import stroke_keys
            self.strokes = stroke_keys.Strokes()
            self.strokes.install(self.text)
        except Exception:
            self.strokes = None

    def _edited(self, text, discard=False, edit=None):
        try:
            if '\n' in text:
                self.root.after_idle(self._drop_newlines)
            if self.events is not None and self.doc is not None:
                inserted = (edit[0], edit[1] + len(text) - len(self.doc.text)) if edit and not discard else None
                self.events.ranges.edited(self.text, edit, inserted, discard)
            if self.doc is not None:
                self.doc.update(text, discard_readings=discard, edited=True, edit=edit)
        except Exception:
            _quiet('typing_check.TypingCheck._edited#1')

    def _drop_newlines(self):
        try:
            while True:
                at = self.text.search('\n', '1.0', 'end-1c')
                if not at:
                    break
                self.text.delete(at)
        except tk.TclError:
            pass

    def _drain(self):
        if self.events is None or self.doc is None:
            return
        try:
            self.events.take()
            taken = list(self.events.ranges.take(self.text, self.doc.text))
            if not taken:
                return
            if detail_on():
                # 確定ごとの打鍵（2026-11-24 CN_TYPING_CHECK_DETAIL）。前は文節ごとに for_commits を呼び、2文節以上の確定
                # （文を変換して確定した時のふつうの形）では打鍵を捨てていた（strokes が空）。本体のメモ欄と同じく、確定1回の
                # 打鍵を1度だけ取り、2文節以上は stroke_split で文節の読みに分ける（app._commit_strokes_for と同じ）。
                # 分けられない時、補正へは渡さず（本体と同じ）、記録には確定の全部の打鍵を先頭の文節に残す（whole_commit）
                keys, shifts = self.strokes.clock.take() if self.strokes else ((), ())
                keys, shifts = tuple(keys), tuple(shifts)
                parts = None
                if len(taken) == 1:
                    parts = [(keys, shifts)]
                elif keys:
                    try:
                        import keyboard_layout
                        import stroke_split
                        settings = getattr(self.app, 'settings', None)
                        parts = stroke_split.split(keys, shifts, [r for _s, _e, _f, r in taken],
                                                   (settings.get('input_method') if settings else None) or 'kana',
                                                   keyboard_layout.spec(settings) if settings is not None else None)
                    except Exception:
                        parts = None
                    if parts is not None and len(parts) != len(taken):
                        parts = None
                for i, (start, end, surface, reading) in enumerate(taken):
                    k, s = parts[i] if parts is not None else ((), ())
                    settings = getattr(self.app, 'settings', None)
                    try:
                        import keyboard_layout
                        spec = keyboard_layout.spec(settings) if settings is not None else None
                    except Exception:
                        spec = None
                    try:
                        import commit_digits
                        kept_in_doc, _parts = commit_digits.remember(
                            self.doc, start, end, surface, reading, k, s,
                            (settings.get('input_method') if settings else None) or 'kana', spec)
                    except Exception:
                        kept_in_doc = self.doc.remember(start, end, surface, reading, k, s)
                    if not kept_in_doc and keep_commits_on():
                        # 本体の Document は、読みに数字などかな以外が混ざる確定（5分ほどの → 5ふんほどの）を受け取らない
                        # （analysis_work.Document.remember・is_kana_reading）。記録には残す（CN_TYPING_CHECK_KEEP_COMMITS）
                        try:
                            from ime_readings import reading_to_hiragana
                            hira = reading_to_hiragana(reading)
                        except Exception:
                            hira = to_hira(reading)
                        self.loose_commits[(start, end, surface)] = hira
                    if parts is None and i == 0 and keys:
                        self.commit_keys[(start, end, surface)] = (keys, True)
                    elif k:
                        self.commit_keys[(start, end, surface)] = (tuple(k), False)
                return
            for start, end, surface, reading in taken:
                keys, shifts = self.strokes.for_commits(1 if len(taken) == 1 else 2) if self.strokes else ((), ())
                self.doc.remember(start, end, surface, reading, keys, shifts)
        except Exception:
            _quiet('typing_check.TypingCheck._drain#1')

    def _tick(self):
        self.tick_job = None
        if self.closed:
            return
        self._drain()
        if getattr(self, 'timer', False) and self.timer_start is None and not self.holding:
            try:
                if self._composition():
                    self._timer_begin()         # IME の変換が始まった時も
                    if chara2_on() and self.chara is not None and self.chara.state == 'start' and not self.bound:
                        self.chara.show('normal')
            except Exception:
                _quiet('typing_check.TypingCheck._tick#1')
        if self.progress and not getattr(self, 'holding', False):
            self.update_progress()
        try:
            self.tick_job = self.root.after(TICK_MS, self._tick)
        except tk.TclError:
            pass

    def _composition(self):
        """IME の変換中の字（未確定・読むだけ）。取れなければ ''。"""
        try:
            import ime_watch
            got = ime_watch.read_composition(int(self.win.winfo_id())) or {}
            return got.get('comp') or ''
        except Exception:
            return ''

    def update_progress(self, typed=None, composing=None):
        """お手本を、打った字数ぶん左から灰色に（字が合っているかは見ない）。変わった時だけ描き直す。"""
        if not self.progress:
            return None
        if typed is None:
            typed = self.typed()
        if composing is None:
            # 確定した字だけを数える（2026-11-24 15:10Z うにさん「文字を確定していない時は、まだグレーにしない」）
            composing = ''
        count = gray_count(self.sample, typed + composing)
        if count != getattr(self, '_gray', None):
            self._gray = count
            try:
                self.model.tag_remove('done', '1.0', 'end')
                if count:
                    self.model.tag_add('done', '1.0', '1.0+%dc' % count)
            except tk.TclError:
                pass
        return count

    def _ms(self):
        # 打鍵の間隔を見るため、時計は perf_counter（monotonic は Windows で 15.6ms 刻み・CN_TYPING_CHECK_DETAIL）
        if detail_on():
            return int((time.perf_counter() - self.t0p) * 1000)
        return int((time.monotonic() - self.t0) * 1000)

    def _key_down(self, event):
        if getattr(self, 'holding', False):
            return 'break'                      # 止めの間のキーは受け付けない（次の文に持ち越さない）
        if getattr(self, 'hint', None) is not None:
            self._show_hint(False)              # 入力をはじめたら案内を消す（IME が受けたキーも）
        if paste_on() and is_paste_key(event):
            self._mark_paste()
        self.keys.append([self._ms(), 'd', str(event.keysym), int(event.keycode or 0)])
        if chara2_on():
            self.last_key_at = time.monotonic()
            chara = getattr(self, 'chara', None)
            bound = getattr(self, 'bound', False)
            if chara is not None and chara.state == 'waiting' and not bound:
                chara.show('normal')                  # 13秒の待ちから戻る（どのキーでも）
            pending = key_fix_on() and int(event.keycode or 0) == PROCESS_KEY
            if not pending and starts_typing(str(event.keysym), event.keycode):
                if chara is not None and chara.state == 'start' and not bound:
                    chara.show('normal')
                if getattr(self, 'timer', False):
                    self._timer_begin()
            return None
        if getattr(self, 'timer', False) and str(event.keysym) not in ('Shift_L', 'Shift_R', 'Control_L', 'Control_R',
                                                                         'Alt_L', 'Alt_R', 'Return', 'KP_Enter'):
            self._timer_begin()                 # 1字目（最初のキーの押し）で始める

    def _mark_paste(self, event=None):
        """ペーストのコマンドを受けた: この文に「ペーストあり」の印（貼り付けそのものは止めない）。"""
        if not getattr(self, 'holding', False):
            self.pasted = True
        return None

    def _key_up(self, event):
        self.keys.append([self._ms(), 'u', str(event.keysym), int(event.keycode or 0)])
        if (chara2_on() and key_fix_on() and not getattr(self, 'holding', False)
                and starts_typing(str(event.keysym), event.keycode)
                and any(k[1] == 'd' and k[3] == PROCESS_KEY for k in self.keys)):
            # IME が受けた押し（229）の離し: 字のキーなら1字目（切り替えキーの離し 243/244 などは始めない）
            chara = getattr(self, 'chara', None)
            if chara is not None and chara.state == 'start' and not getattr(self, 'bound', False):
                chara.show('normal')
            if getattr(self, 'timer', False):
                self._timer_begin()

    def _composing(self):
        try:
            import ime_watch
            return bool(ime_watch.composition_active(int(self.win.winfo_id())))
        except Exception:
            return False

    # ---- 決定・スキップ・途中 ------------------------------------------------------------------------
    def typed(self):
        return self.text.get('1.0', 'end-1c').replace('\n', '')

    def _record(self, kind, typed, extra=None):
        self.serial += 1
        self._drain()
        readings = []
        if self.doc is not None and typed == self.doc.text:
            for item in self.doc.occurrences:
                strokes = [list(x) if isinstance(x, (tuple, list)) else x for x in (getattr(item, 'strokes', ()) or ())]
                entry = dict(start=item.start, end=item.end, surface=item.surface, reading=item.reading, strokes=strokes)
                kept = self.commit_keys.get((item.start, item.end, item.surface)) if detail_on() else None
                if kept is not None:
                    if not strokes:
                        entry['strokes'] = [list(x) if isinstance(x, (tuple, list)) else x for x in kept[0]]
                    if kept[1]:
                        entry['whole_commit'] = True    # 2文節以上の確定を分けられなかった: 確定の全部の打鍵
                readings.append(entry)
        if keep_commits_on() and getattr(self, 'loose_commits', None):
            covered = [(r['start'], r['end']) for r in readings]
            for (start, end, surface), hira in sorted(self.loose_commits.items()):
                if typed[start:end] != surface or any(a < end and start < b for a, b in covered):
                    continue                    # その後の書き換えで位置がずれた・ほかの確定と重なる
                kept = self.commit_keys.get((start, end, surface)) if detail_on() else None
                strokes = [list(x) if isinstance(x, (tuple, list)) else x for x in (kept[0] if kept else ())]
                readings.append(dict(start=start, end=end, surface=surface, reading=hira, strokes=strokes,
                                     not_in_doc=True))
            readings.sort(key=lambda r: r['start'])
        record = dict(id='%s-%d' % (self.session, self.serial), kind=kind,
                      time=time.strftime('%Y-%m-%dT%H:%M:%S'), sample=self.sample, typed=typed,
                      keys=list(self.keys), readings=readings,
                      input_method=(self.app.settings.get('input_method') if getattr(self.app, 'settings', None) else None)
                      or 'kana', skipped=(kind == 'skip'))
        if detail_on():
            # 15:30Z うにさん: 秒は最初のキーを押してから決定（スキップ・途中はその時）まで。お手本の読みと打った平仮名も残す
            downs = [k[0] for k in record['keys'] if len(k) > 1 and k[1] == 'd']
            try:
                record['typing_seconds'] = round((self._ms() - downs[0]) / 1000.0, 2) if downs else None
            except Exception:
                record['typing_seconds'] = None
            record['sample_reading'] = sample_reading(self.sample)
            record['typed_kana'] = typed_kana(typed, readings)
        record.update(extra or {})
        self.log.add(record)
        getattr(self, 'session_records', []).append(record)
        return record

    def _on_return(self, event=None):
        if self._composing():
            return None                 # 変換中の Enter は IME の確定
        self.decide()
        return 'break'

    def decide(self):
        typed = self.typed()
        if not typed.strip():
            return 'break'
        if getattr(self, 'holding', False):
            return 'break'
        self.decided_left = self._timer_left()
        fields = self._timer_fields()
        if self.decided_left is not None:
            fields['timer_left'] = self.decided_left          # スコアの残り時間（11-29・項目を足すだけ）
        pasted = paste_on() and bool(getattr(self, 'pasted', False))
        if pasted:
            fields['pasted'] = True                           # ペーストあり（12-01・項目を足すだけ）
            self.paste_run = getattr(self, 'paste_run', 0) + 1
        else:
            self.paste_run = 0
        record = self._record('decide', typed, fields)
        self.decided += 1
        task_readings = ()
        if self.doc is not None and typed == self.doc.text:
            try:
                task_readings = tuple(self.doc.row_readings(0, typed))
            except Exception:
                task_readings = ()
        self.jobs.append(dict(id=record['id'], sample=self.sample, typed=typed, readings=task_readings,
                              sample_reading=record.get('sample_reading'), typed_kana=record.get('typed_kana'),
                              timer_left=self.decided_left, decided_at=time.monotonic()))
        if pasted:
            self.jobs[-1]['pasted'] = True
        try:
            self._ask_plan(self.bag.peek())     # 次の例題の品詞判定を、待ちの間に用意する（11-29 06:35Z）
        except Exception:
            _quiet('typing_check.TypingCheck.decide#plan')
        self._show_count()
        if chara2_on():
            self._count_short(typed)
        # 決定時の絵: ペーストありは chara_waiting、PASTE_BIND_RUN 回続いたらその回から chara_bind（12-01 うにさん）
        face = (('bind' if self.paste_run >= PASTE_BIND_RUN else 'waiting') if pasted else 'surprised')
        if self.timer:
            hold = (SHOW_TYPED_AFTER_MS + hold_typed_ms()) if chara2_on() else HOLD_MS
            if self.chara is not None and not self.bound:      # ええっは止めの間、どうぞは次の文が出た時
                self.chara.sequence((face, hold), ('please', PLEASE_MS), ('normal', None))
            self._hold_then_next(typed)
        else:
            if self.chara is not None:
                self.chara.sequence((face, SURPRISED_MS), ('please', PLEASE_MS), ('normal', None))
            self.next_sample()
        self._pump()
        return 'break'

    def skip(self):
        if getattr(self, 'holding', False):
            return
        self._record('skip', self.typed(), self._timer_fields() if getattr(self, 'timer', False) else None)
        self.skipped += 1
        self.paste_run = 0                      # スキップでペーストの続きを数え直す
        self._show_count()
        if self.chara is not None and not self.bound:
            self.chara.sequence(('please', PLEASE_MS), ('normal', None))
        self.next_sample()
        self.text.focus_set()

    def copy_log(self, as_json=None):
        """この窓を開いてからの記録をクリップボードへ（読む形・Shift なら log.jsonl の行のまま）。入れた文の数を返す。"""
        as_json = self._copy_shift if as_json is None else as_json
        self._copy_shift = False
        if as_json:
            text = chr(10).join(json.dumps(r, ensure_ascii=False) for r in self.session_records)
            count = sum(1 for r in self.session_records if r.get('kind') != 'result')
        else:
            text, count = format_records(self.session_records)
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except tk.TclError:
            return 0
        try:
            self.count_label.config(text=_tr('コピーしました（%d文）') % count)
            if self._count_job is not None:
                self.root.after_cancel(self._count_job)
            self._count_job = self.root.after(2000, self._restore_count)
        except tk.TclError:
            pass
        try:
            self.text.focus_set()
        except tk.TclError:
            pass
        return count

    def _show_score(self, text):
        if self.closed:
            return
        if isinstance(text, tuple):
            self._show_score2(*text)
            return
        try:
            self.score_label.config(text=text)
        except (tk.TclError, AttributeError):
            pass

    def _show_score2(self, total, gained, typed):
        """累計の行（右端・「累計 N」＋ハート）と、その下の獲得の行（打った文字列＋「（♥ +M）」）。長い文字列は頭を「…」で詰め、
        右端の（♥ +M）は必ず見える（11-29 15:15Z）。"""
        try:
            self.score_label.config(text='%d' % total)
            self.gain_points.config(text='+%d）' % gained)
            self.gain_open.config(text='（')
            self.gain_heart.itemconfigure('heart', state='normal')
            if not self.gain_frame.winfo_manager():
                self.gain_frame.pack(side='right')
            self.gain_text.config(text=typed)
            self.win.update_idletasks()
            self.gain_text.config(text=self._fit_gain_text(typed))
        except (tk.TclError, AttributeError):
            pass

    def _fit_gain_text(self, typed):
        import tkinter.font as tkfont
        foot = self.gain_frame.master
        left = 0
        for w in (self.skip_button, getattr(self, 'copy_button', None), self.count_label):
            if w is not None and w.winfo_manager() and w.master is foot:
                left = max(left, w.winfo_x() + w.winfo_width() + 8)
        fixed = self.gain_open.winfo_reqwidth() + self.gain_heart.winfo_reqwidth() + self.gain_points.winfo_reqwidth()
        # 閉じ括弧が欄の右端（累計の右端とそろう所）まで来るまで字を入れる（11-29 15:30Z「閉じた括弧の右側に」空きがあった）
        room = foot.winfo_width() - left - fixed - 2
        font = tkfont.Font(root=self.win, font=self.gain_text.cget('font'))
        if room <= 0:
            return ''
        if font.measure(typed) <= room:
            return typed
        for k in range(len(typed) - 1, 0, -1):
            cut = '…' + typed[-k:]
            if font.measure(cut) <= room:
                return cut
        return '…'

    # ---- 例題の品詞の塗り・1問目の案内（11-29 06:35Z）-----------------------------------------------------
    def _ask_plan(self, text):
        if (not text or not self.progress or not getattr(self, '_pos_styles', None) or text in self.pos_plans
                or any(j['text'] == text for j in self.plan_jobs)):
            return
        self.plan_jobs.append(dict(kind='plans', text=text))
        try:
            self.root.after(1, lambda: self._pump())      # 開いている途中・決定の途中では頼まない（手が空いてから）
        except tk.TclError:
            pass

    def _plans_answered(self, values):
        for text, plan in (values or {}).items():
            try:
                self.pos_plans[text] = [(str(m), int(a), int(z)) for m, a, z in plan[2]]
            except Exception:
                self.pos_plans[text] = []
        if len(self.pos_plans) > 64:
            for key in list(self.pos_plans)[:-32]:
                if key != getattr(self, 'sample', None):
                    self.pos_plans.pop(key, None)
        if not getattr(self, 'holding', False):
            self._paint_pos()

    def _paint_pos(self):
        """今の例題に品詞の大きさ・色を付ける（判定が来ていなければ無地のまま）。打った分の灰色は上に重ねる。"""
        styles = getattr(self, '_pos_styles', None)
        spans = self.pos_plans.get(getattr(self, 'sample', None))
        if not self.progress or not styles or not spans:
            return
        m = self.model
        try:
            for major, (font, color) in styles.items():
                tag = pos_tag(major)
                options = {}
                if font:
                    options['font'] = font
                if color:
                    options['foreground'] = color
                m.tag_configure(tag, **options)
                m.tag_remove(tag, '1.0', 'end')
            for major, a, z in spans:
                if major in styles and z > a:
                    m.tag_add(pos_tag(major), '1.0+%dc' % a, '1.0+%dc' % z)
            m.tag_raise('done')
        except tk.TclError:
            pass

    def _show_hint(self, on):
        hint = getattr(self, 'hint', None)
        if hint is None:
            return
        try:
            if on and self.decided == 0 and self.skipped == 0 and not self.keys:
                hint.place(in_=self.model, relx=0.5, y=self._hint_y, anchor='n')
                hint.lift()
            else:
                hint.place_forget()
        except tk.TclError:
            pass

    def _restore_count(self):
        self._count_job = None
        self._show_count()

    def _show_count(self):
        try:
            # 決定・スキップの数は、新しい出し方では出さない（11-29 15:15Z「決定とスキップのカウント表示を消す」・記録は今まで通り）
            self.count_label.config(text='' if getattr(self, 'layout2', False) else
                                    _tr('決定 %d・スキップ %d') % (self.decided, self.skipped))
        except tk.TclError:
            pass

    def close(self):
        if self.closed:
            return
        typed = self.typed() if self.win.winfo_exists() else ''
        if typed or self.keys:
            self._record('partial', typed, self._timer_fields() if getattr(self, 'timer', False) else None)  # 打ちかけで閉じた
        self.closed = True
        if self.chara is not None:
            self.chara.stop()
        if getattr(self, 'waiting_job', None) is not None:
            try:
                self.root.after_cancel(self.waiting_job)
            except tk.TclError:
                pass
            self.waiting_job = None
        if getattr(self, 'timer', False):
            self._cancel_timer()
            if self.hold_job is not None:
                try:
                    self.root.after_cancel(self.hold_job)
                except tk.TclError:
                    pass
                self.hold_job = None
        if getattr(self, '_count_job', None) is not None:
            try:
                self.root.after_cancel(self._count_job)
            except tk.TclError:
                pass
            self._count_job = None
        for name in ('poll_job', 'tick_job'):
            job = getattr(self, name)
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
        try:
            if self.events is not None:
                self.events.close()
        except Exception:
            _quiet('typing_check.TypingCheck.close#1')
        try:
            if self.worker is not None:
                self.worker.close()
        except Exception:
            _quiet('typing_check.TypingCheck.close#2')
        try:        # 窓を壊す前に、変換中の字を描く手続きを外す（ime_self_draw）
            import ime_self_draw
            ime_self_draw.detach(self.app, self.win)
        except Exception:
            _quiet('typing_check.TypingCheck.close#3')
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if getattr(self.app, '_typing_check', None) is self:
            self.app._typing_check = None

    # ---- 補正（解析の子・待たない）------------------------------------------------------------------
    def _task(self, job):
        if job.get('kind') == 'plans':
            return dict(kind='plans', texts=[job['text']])
        import keyboard_layout
        settings = getattr(self.app, 'settings', None)
        return dict(kind='quick', lines=[job['typed']],
                    input_method=(settings.get('input_method') if settings else None) or 'kana',
                    keyboard=keyboard_layout.spec(settings) if settings is not None else None,
                    attested=tuple(getattr(self.app, '_attested_surfaces', {}) or ()),
                    readings={0: job['readings']}, calculations={0: ()})

    def _pump(self):
        if self.closed or self.current is not None or not (self.jobs or getattr(self, 'plan_jobs', None)):
            return
        job = self.jobs.pop(0) if self.jobs else self.plan_jobs.pop(0)
        try:
            from analysis_worker import Worker, snapshot, state_key
            if self.worker is None or not self.worker.process.is_alive():
                if self.worker is not None:
                    self.worker.close()
                self.worker = Worker()
                self.worker_state = None
            dependencies = state_key(self.app)
            state = snapshot(self.app) if self.worker_state != dependencies else None
            job['request'] = self.worker.submit(self._task(job), state)
            self.worker_state = dependencies
            job['asked'] = time.monotonic()
            self.current = job
        except Exception as error:
            if job.get('kind') != 'plans':
                self._answered(job, None, error=repr(error)[:200])
            return
        self._schedule_poll()

    def _schedule_poll(self):
        if self.poll_job is None and not self.closed:
            try:
                self.poll_job = self.root.after(POLL_MS, self._poll)
            except tk.TclError:
                self.poll_job = None

    def _poll(self):
        self.poll_job = None
        job = self.current
        if job is None or self.closed:
            return
        try:
            value = self.worker.poll(job['request'])
        except Exception as error:
            self.current = None
            if job.get('kind') == 'plans':
                self._pump()
                return
            self._answered(job, None, error=repr(error)[:200])
            self._pump()
            return
        if value is None:
            self._schedule_poll()
            return
        self.current = None
        if job.get('kind') == 'plans':
            self._plans_answered(value if isinstance(value, dict) else {})
            self._pump()
            return
        result = None
        try:
            result = (value.get('results') or [None])[0]
        except Exception:
            result = None
        self._answered(job, result)
        self._pump()

    def _answered(self, job, result, error=None):
        corrected = (result or {}).get('corrected') if isinstance(result, dict) else None
        if corrected is None and isinstance(result, dict):
            corrected = result.get('original')
        match = same_text(corrected, job['sample']) if corrected is not None else None
        odd = _spans(result, 'odd_spans')
        unsure = _spans(result, 'unsure_spans')
        record = dict(id=job['id'], kind='result', time=time.strftime('%Y-%m-%dT%H:%M:%S'), sample=job['sample'],
                      typed=job['typed'], corrected=corrected, purple=odd, unsure=unsure, match=match,
                      seconds=round(time.monotonic() - job.get('asked', time.monotonic()), 2))
        if error:
            record['error'] = error
        if detail_on():
            # 行の検査（row_state）が読むのと同じ答えの項目をそのまま足す（2026-11-24 CN_TYPING_CHECK_DETAIL・補正の担当の形）:
            # odd_reasons＝紫ごとの［始め, 終わり, 理由…］、details＝直しごとの［元の字, 直した字, 理由］。前の項目は変えない
            record['detail_version'] = DETAIL_VERSION
            record['odd_reasons'] = _plain((result or {}).get('odd_reasons') if isinstance(result, dict) else None)
            record['details'] = _plain((result or {}).get('details') if isinstance(result, dict) else None)
            # 判定（15:30Z うにさん「ひらがなの入力は一致していて変換が違う場合は、変換の不一致」）
            if match:
                record['verdict'] = 'match'
            elif match is not None:
                typed_kana = drop_extra_period(job.get('typed_kana'), job['sample'])      # 句点の付け足しは外して比べる
                same = (typed_kana is not None and job.get('sample_reading') is not None
                        and _kana_norm(typed_kana) == _kana_norm(job['sample_reading']))
                matched = _kana_norm(job['sample_reading']) if same else None
                if not same and typed_kana is not None and alt_readings_on():
                    try:
                        matched = match_reading(job['sample'], typed_kana)   # 別の読みにも当てる（1文に1回）
                    except Exception:
                        matched = None
                    same = matched is not None
                record['verdict'] = 'conversion_mismatch' if same else 'mismatch'
                if matched is not None:
                    record['matched_reading'] = matched
            record['sample_reading'] = job.get('sample_reading')
            record['typed_kana'] = job.get('typed_kana')
        # スコア（11-29 03:19Z うにさん・項目を足すだけ）。判定が無い形（CN_TYPING_CHECK_DETAIL=0）は一致かどうかだけで
        verdict = None if error else (record.get('verdict') or ('match' if match else None))
        gained = score_for(verdict, job.get('timer_left'), job['sample'])
        if (verdict == 'mismatch' and not error and corrected is not None
                and os.environ.get('CN_TYPING_CHECK_PARTIAL_SCORE') != '0'):
            gained = partial_score(job['sample'], corrected)     # 読みも違う不一致（11-29 15:34Z）
        pasted = bool(job.get('pasted')) and paste_on()
        if pasted:
            # ペーストあり: 字が例文と同じでも不一致として、不一致の採点（頭から一致＋末尾から一致の字数）。記録の判定（match・
            # verdict）は本当のまま残す（結果をコピーで正しく書く・12-01 うにさん）
            record['pasted'] = True
            gained = 0 if (error or corrected is None) else partial_score(job['sample'], corrected)
        self.score_total = getattr(self, 'score_total', 0) + gained
        if gained:
            save_score_total(self.log, self.score_total)
        record['score'] = gained
        record['score_total'] = self.score_total
        self.log.add(record)
        getattr(self, 'session_records', []).append(record)
        self.results.append(record)
        if self.closed:
            return
        # 表示は決定から SCORE_ADD_DELAY_MS 後（答えがそれより遅ければ答えの時）。記録は上で書いた
        shown = _tr('累計 %d（今回 +%d）') % (self.score_total, gained)
        if getattr(self, 'layout2', False):
            shown = (self.score_total, gained, job.get('typed') or '')
        wait = score_add_delay_ms() - int((time.monotonic() - job.get('decided_at', time.monotonic())) * 1000)
        if wait > 0:
            try:
                self.root.after(wait, lambda: self._show_score(shown))
            except tk.TclError:
                self._show_score(shown)
        else:
            self._show_score(shown)
        try:
            if error:
                text = _tr('補正できませんでした')
            else:
                mark = _tr(VERDICT_LABELS.get(record.get('verdict')) or ('一致' if match else '不一致'))
                if pasted:
                    mark += '・' + _tr('ペースト')
                text = '%s：%s' % (mark, corrected or '')
                if odd:
                    text += '　' + _tr('紫') + ' ' + '・'.join(job['typed'][a:b] for a, b in odd)
            good, bad = ((self.pal['good'], self.pal['bad']) if self.pal else ('#1a7f37', '#b3261e'))
            self.answer.config(text=_raw(text), fg=good if (match and not pasted) else bad)
        except tk.TclError:
            pass


def _raw(text):
    try:
        import ui_lang
        return ui_lang.raw(text)
    except Exception:
        return text


def _tr(text):
    try:
        import ui_lang
        return ui_lang.tr(text)
    except Exception:
        return text


def open_window(app, colors=None):
    """デバッグメニューのボタンから。開いていれば前に出す。"""
    current = getattr(app, '_typing_check', None)
    if current is not None and not current.closed:
        try:
            current.win.deiconify()
            current.win.lift()
            current.text.focus_set()
        except tk.TclError:
            pass
        return current
    check = TypingCheck(app, colors)
    app._typing_check = check
    return check
