# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""キー入力と IME の受け口（2026-11-26 うにさん「よいです。進めて。」・AI分析 11-25 版 第3章の3）。

画面のクラス（app.CorrectNoteApp）から、IME の確定の知らせを受ける所・確定ごとの打鍵を組む所・変換中の字の見張り・
確定の読みを覚える所を、そのまま移した（動きは変えない・切り出しだけ）。reinput.py と同じ形（画面を引数で受け取る
関数の集まり）で、画面のクラスには同じ名前の受け渡しだけを残した。
移したもの: _set_ime_font・_start_ime_reading_watch・_drain_ime_result_events・_commit_strokes_for・_commit_strokes・
_ime_reading_tick・_remember_ime_pair
中で使う app.py の名前（モジュール・関数・定数）は、app.py の読み込みの最後に bind(globals()) で写す。"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import builtins as _builtins
import os


def bind(app_globals):
    """移した関数が使う app.py の名前を、このモジュールに写す（app.py の読み込みの最後に1回）。"""
    mine = globals()
    def names(code):
        out = set(code.co_names)
        for const in code.co_consts:
            if hasattr(const, 'co_names'):
                out |= names(const)
        return out
    wanted = set()
    for fn in _MOVED:
        wanted |= names(mine[fn].__code__)
    for name in wanted:
        if name not in mine and not hasattr(_builtins, name) and name in app_globals:
            mine[name] = app_globals[name]


def _set_ime_font(self, widget=None):
    """
    **未変換（変換中）の文字を、メモ欄と同じ字で描かせる**
    （項目48-LO・うにさんの報告・2026-08-30「入力して未変換状態の
    文字が、一回り小さいサイズで表示されることがある」）。

    Tk は未変換文字列の位置しか IME に伝えないので、字は IME の
    既定のまま＝メモ欄と食い違うことがある（ime_watch.
    set_composition_font の説明を参照）。ここでメモ欄の**いまの字**
    （俯瞰中なら小さい字）をピクセルに直して IME へ渡す。

    widget: 掛ける先の欄。省略ならメモ欄。簡易入力は専用の
        IME 文脈を持つ（項目48-LR）ので、開くたびにその文脈へも
        掛け直す（呼び元 _open_quick_capture）。

    呼びどころ（学び22——片方だけに掛けると迂回される）:
      - メモ欄の <FocusIn>（IME の文脈は焦点・入力言語の
        切り替えで作り直されることがある）
      - 起動直後（最初の焦点が FocusIn を運ばない環境の保険）
      - 俯瞰の出入り（_overview_fonts。字の大きさが変わる）
      - 簡易入力を開いたとき（専用文脈・項目48-LR）
    """
    try:
        import ime_watch
        if not ime_watch.HAS_SUPPORT:
            return
        import tkinter.font as tkfont
        w = widget if widget is not None else self.editor
        f = tkfont.Font(font=w.cget('font'))
        family = str(f.cget('family'))
        size = int(f.cget('size'))
        # Tk の字の大きさは 正=ポイント・負=ピクセル
        if size > 0:
            px = int(round(self.root.winfo_fpixels(f'{size}p')))
        else:
            px = -size
        ime_watch.set_composition_font(w.winfo_id(), family, px)
    except Exception:
        _quiet('input_intake._set_ime_font#1')

def _start_ime_reading_watch(self):
    """
    変換の見張りを始める（**Windows のみ**）。

    Windows 以外・IMM32 が無い環境では**何もしない**。
    そのときは対が1つも溜まらず、補正は今までどおり逆算だけで
    動く（`kanji_guess` 側が素通りする）。
    """
    try:
        import ime_watch
        if not ime_watch.HAS_SUPPORT:
            return
    except Exception:
        return
    if getattr(self,'_ime_watch_id',None):return
    try:
        from ime_events import ResultEvents
        self._ime_result_events=ResultEvents(self.root.winfo_id())      # IME の知らせは Tk のキーの入力先（窓）へ届く（2026-11-05 実機）
        import analysis_work_app as input_work
        self._ime_result_events.ranges.set_owner(input_work.owner(self))
    except Exception:
        self._ime_result_events=None
    # 確定ごとの打鍵（stroke_keys・keystroke_doubt・2026-10-24）。メモ欄の KeyPress/KeyRelease だけ
    # （全体のフック・Win32 の呼び出しは無し）。時刻は覚えるだけで、どこにも書かない
    try:
        import stroke_keys
        self._strokes=stroke_keys.Strokes()
        import ime_burst
        ime_burst.install(self)
        self._strokes.install(self.editor)
    except Exception:
        self._strokes=None
    self._ime_reading_tick()

