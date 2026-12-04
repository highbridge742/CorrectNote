# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""Visible explicit links; opening requires an uninterrupted user click."""
from bisect import bisect_right
from dataclasses import dataclass
import re
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Link:
    start: int
    end: int
    target: str
    kind: str


_START = re.compile(r'(?<![A-Za-z0-9_])(?:https?://|[A-Za-z]:[\\/]|\\\\)', re.I)
# file:/// の URL も1つのリンクにする（2026-12-01 14:39Z うにさん「file:///C:/ がリンクにならない」・CN_FILE_URL_LINKS）。前は中の
# 「C:/…」だけがパスのリンクになり、% の符号・# の付いた物は開けなかった。試験: tests_links_no_reinput_20261201
_START_FILE = re.compile(r'(?<![A-Za-z0-9_])(?:file:///?|https?://|[A-Za-z]:[\\/]|\\\\)', re.I)


def file_links_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_FILE_URL_LINKS') != '0'


def file_url_path(target):
    """file: の URL を開く時のローカルのパス（% の符号を戻す・# から後は外す）。"""
    from urllib.request import url2pathname
    from urllib.parse import urlsplit
    parts = urlsplit(target)
    if parts.netloc and parts.netloc.lower() != 'localhost':
        return url2pathname('//' + parts.netloc + parts.path)
    return url2pathname(parts.path)
_END = re.compile(r'''[\s<>"'。、，．！？「」『』【】〈〉《》]''')
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_URL_SPACE = re.compile(r'\s')
_QUOTES = {'"':'"', "'":"'", '「':'」', '『':'』'}
_CLOSERS = {')':'(', ']':'[', '}':'{', '）':'（'}


def find_links(text):
    """Find lexical ranges only: never inspect files or contact a server.

    A path containing spaces needs matching quotes. Relative paths and bare
    hostnames have no reliable boundary in prose and are deliberately left alone.
    """
    if not any(marker in text for marker in ('://',':\\',':/','\\\\')):return ()
    links=[]; consumed=0
    files=file_links_on()
    for match in (_START_FILE if files else _START).finditer(text):
        start=match.start()
        if start<consumed:continue
        is_url=match.group().lower().startswith(('http://','https://'))
        is_file=files and match.group().lower().startswith('file:')
        end=start
        quote=_QUOTES.get(text[start-1]) if start else None
        quoted=False
        if quote is not None:
            close=text.find(quote,match.end())
            newline=text.find('\n',match.end())
            if close>=0 and (newline<0 or close<newline):
                end=close;quoted=True
        if not quoted:
            boundary=_END.search(text,match.end())
            end=boundary.start() if boundary else len(text)
        target=text[start:end]
        if not quoted:
            target=target.rstrip('.,;:!')
            while target and target[-1] in _CLOSERS:
                close=target[-1];opening=_CLOSERS[close]
                if target.count(close)<=target.count(opening):break
                target=target[:-1].rstrip('.,;:!')
            end=start+len(target)
        # Never activate a nested drive/URL fragment inside a rejected token
        # (for example a Win32 device path such as \\?\C:\...).
        consumed=end
        if not target or _CONTROL.search(target):continue
        if is_file:
            try:
                path=file_url_path(target)
            except Exception:
                path=''
            if (not path or _URL_SPACE.search(target) or not (re.match(r'^[A-Za-z]:[\\/]',path) or path.startswith('\\\\'))):
                continue
            links.append(Link(start,end,target,'file'));consumed=end
            continue
        if is_url:
            # Parsing is syntactic only. Do not turn an incomplete scheme into
            # an active link while it is still being typed.
            try:
                parsed=urlsplit(target)
                valid=bool(parsed.hostname) and not _URL_SPACE.search(target)
            except ValueError:valid=False
            if not valid:continue
            kind='url'
        else:
            if any(c in target for c in '<>"|?*\r\n\t'):continue
            if target.startswith('\\\\'):
                parts=target[2:].split('\\')
                if len(parts)<2 or not parts[0] or not parts[1]:continue
                if parts[0] in ('.','?') or ':' in parts[0]:continue
            elif not re.match(r'^[A-Za-z]:[\\/]',target):continue
            kind='path'
        links.append(Link(start,end,target,kind));consumed=end
    return tuple(links)


