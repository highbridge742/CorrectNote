# -*- coding: utf-8 -*-
"""Nonblocking quick-input correction, owned by the current widget and edit generation."""
import keyboard_layout
import romaji_ime   # ローマ字の読み方の型を子への頼みに載せる（2026-11-27・CN_ROMAJI_IME_TO_CHILD）
import traceback
import math
import time
import analysis_work_app as input_work
import quick_row_reuse
import memory_usage
from analysis_worker import Worker,WorkerExitedError,snapshot,state_key


def _scope(app):
    widget=getattr(app,'_quick_text',None)
    if widget is None:return None
    text=widget.get('1.0','end-1c')
    return input_work.quick_document(app,text).work(state_key(app))


# Start the same committed work early while retaining the prior display pause.
# From the keystroke itself (2026-10-17, as the editor's analysis_input; it was
# 80ms): a newer key supersedes the computation in the child.
COMPUTE_DELAY_MS = 1
# 40ms (2026-10-23 うにさん「簡易入力の待ちも250から40にする」). The debug menu's range stays 0-250
DISPLAY_QUIET_MS = 40
DISPLAY_QUIET_MS_MAX = 250


def _pause_identity(scope):
    # Current ownership only; do not retain another copy of input or readings.
    return scope.owner,scope.generation,scope.dependencies


def schedule_change(app):
    scope=_scope(app)
    if scope is None:return
    current=_pause_identity(scope)
    if current==getattr(app,'_quick_pause_identity',None):return
    app._quick_pause_identity=current
    app._quick_changed_at=time.monotonic()
    app._quick_display_after=app._quick_changed_at+DISPLAY_QUIET_MS/1000
    identifier=getattr(app,'_quick_after_id',None)
    if identifier:app.root.after_cancel(identifier)
    _schedule(app,COMPUTE_DELAY_MS)


def content_changed(app):
    """Text that arrived without a key release (an IME commit, a drop) is
    still typed input. Start its work only when no timer will read it."""
    # 2026-10-21: an IME commit without <KeyRelease> left quick input
    # uncorrected, while the memo's IME watch reran its analysis.
    if getattr(app,'_quick_after_id',None) is not None:return
    schedule_change(app)


def refresh_after_mode(app):
    """Revisit display deferred by a mode, without inventing another key pause."""
    if getattr(app,'_quick_text',None) is None or getattr(app,'_quick_after_id',None) is not None:return
    _schedule(app,0)


def _follow_pause_identity(app,scope):
    current=getattr(app,'_quick_pause_identity',None)
    if scope is not None and current and scope.owner is current[0]:
        # Committed readings and our projection can advance the Document
        # without a new typed pause. Follow them without extending its end.
        app._quick_pause_identity=_pause_identity(scope)


def _display_wait_ms(app,scope):
    current=getattr(app,'_quick_pause_identity',None)
    if not current or scope.owner is not current[0]:return 0
    # Explicit F2 already cancels the automatic timer to request current units.
    if getattr(app,'_quick_f2_pending',None)==(scope,app._quick_text.index('insert')):return 0
    return max(0,math.ceil((getattr(app,'_quick_display_after',0)-time.monotonic())*1000))


def _schedule(app,delay=40):
    app._quick_after_id=app.root.after(delay,app._analyze_quick)


def _composing(app):
    import ime_watch
    return bool(ime_watch.composition_live(app._quick_text.winfo_id()))   # 2026-10-19


def defer_f2(app):
    app._quick_f2_pending=(_committed_scope(app),app._quick_text.index('insert'))


def _f2_ready(app,scope):
    pending=getattr(app,'_quick_f2_pending',None)
    app._quick_f2_pending=None
    if pending and pending==(scope,app._quick_text.index('insert')):
        app._on_quick_f2()


def _cancel_idle_release(app):
    identifier=getattr(app,'_quick_idle_after_id',None)
    if identifier:
        try:app.root.after_cancel(identifier)
        except Exception:pass
    app._quick_idle_after_id=None


