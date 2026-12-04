# -*- coding: utf-8 -*-
"""一覧（右クリック・F5・簡易入力の F2）を開く時に、解析の子が解いている本体の行を取り消さない（2026-11-28・
CN_DROPDOWN_ASK_NO_SUPERSEDE）。

取りまとめ 11-28: 11-27 にうにさんは右の欄のキーを確かめるために、解析中に再変換を何度も開いていた。前の形は一覧を
開くたびに、子が解いている本体の行（1行5〜30秒の重い行もある）を取り消して一覧の頼みを先にし（f5_async._preempt・
analysis_async.ask_child）、取り消された行は初めから解き直しになっていた（見えている範囲がなかなか終わらない）。
・子が本体の行（打った行・見える範囲・先読み・下準備）を解いている間は取り消さない。一覧の中身の頼みは子の合間に出す
  （11-22 の CN_HOVER_ASK_NO_SUPERSEDE と同じ形）
・右クリックの一覧はすぐ出す: 本体にある物だけで組み（子に尋ねる所は空のまま・本体で表を読まない）、最後に
  「（確かめています…）」の項目を足す。子の合間に組み直して入れ替える。待ちが長い（f5_async.TIMEOUT_S）時は、その項目
  だけ外す
・F5・簡易入力の F2 は、焦点を取らない小さい一覧で「（確かめています…）」を出し、合間に開く
作り物の本体と子だけ。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_async
import auto_candidates as AC
import f5_async as F


class Worker:
    def __init__(self):
        self.submitted = []
        self.closed = False
        self.process = NS(is_alive=lambda: True)
        self.serial = 1

    def submit(self, task, state=None):
        self.submitted.append(task)
        self.serial += 1
        return self.serial


def fake_app(**kw):
    jobs = []
    app = NS(_async_request=(('line', 'w', 'd', 't', 7, False), 1), _async_background_request=None,
             _correction_worker=Worker(), _f5_wait=None,
             root=NS(after=lambda ms, fn: (jobs.append((ms, fn)), 'job')[1], after_cancel=lambda j: None),
             _dropdown=None, _dropdown_parts=None, jobs=jobs)
    app.run_soon = lambda: [fn() for ms, fn in list(jobs) if ms <= 1]
    app._close_dropdown = lambda *a, **k: None
    app._clear_f2_target = lambda: None
    app.__dict__.update(kw)
    return app


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_DROPDOWN_ASK_NO_SUPERSEDE': '', 'CN_F5_ASYNC': '', 'CN_RIGHT_CLICK_ASYNC': '',
                                         'CN_HOVER_ASK_NO_SUPERSEDE': '', 'CN_HOVER_GAP_ASYNC': '', 'CN_HOVER_ASYNC': ''})
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.object(F, '_snapshot', lambda app, w: ('snap',))
        q.start()
        self.addCleanup(q.stop)


class Preempt(Base):
    def test_main_row_is_not_cancelled(self):
        app = fake_app(_f5_wait={})
        with mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            self.assertFalse(F._preempt(app))
        cancel.assert_not_called()

    def test_old_form_cancels(self):
        app = fake_app(_f5_wait={})
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_ASK_NO_SUPERSEDE': '0'}), \
                mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            self.assertTrue(F._preempt(app))
        cancel.assert_called_once()

    def test_plans_may_still_give_way(self):
        app = fake_app(_f5_wait={}, _async_request=(('plans', 1.0), 1))
        with mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            self.assertTrue(F._preempt(app))
        cancel.assert_called_once()


class LocalOnly(Base):
    def test_ask_child_answers_empty_without_the_child(self):
        app = fake_app(_dropdown_local_only=True)
        with mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            self.assertEqual(analysis_async.ask_child(app, dict(kind='candidates', surface='x', reading='x')), [])
            self.assertEqual(analysis_async.ask_child(app, dict(kind='suspect_units', result={})), [])
        cancel.assert_not_called()
        self.assertEqual(app._correction_worker.submitted, [])


class RightClick(Base):
    def test_list_opens_at_once_from_what_the_window_has(self):
        app = fake_app()
        seen = []

        def opener():
            seen.append((getattr(app, '_dropdown_local_only', False), getattr(app, '_dropdown_add_waiting', False)))
        with mock.patch.object(AC, 'worker_in_use', lambda a: True), \
                mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            self.assertTrue(F.defer_action(app, 'editor', opener))
            self.assertEqual(seen, [])                                # 押した処理はすぐ返す（組むのは次の一瞬）
            app.run_soon()
        cancel.assert_not_called()                                   # 子の行は取り消さない
        self.assertEqual(seen, [(True, True)])                        # 本体にある物だけで、確かめています…の項目つき
        self.assertFalse(getattr(app, '_dropdown_local_only', False))
        self.assertIsNotNone(app._f5_wait)                            # 子の合間に組み直す

    def test_no_list_when_the_tab_changed_before_it_is_drawn(self):
        # tests_gui_tab_wheel（2026-11-28 の見回り）: 右の離しの直後にタブを替えると、次の一瞬に出す一覧が替えた先のタブに
        # 開き、タブのホイールの手順を崩していた
        app = fake_app()
        seen = []
        with mock.patch.object(AC, 'worker_in_use', lambda a: True):
            self.assertTrue(F.defer_action(app, 'editor', lambda: seen.append(1)))
            with mock.patch.object(F, '_snapshot', lambda a, w: ('another tab',)):
                app.run_soon()
        self.assertEqual(seen, [])
        self.assertIsNone(app._f5_wait)

    def test_old_form_waits_and_cancels(self):
        app = fake_app()
        seen = []
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_ASK_NO_SUPERSEDE': '0'}), \
                mock.patch.object(AC, 'worker_in_use', lambda a: True), \
                mock.patch.object(F, '_attempt', lambda a, w: 'deferred'), \
                mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            self.assertTrue(F.defer_action(app, 'editor', lambda: seen.append(1)))
        cancel.assert_called_once()
        self.assertEqual(seen, [])

    def test_inner_open_during_the_attempt_is_not_deferred_again(self):
        app = fake_app(_f5_attempting=True, _f5_wait={'snap': ('snap',)})
        with mock.patch.object(AC, 'worker_in_use', lambda a: True):
            self.assertFalse(F.defer_action(app, 'editor', lambda: None))
        self.assertEqual(app._f5_wait, {'snap': ('snap',)})          # 組み直しの途中の待ちを消さない

    def test_waiting_item_is_dropped_when_it_takes_too_long(self):
        removed = []
        items = [('「語」', None), ('  候補', print), ('  ' + F.WAITING, None)]
        app = fake_app(_dropdown='dd', _dropdown_parts=dict(items=items))
        app._dropdown_remove = removed.append
        app._f5_wait = dict(snap=('snap',), local_parts=app._dropdown_parts, job=None)
        F.cancel(app)
        self.assertEqual(removed, [2])


class TabSwitch(Base):
    def test_switching_tabs_closes_the_list_shown_ahead(self):
        # tests_gui_tab_wheel（2回に1回）: 先に出した一覧が、タブを替えた後も前のタブの一覧のまま残り、右ボタンとホイールの
        # タブ替えの手順を崩した（前の形は合間まで何も出さないので残らなかった）
        closed = []
        parts = dict(items=[('「語」', None), ('  ' + F.WAITING, None)])
        app = fake_app(_dropdown='dd', _dropdown_parts=parts)
        app._dropdown_remove = lambda k: None
        app._close_dropdown = lambda *a, **k: closed.append(1)
        app._f5_wait = dict(snap=('snap',), local_parts=parts, job=None)
        F.drop_for_switch(app)
        self.assertIsNone(app._f5_wait)
        self.assertEqual(closed, [1])

    def test_switch_tab_calls_it(self):
        import inspect
        import app
        self.assertIn('f5_async.drop_for_switch(self)', inspect.getsource(app.CorrectNoteApp._switch_tab))


class QuickRightClick(Base):
    def test_quick_right_click_goes_through_the_same_door(self):
        # 簡易入力の右クリックも、一覧の中身を子に尋ねる（ask_child は子の本体の行を取り消す）ので、右クリックと同じ
        # 入口（_open_candidates_soon → f5_async.defer_action）を通す（2026-11-28 の見直し）
        import inspect
        import app
        src = inspect.getsource(app.CorrectNoteApp._on_quick_right_click)
        self.assertNotIn('self._open_quick_dropdown(event, row', src.replace('lambda', ''))
        self.assertIn('_open_candidates_soon(self._quick_text', src)


class MovingInTheList(Base):
    def test_arrow_keys_in_the_shown_list_keep_waiting(self):
        lb = object()
        parts = dict(lb=lb, items=[])
        app = fake_app(_dropdown='dd', _dropdown_parts=parts)
        app._f5_wait = dict(snap=('snap',), local_parts=parts, job=None)
        F.note_input(app, NS(keysym='Down', widget=lb))
        self.assertIsNotNone(app._f5_wait)                          # 一覧の中を動くだけなら、組み直しを待ち続ける
        app._dropdown_remove = lambda k: None
        F.note_input(app, NS(keysym='a', widget=lb))
        self.assertIsNone(app._f5_wait)                             # ほかのキーはやめる（今までどおり）


class Keys(Base):
    def test_f5_shows_a_waiting_note_without_cancelling(self):
        app = fake_app()
        shown = []
        with mock.patch.object(AC, 'worker_in_use', lambda a: True), \
                mock.patch.object(F, '_show_waiting_note', lambda a, w: shown.append(1)), \
                mock.patch.object(analysis_async, 'cancel_foreground_request') as cancel:
            w = dict(snap=('snap',), presses=1, since=0.0, asks=None, job=None)
            app._f5_wait = w
            F._wait_shown(app, w)
            app.run_soon()
        cancel.assert_not_called()
        self.assertEqual(shown, [1])


if __name__ == '__main__':
    unittest.main()