# 実行できるファイル・ネットワークの共有フォルダ（UNC）のリンクだけ、開く前に確かめる（2026-11-25 09:00Z うにさん・AI分析。
# ほかのファイル・フォルダ・URL は今までどおり確かめずに開く）。CN_LINK_CONFIRM_EXEC=0 で前の形
EXEC_SUFFIXES = frozenset(('.exe', '.bat', '.cmd', '.com', '.ps1', '.psm1', '.psd1', '.vbs', '.vbe', '.js', '.jse',
                           '.wsf', '.wsh', '.msi', '.msp', '.mst', '.scr', '.lnk', '.pif', '.cpl', '.hta', '.jar',
                           '.reg', '.url', '.appref-ms', '.application', '.gadget', '.inf', '.scf', '.msc'))
CONFIRM_EXEC = '実行できるファイルを開こうとしています。開きますか？'
CONFIRM_UNC = 'ネットワークの共有フォルダの場所を開こうとしています。開きますか？'
CONFIRM_TITLE = 'リンクを開く'


def confirm_exec_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_LINK_CONFIRM_EXEC') != '0'


def needs_confirm(link):
    """確かめる理由の文（日本語の元の文）。確かめなくてよければ None。file: の URL はローカルのパスに直して同じに見る。
    エクスプローラーで選ぶだけの形（select_in_explorer_on）では、ファイルを実行しないので実行できる種類は確かめない
    （ネットワークの共有フォルダは今までどおり確かめる）。"""
    select=select_in_explorer_on()
    if link.kind=='file':
        try:
            link=Link(link.start,link.end,file_url_path(link.target),'path')
        except Exception:
            return None if select else (CONFIRM_EXEC if confirm_exec_on() else None)
    if link.kind!='path' or not confirm_exec_on():return None
    target=link.target.strip().strip('"').rstrip('\\/ .')
    if target.startswith(('\\\\','//')):return CONFIRM_UNC
    if select:return None
    import ntpath
    name=ntpath.basename(target.replace('/','\\')).lower()
    if any(name.endswith(suffix) for suffix in EXEC_SUFFIXES):return CONFIRM_EXEC
    return None


# ファイルのパスのリンクは、実行も関連付けのアプリでの表示もせず、エクスプローラーでそのファイルを選んだ状態で見せる
# （2026-12-04 15:48Z うにさん「ファイルパスをクリックした場合は、エクスプローラを開いて、そのファイルが選択された状態にします。
# 実行したり開いたりしません」）。フォルダはそのフォルダを開く。無いファイルは親のフォルダ、親も無ければ開かない。
# http(s) は今までどおりブラウザー。CN_LINK_SELECT_IN_EXPLORER=0 で前の形・試験 tests_link_select_in_explorer_20261204
def select_in_explorer_on(environ=None):
    import os
    environ = os.environ if environ is None else environ
    return environ.get('CN_LINK_SELECT_IN_EXPLORER') != '0'


class LinkTargetMissing(OSError):
    pass


def _explorer():
    import os
    return os.path.join(os.environ.get('SystemRoot') or os.environ.get('windir') or 'C:\\Windows', 'explorer.exe')


def _folder_arg(path):
    """エクスプローラーに渡すフォルダ（末尾の \\ は外して引用符で囲む・ドライブの根は C:\\ のまま引用符なし）。"""
    import re
    trimmed=path.rstrip('\\')
    if re.match(r'^[A-Za-z]:$',trimmed):return trimmed+'\\'
    return '"%s"'%trimmed


