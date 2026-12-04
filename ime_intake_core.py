# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""IME の確定の受付の、画面に触らない部分（2026-11-29 06:52Z うにさん「キー入力と IME の受け口を、画面のクラスから切り出す
Windows からの知らせを受ける関数が 3 つあり、さらに 30ms・150ms ごとに状態を確かめる処理も、同じ確定を読みにいく。どれが先に届くかで
結果が変わりうるのに、画面ごと起動しないと試せない。」・取りまとめ 06:54Z「画面なしで試せる形、届く順を入れ替えた試験、補正の答えは
変えない」）。

ここに移したのは、見回り（input_intake._ime_reading_tick・30ms／150ms）の「変換の様子から、いつ・どの確定を覚えるか」を決める
ところ。前は画面のクラスの属性（_ime_comp・_ime_comp_reading・_ime_first_kana・_ime_last_result）を直に書き換えながら決めて
いて、画面を起動しないと試せなかった。決め方は1字も変えていない（CN_IME_INTAKE_CORE=0 で前の書き方のまま動く）。
・CompositionTracker.step(active, got) は、1回の見回りで読んだ値（変換中か・IME の4つの値）だけを受け取り、何をすべきか（Step）を
  返す。画面・Tk・Win32 には触らない
・画面の側（input_intake）は、Step のとおりに覚える・先読みを頼む・解き直しを予約する。状態は画面の属性と行き来させるので、
  ほかの所が属性を読む・消すのは今までどおり
・確定の知らせ（ime_events の窓の手続き・ime_burst）が見回りより先に届いても後に届いても、同じ確定の (表記, 読み) は1回だけ
  「結果の対」として出る（last_result で同じ確定を2回出さない）。覚える側（ime_readings.remember）は同じ対を2回渡されても
  1回分しか変えない
区切り2（同じ日）: 確定の知らせ（ime_events）の受付で「覚える対」と「本文の記録へ渡す確定（範囲・表記・読み・打鍵）」を決める
ところ（plan_event_commits）と、ime_burst の時刻（commit_time_ms・arriving）もここへ寄せた。
試験: tests_ime_intake_core_20261129（届く順を入れ替えた並びを画面なしで流す）・tests_ime_intake_events_20261129（前の書き方と
突き合わせ）"""
import os
from collections import namedtuple

Step = namedtuple('Step', 'fast started speculate pairs ended')
# fast: 次の見回りを速い間合い（変換中・確定の直後）にする
# started: 新しい変換が始まった（画面の側はこの変換の始まりの印を付ける）
# speculate: (変換中の字, 読み) — 確定の前から、その句の行を子に補正させておく（ime_speculation）。無ければ None
# pairs: [(表記, 読み, 本文に入った時だけか), ...] — 覚える対（並びのとおりに覚える）
# ended: 変換が終わった（確定か取消）。画面の側は本文の変化として扱う


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_IME_INTAKE_CORE') != '0'


class CompositionTracker:
    """1つの欄の変換の様子（今の変換中の字・その読み・かなだった間の一番長い字・最後に覚えた確定）。"""

    FIELDS = ('comp', 'comp_reading', 'first_kana', 'last_result')

    def __init__(self, is_kana=None):
        self.comp = ''
        self.comp_reading = ''
        self.first_kana = ''
        self.last_result = ''
        self.is_kana = is_kana or (lambda text: False)

    def load(self, holder, names):
        """画面の側の属性から今の状態を読む（names は FIELDS と同じ並びの属性名）。"""
        for field, name in zip(self.FIELDS, names):
            setattr(self, field, getattr(holder, name, '') or '')

    def store(self, holder, names):
        for field, name in zip(self.FIELDS, names):
            setattr(holder, name, getattr(self, field))

    def step(self, active, got):
        """1回の見回り。active: 変換中か（True／False・読めなければ None）。got: ime_watch.read_composition の値か None。"""
        fast = False
        started = False
        speculate = None
        pairs = []
        ended = False
        if active is None and self.comp:
            fast = True
        if active is not None and (active or self.comp):
            if got is None:
                fast = True             # 読めない文脈は確定の知らせではない
            else:
                comp = got.get('comp') or ''
                reading = got.get('comp_reading') or ''
                result = got.get('result') or ''
                if comp:
                    if not self.comp:
                        started = True
                    fast = True
                    self.comp = comp
                    # 変換中の字は変換すると漢字に変わる。まだ全部かなだった間の一番長い値を控える
                    if self.is_kana(comp) and len(comp) >= len(self.first_kana):
                        self.first_kana = comp
                    speculate = (comp, reading or self.comp_reading or self.first_kana)
                if reading:
                    self.comp_reading = reading
                # 文節ごとに何度も確定することがある。確定の表記と読みは確定のたびに対で来るので、変わったらその場で覚える
                if result and result != self.last_result:
                    self.last_result = result
                    pairs.append((result, got.get('result_reading') or '', False))
                if active:
                    fast = True
                if not comp and self.comp and active is False:
                    # 確定または取消。確定の表記を取り逃した時だけ、この変換で本文へ入った範囲と直前の値を照合する
                    if not result:
                        pairs.append((self.comp, self.comp_reading or self.first_kana, True))
                    self.comp = ''
                    self.comp_reading = ''
                    self.first_kana = ''
                    self.last_result = ''
                    ended = True
        return Step(fast, started, speculate, pairs, ended)


# ------------------------------------------------------------------ 確定の知らせ（ime_events）の受付
def plan_event_commits(pairs, taken, strokes_for):
    """知らせの対 pairs [(表記, 読み)] と、本文に入った範囲 taken [(始め, 終わり, 表記, 読み)] から、
    (覚える対 [(表記, 読み)], 本文の記録へ渡す確定 [(始め, 終わり, 表記, 読み, 打鍵, Shift)])。
    strokes_for(taken) は範囲ごとの (打鍵, Shift) の並び（打鍵の受け持ち・stroke_keys）。範囲が無ければ呼ばない。"""
    pair_calls = [(surface, reading) for surface, reading in pairs or ()]
    doc_calls = []
    taken = list(taken or ())
    if taken:
        for (start, end, surface, reading), (strokes, shifts) in zip(taken, strokes_for(taken)):
            doc_calls.append((start, end, surface, reading, strokes, shifts))
    return pair_calls, doc_calls


# ------------------------------------------------------------------ ime_burst の時刻
def commit_time_ms(at, now, perf_now_s, slack_ms, max_age_s=1.0):
    """確定の知らせが届いた時刻を perf_counter の ms で。at・now は time.monotonic、perf_now_s は time.perf_counter（秒）。
    届いていない・max_age_s より前は None。monotonic は 15.6ms 刻みなので slack_ms だけ後ろへ余裕を持たせる。"""
    if not at or now - at > max_age_s:
        return None
    return (perf_now_s - (now - at)) * 1000.0 + slack_ms


def arriving(value, at, now, max_age_s):
    """まとめて待っている確定の字。max_age_s より前に届いたものは待たない（None）。"""
    if value and now - at > max_age_s:
        return None
    return value
