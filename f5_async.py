# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""F5（語の候補）を、解析の子を本体で待たずに開く（2026-11-23・決まり「マウス・キーから呼ばれる本体の処理は解析の子を
同期で待たない」）。前は、解析の途中に F5 を押すと、子が解いている行を取り消して候補の答えを本体で待ち、本体が約 0.3秒
止まっていた。

・子が本体の行を解いている間に押した F5 は、その場では何もせず、押した時の様子（欄・カーソル・選択・本文の変わり目・
  タブ・表示）と押した回数を覚える。押し直しは回数を足すだけ
・子が1行を解き終えた合間（app._nearby_words_for → run_waiting・子が空いている）に、押した回数だけ F5 の処理を
  やり直す。候補の答えは子へ待たない頼みで出し（auto_candidates._hover_ask と同じ作り）、答えがそろうまで解析の次の
  行は頼まない（hold・子は本体の行を捨てない）。答えがそろったら、はじめから押した回数だけやり直して一覧を開く
  （前の形で同じ押し方をした時と同じ候補・同じ選択位置）
・待ちの間に、ほかのキー・クリック・カーソルの移動・本文の変化・タブの切り替え・Esc があったら開かずにやめる。待ちは
  長くても TIMEOUT_S。子がいない・作り直された・解析の段取りが変わった時も外れる