def _same_stem(folder, name):
    """拡張子を抜いたパスのファイル: folder の中で、拡張子を除いた名前が name と同じファイル（大文字小文字は区別しない）。
    1つならそれ、複数なら更新日時が最新の1つ。無ければ None。探すのは folder の中だけ（開かない・実行しない）。
    2026-12-04 16:00Z うにさん「更新日時が最新の1つは可能か」・CN_LINK_SELECT_STEM_MATCH=0 で前の形（親のフォルダを開くだけ）"""
    import os
    if os.environ.get('CN_LINK_SELECT_STEM_MATCH')=='0' or not name:return None
    want=name.casefold();best=None
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                try:
                    stem,ext=os.path.splitext(entry.name)
                    if not ext or stem.casefold()!=want or not entry.is_file():continue
                    mtime=entry.stat().st_mtime
                except OSError:
                    continue
                if best is None or mtime>best[0]:best=(mtime,entry.path)
    except OSError:
        return None
    return None if best is None else os.path.normpath(best[1])


def show_in_explorer(path, popen=None):
    """path をエクスプローラーで見せる。フォルダは開く、ファイルは /select で選ぶ、無ければ親のフォルダを開く。
    引数は1つの文字列で渡す（shell=False）。並びで渡すと subprocess が /select,"…" の引用符を \\" に書き換え、空白・カンマの
    あるパスが選ばれない。何をしたか（'folder'・'select'・'stem'・'parent'）を返す。どこも無ければ LinkTargetMissing。"""
    import os
    import subprocess
    popen=popen or subprocess.Popen
    path=os.path.normpath(path.strip().strip('"'))
    explorer='"%s"'%_explorer()
    if os.path.isdir(path):
        popen('%s %s'%(explorer,_folder_arg(path)),shell=False)
        return 'folder'
    if os.path.exists(path):
        popen('%s /select,"%s"'%(explorer,path.rstrip('\\')),shell=False)
        return 'select'
    parent=os.path.dirname(path.rstrip('\\'))
    if parent and parent!=path and os.path.isdir(parent):
        found=_same_stem(parent,os.path.basename(path.rstrip('\\')))
        if found is not None:
            popen('%s /select,"%s"'%(explorer,found),shell=False)
            return 'stem'
        popen('%s %s'%(explorer,_folder_arg(parent)),shell=False)
        return 'parent'
    raise LinkTargetMissing('ファイルもフォルダもありません: '+path)


def _ask(question, target, parent=None):
    """はい／いいえ（既定は「いいえ」）。画面の言語に合わせる（ui_lang）。"""
    from tkinter import messagebox
    try:
        import ui_lang
        tr=ui_lang.tr
    except Exception:
        tr=lambda text:text
    options=dict(icon='warning',default='no')
    if parent is not None:options['parent']=parent
    return messagebox.askyesno(tr(CONFIRM_TITLE),tr(question)+'\n\n'+target,**options)


def open_link(link, ask=None, parent=None):
    """This is called only by a completed left-click, never by detection."""
    if link.kind=='url':
        import webbrowser
        if not webbrowser.open(link.target):raise OSError('ブラウザーを開けませんでした')
    elif select_in_explorer_on():
        # パス・file:///: 実行も関連付けでの表示もせず、エクスプローラーで選ぶ（# の付いた .html もブラウザーへ渡さない）
        question=needs_confirm(link)
        if question is not None and not (ask or _ask)(question,link.target,parent):
            return False
        show_in_explorer(file_url_path(link.target) if link.kind=='file' else link.target)
    elif link.kind=='file':
        # ファイルのリンクと同じに確かめてから開く。# の付いた物（ページの中の見出しへ）は、その印ごと既定のブラウザーで
        import os
        question=needs_confirm(link)
        if question is not None and not (ask or _ask)(question,link.target,parent):
            return False
        # ブラウザーへ渡すのは # の付いた .html/.htm だけ。ほかは # を外したパスとして開く（2026-12-01 15:09Z うにさん
        # 「ファイルパスなのにブラウザが開いていた」・CN_FILE_URL_BROWSER_HTML_ONLY=0 で前の形＝# があればブラウザー）
        if '#' in link.target and (os.environ.get('CN_FILE_URL_BROWSER_HTML_ONLY') == '0'
                                   or file_url_path(link.target).lower().endswith(('.html', '.htm'))):
            import webbrowser
            if not webbrowser.open(link.target):raise OSError('ブラウザーを開けませんでした')
        else:
            os.startfile(file_url_path(link.target))
    else:
        import os
        question=needs_confirm(link)
        if question is not None and not (ask or _ask)(question,link.target,parent):
            return False
        os.startfile(link.target)
    return True


