# -*- coding: utf-8 -*-
"""Ctrl+G の「行へ移る・文字を探す」小さな欄（2026-10-15 うにさん）。

うにさん「Ctrl+Gで入力ボックスを出し、そこに数字を入れエンターしたら数字の行数にジャンプする。
Excelの使い勝手に近い。アプリ本体がアクティブの時にCtrl+Gをした場合のみ有効。また、数字ではなく
文字列を入れたら、同タブ内のカーソル個所から下に検索して、ヒットした文字の末尾にカーソルを置く。
最終行まで何もヒットしない場合は、1行目からカーソル位置までも見る。見つからなくても、新しい
ダイアログは出さない。入力が空欄なら何もしない。」

- 欄は本体の窓の中に置く1行の欄（別の窓にしない）。Enter で実行して閉じる。Esc・欄の外を押すと
  何もせずに閉じる。次に開くと前の入力を全部選んだ形で出す（そのまま Enter で次の該当へ）。
- 対象は Ctrl+G を押したときに焦点のあった欄（メモ欄か補正欄。ほかならメモ欄）。
- 数字（全角も・前後の空白は無視）: その行の頭へ（最終行へ移るときと同じ見せ方）。最終行より
  大きければ最終行、0 は1行目。
- 文字列: カーソルから下へ、無ければ1行目からカーソルまで。大文字と小文字は区別しない
  （検索窓の既定と同じ）。字はそのまま探す（正規表現にはしない）。見つかった字の末尾へ。
  絵文字などのまとまりの途中では止めない。見つからなければ下の欄に短く出すだけ。
- カーソルを動かすだけなので、元に戻す（Ctrl+Z）の履歴は増えない。
"""
import os
import tkinter as tk
import unicodedata

NOT_FOUND = '「{}」は見つかりません'


def parse_line(text):
    """'12'・'１２'・' 3 ' を行の数に。数字だけでなければ None。"""
    value = unicodedata.normalize('NFKC', text).strip()
    if value and value.isdigit() and value.isascii():
        return int(value)
    return None


def find_after(text_before, text_after, needle):
    """カーソルの後ろ（text_after）から、無ければ前（text_before）から needle を探す。
    見つかった字の末尾の位置を ('after', 字数) か ('before', 字数) で返す。無ければ None。
    大文字と小文字は区別しない。"""
    if not needle:
        return None
    low = needle.lower()
    i = text_after.lower().find(low)
    if i >= 0:
        return 'after', i + len(needle)
    i = text_before.lower().find(low)
    if i >= 0:
        return 'before', i + len(needle)
    return None