def queue_idle_prewarm(app,delay=1200):
    """Use quiet time for public resources; never replace a pending correction."""
    # Closed when idle in every tier (high and mid after a minute, 2026-10-30); the prewarm below still uses
    # the quiet time while the child is kept
    memory_usage.queue_release(app, 'quick')
    if not memory_usage.retains(app, 'quick'):
        return
    widget=getattr(app,'_quick_text',None);worker=getattr(app,'_quick_worker',None)
    if (widget is None or worker is None or getattr(app,'_closing',False)
            or getattr(app,'_quick_prewarm_after_id',None) is not None
            or getattr(worker,'_quick_idle_prewarm_submitted',False) is True):return
    def ready():
        if getattr(app,'_quick_prewarm_after_id',None)!=identifier:return
        app._quick_prewarm_after_id=None
        if (not memory_usage.retains(app, 'quick') or getattr(app,'_closing',False) or getattr(app,'_quick_text',None) is not widget
                or getattr(app,'_quick_worker',None) is not worker
                or not worker.process.is_alive()
                or getattr(worker,'_quick_idle_prewarm_submitted',False) is True
                or getattr(app,'_quick_job',None) is not None
                or getattr(app,'_quick_f2_pending',None) is not None
                or getattr(app,'_quick_worker_state',None)!=state_key(app)
                or time.monotonic()<getattr(app,'_quick_display_after',0)):
            return
        # The composition timer may wait for commit while no text work is
        # active. Public resources do not read or reinterpret preedit text.
        if getattr(app,'_quick_after_id',None) is not None and not _composing(app):return
        try:
            worker.submit(dict(kind='warmup'))
            worker._quick_idle_prewarm_submitted=True
        except Exception:traceback.print_exc()
    identifier=app.root.after(delay,ready)
    app._quick_prewarm_after_id=identifier


def _prepare_composition(app,moving=False):
    if not moving and not memory_usage.quick_prepare(app):return
    # Opening the quick window or its first IME composition gives the child
    # time to prepare public lexical evidence. No text is analysed.
    if getattr(app,'_quick_composition_prepared',False):return
    worker=getattr(app,'_quick_worker',None)
    if worker is None or not worker.process.is_alive():
        if worker is not None:worker.close()
        worker=Worker();app._quick_worker=worker;app._quick_worker_state=None
    dependencies=state_key(app)
    data=snapshot(app) if getattr(app,'_quick_worker_state',None)!=dependencies else None
    worker.submit(dict(kind='quick_prepare'),data)
    app._quick_worker_state=dependencies
    app._quick_composition_prepared=True
    queue_idle_prewarm(app)



def prepare(app):
    if getattr(app,'_quick_text',None) is None or getattr(app,'_quick_job',None) is not None:
        return
    try:_prepare_composition(app)
    except Exception:
        # Optional preparation is not retried by timers. Real correction has
        # its own process recovery and reports actual analysis failures.
        app._quick_composition_prepared=True
        traceback.print_exc()


AFTER_MOVE_MS = 400
AFTER_MOVE_KEEP_MS = 60000      # 準備した子を、打ち始めるまで少し残す（中は普段5秒で閉じる）


def window_moved(app):
    """The quick window is being dragged: the time goes to what the first character would wait for (2026-11-05
    うにさん). The child comes up and reads its tables, off the Tk thread; a real request supersedes that. Low keeps to its
    one child at a time."""
    if (memory_usage.low(app) or getattr(app,'_quick_text',None) is None
            or getattr(app,'_quick_job',None) is not None or getattr(app,'_closing',False)):return
    _cancel_idle_release(app)
    memory_usage.cancel_release(app,'quick')
    try:
        _prepare_composition(app,moving=True)
        worker=getattr(app,'_quick_worker',None)
        if (worker is not None and getattr(worker,'_quick_idle_prewarm_submitted',False) is not True
                and getattr(app,'_quick_worker_state',None)==state_key(app)):
            worker.submit(dict(kind='warmup'))
            worker._quick_idle_prewarm_submitted=True
    except Exception:
        traceback.print_exc()
        return
    job=getattr(app,'_quick_after_move_id',None)
    if job is not None:
        try:app.root.after_cancel(job)
        except Exception:pass
    def still():
        # The usual quiet-time rule again, from the end of the drag
        app._quick_after_move_id=None
        if getattr(app,'_quick_text',None) is not None:
            memory_usage.queue_release(app,'quick',max(memory_usage.release_delay(app,'quick'),AFTER_MOVE_KEEP_MS))
    app._quick_after_move_id=app.root.after(AFTER_MOVE_MS,still)


# 窓が出て打てるようになってから準備する（2026-11-05 うにさん「すぐに文字が打てるほうを優先する」）。
# 40ms だと準備の約70msが最初の表示の前に入っていた。先に打てば start が同じ準備を引き受ける
OPEN_PREPARE_MS = 350


