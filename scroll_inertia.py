# -*- coding: utf-8 -*-
"""Short, cancellable pixel scrolling; no document edits or recurring idle work."""
import math
import time


# Double wheel travel and decay together to retain the initial response.
_WHEEL_DECAY_SECONDS = .24
_WHEEL_DISTANCE_SCALE = 2.
# The touch fling (2026-11-30 うにさん「タッチスクリーン1本指で…指を離した瞬間にスクロールが止まる。慣性でしばらく続ける」・
# touch_inertia): the speed falls to 0.95 of itself every 16 ms, so the time constant is 16 ms / ln(1/0.95) and the glide
# travels speed x that. tests_touch_inertia_20261130
_TOUCH_DECAY_SECONDS = .016 / math.log(1 / .95)
_TOUCH_MAX_SPEED = 6000.


def _stop_on_down():
    import os
    return os.environ.get('CN_TOUCH_STOP_ON_DOWN') != '0'


class ScrollInertia:
    # touch: 指が触れた数（finger_downs）と惰性が流れているか（set_flinging）の相手（paper_window）。惰性の1コマごとに数を見て、
    # 始めた時から変わっていたら止める（2026-12-02 うにさん「指でスクロール中に、再度タッチしたらスクロールをとめる」・
    # CN_TOUCH_STOP_ON_DOWN・tests_touch_stop_on_down_20261202）。指の左の押しは触れた時には来ないので Tk の束縛では止まらなかった
    def __init__(self, root, scroll, owner, clock=time.monotonic, touch=None):
        self.root, self.scroll, self.owner, self.clock = root, scroll, owner, clock
        self.touch = touch
        self.touch_seen = None
        self.job = None
        self.ticket = None
        self.scope = None
        self.remaining = 0.
        self.fraction = 0.
        self.last = None
        self.kind = None
        self.samples = []
        self.closed = False

    def cancel(self, event=None):
        if self.job is not None:
            self.root.after_cancel(self.job)
        if self.kind == 'touch':
            self._flinging(False)
        self.touch_seen = None
        self.job = self.ticket = None
        self.remaining = self.fraction = 0.
        self.last = self.scope = self.kind = None
        self.samples = []

    def close(self):
        self.cancel(); self.closed = True

    def wheel(self, pixels):
        if self.closed or not math.isfinite(pixels) or not pixels:
            return
        owner = self.owner()
        if self.kind != 'wheel' or owner is not self.scope or self.remaining * pixels < 0:
            self.cancel()
        self.kind = 'wheel'; self.scope = owner
        self.remaining += pixels * _WHEEL_DISTANCE_SCALE
        self.last = self.clock() if self.last is None else self.last
        self._schedule()

    def sample_drag(self, pixels):
        now = self.clock()
        self.samples = [(at, delta) for at, delta in self.samples if now-at <= .10]
        if self.samples and pixels * self.samples[-1][1] < 0:
            self.samples = []
        self.samples.append((now, pixels))

    def release_drag(self):
        now = self.clock()
        samples = [(at, delta) for at, delta in self.samples if now-at <= .10]
        self.samples = []
        if self.closed or len(samples) < 2 or now-samples[-1][0] > .07:
            return
        elapsed = samples[-1][0]-samples[0][0]
        if elapsed <= .008:
            return
        # Ignore the first sample's distance: its preceding interval is unknown.
        velocity = sum(delta for _, delta in samples[1:])/elapsed
        velocity = max(-5000., min(5000., velocity))
        if abs(velocity) < 70:
            return
        self.cancel()
        self.kind = 'drag'; self.scope = self.owner(); self.last = now
        self.remaining = velocity * .12
        self._schedule()

    def fling(self, velocity):
        """A touch drag let go at `velocity` pixels a second (positive: the text moves down the page as a wheel down)."""
        if self.closed or not math.isfinite(velocity) or not velocity:
            return
        velocity = max(-_TOUCH_MAX_SPEED, min(_TOUCH_MAX_SPEED, velocity))
        self.cancel()
        self.kind = 'touch'; self.scope = self.owner(); self.last = self.clock()
        self.remaining = velocity * _TOUCH_DECAY_SECONDS
        self._flinging(True)
        self._schedule()

    def _flinging(self, on):
        try:
            if self.touch is not None:
                self.touch.set_flinging(on)
        except Exception:
            pass

    def _finger_downs(self):
        try:
            return self.touch.finger_downs() if self.touch is not None and _stop_on_down() else None
        except Exception:
            return None

    def _schedule(self):
        if self.touch_seen is None:
            self.touch_seen = self._finger_downs()      # 動き始めた時の数（触れている指の分は含む）
        if self.job is None and not self.closed:
            ticket = self.ticket = object()
            self.job = self.root.after(12, lambda: self._tick(ticket))

    def _tick(self, ticket):
        if self.closed or ticket is not self.ticket:
            return
        self.job = self.ticket = None
        if self.scope is not self.owner():
            self.cancel(); return
        if self.touch_seen is not None and self._finger_downs() not in (None, self.touch_seen):
            self.cancel(); return                          # 指が触れた（CN_TOUCH_STOP_ON_DOWN）
        now = self.clock()
        elapsed = max(0., now-self.last); self.last = now
        decay = (_WHEEL_DECAY_SECONDS if self.kind == 'wheel' else _TOUCH_DECAY_SECONDS if self.kind == 'touch' else .12)
        if abs(self.remaining) < .6 or elapsed > .2:
            step, self.remaining = self.remaining, 0.
        else:
            step = self.remaining * (1-math.exp(-elapsed/decay))
            self.remaining -= step
        self.fraction += step
        pixels = int(self.fraction)
        if not self.remaining:
            pixels = round(self.fraction)
        self.fraction -= pixels
        if pixels and self.scroll(pixels) is False:
            self.cancel(); return
        if self.remaining:
            self._schedule()
        else:
            self.cancel()


def install(app):
    """Cancel before keys/presses even when a widget binding returns break."""
    try:
        import paper_window as touch
    except Exception:
        touch = None
    controller = ScrollInertia(app.root, app._scroll_pixels,
        lambda:app.session.current() if getattr(app,'session',None) is not None else None, touch=touch)
    app._scroll_inertia = controller
    tag = 'CorrectNoteScrollStop_'+str(id(controller))
    root = app.root
    commands = []
    for event in ('<KeyPress>', '<ButtonPress-1>', '<ButtonPress-2>', '<ButtonPress-3>', '<FocusOut>'):
        commands.append(root.bind_class(tag, event, controller.cancel))
    # Tkinter's class binding commands belong to root for teardown.
    if root._tclCommands is None:root._tclCommands=[]
    root._tclCommands.extend(command for command in commands if command not in root._tclCommands)
    for widget in (app.editor, app.result_view, app.editor_gutter, app.result_gutter):
        widget.bindtags((tag,)+widget.bindtags())
    root.bind('<ButtonPress-1>', controller.cancel, add=True)
    return controller