def at(line, col):
    """行 line の col 字目がリンク（URL・パス・file: の URL・www. で始まる並び）の中なら True（字だけで見る・本体ですぐ）。
    再変換の候補を出さない所の見分け（2026-12-01 うにさん・app._on_link_text・auto_candidates._word_like）。"""
    if not line:
        return False
    for link in find_links(line):
        if link.start <= col < link.end:
            return True
    for m in re.finditer(r'(?<![A-Za-z0-9_])(?:www\.|file:/)[^\s　]+', line, re.I):
        if m.start() <= col < m.end():
            return True
    return False


_LINK_YVIEW = __import__('os').environ.get('CN_LINK_YVIEW') == '1'


class TextLinks:
    TAG='explicit_link'
    UNWRAPPED_TAG='literal_no_wrap'
    ELIDED_TAG='literal_hidden_tail'

    def __init__(self,widget,*,blocked=lambda:False,scope=lambda:None,
                 opener=open_link,on_error=lambda error:None,dark=False,links=True):
        from analysis_work import observe_text
        self.widget=widget;self.blocked=blocked;self.scope=scope
        self.opener=opener;self.on_error=on_error;self._links_enabled=links
        # Windows Tk Mod1 is NumLock, not Alt (tkWinPointer.c).
        # Keep lock keys transparent; preserve X11 Alt/AltGr selection gestures.
        windows=widget.tk.call('tk','windowingsystem')=='win32'
        self._modifier_mask=0x1|0x4|0x600|(0x20000 if windows else (0x8|0x80|0x20000))
        self._rows={};self._pressed=None;self._pending=None;self._generation=0
        self._dirty_rows=None;self._line_count=None
        self._pending_lines=None;self._row_text={}
        self._unwrapped_rows={};self._clip_signature=None
        self._destroyed=False
        widget._correctnote_literal_display=self
        # Reuse the existing widget observer; leave document/cursor callbacks
        # intact. Display-only projection changes must invalidate links too.
        observe_text(widget)
        widget._correctnote_observers.setdefault('changed',[]).append(self.changed)
        if links:widget._correctnote_observers.setdefault('viewed',[]).append(self.view_changed)
        self._bindtag='CorrectNoteLinks_'+str(id(self))
        widget.bindtags((self._bindtag,)+widget.bindtags())
        self._bindings={}
        # Class bindings are owned by root in current Tkinter. Use the same
        # owner for registration and deletion on older versions as well.
        self._binding_owner=widget._root()
        for event,handler in (
                ('<ButtonPress-1>',self.press),('<ButtonRelease-1>',self.release),
                ('<B1-Motion>',self.motion),('<Double-Button-1>',self.cancel),
                ('<ButtonPress-2>',self.cancel),('<ButtonPress-3>',self.cancel),
                ('<KeyPress>',self.cancel),('<FocusOut>',self.cancel),
                ('<MouseWheel>',self.cancel),('<Button-4>',self.cancel),
                ('<Button-5>',self.cancel),('<Configure>',self._display_configured),
                ('<Destroy>',self.destroy)):
            if not links and event not in ('<Configure>','<Destroy>'):continue
            self._bindings[event]=self._binding_owner.bind_class(self._bindtag,event,handler)
        widget.tag_configure(self.UNWRAPPED_TAG,wrap='none')
        widget.tag_configure(self.ELIDED_TAG,elide=True)
        self.set_dark(dark);self.changed()

    def set_dark(self,dark):
        if self._links_enabled:
            self.widget.tag_configure(self.TAG,foreground='#78b9ff' if dark else '#065dcc')
        self.widget.tag_raise('sel')

    def cancel(self,event=None):
        self._pressed=None

    def _view_y(self):
        """Where the view is: the row at the top and how far it is moved up. yview()'s fractions also change while Tk is
        still measuring the rows' heights (nothing moved), and a click on a link was dropped as if scrolled (2026-11-08:
        the other pane's view was set again to the same row when the memo pane redrew). CN_LINK_YVIEW=1: as before"""
        w=self.widget
        if _LINK_YVIEW:return w.yview()
        try:
            top=w.index('@0,0');info=w.dlineinfo(top)
            return (top,info[1] if info else None)
        except Exception:
            return w.yview()

    def view_changed(self):
        if self._pressed and (self._pressed[3]!=self._view_y() or self._pressed[4]!=self.widget.xview()):
            self.cancel()

    def changed(self,args=None):
        if self._destroyed:return
        self._generation+=1;self.cancel()
        widget=self.widget;row=None
        count=int(widget.index('end-1c').split('.')[0])
        # With an unchanged line count, insert or a single delete cannot cross
        # a newline. A replace is equally local only when its new text has no
        # newline. Multi-range deletes, Undo and display rebuilds use full scan.
        if args and count==self._line_count and (
                args[0]=='insert' or (args[0]=='delete' and len(args)<=3)
                or (args[0]=='replace' and not any('\n' in value for value in args[3::2]))):
            from tkinter import TclError
            try:row=min(count,int(widget.index(args[1]).split('.')[0]))
            except TclError:
                # sel.first/last may cease to exist after a successful delete.
                # Do not turn that completed edit into an observer error.
                row=None
        old_count=self._line_count
        self._line_count=count
        if row is None and args and old_count is not None and count!=old_count and self._follow_rows(args,count,old_count):
            if not self._links_enabled:
                self._pending_lines=None;self._row_text={};self._dirty_rows=set()
                return
            if self._pending is None:self._pending=self.widget.after_idle(self.refresh)
            return
        if row is None:
            self._dirty_rows=None;self._rows={};self._row_text={}
            self._pending_lines=widget.get('1.0','end-1c').split('\n')
            if self._links_enabled:widget.tag_remove(self.TAG,'1.0','end')
            self._sync_unwrapped(enumerate(self._pending_lines,1))
        else:
            self._rows.pop(row,None)
            text=widget.get(f'{row}.0',f'{row}.end')
            if self._pending_lines is not None:self._pending_lines[row-1]=text
            else:self._row_text[row]=text
            if self._links_enabled:widget.tag_remove(self.TAG,f'{row}.0',f'{row}.end')
            self._sync_unwrapped(((row,text),),row)
            if self._dirty_rows is not None:self._dirty_rows.add(row)
        if not self._links_enabled:
            self._pending_lines=None;self._row_text={};self._dirty_rows=set()
            return
        if self._pending is None:self._pending=self.widget.after_idle(self.refresh)

    def _follow_rows(self,args,count,old_count):
        """An edit that added or removed rows (Enter, a pasted block): only its rows are looked at again.

        The link and display tags move with the text in Tk; the rows kept here move by the edit's row change
        (analysis_work's _correctnote_last_edit: the first row, the change of the row count, the last row it took
        text from). An Enter in a 1,500-row pane went over every row each time, twice (2026-11-07, うにさん
        「エンターを押しっぱなしにして連続で改行を入れる動作が重いです」). False: the whole text is gone over."""
        if args[0] not in ('insert','delete','replace') or self._pending_lines is not None or self._dirty_rows is None:
            return False
        span=getattr(self.widget,'_correctnote_last_edit',None)
        try:
            first,delta,last=int(span[0]),int(span[1]),int(span[2])
        except (TypeError,ValueError,IndexError):
            return False
        if first<1 or last<first or old_count+delta!=count:
            return False
        new_last=max(first,last+delta)
        if new_last>count:return False
        def moved(r):
            if r<first:return r
            if r<=last:return None
            return r+delta
        for name in ('_rows','_row_text','_unwrapped_rows'):
            old=getattr(self,name);new={}
            for r,value in old.items():
                target=moved(r)
                if target is not None:new[target]=value
            setattr(self,name,new)
        self._dirty_rows={target for target in map(moved,self._dirty_rows) if target is not None}
        widget=self.widget
        rows=range(first,new_last+1)
        import os
        if os.environ.get('CN_LINK_FOLLOW_ONE_GET')!='0':
            # The rows' text in one read (2026-11-26: a tab switch rebuilds the whole correction pane, and 20,000 rows
            # meant 20,000 gets, 0.3 s). The same texts as one get per row. CN_LINK_FOLLOW_ONE_GET=0: as before
            texts=list(zip(rows,widget.get(f'{first}.0',f'{new_last}.end').split('\n')))
        else:
            texts=[(r,widget.get(f'{r}.0',f'{r}.end')) for r in rows]
        if self._links_enabled:widget.tag_remove(self.TAG,f'{first}.0',f'{new_last}.end')
        widget.tag_remove(self.UNWRAPPED_TAG,f'{first}.0',f'{new_last}.end')
        widget.tag_remove(self.ELIDED_TAG,f'{first}.0',f'{new_last}.end')
        from literal_lines import unwrapped_only
        ranges=[]
        for r,text in texts:
            self._rows.pop(r,None)
            self._row_text[r]=text
            self._dirty_rows.add(r)
            if unwrapped_only(text):
                self._unwrapped_rows[r]=text
                ranges.extend((f'{r}.0',f'{r}.end'))
        if ranges:widget.tag_add(self.UNWRAPPED_TAG,*ranges)
        for r,_text in texts:
            if r in self._unwrapped_rows:self._refresh_clipping(r)
        return True

    def _remove_all(self,tag):
        # These tags change how rows are laid out, and Tk counts every row in a range it is told to take such a tag
        # from, present or not: an Enter in a 3,700-row pane cost about 2 seconds of the main process (2026-11-05).
        widget=self.widget
        ranges=widget.tag_ranges(tag)
        for first,last in zip(ranges[::2],ranges[1::2]):
            widget.tag_remove(tag,first,last)

    def _sync_unwrapped(self,lines,row=None):
        # Tk undo/redo can issue see before idle callbacks. Apply presentation
        # tags in the completed edit notification, including nested replay.
        # Keep the shared predicate local to avoid literal_lines/find_links'
        # import cycle. No payload decoding or extra widget listener is needed.
        from literal_lines import unwrapped_only
        widget=self.widget
        if row is None:self._remove_all(self.UNWRAPPED_TAG)
        else:widget.tag_remove(self.UNWRAPPED_TAG,f'{row}.0',f'{row}.end')
        if row is None:self._unwrapped_rows={}
        else:self._unwrapped_rows.pop(row,None)
        ranges=[]
        for line,text in lines:
            if unwrapped_only(text):
                self._unwrapped_rows[line]=text
                ranges.extend((f'{line}.0',f'{line}.end'))
        if ranges:widget.tag_add(self.UNWRAPPED_TAG,*ranges)
        self._refresh_clipping(row)

    def _display_metrics(self):
        widget=self.widget;font=widget.cget('font')
        measure=lambda value:int(widget.tk.call('font','measure',font,'-displayof',widget._w,value))
        unit=max(1,measure('0'))
        inset=2*sum(widget.winfo_pixels(str(widget.cget(option)))
                    for option in ('padx','borderwidth','highlightthickness'))
        # Cap native drawing even at unusually wide windows.
        budget=min(8192,max(1,widget.winfo_width()-inset)+min(128,2*unit))
        tabs=tuple(map(str,widget.tk.splitlist(widget.cget('tabs'))))
        signature=(budget,str(font),tuple(widget.tk.call('font','actual',font)),tabs,
                   str(widget.cget('tabstyle')))
        return signature,measure,unit

    def _visible_prefix(self,text,budget,measure,unit,tabs):
        # This secondary work cap never replaces the measured pixel limit.
        limit=min(len(text),4096);cursor=0;x=0.;positions=[];left_tabs=True
        for item in tabs:
            if item in ('left','right','center','numeric'):
                left_tabs=left_tabs and item=='left'
            else:
                try:positions.append(float(self.widget.winfo_fpixels(item)))
                except (ValueError,TypeError):left_tabs=False
        step=positions[-1]-(positions[-2] if len(positions)>1 else 0) if positions else 8*unit
        step=max(1.,step);chunk=max(1,min(32,int(budget//unit)))
        while cursor<limit:
            if text[cursor]=='\t':
                # Non-left alignment depends on a distant cell end: stop here.
                if not left_tabs:break
                target=next((stop for stop in positions if stop>x),None)
                if target is None:
                    last=positions[-1] if positions else 0.
                    target=last+(int((x-last)//step)+1)*step
                if target>budget:break
                x=target;cursor+=1;continue
            base=cursor;end=text.find('\t',cursor,limit)
            if end<0:end=limit
            while cursor<end:
                stop=min(end,cursor+chunk)
                if x+measure(text[base:stop])>budget:
                    low,high=cursor,stop-1
                    while low<high:
                        middle=(low+high+1)//2
                        if x+measure(text[base:middle])<=budget:low=middle
                        else:high=middle-1
                    return low
                cursor=stop
            x+=measure(text[base:cursor])
        return cursor

    def _refresh_clipping(self,row=None):
        widget=self.widget
        if row is None:self._remove_all(self.ELIDED_TAG)
        else:widget.tag_remove(self.ELIDED_TAG,f'{row}.0',f'{row}.end')
        if not self._unwrapped_rows:return
        signature,measure,unit=self._display_metrics()
        if signature!=self._clip_signature:
            row=None;self._remove_all(self.ELIDED_TAG)
        self._clip_signature=signature
        rows=self._unwrapped_rows.items() if row is None else ((row,self._unwrapped_rows[row]),) if row in self._unwrapped_rows else ()
        ranges=[]
        for line,text in rows:
            end=self._visible_prefix(text,signature[0],measure,unit,signature[3])
            if end<len(text):ranges.extend((f'{line}.0+{end}c',f'{line}.end'))
        if ranges:widget.tag_add(self.ELIDED_TAG,*ranges)
        widget.tag_raise(self.ELIDED_TAG)

    def refresh_display(self):
        # Public hook for same-size font/tab changes, with document untouched.
        if not self._destroyed:self._refresh_clipping()

    def _display_configured(self,event):
        if event.widget!=self.widget or self._destroyed or not self._unwrapped_rows:return
        signature,_,_=self._display_metrics()
        if signature!=self._clip_signature:self.refresh_display()

    def refresh(self):
        self._pending=None
        if self._destroyed:return
        widget=self.widget;dirty=self._dirty_rows;self._dirty_rows=set()
        pending=self._pending_lines;row_text=self._row_text
        self._pending_lines=None;self._row_text={}
        if dirty is not None:
            ranges=[]
            for row in sorted(dirty):
                if row in self._unwrapped_rows:continue
                links=find_links(row_text[row])
                if links:self._rows[row]=[(link.start,link.end,link) for link in links]
                for link in links:
                    ranges.extend((f'{row}.0+{link.start}c',f'{row}.0+{link.end}c'))
            if ranges:widget.tag_add(self.TAG,*ranges)
            return
        # Empty excluded rows preserve following links' logical coordinates.
        text='\n'.join('' if row in self._unwrapped_rows else line
                       for row,line in enumerate(pending,1))
        links=find_links(text)
        starts=[0]+[match.end() for match in re.finditer('\n',text)] if links else []
        rows={};ranges=[]
        for link in links:
            line=bisect_right(starts,link.start)
            a=link.start-starts[line-1];z=link.end-starts[line-1]
            rows.setdefault(line,[]).append((a,z,Link(a,z,link.target,link.kind)))
            ranges.extend((f'{line}.0+{a}c',f'{line}.0+{z}c'))
        if ranges:widget.tag_add(self.TAG,*ranges)
        self._rows=rows

    def _hit(self,event):
        widget=self.widget
        line,column=map(int,widget.index(f'@{event.x},{event.y}').split('.'))
        # Tk 8.6 reports UTF-16 columns; +Nc indices use Unicode characters.
        if int(widget.tk.call('string','length','\U0001f600'))!=1 and column:
            text=widget.get(f'{line}.0',f'{line}.end')
            prefix=text[:column].encode('utf-16-le','surrogatepass')[:column*2]
            column=len(prefix.decode('utf-16-le','surrogatepass'))
        box=widget.bbox(f'{line}.0+{column}c')
        if not box or not (box[0]<=event.x<box[0]+box[2] and box[1]<=event.y<box[1]+box[3]):
            return None
        return next((link for a,z,link in self._rows.get(line,()) if a<=column<z),None)

    def _modified(self,event):
        # Shift/Ctrl/Alt and another held mouse button belong to selection or
        # scrolling. CapsLock/NumLock do not change a normal click.
        return bool(getattr(event,'state',0)&self._modifier_mask)

    def press(self,event):
        self.cancel()
        if self.blocked() or self._modified(event):return
        link=self._hit(event)
        if link is not None:
            self._pressed=(link,self._generation,self.scope(),self._view_y(),
                           self.widget.xview(),event.x,event.y)

    def motion(self,event):
        # Do not consume motion: the ordinary Tk selection drag must run.
        if self._pressed and max(abs(event.x-self._pressed[-2]),abs(event.y-self._pressed[-1]))>3:self.cancel()

    def release(self,event):
        pressed=self._pressed;self.cancel()
        if pressed is None or self.blocked() or self._modified(event):return
        link,generation,scope,yview,xview,x,y=pressed
        if (generation!=self._generation or scope!=self.scope()
                or yview!=self._view_y() or xview!=self.widget.xview()
                or abs(x-event.x)>3 or abs(y-event.y)>3
                or link!=self._hit(event) or self.widget.tag_ranges('sel')):
            return
        self.widget.tk.call('tk::CancelRepeat')
        try:self.opener(link)
        except (OSError,ValueError) as error:self.on_error(error)
        return 'break'

    def destroy(self,event):
        if event.widget!=self.widget or self._destroyed:return
        self._destroyed=True;self.cancel();self._rows={}
        self._pending_lines=None;self._row_text={};self._unwrapped_rows={}
        if getattr(self.widget,'_correctnote_literal_display',None) is self:
            del self.widget._correctnote_literal_display
        if self._pending is not None:self.widget.after_cancel(self._pending)
        self._pending=None
        changed=self.widget._correctnote_observers.get('changed',[])
        if self.changed in changed:changed.remove(self.changed)
        viewed=self.widget._correctnote_observers.get('viewed',[])
        if self.view_changed in viewed:viewed.remove(self.view_changed)
        for event,command in self._bindings.items():
            self._binding_owner.unbind_class(self._bindtag,event)
            self._binding_owner.deletecommand(command)


def install(app):
    import analysis_work_app as work
    for widget,attribute in ((app.editor,'_text_links'),(app.result_view,'_result_text_links')):
        setattr(app,attribute,TextLinks(widget,
            blocked=lambda:bool(getattr(app,'_pick_mode',None)),
            scope=lambda:work.token(app),dark=app.settings.get('dark_mode'),
            on_error=lambda error:app.status.configure(text='リンクを開けませんでした: '+str(error))))