・遡りの途中（一覧が開いている・F5 の印が残っている）の F5 は、今までどおりその場で動かす
CN_F5_ASYNC=0 で前の形。
"""
import os
import time

TIMEOUT_S = 6.0
POLL_MS = 15
_PASS_KEYS = ('F5', 'Shift_L', 'Shift_R', 'Control_L', 'Control_R', 'Alt_L', 'Alt_R')


def on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_F5_ASYNC') != '0'


# --- 一覧を開く時に、子が解いている本体の行を取り消さない（2026-11-28・CN_DROPDOWN_ASK_NO_SUPERSEDE）-------------------
# 11-27 にうにさんは解析中に再変換を何度も開いていた。前の形は開くたびに子の本体の行（1行5〜30秒の重い行もある）を
# 取り消して一覧の頼みを先にし（_preempt）、取り消された行は初めから解き直しになっていた（見えている範囲が終わらない）。
# 本体の行（打った行・見える範囲・先読み・下準備）は取り消さず、一覧の中身は子の合間に頼む（11-22 の
# CN_HOVER_ASK_NO_SUPERSEDE と同じ形）。待つ間の見せ方:
#   右クリック（defer_action）  本体にある物だけで一覧を組んで（子に尋ねる所は空・本体で表を読まない）すぐ出し、最後に
#                              「（確かめています…）」の項目。子の合間に組み直して入れ替える
#   F5・簡易入力の F2           焦点を取らない小さい一覧で「（確かめています…）」
# 待ちが TIMEOUT_S を過ぎたら、その項目（小さい一覧）だけ外す
WAITING = '（確かめています…）'


def no_supersede_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_DROPDOWN_ASK_NO_SUPERSEDE') != '0'


def _pointer_at(app, w):
    at = w.get('at')
    if at is not None:
        return at
    try:
        widget = w['snap'][0]
        bbox = widget.bbox('insert')
        if bbox:
            return widget.winfo_rootx() + bbox[0], widget.winfo_rooty() + bbox[1] + bbox[3]
        return widget.winfo_pointerxy()
    except Exception:
        return None


def _show_waiting_note(app, w):
    """焦点を取らない小さい一覧に「（確かめています…）」だけを出す。"""
    at = _pointer_at(app, w)
    if at is None:
        return
    try:
        app._dropdown_passive = 'waiting'
        app._make_dropdown([(WAITING, None)], at[0], at[1])
        w['note'] = getattr(app, '_dropdown', None)
    except Exception:
        w['note'] = None
    finally:
        app._dropdown_passive = None


def _local_list(app, w, waiting=True):
    """右クリックの一覧を、本体にある物だけで組んで出す（子に尋ねる所は空のまま）。出せなければ False。"""
    action = w.get('action')
    if action is None:
        return False
    app._dropdown_local_only = True
    app._dropdown_add_waiting = waiting
    app._f5_attempting = True
    if waiting:
        # 先に出す一覧は焦点を取らない（本文の欄・右ボタンとホイールのタブ替えをそのまま使える・tests_gui_tab_wheel）。
        # 子の合間に組み直す一覧は今までどおり焦点を取る
        app._dropdown_passive = 'waiting'
    try:
        action()
    except Exception:
        pass
    finally:
        app._dropdown_local_only = False
        app._dropdown_add_waiting = False
        app._f5_attempting = False
        if waiting:
            app._dropdown_passive = None
    parts = getattr(app, '_dropdown_parts', None) if getattr(app, '_dropdown', None) is not None else None
    w['local_parts'] = parts if waiting else None
    try:
        snap = _snapshot(app, w['snap'][0])      # 一覧を組んだ後の姿を、待ちの見比べの基準に
        if snap is not None:
            w['snap'] = snap
    except Exception:
        pass
    return parts is not None


def _wait_shown(app, w):
    """待ちに入った: 一覧（右クリック）か小さい一覧（F5・簡易入力）を出し、待ちが長い時に外す時計を掛ける。"""
    if not no_supersede_on():
        return

    def show():
        # 押したキー・クリックの処理はすぐ返す（一覧を作る・描くのは次の一瞬。描くと Tk が溜まった描き直しを済ませるので、
        # 大きいタブでは 200ms ほどかかる）
        w['show_job'] = None
        if getattr(app, '_f5_wait', None) is not w:
            return
        if not _same(app, w):
            cancel(app)                  # 押してから次の一瞬までに、タブ・カーソル・本文・表示が変わった: 出さない
            return
        if not _local_list(app, w) and w.get('action') is None:
            _show_waiting_note(app, w)   # F5・簡易入力だけ（右クリックで語が無い所は何も出さない＝前の形と同じ）
    try:
        w['show_job'] = app.root.after(1, show)
    except Exception:
        show()
    try:
        w['expire_job'] = app.root.after(int(TIMEOUT_S * 1000), lambda: _expire(app, w))
    except Exception:
        w['expire_job'] = None


def drop_for_switch(app):
    """タブを替える: 子の合間を待っている一覧をやめ、先に出した一覧（本体にある物だけの一覧・小さい一覧）を閉じる。"""
    w = getattr(app, '_f5_wait', None)
    if w is None or not no_supersede_on():
        return False
    shown = w.get('local_parts')
    note = w.get('note')
    if shown is None and note is None:
        return False                     # 何も出していない待ちは今までどおり（合間に、押した時の姿と違えばやめる）
    cancel(app)
    try:
        same_list = shown is not None and getattr(app, '_dropdown_parts', None) is shown
        same_note = note is not None and getattr(app, '_dropdown', None) is note
        if same_list or same_note:
            app._close_dropdown()
    except Exception:
        pass
    return True


def _expire(app, w):
    w['expire_job'] = None
    if getattr(app, '_f5_wait', None) is w:
        cancel(app)


def _drop_waiting(app, w):
    """待ちをやめた: 「（確かめています…）」の項目・小さい一覧を外す（組んだ一覧はそのまま）。"""
    show = w.get('show_job')
    if show is not None:
        try:
            app.root.after_cancel(show)
        except Exception:
            pass
        w['show_job'] = None
    job = w.get('expire_job')
    if job is not None:
        try:
            app.root.after_cancel(job)
        except Exception:
            pass
        w['expire_job'] = None
    parts = w.get('local_parts')
    if parts is not None and getattr(app, '_dropdown_parts', None) is parts:
        try:
            items = parts['items']
            for k in range(len(items) - 1, -1, -1):
                if items[k][1] is None and str(items[k][0]).strip() == WAITING:
                    app._dropdown_remove(k)
                    break
        except Exception:
            pass
    note = w.get('note')
    if note is not None and getattr(app, '_dropdown', None) is note:
        try:
            app._close_dropdown()
        except Exception:
            pass


def _fresh(app):
    """遡りの途中でない、まっさらな F5 か。"""
    return (getattr(app, '_dropdown', None) is None and not getattr(app, '_f2_cycle', None)
            and getattr(app, '_f2_focus_target', None) is None)


def _snapshot(app, widget):
    try:
        whole = getattr(widget, '_correctnote_whole_text', None) or {}
        return (widget, str(widget.index('insert')), tuple(str(i) for i in widget.tag_ranges('sel')),
                whole.get('changes'), getattr(getattr(app, 'session', None), 'active', None),
                str(widget.index('@0,0')))
    except Exception:
        return None


def _same(app, w):
    snap = w.get('snap')
    return snap is not None and _snapshot(app, snap[0]) == snap


def pending(app):
    return getattr(app, '_f5_wait', None) is not None


def cancel(app):
    w = getattr(app, '_f5_wait', None)
    app._f5_wait = None
    if w is not None:
        _drop_waiting(app, w)
    job = (w or {}).get('job')
    if job is not None:
        try:
            app.root.after_cancel(job)
        except Exception:
            pass


def defer(app, event):
    """F5 を押した: 今は開かずに、子の合間に開く（True）。今までどおりその場で開くなら False。"""
    if not on():
        return False
    w = getattr(app, '_f5_wait', None)
    if w is not None:
        if _same(app, w):
            w['presses'] += 1            # 押し直し: 開く時に同じ数だけ送る
            return True
        cancel(app)
        return False
    import auto_candidates as AC
    closed = _wake_needed(app)
    idle = not closed and _idle_async(app)
    if not AC.gap_async_on() or not (AC.worker_in_use(app) or closed or idle) or not _fresh(app):
        return False
    widget = getattr(event, 'widget', None)
    if widget not in (getattr(app, 'editor', None), getattr(app, 'result_view', None)):
        try:
            widget = app.root.focus_get()
        except Exception:
            widget = None
        if widget not in (getattr(app, 'editor', None), getattr(app, 'result_view', None)):
            return False
    try:
        if not widget.tag_ranges('sel'):
            if not widget.get('insert', 'insert lineend').strip():
                return False             # カーソルの右に字が無い: 予測で開く（子に尋ねない）ので、その場で
            left = widget.get('insert linestart', 'insert')
            if not left.strip():
                return False             # 行頭: 予測で開く（右に字があっても・f5_predict）
            import f5_predict
            if f5_predict.after_head(app, left, f5_predict.has_wide(left)):
                return False             # 行頭の候補を入れた後: これも予測
    except Exception:
        return False
    snap = _snapshot(app, widget)
    if snap is None:
        return False
    app._f5_wait = dict(snap=snap, presses=1, since=time.monotonic(), event=event, asks=None, job=None)
    if closed:
        _wait_shown(app, app._f5_wait)
        _wake(app, app._f5_wait)
        return True
    if idle:
        _start_now(app, app._f5_wait)
        return True
    if _preempt(app):
        # 人が今押した F5 を先に: 子が解いている本体の行を取り消し、本体で待たずに F5 の頼みを出す。取り消した行は
        # 解析が次に進む時に頼み直す（行の答えをまだ当てていないので、line_step がその行をもう一度頼む）。F5 の答えを
        # 待つ間は解析の次の行を頼まない（hold）が、答え・待ちの外れのどちらでも待ちは外れる
        if _attempt(app, app._f5_wait) == 'busy':
            app._f5_wait['asks'] = None       # 頼めなかった: 子の合間に開く（run_waiting）
    else:
        _wait_shown(app, app._f5_wait)    # 子の本体の行は取り消さない: 確かめています…を出して合間に開く
    return True


def _preempt_on(environ=None):
    """人が押した F5 を先に: 子が解いている本体の行を取り消して F5 の頼みを出すか（CN_F5_ASYNC_PREEMPT=0 で前の形）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_F5_ASYNC_PREEMPT') != '0'


