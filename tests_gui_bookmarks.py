# -*- coding: utf-8 -*-
"""Bookmarks stay current when saving or changing tabs during analysis preparation."""
from pathlib import Path
import json,os,shutil,subprocess,sys,tempfile,time,traceback,unittest

def child():
    import tkinter as tk
    from unittest.mock import Mock,patch
    import app,analysis_worker,analysis_work_app as work
    from session import new_tab
    assert (Path.cwd()/'.ui-test-isolated').exists()
    text='先頭の文です。\n'+'\n'.join('同じ内容の行です。' for _ in range(18))+'\n末尾の文です。'
    Path('settings.json').write_text(json.dumps(dict(layout='split',input_method='kana',input_method_auto=False)),encoding='utf-8')
    Path('session.json').write_text(json.dumps(dict(version=1,active=0,tabs=[new_tab(text=text,bookmarks=[3,8,15]),new_tab(text='別のタブです。',bookmarks=[1])]),ensure_ascii=False),encoding='utf-8')
    root=tk.Tk();root.withdraw();a=None;errors=[];hold=[False]
    root.report_callback_exception=lambda *exc:errors.append(''.join(traceback.format_exception(*exc)))
    original=analysis_worker.Worker.poll
    def poll(worker,identifier):
        pending=getattr(a,'_async_request',None)
        if hold[0] and pending and pending[0][0]=='prepare':return None
        return original(worker,identifier)
    def until(predicate,seconds=100):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            root.update();assert not errors,errors
            if predicate():return
            time.sleep(.005)
        raise AssertionError((a.status.cget('text'),getattr(a,'_async_request',None)))
    def done():
        return (not a._foreground_analysis_pending() and a._analyze_text==a.editor_source_text()
            and a._analyze_work==work.token(a) and a._analyze_dependencies==analysis_worker.state_key(a))
    with patch.object(app,'GlobalHotkeys',return_value=Mock()),patch.object(app.CorrectNoteApp,'_learn_now',lambda *args:None),patch.object(analysis_worker.Worker,'poll',poll):
        try:
            a=app.CorrectNoteApp(root);until(done)
            # A CI desktop may cap geometry below the requested toolbar width.
            # Allocate the fixture's real width before asserting full labels.
            maximum=root.maxsize();root.maxsize(max(maximum[0],2000),max(maximum[1],1600))
            # Wide enough for full labels (stage 0) on any desktop font: the toolbar needs about 1450 here and 1591 on
            # the CI runner (2026-10-27). This test is about bookmarks while saving and switching, not the stages.
            root.attributes('-alpha',0);root.geometry('1800x720+10000+10000');root.deiconify();root.update()
            until(lambda:root.winfo_width()>=1800 and a._toolbar_fit_job is None)
            assert a._toolbar_label_stage==0,(root.geometry(),a._toolbar_label_stage)
            original_text=a.editor_source_text()
            toolbar=a.first_line_btn.master
            labels=[w.cget('text') for w in toolbar.pack_slaves() if w.winfo_class()=='Button']
            assert labels[:4]==['1行目','最終行','▲ 前のブックマーク','▼ 次のブックマーク'],labels
            def glyph_center(w,row):
                info=w.dlineinfo(f'{row}.0');assert info,(row,w.yview())
                ascent=int(w.tk.call('font','metrics',w.cget('font'),'-ascent'))
                height=int(w.tk.call('font','metrics',w.cget('font'),'-linespace'))
                return w.winfo_rooty()+info[1]+info[4]-ascent+height/2
            # 飛び先の置き方。1行目付近へ飛ぶ時は 2026-12-01 13:53Z うにさん「前のブックマークを押して1行目付近にスクロールすると、
            # タイトルと目次が表示されない」で決まりが変わった（R-20261201-09・CN_NAV_TOP_HEADER）: 見出しがあり、一番上に戻しても
            # 飛び先が窓の中央より上に見える行なら、中央へ寄せずに一番上へ戻す。それ以外（下の行・見出しが無い・=0）は今までどおり
            # 窓の中央。1行目は見出しの下で中央より上なので、見出しがあれば必ず一番上の形（2026-12-05・GitHub の検査で古い期待が落ちた）
            # 2026-12-05 うにさん「窓に収まれば上」（CN_NAV_TOP_FITS）: 一番上に置いて窓の中に見える行なら一番上（=0 は中央より上）
            def at_destination(w,row):
                middle=root.winfo_rooty()+root.winfo_height()/2
                limit=middle if os.environ.get('CN_NAV_TOP_FITS')=='0' else w.winfo_rooty()+w.winfo_height()
                header=a._title_toc is not None and os.environ.get('CN_NAV_TOP_HEADER')!='0'
                top=header and w.yview()[0]==0.0 and glyph_center(w,row)<limit
                if row==1 and header:
                    assert top,(row,w.yview(),glyph_center(w,row),middle)
                if not top:
                    assert abs(glyph_center(w,row)-middle)<=2,(root.winfo_height(),row,glyph_center(w,row),middle)
            for window_height in (720,1400):
                root.geometry(f'1400x{window_height}+10000+10000');root.update()
                for target in (1,3,15,20):
                    a._goto_line(target);root.update()
                    for w in (a.editor,a.result_view):at_destination(w,target)
                    assert a.editor.index('insert')==f'{target}.0'
                    assert a.editor_source_text()==original_text
                a.last_line_btn.invoke();root.update()
                assert a.editor.index('insert')=='21.0'
                at_destination(a.editor,21)
                a.first_line_btn.invoke();root.update()
                assert a.editor.index('insert')=='1.0'
                assert not a.editor.tag_ranges('navigation_head')
                assert not a.editor.tag_ranges('navigation_tail')
                assert a.editor_source_text()==original_text
            root.geometry('1400x720+10000+10000');root.update()
            # Toolbar and right-pane shortcuts share the central destination.
            a.bookmark_next_btn.invoke();root.update()
            assert a.editor.index('insert')=='3.0'
            at_destination(a.editor,3)
            a.result_view.mark_set('insert','3.0')
            a._goto_bookmark(True,widget=a.result_view);root.update()
            assert a.result_view.index('insert')=='8.0'
            at_destination(a.result_view,8)
            a._set_layout_unified();until(done);root.update()
            a.last_line_btn.invoke();root.update()
            assert a.editor.index('insert')=='21.0'
            at_destination(a.editor,21)
            a._set_layout_split();until(done);root.update()
            a.first_line_btn.invoke();root.update()
            a.result_view.mark_set('insert','1.0')
            print('CENTERED_NAVIGATION_OK',flush=True)
            # Centering is a one-time destination. Manual scrolling must
            # return the real first row to the top without a tab switch.
            for unified in (False,True):
                (a._set_layout_unified if unified else a._set_layout_split)()
                until(done);root.update()
                # From another row: the button pressed again right away goes back to where it came from (2026-11-04)
                a.editor.mark_set('insert','2.0')
                a.first_line_btn.invoke();root.update()
                normal=a.editor.dlineinfo('1.0');normal_baseline=normal[1]+normal[4]
                for scroll in (lambda:a._on_scrollbar('moveto',0),lambda:a._on_wheel_units(-100)):
                    a._goto_line(3);root.update()
                    scroll();root.update()
                    assert not a.editor.tag_ranges('navigation_head'), (unified,a.editor.yview())
                    assert not a.editor.tag_ranges('navigation_tail')
                    assert a.editor.index('@0,0')=='1.0'
                    info=a.editor.dlineinfo('1.0');assert info
                    assert abs(info[1]+info[4]-normal_baseline)<=1,(unified,info,normal_baseline)
                    assert a.editor_source_text()==original_text
            a._set_layout_split();until(done);root.update()
            a.first_line_btn.invoke();root.update()
            a.result_view.mark_set('insert','1.0')
            print('MANUAL_SCROLL_AFTER_BOOKMARK_OK',flush=True)
            # Right-pane navigation follows the same surviving row while
            # analysis preparation is held. An old visual cursor must not
            # make Previous revisit the bookmark we are already on.
            a._goto_bookmark(True,widget=a.result_view)
            assert a.result_view.index('insert')=='3.0'
            hold[0]=True;a.editor.delete('1.0','2.0');a._on_change()
            a._goto_bookmark(False,widget=a.result_view)
            assert a.bookmarks=={2,7,14},a.bookmarks
            assert a.editor.index('insert')=='14.0',a.editor.index('insert')
            assert a.result_view.index('insert')=='14.0',a.result_view.index('insert')
            # Restore the synthetic first row before the existing lifecycle.
            a.editor.insert('1.0','先頭の文です。\n');a._on_change();a._render_corrected()
            assert a.bookmarks=={3,8,15},a.bookmarks
            assert a.result_view.index('insert')=='15.0',a.result_view.index('insert')
            hold[0]=True;a.editor.insert('1.0','追記した行です。\n');a._on_change()
            assert a.bookmarks=={4,9,16},a.bookmarks
            until(lambda:getattr(a,'_async_context_scope',None) is not None)
            a.editor.delete('2.0','3.0');a.editor.insert('11.0','さらに一行です。\n');a._on_change()
            assert a.bookmarks=={3,8,16},a.bookmarks
            a._capture_session();assert a.session.current()['bookmarks']==[3,8,16]
            a._switch_tab(1);assert a.bookmarks=={1},a.bookmarks
            hold[0]=False;until(done)
            a._switch_tab(0);until(done)
            assert a.bookmarks=={3,8,16},a.bookmarks
            assert a.editor_gutter.bookmarks is a.bookmarks
            assert a.result_gutter.bookmarks is a.bookmarks
            a._capture_session();assert a.session.current()['bookmarks']==[3,8,16]
            print('BOOKMARK_LIFECYCLE_OK',flush=True)
        finally:
            if a is not None:a._on_close()
            else:root.destroy()

class BookmarkLifecycleGuiTests(unittest.TestCase):
    def test_save_and_switch_while_prepare_is_pending(self):
        from bundle_manifest import NAMES
        source=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-bookmarks-') as folder:
            dest=Path(folder)
            for p in source.iterdir():
                if p.is_file() and (p.suffix=='.py' or p.name in NAMES):shutil.copy2(p,dest/p.name)
            (dest/'.ui-test-isolated').touch()
            run=subprocess.run([sys.executable,'-X','utf8',str(dest/Path(__file__).name),'--child'],cwd=dest,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',timeout=240)
            print(run.stdout,flush=True);self.assertEqual(run.returncode,0,run.stdout)

if __name__=='__main__':
    child() if '--child' in sys.argv else unittest.main()