def _drain_ime_result_events(self):
    import ime_intake_core
    if ime_intake_core.enabled():
        return _drain_with_core(self)
    events=getattr(self,'_ime_result_events',None)
    pairs=events.take() if events is not None else ()
    for surface,reading in pairs:
        self._remember_ime_pair(surface,reading,bind_occurrence=False)
    # Native callbacks record only plain values. The normal Tk timer
    # binds ranges after actual edits, with no cursor or text-history guess.
    ranges=getattr(events,'ranges',None)
    doc=getattr(self,'_input_document',None)
    changed=False
    if ranges is not None and doc is not None:
        import analysis_work_app as input_work
        if doc.owner==input_work.owner(self):
            taken=list(ranges.take(doc.owner,doc.text))
            for (start,end,surface,reading),(strokes,shifts) in zip(taken,self._commit_strokes_for(taken)):
                try:      # 確定の記録の道と打鍵の有無を数える（符号だけ・2026-11-28・CN_REINPUT_KEYS_TRACE）
                    import reinput_keys
                    reinput_keys.trace('commit_event_keyed' if strokes else 'commit_event_nokeys')
                except Exception:
                    pass
                # 数字を含む確定は数字の所で切って渡す（commit_digits・CN_COMMIT_SPLIT_DIGITS・2026-11-25 補正担当の決定）
                try:
                    import commit_digits,keyboard_layout
                    kept,_parts=commit_digits.remember(doc,start,end,surface,reading,strokes,shifts,
                        self.settings.get('input_method') or 'kana',keyboard_layout.spec(self.settings))
                except Exception:
                    kept=doc.remember(start,end,surface,reading,strokes,shifts)
                changed=kept or changed
    if changed:self._work_epoch=getattr(self,'_work_epoch',0)+1
    return bool(pairs) or changed

def _drain_with_core(self):
    """_drain_ime_result_events と同じ。何を覚えるかは ime_intake_core.plan_event_commits が決める（2026-11-29・区切り2）。"""
    import ime_intake_core
    events=getattr(self,'_ime_result_events',None)
    pairs=events.take() if events is not None else ()
    ranges=getattr(events,'ranges',None)
    doc=getattr(self,'_input_document',None)
    taken=()
    if ranges is not None and doc is not None:
        import analysis_work_app as input_work
        if doc.owner==input_work.owner(self):
            taken=list(ranges.take(doc.owner,doc.text))
    # 打鍵の受け持ちは範囲がある時だけ引く（plan_event_commits の約束・前の道 _drain_ime_result_events と同じ）。前は範囲が
    # 無くても self._commit_strokes_for を先に引き、それを持たない作り物の窓（試験の窓）では知らせの対まで捨てていた
    # （2026-12-01・tests_ime_commit_evidence の8件・11-29 の区切り2から）。CN_INTAKE_LAZY_STROKES=0 で前の形
    if os.environ.get('CN_INTAKE_LAZY_STROKES')=='0':
        strokes_for=self._commit_strokes_for
    else:
        strokes_for=lambda ranges:self._commit_strokes_for(ranges)
    pair_calls,doc_calls=ime_intake_core.plan_event_commits(pairs,taken,strokes_for)
    for surface,reading in pair_calls:
        self._remember_ime_pair(surface,reading,bind_occurrence=False)
    changed=False
    for start,end,surface,reading,strokes,shifts in doc_calls:
        try:      # 確定の記録の道と打鍵の有無を数える（符号だけ・2026-11-28・CN_REINPUT_KEYS_TRACE）
            import reinput_keys
            reinput_keys.trace('commit_event_keyed' if strokes else 'commit_event_nokeys')
        except Exception:
            pass
        # 数字を含む確定は数字の所で切って渡す（commit_digits・CN_COMMIT_SPLIT_DIGITS・2026-11-25 補正担当の決定）
        try:
            import commit_digits,keyboard_layout
            kept,_parts=commit_digits.remember(doc,start,end,surface,reading,strokes,shifts,
                self.settings.get('input_method') or 'kana',keyboard_layout.spec(self.settings))
        except Exception:
            kept=doc.remember(start,end,surface,reading,strokes,shifts)
        changed=kept or changed
    if changed:self._work_epoch=getattr(self,'_work_epoch',0)+1
    return bool(pairs) or changed