def _preempt(app):
    """子が解いている本体の行（解析の頼み）を取り消せたら True（前の同期の形 analysis_async.ask_child と同じ取り消し）。
    裏のタブの行が同じ子を使っている時（メモリ「中」）・取り消さない種類の頼みの時は False（子の合間を待つ）。"""
    if not _preempt_on():
        return False
    import analysis_async
    pending = getattr(app, '_async_request', None)
    if pending is None:
        return False
    try:
        kind = pending[0][0]
    except (TypeError, IndexError):
        return False
    if kind not in ('line', 'prepare', 'plans'):
        return False
    if no_supersede_on() and kind in ('line', 'prepare'):
        return False                     # 本体の行は取り消さない（子の合間に開く・CN_DROPDOWN_ASK_NO_SUPERSEDE）
    if getattr(app, '_async_background_request', None) is not None:
        try:
            import memory_usage
            if memory_usage.shares_worker(app):
                return False
        except Exception:
            return False
    try:
        analysis_async.cancel_foreground_request(app)
        if kind == 'prepare':
            # 下準備を取り消した: ask_child と同じく、少し後に解析をやり直す
            app._async_context_scope = None
            app.root.after(analysis_async.PREPARE_POLL_MS, app._analyze_if_changed)
    except Exception:
        return False
    w = getattr(app, '_f5_wait', None)
    if w is not None:
        w['preempted'] = pending[0]
    return True