# 打っている間は重い段を後回しにして軽い答えをすぐ出し、手が止まったら解く（2026-11-05 うにさん「後回しにする」。
# メモ欄の defer_heavy・_arm_heavy_redo と同じ形・同じ間）
HEAVY_AFTER_MS = 1200


def _cancel_heavy(app):
    identifier=getattr(app,'_quick_heavy_after_id',None)
    app._quick_heavy_after_id=None
    if identifier:
        try:app.root.after_cancel(identifier)
        except Exception:pass


def _heavy_delay(app,floor=20):
    """手が止まって HEAVY_AFTER_MS（最後に変えた時から数える・2026-11-07 速さ）。軽い答えが届くまでに手が止まっていれば、
    届いてからさらに 1.2秒は待たない（メモ欄の _arm_heavy_redo と同じ）。変えた時刻が無ければ今までどおり。"""
    changed=getattr(app,'_quick_changed_at',None)
    if not changed:return HEAVY_AFTER_MS
    left=HEAVY_AFTER_MS-(time.monotonic()-changed)*1000.0
    return int(max(floor,min(HEAVY_AFTER_MS,left)))


def _queue_heavy(app,scope,floor=20):
    _cancel_heavy(app)
    def ready():
        app._quick_heavy_after_id=None
        if getattr(app,'_quick_text',None) is None or _scope(app)!=scope:return
        if _composing(app) or getattr(app,'_quick_job',None) is not None:
            _queue_heavy(app,scope,floor=100)     # 変換中・ほかの解析が先: 0.1秒ごとに見る
            return
        app._quick_heavy_scope=scope
        _schedule(app,COMPUTE_DELAY_MS)
    app._quick_heavy_after_id=app.root.after(_heavy_delay(app,floor),ready)


def schedule_prepare(app):
    if not memory_usage.quick_prepare(app):return
    widget=getattr(app,'_quick_text',None)
    if widget is None:return
    _cancel_idle_release(app)
    if (getattr(app,'_quick_composition_prepared',False)
            or getattr(app,'_quick_prepare_after_id',None)):
        return
    def ready():
        if (getattr(app,'_quick_text',None) is not widget
                or getattr(app,'_quick_prepare_after_id',None)!=identifier):return
        app._quick_prepare_after_id=None
        prepare(app)
    identifier=app.root.after(OPEN_PREPARE_MS,ready)
    app._quick_prepare_after_id=identifier


def _committed_scope(app):
    # Both F2 and correction own the same positioned committed evidence.
    scope=_scope(app)
    if scope is None:return
    reserved=_pause_identity(scope)==getattr(app,'_quick_pause_identity',None)
    if input_work.drain_quick_readings(app):
        scope=_scope(app)
        if scope is None:return
        # Follow only the reading update just drained for the reserved edit.
        # A real edit delivered before its KeyRelease still starts a new pause.
        if reserved:_follow_pause_identity(app,scope)
    return scope