def _commit_strokes_for(self,taken):
    """Each clause's (keys, Shift presses). One commit in clauses (春が／来た) gets its keys split by the clause
    readings when they fit exactly (stroke_split, 2026-11-06: before this, a commit of two or more clauses
    got no keys at all); otherwise ((), ()) for every clause, as before."""
    if len(taken)<=1:
        one=self._commit_strokes(len(taken))
        if taken and not one[0]:
            try:      # 1つの確定に打鍵が見つからなかった（符号だけ・2026-11-28・CN_REINPUT_KEYS_TRACE）
                import reinput_keys
                reinput_keys.trace('keys_single_empty')
            except Exception:
                pass
        return [one]*len(taken)
    strokes=getattr(self,'_strokes',None)
    if strokes is None:return [((),())]*len(taken)
    keys,shifts=strokes.clock.take()
    import os
    if os.environ.get('CN_STROKE_SPLIT')=='0':return [((),())]*len(taken)
    try:
        import keyboard_layout,stroke_split
        got=stroke_split.split(keys,shifts,[reading for _s,_e,_f,reading in taken],
                               self.settings.get('input_method') or 'kana',keyboard_layout.spec(self.settings))
    except Exception:
        got=None
    if got is not None and len(got)==len(taken):return got
    try:      # 文節が2つ以上で打鍵を分けられなかった（符号だけ・2026-11-28・CN_REINPUT_KEYS_TRACE）
        import reinput_keys
        reinput_keys.trace('keys_split_failed')
        if got is None and hasattr(stroke_split,'why'):     # 分けられない理由の符号も（字・打鍵は書かない）
            reinput_keys.trace('split_why_%s'%stroke_split.why(keys,shifts,[reading for _s,_e,_f,reading in taken],
                self.settings.get('input_method') or 'kana',keyboard_layout.spec(self.settings)))
    except Exception:
        pass
    return [((),())]*len(taken)

def _commit_strokes(self,count):
    """(keys, Shift presses) of this commit when exactly one came now (stroke_keys), else ((), ()). With no
    commit, keys left from nothing being converted are dropped."""
    strokes=getattr(self,'_strokes',None)
    if strokes is None:return (),()
    if count:
        before=_commit_time_ms(self) if os.environ.get('CN_COMMIT_KEYS_BY_TIME')!='0' else None
        if before is None:return strokes.for_commits(count)
        return strokes.for_commits(count,before_ms=before)
    strokes.idle(self._composing(self.editor))
    return (),()