def defer_quick(app, event):
    """簡易入力の F2 も、本体の F5 と同じく待たずに開く（2026-11-23・CN_QUICK_F2_ASYNC=0 で前の形）。"""
    if not on() or os.environ.get('CN_QUICK_F2_ASYNC') == '0':
        return False
    tw = getattr(app, '_quick_text', None)
    if tw is None:
        return False
    w = getattr(app, '_f5_wait', None)
    if w is not None:
        if w.get('quick') and _same(app, w):
            w['presses'] += 1
            return True
        cancel(app)
        return False
    import auto_candidates as AC
    closed = _wake_needed(app)
    idle = not closed and _idle_async(app)
    if (not AC.gap_async_on() or not (AC.worker_in_use(app) or closed or idle) or getattr(app, '_dropdown', None) is not None
            or getattr(app, '_f2q_cycle', None)):
        return False
    try:
        if not tw.tag_ranges('sel'):
            if not tw.get('insert', 'insert lineend').strip():
                return False             # 予測で開く（子に尋ねない）
            left = tw.get('insert linestart', 'insert')
            if not left.strip():
                return False
            import f5_predict
            if f5_predict.after_head(app, left, f5_predict.has_wide(left)):
                return False
    except Exception:
        return False
    snap = _snapshot(app, tw)
    if snap is None:
        return False

    def reset():
        try:
            app._close_dropdown()
        except Exception:
            pass
        app._f2q_cycle = None
        try:
            tw.tag_remove('f2_focus', '1.0', 'end')
            tw.tag_remove('f2_next', '1.0', 'end')
        except Exception:
            pass
        try:
            app._clear_f2_target()
        except Exception:
            pass
    app._f5_wait = dict(snap=snap, presses=1, since=time.monotonic(), event=None, asks=None, job=None, quick=True,
                        replay=lambda: app._on_quick_f2_open(None), reset=reset)
    if closed:
        _wait_shown(app, app._f5_wait)
        _wake(app, app._f5_wait)
        return True
    if idle:
        _start_now(app, app._f5_wait)
        return True
    if _preempt(app):
        if _attempt(app, app._f5_wait) == 'busy':
            app._f5_wait['asks'] = None
    else:
        _wait_shown(app, app._f5_wait)
    return True


# 子が閉じている時（何もしない10分の後）の一覧（2026-11-30 取りまとめ 03:41Z・CN_DROPDOWN_WAKE_ASYNC）: 前は
# analysis_async.ask_child が子を作り直し、答えを本体の糸で待った（写しで約2秒止まった）。今は CN_DROPDOWN_ASK_NO_SUPERSEDE と
# 同じく、本体にある分の一覧と「（確かめています…）」をすぐ出し、子の作り直しは待たない頼みで始める（kind='learn_tokens'・空の字・
# 状態の写しが一緒に渡る）。答えが来たら（子が今の状態を持った）、待たない頼みで一覧の中身を尋ねて組み直す（_attempt）。
# 試験: tests_dropdown_wake_async_20261130
WAKE_POLL_MS = 40