class GotoBox:
    """本体の窓の中に出す Ctrl+G の欄。"""

    def __init__(self, app):
        self.app = app
        self.last = ''
        self.frame = None
        self.entry = None
        self.target = None

    # ------------------------------------------------------------- 開く・閉じる
    def open(self, event=None):
        app = self.app
        root = app.root
        try:
            focus = root.focus_get()
        except Exception:
            focus = None
        # 本体が前にあるときだけ（簡易入力・検索窓・ほかのダイアログでは効かない）
        if focus is None or focus.winfo_toplevel() is not root:
            return None
        if self.frame is not None:
            self.close()
        panes = [w for w in (getattr(app, 'editor', None), getattr(app, 'result_view', None)) if w is not None]
        target = focus if focus in panes else getattr(app, 'editor', None)
        if target is None:
            return 'break'
        self.target = target
        colors = self._colors()
        if _palette_on():
            return self._open_palette(root, target, colors)
        frame = tk.Frame(root, bg=colors['rule'], bd=0, highlightthickness=0)
        inner = tk.Frame(frame, bg=colors['panel'], bd=0)
        inner.pack(padx=1, pady=1)
        tk.Label(inner, text='行番号か文字列', bg=colors['panel'], fg=colors['ink'],
                 font=('Yu Gothic UI', 9)).pack(side='left', padx=(8, 4), pady=4)
        var = tk.StringVar(root, value=self.last)
        try:
            from marked_entry import MarkedEntry
            entry = MarkedEntry(inner, textvariable=var, width=24, exportselection=False,
                                font=('Yu Gothic UI', 10), relief='flat',
                                bg=colors['bg'], fg=colors['ink'], insertbackground=colors['ink'])
        except Exception:
            entry = tk.Entry(inner, textvariable=var, width=24, exportselection=False,
                             font=('Yu Gothic UI', 10), relief='flat',
                             bg=colors['bg'], fg=colors['ink'], insertbackground=colors['ink'])
        entry.pack(side='left', padx=(0, 6), pady=4, ipady=2)
        self.var, self.frame, self.entry = var, frame, entry
        entry.bind('<Return>', self._enter)
        entry.bind('<KP_Enter>', self._enter)
        entry.bind('<Escape>', lambda e: (self.close(refocus=True), 'break')[1])
        entry.bind('<FocusOut>', self._focus_out)
        frame.place(in_=target, relx=1.0, x=-10, y=8, anchor='ne')
        frame.lift()
        entry.focus_set()
        entry.select_range(0, 'end')
        entry.icursor('end')
        return 'break'

    # ------------------------------------------------- コマンドの窓（2段・command_palette）
    LIST_ROWS = 10          # プルダウンに一度に見せる行の数（多ければ送る）

    def _open_palette(self, root, target, colors):
        """2段の欄（2026-11-29 05:09Z うにさん）: 左に「行番号でジャンプ」「コマンドで実行」、右に入力欄とその下のプルダウン。"""
        import tkinter.font as tkfont
        frame = tk.Frame(root, bg=colors['rule'], bd=0, highlightthickness=0)
        inner = tk.Frame(frame, bg=colors['panel'], bd=0)
        inner.pack(padx=1, pady=1)
        label_font = ('Yu Gothic UI', 9)
        tk.Label(inner, text='行番号でジャンプ', bg=colors['panel'], fg=colors['ink'], font=label_font,
                 anchor='w').grid(row=0, column=0, sticky='w', padx=(8, 6), pady=(6, 2))
        tk.Label(inner, text='コマンドで実行', bg=colors['panel'], fg=colors['ink'], font=label_font,
                 anchor='nw').grid(row=1, column=0, sticky='nw', padx=(8, 6), pady=(4, 6))
        var = tk.StringVar(root, value=self.last)
        entry_font = ('Yu Gothic UI', 10)
        try:
            from marked_entry import MarkedEntry
            entry = MarkedEntry(inner, textvariable=var, width=40, exportselection=False, font=entry_font,
                                relief='flat', bg=colors['bg'], fg=colors['ink'], insertbackground=colors['ink'])
        except Exception:
            entry = tk.Entry(inner, textvariable=var, width=40, exportselection=False, font=entry_font,
                             relief='flat', bg=colors['bg'], fg=colors['ink'], insertbackground=colors['ink'])
        entry.grid(row=0, column=1, sticky='we', padx=(0, 8), pady=(6, 2), ipady=2)
        # 予測の残り（灰色・入力の後ろに重ねる）
        muted = colors.get('muted') or '#8a8a8a'
        ghost = tk.Label(entry, text='', bg=colors['bg'], fg=muted, font=entry_font, bd=0, padx=0, pady=0)
        self._entry_font = tkfont.Font(root=root, font=entry_font)
        box = tk.Frame(inner, bg=colors['panel'])
        box.grid(row=1, column=1, sticky='we', padx=(0, 8), pady=(4, 2))
        listbox = tk.Text(box, height=self.LIST_ROWS, width=46, wrap='none', font=('Yu Gothic UI', 9), bd=0,
                          highlightthickness=0, bg=colors['bg'], fg=colors['ink'], cursor='arrow', takefocus=0,
                          padx=4, pady=2)
        bar = tk.Scrollbar(box, orient='vertical', command=listbox.yview, takefocus=0)
        listbox.configure(yscrollcommand=bar.set)
        listbox.pack(side='left', fill='both', expand=True)
        bar.pack(side='right', fill='y')
        listbox.tag_configure('row_on', background=colors['rule'])
        listbox.tag_configure('key', foreground=muted)
        reason = tk.Label(inner, text='', bg=colors['panel'], fg=colors['ink'], font=label_font, anchor='w')
        reason.grid(row=2, column=1, sticky='we', padx=(0, 8), pady=(0, 6))
        inner.columnconfigure(1, weight=1)
        self.var, self.frame, self.entry = var, frame, entry
        self.ghost, self.listbox, self.reason = ghost, listbox, reason
        self.list_rows, self.list_at = [], -1
        entry.bind('<Return>', self._enter)
        entry.bind('<KP_Enter>', self._enter)
        entry.bind('<Escape>', lambda e: (self.close(refocus=True), 'break')[1])
        entry.bind('<FocusOut>', self._focus_out)
        entry.bind('<Tab>', lambda e: self._accept_prediction() or 'break')
        entry.bind('<Right>', self._on_right)
        entry.bind('<Down>', lambda e: (self._move_in_list(1), 'break')[1])
        entry.bind('<Up>', lambda e: (self._move_in_list(-1), 'break')[1])
        entry.bind('<KeyPress>', self._hide_ghost_while_composing, add='+')
        listbox.bind('<Button-1>', self._on_list_click)
        listbox.bind('<Configure>', lambda e: self._set_key_column())
        listbox.bind('<MouseWheel>', lambda e: None)
        self._trace = var.trace_add('write', lambda *a: self._refresh())
        frame.place(in_=target, relx=1.0, x=-10, y=8, anchor='ne')
        frame.lift()
        entry.focus_set()
        entry.select_range(0, 'end')
        entry.icursor('end')
        self._refresh()
        return 'break'

    def _refresh(self):
        """入力に合わせてプルダウンを絞り、予測の残りを灰色で出す。"""
        if self.entry is None or getattr(self, 'listbox', None) is None:
            return
        import command_palette
        text = self.var.get()
        try:
            self.list_rows = command_palette.rows(self.app, text)
        except Exception:
            self.list_rows = []
        lb = self.listbox
        lb.configure(state='normal')
        lb.delete('1.0', 'end')
        self._set_key_column()
        for i, row in enumerate(self.list_rows):
            lb.insert('end', ('\n' if i else '') + row['name'])
            if row.get('shortcut'):
                lb.insert('end', '\t')
                lb.insert('end', row['shortcut'], ('key',))
        lb.configure(state='disabled')
        self.list_at = -1
        self.reason.config(text='')
        self._show_ghost(text)

    def _set_key_column(self):
        """ショートカットを右の端にそろえる（欄の今の幅の右寄せのタブ）。"""
        lb = getattr(self, 'listbox', None)
        if lb is None:
            return
        try:
            width = lb.winfo_width()
            if width <= 1:
                width = int(lb.winfo_reqwidth())
            width = max(120, width - 2 * int(float(lb.cget('padx'))) - 6)
            lb.configure(tabs=(width, 'right'))
        except Exception:
            pass

    def _show_ghost(self, text=None):
        ghost = getattr(self, 'ghost', None)
        if ghost is None or self.entry is None:
            return
        import command_palette
        text = self.var.get() if text is None else text
        rest = ''
        try:
            selected = self.entry.selection_present()
        except Exception:
            selected = False
        if not selected:
            try:
                rest = command_palette.predict(self.app, text)
            except Exception:
                rest = ''
        ghost.config(text=rest)
        if not rest:
            ghost.place_forget()
            return
        try:
            x = self._entry_font.measure(text) + int(float(self.entry.cget('borderwidth'))) + 1
            if x + self._entry_font.measure(rest) > self.entry.winfo_width():
                ghost.place_forget()
                return
            ghost.place(x=x, rely=0.5, anchor='w')
        except Exception:
            ghost.place_forget()

    def _hide_ghost_while_composing(self, event=None):
        # IME が受けたキー（keycode 229）の間は、変換中の字と重ならないよう灰色を隠す（確定で入力が変わったら出し直す）
        try:
            if int(getattr(event, 'keycode', 0) or 0) == 229 and getattr(self, 'ghost', None) is not None:
                self.ghost.place_forget()
        except Exception:
            pass
        if getattr(event, 'keysym', '') not in ('Tab', 'Right', 'Down', 'Up', 'Return', 'KP_Enter', 'Escape'):
            try:
                self.app.root.after_idle(lambda: self._show_ghost() if self.entry is not None else None)
            except Exception:
                pass
        return None

    def _accept_prediction(self):
        """灰色の予測を受け入れる（Tab・末尾での →）。"""
        import command_palette
        text = self.var.get()
        rest = command_palette.predict(self.app, text)
        if not rest:
            return False
        self.var.set(text + rest)
        self.entry.icursor('end')
        self.entry.selection_clear()
        return True

    def _on_right(self, event=None):
        try:
            at_end = self.entry.index('insert') == len(self.var.get())
        except Exception:
            at_end = False
        if at_end and self._accept_prediction():
            return 'break'
        return None

    def _move_in_list(self, step):
        if not self.list_rows:
            return
        at = self.list_at + step
        at = max(0, min(len(self.list_rows) - 1, at))
        self._mark_row(at)

    def _mark_row(self, at):
        lb = self.listbox
        lb.tag_remove('row_on', '1.0', 'end')
        self.list_at = at
        if at >= 0:
            lb.tag_add('row_on', '%d.0' % (at + 1), '%d.0 lineend+1c' % (at + 1))
            lb.see('%d.0' % (at + 1))

    def _on_list_click(self, event):
        try:
            at = int(self.listbox.index('@%d,%d' % (event.x, event.y)).split('.')[0]) - 1
        except Exception:
            return 'break'
        if 0 <= at < len(self.list_rows):
            self._choose(at)
        return 'break'

    def _choose(self, at):
        """プルダウンの行を選んだ: 入力欄にコマンドを入れる（引数が要るものは後ろの半角スペースまで）。実行はしない。"""
        row = self.list_rows[at]
        self.var.set(row['insert'])
        try:
            self.entry.focus_set()
            self.entry.icursor('end')
            self.entry.selection_clear()
        except Exception:
            pass
        self._show_ghost()

    def _colors(self):
        # The running app's own module: under `py app.py` an `import app` is a second copy with the first theme's colours
        import sys
        A = sys.modules.get(type(self.app).__module__)
        if not hasattr(A, 'BG'):
            import app as A
        return {'bg': getattr(A, 'BG', '#ffffff'), 'panel': getattr(A, 'PANEL', '#f0f0f0'),
                'ink': getattr(A, 'INK', '#000000'), 'rule': getattr(A, 'RULE', '#888888'),
                'muted': getattr(A, 'MUTED', '#8a8a8a')}

    def _focus_out(self, event=None):
        # IME の窓などで一瞬焦点が外れるだけのことがあるので、少し待って見直す
        def check():
            if self.entry is None:
                return
            try:
                focus = self.app.root.focus_get()
            except Exception:
                focus = None
            inside = str(self.frame) if (self.frame is not None and _palette_on()) else str(self.entry)
            if focus is not self.entry and not str(focus or '').startswith(inside):
                self.close()
        try:
            self.app.root.after(120, check)
        except Exception:
            self.close()

    def close(self, refocus=False):
        frame, target = self.frame, self.target
        trace = getattr(self, '_trace', None)
        if trace is not None:
            try:
                self.var.trace_remove('write', trace)
            except Exception:
                pass
            self._trace = None
        self.frame = self.entry = None
        self.listbox = self.ghost = self.reason = None
        self.list_rows, self.list_at = [], -1
        if frame is not None:
            try:
                frame.destroy()
            except Exception:
                pass
        if refocus and target is not None:
            try:
                target.focus_set()
            except Exception:
                pass

    # ------------------------------------------------------------------ 実行
    def _enter(self, event=None):
        text = self.var.get() if self.entry is not None else ''
        target = self.target
        if self.entry is not None and getattr(self, 'listbox', None) is not None:
            # コマンドの窓（2026-11-29 05:09Z うにさん）: プルダウンで選んだ行は入力欄へ入れるだけ。コマンドの書き方に当たれば
            # 閉じてから実行（実行できなければ閉じずに理由）。数字・ほかの字は今まで通り（行へ・探す）
            if self.list_at >= 0 and self.list_rows:
                self._choose(self.list_at)
                return 'break'
            import command_palette
            if command_palette.parse(text) is not None and parse_line(text) is None:
                problem = command_palette.check(self.app, text)
                if problem:
                    self.reason.config(text=problem)
                    return 'break'
                self.last = _kept_input(text)
                self.close()
                if target is not None:
                    try:
                        target.focus_set()
                    except Exception:
                        pass
                ok, message = command_palette.run(self.app, text, target)
                if ok is False and message:
                    status = getattr(self.app, 'status', None)
                    try:
                        status.config(text=message)
                    except Exception:
                        pass
                return 'break'
        self.close()
        if not text.strip() or target is None:
            if target is not None:
                target.focus_set()
            return 'break'
        self.last = _kept_input(text)
        line = parse_line(text)
        if line is not None:
            self.goto_line(target, line)
        else:
            self.find(target, text)
        return 'break'

    def goto_line(self, widget, line):
        app = self.app
        last = int(widget.index('end-1c').split('.')[0])
        line = max(1, min(line, last))
        goto = getattr(app, '_goto_line', None)
        if callable(goto):
            goto(line, centered=True)
        else:
            widget.mark_set('insert', f'{line}.0')
            widget.see('insert')
        if widget is not getattr(app, 'editor', None):
            widget.mark_set('insert', f'{line}.0')
            widget.see('insert')
        widget.focus_set()
        return line

    def find(self, widget, needle):
        """見つかったら True。見つからなければ下の欄に知らせて False。"""
        before = widget.get('1.0', 'insert')
        after = widget.get('insert', 'end-1c')
        hit = find_after(before, after, needle)
        if hit is None:
            status = getattr(self.app, 'status', None)
            if status is not None:
                try:
                    shown = needle if len(needle) <= 20 else needle[:20] + '…'
                    status.config(text=NOT_FOUND.format(shown))
                except Exception:
                    pass
            widget.focus_set()
            return False
        side, offset = hit
        mark = 'correctnote_goto_hit'
        # 字数は Python の数え方。Tk 8.6.9 の +Nc は1字ずつ前へ進むので、印と相対の移動だけを使う
        # （返ってきた index を渡し直さない）
        widget.mark_set(mark, ('insert' if side == 'after' else '1.0') + f'+{offset}c')
        try:
            from text_edit import cluster_edge
            cluster_edge(lambda *a: widget.tk.call(widget._w, *a), mark, 'forward')
        except Exception:
            pass
        widget.tag_remove('sel', '1.0', 'end')
        widget.mark_set('insert', mark)
        widget.mark_unset(mark)
        widget.see('insert')
        widget.focus_set()
        return True


def install(app):
    """本体の窓に Ctrl+G を張る（本体の窓の中の部品にだけ届く）。"""
    box = GotoBox(app)
    app._goto_box = box
    for seq in ('<Control-g>', '<Control-G>'):
        app.root.bind(seq, box.open, add='+')
    if _palette_on():
        # Ctrl+Shift+P でも同じ欄（2026-11-29 05:09Z うにさん・command_palette）
        for seq in ('<Control-P>', '<Control-Shift-P>', '<Control-Shift-p>'):
            app.root.bind(seq, box.open, add='+')
    return box


def _kept_input(text):
    """次に開いた時に入力欄へ出す字。コマンドの窓では、実行したら空に戻す（2026-11-29 06:20Z うにさん「コマンドパレットの
    入力欄は、実行したら空欄に戻す」・行へ・探すも同じ）。CN_PALETTE_CLEAR=0・CN_COMMAND_PALETTE=0 で前の形（前の入力）"""
    if _palette_on() and os.environ.get('CN_PALETTE_CLEAR') != '0':
        return ''
    return text


def _palette_on():
    try:
        import command_palette
        return command_palette.enabled()
    except Exception:
        return False