def _ime_reading_tick(self):
    import analysis_work_app as input_work
    """
    変換の様子を1回見る。**次の予約を必ず入れる。**

    RESULTSTR/RESULTREADSTRの対を確定の証拠にする。
    COMPSTRが空になった場合は取消の可能性もあるため、直前値は
    この変換で本文に挿入された範囲と一致するときだけ補う。

    読みは3通りのどれかで取れる（実機で3通りとも生きていた）:

        ① RESULTREADSTR   確定した読み。**表記と対で来る**
        ② COMPREADSTR     変換中の読み。**変換後も残る**
        ③ 変換前の COMPSTR 「まだ全部かなだった間のいちばん長い値」

    ①が空の IME（TSF ベース）もあるので、②③を控えに持つ。
    """
    delay = self._IME_POLL_IDLE_MS
    # 窓の手続きが積んだ IME の字（Tk が捨てる絵文字など）も、ここで入れる。ドロップの見回り（DROP_POLL_MS）を
    # 1秒にしたので、そちらだけでは入るのが最大1秒遅れる（2026-11-07）
    try:
        q = getattr(self, '_ime_text_queue', None)
        while q:
            self._insert_ime_text(q.pop(0))
        if getattr(self, '_drop_icon_pending', False):
            # タスクバーが作り直された時の窓のアイコンも同じ（ドロップの見回りの受け持ちだった）
            self._drop_icon_pending = False
            self._queue_window_icons()
    except Exception:
        _quiet('input_intake._ime_reading_tick#1')
    try:
        event_results=CorrectNoteApp._drain_ime_result_events(self)
        self._take_ime_commits()
        if input_work.drain_quick_readings(self):
            # メモ欄の event_results → _on_change と同じ（遅れて届いた読み）
            import quick_analysis
            quick_analysis.content_changed(self)
        pointer = getattr(self, '_typing_pointer', None)
        import ime_watch
        hwnd = self.editor.winfo_id()
        active = ime_watch.composition_active(hwnd)
        got = None
        if active is not None and (active or self._ime_comp):
            got = ime_watch.read_composition(hwnd)
        if pointer is not None:
            # This tick's owned editor observation is also enough for
            # pointer hiding. Other focused panes still query their own IME.
            pointer.poll_composition((self.editor, hwnd, active,
                (got or {}).get('comp') or ''))
        import ime_intake_core
        if ime_intake_core.enabled():
            # 何をするかは画面に触らない部品で決める（ime_intake_core・2026-11-29・CN_IME_INTAKE_CORE=0 で下の前の書き方）
            tracker = ime_intake_core.CompositionTracker(ime_readings_kana)
            names = ('_ime_comp', '_ime_comp_reading', '_ime_first_kana', '_ime_last_result')
            tracker.load(self, names)
            step = tracker.step(active, got)
            tracker.store(self, names)
            if step.fast:
                delay = self._IME_POLL_ACTIVE_MS
            if step.started:
                self._ime_origin_work=input_work.token(self)
                self._ime_inserted_range=(None,None)
            if step.speculate is not None:
                # 確定する前から、その句が入った行を子に補正させておく（ime_speculation・2026-10-17）
                try:
                    import ime_speculation
                    ime_speculation.speculate(self, *step.speculate)
                except Exception:
                    _quiet('input_intake._ime_reading_tick#2')
            for surface, pair_reading, require in step.pairs:
                if require:
                    self._remember_ime_pair(surface, pair_reading, require_insertion=True)
                else:
                    self._remember_ime_pair(surface, pair_reading)
            if step.ended:
                self._ime_origin_work=None
                # IME may commit ASCII without a corresponding KeyRelease.
                self._on_change()
                event_results=False
            active_done = True
        else:
            active_done = False
        if not active_done and active is None and self._ime_comp:
            delay = self._IME_POLL_ACTIVE_MS
        if not active_done and active is not None and (active or self._ime_comp):
            # 変換中か、**いま確定した直後**。今回の4値を使う。
            if got is None:
                # An unreadable context is not an IME commit event.
                delay = self._IME_POLL_ACTIVE_MS
            else:
                comp = got.get('comp') or ''
                reading = got.get('comp_reading') or ''
                result = got.get('result') or ''
                if comp:
                    if not self._ime_comp:
                        self._ime_origin_work=input_work.token(self)
                        self._ime_inserted_range=(None,None)
                    delay = self._IME_POLL_ACTIVE_MS
                    self._ime_comp = comp
                    # **COMPSTR は変換すると漢字に変わる。** まだ全部
                    # かなだった間のいちばん長い値を控えておく（③）。
                    if ime_readings_kana(comp) \
                            and len(comp) >= len(self._ime_first_kana):
                        self._ime_first_kana = comp
                    # 確定する前から、その句が入った行を子に補正させておく
                    # （ime_speculation・2026-10-17）。確定が同じなら答えが先にある。
                    try:
                        import ime_speculation
                        ime_speculation.speculate(
                            self, comp, reading or self._ime_comp_reading
                            or self._ime_first_kana)
                    except Exception:
                        _quiet('input_intake._ime_reading_tick#2')
                if reading:
                    self._ime_comp_reading = reading
                # **文節ごとに何度も確定する**ことがある（項目48-GX）。
                # `RESULTSTR`／`RESULTREADSTR` は確定のたびに対で来る
                # ので、変わったらその場で覚える。
                if result and result != self._ime_last_result:
                    self._ime_last_result = result
                    self._remember_ime_pair(
                        result, got.get('result_reading') or '')
                if active:
                    delay = self._IME_POLL_ACTIVE_MS
                if not comp and self._ime_comp and active is False:
                    # 確定または取消。RESULTSTRを取り逃した場合だけ、
                    # この変換で本文へ入った範囲と直前値を照合する。
                    if not result:
                        self._remember_ime_pair(
                            self._ime_comp,
                            self._ime_comp_reading or self._ime_first_kana,
                            require_insertion=True)
                    self._ime_comp = ''
                    self._ime_origin_work=None
                    self._ime_comp_reading = ''
                    self._ime_first_kana = ''
                    self._ime_last_result = ''
                    # IME may commit ASCII without a corresponding KeyRelease.
                    self._on_change()
                    event_results=False
        if event_results:self._on_change()
        # Reuse this watcher when result projection was deferred by IME.
        # Do not keep postponing an already scheduled analysis callback.
        # A conversion left behind while CorrectNote is not in front no longer
        # holds it either (2026-10-19, ime_watch.composition_live).
        if ((active is False or (active and ime_watch.app_behind()))
                and getattr(self, '_unified_autofix_waiting_ime', False)
                and not getattr(self, '_after_id', None)):
            self._after_id = self.root.after(300, self._analyze_if_changed)
    except Exception:
        _quiet('input_intake._ime_reading_tick#3')    # 見張りが落ちても、メモは打てる
    try:
        self._ime_watch_id = self.root.after(
            delay, self._ime_reading_tick)
    except Exception:
        self._ime_watch_id = None