def wake_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_DROPDOWN_WAKE_ASYNC') != '0' and no_supersede_on(environ)


def _child_closed(app):
    worker = getattr(app, '_correction_worker', None)
    if worker is None or getattr(worker, 'closed', False):
        return True
    try:
        return not worker.process.is_alive()
    except Exception:
        return True


def _wake_needed(app):
    return (wake_on() and not getattr(app, '_closing', False) and getattr(app, '_async_request', None) is None
            and _child_closed(app))


def _idle_async(app):
    """子が起きていて空いている時も待たずに開くか（2026-11-30 取りまとめ 04:04Z・試験 tests_dropdown_idle_async_20261130）。
    既定は切り（CN_DROPDOWN_IDLE_ASYNC=1 で入る）: 写しで、本体は止まらなくなるが（59〜410ms → 1〜7ms）、一覧の中身を1つずつ
    待たない頼みで尋ね直すので、出来上がった一覧が出るまでは遅くなった（右クリック 77〜125ms → 217〜389ms・語の上の F5
    278〜650ms → 827ms）。空いている子の待ちは短いので、前の形（その場で尋ねる）のままにする"""
    if os.environ.get('CN_DROPDOWN_IDLE_ASYNC') != '1' or not no_supersede_on():
        return False
    import auto_candidates as AC
    return not getattr(app, '_closing', False) and not _child_closed(app) and not AC.worker_in_use(app)


def _start_now(app, w):
    """子は空いている: 本体にある分の一覧（F5 は小さい一覧）を出し、一覧の中身は待たない頼みですぐ尋ねる。答えが控えに
    そろっていれば、その場で開く（_attempt が 'done'）。"""
    outcome = _attempt(app, w)
    if outcome == 'busy':
        w['asks'] = None                 # 間に本体の頼みが出た: 合間に開く（run_waiting）
    if outcome in ('deferred', 'busy') and getattr(app, '_f5_wait', None) is w:
        # 尋ねている間の一覧を出す。見比べの基準は、尋ねて印を外した後の姿（頼む途中で表示の位置などが動いても待ちをやめない）
        snap = _snapshot(app, w['snap'][0])
        if snap is not None:
            w['snap'] = snap
        _wait_shown(app, w)


def _wake(app, w):
    """子を待たない頼みで作り直し、答えが来たら _attempt。頼めなければ待ちをやめる（一覧は本体にある分のまま）。"""
    import analysis_async
    scope = ('waking', time.monotonic())
    try:
        identifier = analysis_async._request(app, dict(kind='learn_tokens', text=''), scope)
    except Exception:
        identifier = None
    if identifier is None:
        cancel(app)
        return
    w['waking'] = scope

    def check():
        w['wake_job'] = None
        if getattr(app, '_f5_wait', None) is not w:
            return
        if _expired(app, w):
            cancel(app)
            return
        try:
            present, value = analysis_async._poll(app, scope)
        except Exception:
            cancel(app)
            return
        if present and value is None:
            try:
                w['wake_job'] = app.root.after(WAKE_POLL_MS, check)
            except Exception:
                cancel(app)
            return
        w['waking'] = None
        # 子は今の状態を持った（答えが来た）か、ほかの頼みに追い越された（子は起きている）: 一覧の中身を待たない頼みで
        if _attempt(app, w) == 'busy':
            w['asks'] = None             # 子が本体の行を解いている: 合間に開く（run_waiting）
    try:
        w['wake_job'] = app.root.after(WAKE_POLL_MS, check)
    except Exception:
        cancel(app)


