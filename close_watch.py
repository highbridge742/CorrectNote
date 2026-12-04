# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""閉じる途中で止まった時に、どこで止まったかを残し、最後は終わらせる（2026-12-01 取りまとめ・CN_CLOSE_WATCH・CN_CLOSE_GUARD）。

うにさんのアプリ（12-01）: 15:23:39Z に閉じ始め（固まりの記録の stop・session.json の書き込みが同じ秒）、その後の解析の控えは
書かれないまま、プロセスが約2時間残った（子2つも CPU を使い続けた）。落ちた記録（Windows のイベント）は無く、どこで止まったかの
手がかりが無かった。写しでは閉じるのは 0.6〜0.8秒で、止まりを再現できなかった。
・見張り（CN_CLOSE_WATCH）: 閉じ始めに見張りの糸を立て、CLOSE_WATCH_S 秒たっても閉じ終わらなければ、全部の糸の呼び出しの並び
  （faulthandler・ファイル名・行番号・関数の名前だけ。本文の字は入らない）を close_hang_log.txt に書く（REPEAT 回まで）。
・最後の守り（CN_CLOSE_GUARD）: CLOSE_GUARD_S 秒たっても閉じ終わらなければ、子を終わらせてから本体も終わる。ただし、語彙・
  session・控えを書いている間（phase='saving'）は切らずに待つ（最長 SAVE_WAIT_MAX_S）。書き出しは tmp → replace なので、
  それでも切った時は前のファイルが残る。
閉じ終われば何もしない。試験: tests_close_watch_20261201"""
import faulthandler
import os
import threading
import time

CLOSE_WATCH_S = 60.0
REPEAT = 3
CLOSE_GUARD_S = 120.0
SAVE_WAIT_MAX_S = 600.0
LOG_NAME = 'close_hang_log.txt'


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_CLOSE_WATCH') != '0'


def guard_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_CLOSE_GUARD') != '0'


def _kill(pid):
    import signal
    try:
        os.kill(pid, signal.SIGTERM)          # Windows では TerminateProcess
    except Exception:
        pass


class Watch:
    def __init__(self, folder, after_s=None, repeat=None, guard_s=None, save_wait_s=None, exit_fn=None, kill_fn=None):
        self.path = os.path.join(folder, LOG_NAME)
        self.after_s = CLOSE_WATCH_S if after_s is None else after_s
        self.repeat = REPEAT if repeat is None else repeat
        self.guard_s = CLOSE_GUARD_S if guard_s is None else guard_s
        self.save_wait_s = SAVE_WAIT_MAX_S if save_wait_s is None else save_wait_s
        self.exit_fn = exit_fn or (lambda: os._exit(0))
        self.kill_fn = kill_fn or _kill
        self.phase = 'closing'                 # 'saving' の間は最後の守りで切らない
        self.pids = []                         # 子のプロセス（最後の守りで終わらせる）
        self.done = threading.Event()
        self.thread = threading.Thread(target=self._run, name='close-watch', daemon=True)

    def start(self):
        self.thread.start()
        return self

    def finish(self):
        self.done.set()

    def _note(self, text, stacks=False):
        try:
            with open(self.path, 'a', encoding='utf-8') as f:
                f.write(text + '\n')
                if stacks:
                    f.flush()
                    faulthandler.dump_traceback(file=f, all_threads=True)
                    f.write('\n')
        except Exception:
            pass

    def _run(self):
        started = time.monotonic()
        dumps = 0
        while True:
            elapsed = time.monotonic() - started
            next_dump = self.after_s * (dumps + 1) if dumps < self.repeat else None
            targets = [t for t in (next_dump, self.guard_s if guard_on() else None) if t is not None]
            wait = max(0.0, min(targets) - elapsed) if targets else None
            if wait is None:
                return
            if self.done.wait(wait):
                return
            elapsed = time.monotonic() - started
            if next_dump is not None and elapsed >= next_dump:
                dumps += 1
                self._note('close not finished after %.0f s (%d) phase=%s' % (elapsed, dumps, self.phase), stacks=True)
            if guard_on() and elapsed >= self.guard_s:
                if self.phase == 'saving' and elapsed < self.guard_s + self.save_wait_s:
                    self.guard_s = elapsed + min(5.0, self.save_wait_s)        # 書いている間は待つ（少しずつ見直す）
                    continue
                self._note('close guard: ending after %.0f s phase=%s children=%d' % (elapsed, self.phase, len(self.pids)))
                for pid in list(self.pids):
                    self.kill_fn(pid)
                self.exit_fn()
                return


def start(folder, pids=()):
    """閉じ始めに呼ぶ。見張り（finish を呼ぶ物）か None。pids: 子のプロセスの番号（最後の守りで終わらせる）。"""
    if not enabled() or not folder:
        return None
    try:
        watch = Watch(folder)
        watch.pids = [int(p) for p in pids if p]
        return watch.start()
    except Exception:
        return None


def child_pids(app):
    """app の解析の子（打った行・裏のタブ・簡易入力）のプロセスの番号。"""
    out = []
    for name in ('_correction_worker', '_prefetch_worker', '_quick_worker', '_helper'):
        worker = getattr(app, name, None)
        process = getattr(worker, 'process', None)
        pid = getattr(process, 'pid', None)
        if pid:
            out.append(pid)
    return out


def note_exception(folder, where, exc_type, tb=None):
    """閉じる途中の例外を、字を含まない形（段の名前・例外の型・呼び出しの関数の名前）で close_hang_log.txt に書く。"""
    try:
        import traceback
        names = [frame.name for frame in traceback.extract_tb(tb)] if tb is not None else []
        with open(os.path.join(folder, LOG_NAME), 'a', encoding='utf-8') as f:
            f.write('close exception: %s %s via %s\n' % (where, getattr(exc_type, '__name__', '?'), '>'.join(names[-8:])))
    except Exception:
        pass


def always_finish_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_CLOSE_ALWAYS_FINISH') != '0'