def _remember_ime_pair(self, surface, reading, require_insertion=False,
                       bind_occurrence=True):
    """
    (表記 → 打った読み) を1つ覚える。

    読みは**半角カタカナで返る**ので、`ime_readings` 側で
    NFKC → ひらがなに直してから入る（**素通しすると静かに
    効かなくなる**・項目48-GX）。

    読みの意味が変わるとIME保存対の版が進む。同じ読みを再確定
    しただけでは進めない。解析時は、その行が実際に引いた読みの
    変化を照合し、無関係な行と先読みの完了部分を保持する。
    """
    import analysis_work_app as input_work
    if not surface:
        return
    if os.environ.get('CN_IME_MIXED_PROBE') == '1':
        # 確かめ用の読むだけの記録（ime_mixed_probe・2026-11-13）。英字の有無と長さだけで、文字は残さない
        try:
            import ime_mixed_probe
            ime_mixed_probe.note(data_dir(), surface, reading, self.settings.get('input_method'),
                                 fallback=require_insertion)
        except Exception:
            _quiet('input_intake._remember_ime_pair#1')
    try:
        origin=getattr(self,'_ime_origin_work',None)
        inserted=(bind_occurrence and origin is not None and input_work.remember(
            self,surface,reading,since=origin))
        # Empty composition can also mean cancellation. Its last value
        # supplies a fallback pair only when this composition inserted it.
        # An explicit RESULTSTR/RESULTREADSTR remains valid before Tk insert.
        if inserted:
            try:      # 見張りの道で確定を記録した（打鍵は付けない・符号だけ・2026-11-28・CN_REINPUT_KEYS_TRACE）
                import reinput_keys
                reinput_keys.trace('commit_poll')
            except Exception:
                pass
        if require_insertion and not inserted:return
        if self.ime_readings.remember(surface, reading):
            self._ime_pairs_dirty = True
        elif (self.settings.get('input_method') == 'romaji'
              and getattr(self.ime_readings, 'remember_mixed', None) is not None
              and self.ime_readings.remember_mixed(surface, reading)):
            # 英字まじりの打った読み（ローマ字入力で母音の付かない子音が英字のまま残った確定・2026-11-14）。
            # かなだけの表とは別の入れ物。CN_IME_MIXED=0 なら remember_mixed が覚えない
            self._ime_pairs_dirty = True
    except Exception:
        _quiet('input_intake._remember_ime_pair#2')

def _commit_time_ms(self):
    """最後の確定の知らせが届いた時刻を perf_counter の ms で（ime_burst の見張りが time.monotonic で覚えている）。
    1秒より前・分からない時は None。monotonic は 15.6ms 刻みなので、その分だけ後ろへ余裕を持たせる。"""
    import time
    watch=getattr(self,'_ime_burst_watch',None)
    at=getattr(watch,'_at',0.0) if watch is not None else 0.0
    now=time.monotonic()
    import ime_intake_core
    if ime_intake_core.enabled():   # 決め方は ime_intake_core.commit_time_ms（2026-11-29・区切り2）
        return ime_intake_core.commit_time_ms(at,now,time.perf_counter(),COMMIT_TIME_SLACK_MS)
    if not at or now-at>1.0:return None
    return (time.perf_counter()-(now-at))*1000.0+COMMIT_TIME_SLACK_MS


COMMIT_TIME_SLACK_MS=20.0


_MOVED = ('_set_ime_font', '_start_ime_reading_watch', '_drain_ime_result_events', '_commit_strokes_for', '_commit_strokes', '_ime_reading_tick', '_remember_ime_pair')