def defer_action(app, widget, action, at=None):
    """右クリックの候補（_open_editor_dropdown / _open_dropdown）も、F5 と同じく本体で待たずに開く（2026-11-23）。
    action は一覧を開く関数（答えが足りなければ子へ待たない頼みを出し、そろってから呼び直す）。今までどおり
    その場で開くなら False。CN_RIGHT_CLICK_ASYNC=0 で前の形"""
    if not on() or os.environ.get('CN_RIGHT_CLICK_ASYNC') == '0':
        return False
    if getattr(app, '_f5_attempting', False):
        return False                     # 待っていた一覧を組み直している途中（_attempt・_local_list）: その場で開く
    import auto_candidates as AC
    if getattr(app, '_f5_wait', None) is not None:
        cancel(app)                      # 前に押した F5・右クリックは、新しい右クリックでやめる
    closed = _wake_needed(app)
    idle = not closed and _idle_async(app)
    if not AC.gap_async_on() or not (AC.worker_in_use(app) or closed or idle):
        return False
    snap = _snapshot(app, widget)
    if snap is None:
        return False
    app._f5_wait = dict(snap=snap, presses=1, since=time.monotonic(), event=None, asks=None, job=None, action=action,
                        at=at)
    if closed:
        _wait_shown(app, app._f5_wait)
        _wake(app, app._f5_wait)
        return True
    if idle:
        _start_now(app, app._f5_wait)
        return True
    if _preempt(app):
        if _attempt(app, app._f5_wait) == 'busy':
            app._f5_wait['asks'] = None
    else:
        _wait_shown(app, app._f5_wait)
    return True


def note_input(app, event):
    """待ちの間のほかのキー・クリック: 開かずにやめる。"""
    if getattr(app, '_f5_wait', None) is None:
        return None
    keysym = getattr(event, 'keysym', None)
    if keysym in _PASS_KEYS:
        return None
    parts = app._f5_wait.get('local_parts')
    if (parts is not None and getattr(event, 'widget', None) is parts.get('lb')
            and keysym in ('Up', 'Down', 'Prior', 'Next', 'Home', 'End')):
        return None                      # 先に出した一覧の中を動くだけ: 組み直しを待ち続ける（CN_DROPDOWN_ASK_NO_SUPERSEDE）
    cancel(app)
    return None


def _expired(app, w):
    return time.monotonic() - w.get('since', 0.0) > TIMEOUT_S or not _same(app, w)


def run_waiting(app):
    """子が1行を解き終えた合間（_analyze_slice の中・子は空いている）: 待っている F5 を開く。
    子に頼みを出したら auto_candidates.HoldAnalysis を上げて、この回は次の行を頼ませない。"""
    w = getattr(app, '_f5_wait', None)
    if w is None or w.get('asks') is not None or not getattr(app, '_cn_in_analyze_slice', False):
        return False
    if getattr(app, '_async_request', None) is not None:
        return False
    if _expired(app, w):
        cancel(app)
        return False
    import auto_candidates as AC
    if _attempt(app, w) == 'deferred':
        raise AC.HoldAnalysis()
    return True


def hold(app):
    """F5 の頼みの答えを待つ間は、解析の次の行を頼まない（auto_candidates.hold_analysis と同じ外し方）。"""
    w = getattr(app, '_f5_wait', None)
    asks = (w or {}).get('asks')
    if not on() or not asks or not asks.get('pending'):
        return False
    if _expired(app, w):
        cancel(app)
        return False
    if getattr(app, '_async_request', None) is not None:
        return False
    worker = asks.get('worker')
    if worker is not None:
        try:
            if (worker is not getattr(app, '_correction_worker', None) or getattr(worker, 'closed', False)
                    or not worker.process.is_alive()):
                cancel(app)
                return False
        except Exception:
            cancel(app)
            return False
    if 'work' in asks and asks.get('work') != getattr(app, '_analyze_work', None):
        cancel(app)
        return False
    return True