def start(app):
    scope=_committed_scope(app)
    if scope is None:return
    memory_usage.cancel_release(app, 'quick')
    _cancel_idle_release(app)
    pending=getattr(app,'_quick_f2_pending',None)
    if pending and pending[0]!=scope:app._quick_f2_pending=None
    if _composing(app):
        prepare(app)
        _schedule(app,80)
        return
    job=getattr(app,'_quick_job',None)
    try:
        if job is None or job['scope']!=scope:
            worker=getattr(app,'_quick_worker',None)
            if worker is None or not worker.process.is_alive():
                if worker is not None:worker.close()
                worker=Worker();app._quick_worker=worker;app._quick_worker_state=None
            dependencies=state_key(app)
            state=(snapshot(app) if getattr(app,'_quick_worker_state',None)!=dependencies else None)
            from quote_calculator import displayed_calculations
            displayed={row:displayed_calculations(record)
                       for record,row in app._autofix_live_records(w=app._quick_text)}
            lines=scope.source.split('\n');doc=input_work.quick_document(app,scope.source)
            task=dict(kind='quick',lines=lines,input_method=(app.settings.get('input_method') or 'kana'),
                      keyboard=keyboard_layout.spec(app.settings),romaji_profile=romaji_ime.task_profile(),
                      attested=tuple(getattr(app,'_attested_surfaces',{}) or ()),
                      readings={i:doc.row_readings(i,line) for i,line in enumerate(lines)},
                      calculations={i:doc.row_calculations(i,line)+displayed.get(i+1,())
                                    for i,line in enumerate(lines)})
            # F2 を待っている時は、手が止まるのを待たずに本当の答えを出す
            if getattr(app,'_quick_heavy_scope',None)!=scope and not getattr(app,'_quick_f2_pending',None):
                task['defer_heavy']=True
            reusable=quick_row_reuse.select(app,scope,task)
            if reusable:task['reuse']=reusable
            identifier=worker.submit(task,state)
            app._quick_composition_prepared=True
            app._quick_worker_state=dependencies
            job=dict(scope=scope,identifier=identifier,value=None,task=task);app._quick_job=job
        if job['value'] is None:job['value']=app._quick_worker.poll(job['identifier'])
        import early_marks
        take=getattr(app._quick_worker,'take_partial',None)
        parts=take(job['identifier']) if take is not None else ()
        for part in (parts if isinstance(parts,(list,tuple)) else ()):
            # 軽い答えを求めた時だけ（手が止まった後の解き直しは、もう軽い答えが出ている）
            if job['value'] is None and job['task'].get('defer_heavy'):early_marks.quick(app,part)
        if job['value'] is None:
            _schedule(app)
            return
        if scope!=_scope(app):
            _schedule(app)
            return
        if _composing(app):
            _schedule(app,80)
            return
        remaining=_display_wait_ms(app,scope)
        if remaining:
            _schedule(app,remaining)
            return
        value=job['value'];app._quick_job=None
        early_marks.clear_quick(app)      # 答えの紫で描き直す
        from boundary_colors import remember
        remember(app,value.get('navigation'))
        quick_row_reuse.remember(app,scope,job['task'],value)
        again=app._finish_quick_analysis(scope.source,value['results'],value['units'],value['corrected_units'])
        if again:
            following=_scope(app)
            _follow_pause_identity(app,following)
            pending=getattr(app,'_quick_f2_pending',None)
            if pending and pending[0]==scope:
                app._quick_f2_pending=(following,app._quick_text.index('insert'))
        else:
            _f2_ready(app,scope)
            if any(row and row.get('deferred_stages') for row in value['results']):
                # 重い段が先（同じ 1.2 秒に表の先読みを積むと、子がそれを済ませてから重い段に入っていた）
                _queue_heavy(app,scope)
            else:
                queue_idle_prewarm(app)
    except Exception as error:
        app._quick_job=None
        if isinstance(error,WorkerExitedError) and getattr(app,'_quick_worker_retry',None)!=scope:
            app._quick_worker_retry=scope;app._quick_worker.close();app._quick_worker=None
            app._quick_worker_state=None;_schedule(app)
            return
        app._quick_f2_pending=None
        traceback.print_exc()
        try:app.status.config(text='簡易入力の解析でエラーが起きています（コンソール参照）')
        except Exception:pass


def close(app,keep_idle_worker=False):
    memory_usage.cancel_release(app, 'quick')
    keep_idle_worker = keep_idle_worker and memory_usage.retains(app, 'quick')
    input_work.close_quick_readings(app)
    _cancel_idle_release(app)
    _cancel_heavy(app)
    app._quick_heavy_scope=None
    for name in ('_quick_after_id','_quick_prepare_after_id','_quick_prewarm_after_id'):
        identifier=getattr(app,name,None)
        if identifier:
            try:app.root.after_cancel(identifier)
            except Exception:pass
    app._quick_prepare_after_id=None;app._quick_prewarm_after_id=None
    worker=getattr(app,'_quick_worker',None)
    retain=(keep_idle_worker and getattr(app,'_quick_job',None) is None
            and worker is not None and worker.process.is_alive())
    app._quick_after_id=None;app._quick_job=None;app._quick_f2_pending=None
    app._quick_pause_identity=None;app._quick_display_after=0
    app._quick_corrected_units=();app._quick_units_text=None
    app._quick_row_reuse=None
    if not retain:
        if worker is not None:worker.close()
        app._quick_worker=None
    # A reopened widget starts a fresh document context. Keep only the child
    # and its public lexical preparation; set_state clears per-document caches.
    app._quick_worker_state=None
    app._quick_worker_retry=None
    app._quick_composition_prepared=False
    if retain:
        # 閉じた後も前面の子と同じ: 60秒でメモリを外へ出し、10分で閉じる（2026-11-08 うにさんのカード
        # 「60秒で外へ出し10分で閉じる」。前は60秒で閉じていて、少し後に開き直すと子を作り直して待った）
        memory_usage.queue_release(app,'quick')