def _reset(app):
    """やり直す前に、まっさらな F5 の前の姿へ（押した時は一覧も印も無かった）。"""
    w = getattr(app, '_f5_wait', None)
    if w is not None and w.get('reset') is not None:
        w['reset']()
        return
    try:
        app._close_dropdown()
    except Exception:
        pass
    try:
        app._clear_f2_target()
    except Exception:
        pass
    app._f2_cycle = None


def _attempt(app, w):
    """押した回数だけ F5 をやり直す。答えが足りなければ頼みを出して 'deferred'、開けたら 'done'、やめたら 'gone'。"""
    import analysis_async
    import auto_candidates as AC
    if w.get('asks') is None:
        w['asks'] = dict(key='f5', pending={}, got={}, done=w.pop('done_cache', None) or {}, since=time.monotonic())
    asks = w['asks']
    _reset(app)
    real_ask = analysis_async.ask_child
    analysis_async.ask_child = AC._hover_ask(app, store=lambda a: a._f5_wait['asks'])
    outcome = 'done'
    app._f5_attempting = True
    try:
        if w.get('action') is not None:
            w['action']()                # 右クリック: 一覧を開く関数をそのまま
        elif w.get('replay') is not None:
            for _ in range(int(w.get('presses', 1))):
                w['replay']()            # 簡易入力の F2: 押した回数だけ
        else:
            for _ in range(int(w.get('presses', 1))):
                app._on_f2_candidates_open(w.get('event'))
    except AC._Deferred:
        outcome = 'deferred'
    except AC._Busy:
        outcome = 'busy'
    except AC._GiveUp:
        outcome = 'gone'
    except Exception:
        outcome = 'gone'
    finally:
        analysis_async.ask_child = real_ask
        app._f5_attempting = False
    if outcome == 'deferred':
        _reset(app)                      # 途中まで付けた印は外して待つ（開く時にはじめからやり直す）
        asks['since'] = time.monotonic()
        try:
            w['job'] = app.root.after(POLL_MS, lambda: _poll(app))
        except Exception:
            cancel(app)
            return 'gone'
        return 'deferred'
    if outcome == 'busy':
        _reset(app)
        w['done_cache'] = asks.get('done')
        w['asks'] = None                 # 子が本体の行を解いている: 次の合間にやり直す（届いた答えは使い回す）
        if no_supersede_on() and w.get('expire_job') is not None:
            if not _local_list(app, w) and w.get('action') is None:  # 待つ間の一覧を出し直す（_reset で閉じた）
                _show_waiting_note(app, w)
        return 'busy'
    app._f5_wait = None
    _drop_waiting(app, w)
    if outcome == 'gone' and no_supersede_on() and w.get('action') is not None and w.get('expire_job', 1) is None:
        if getattr(app, '_async_request', None) is None:
            # 待たない頼みができなかった（子の持つ状態が違う等）が、子は本体の行を解いていない: 子に尋ねる形のまま開く
            # （取り消す行が無い）
            app._f5_attempting = True
            try:
                w['action']()
            except Exception:
                pass
            finally:
                app._f5_attempting = False
        else:
            _local_list(app, w, waiting=False)   # 組み直せなかった: 本体にある物だけの一覧は残す
    if outcome == 'done':
        try:
            import reinput
            reinput.hide_cursor_for_reconvert(app)
        except Exception:
            pass
    return outcome


def _poll(app):
    w = getattr(app, '_f5_wait', None)
    if w is None:
        return
    w['job'] = None
    if _expired(app, w):
        cancel(app)
        return
    asks = w.get('asks') or {}
    worker = getattr(app, '_correction_worker', None)
    try:
        import auto_candidates as AC
        if worker is not None and asks.get('pending'):
            AC._drain(worker)
            for k, rid in list(asks['pending'].items()):
                got = worker.ready.pop(rid, None)
                if got is not None:
                    asks['got'][k] = got
                    asks['pending'].pop(k, None)
    except Exception:
        cancel(app)
        return
    if asks.get('pending'):
        try:
            w['job'] = app.root.after(POLL_MS, lambda: _poll(app))
        except Exception:
            cancel(app)
        return
    _attempt(app, w)                     # そろった: はじめから押した回数だけやり直して開く
