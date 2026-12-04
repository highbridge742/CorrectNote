# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
編集中の内容の自動保存と、次回起動時の復元。

Windows 11 のメモ帳と同じ使い勝手を目指す:

  - 書いた内容は自動的に控えられる
  - 保存せずに閉じても、次に開くと続きがある
  - ファイルとして保存済みなら、そのファイルとの結び付きも覚える

「保存」（ファイルへの書き出し）とは別物であることに注意。
こちらはユーザーが意識しない裏方の控えで、
アプリのフォルダに session.json として置かれる。

保存形式は最初から **タブの配列** にしてある。
今は1つしか使っていないが、あとでタブ機能を入れるときに
形式を変えずに済ませるため（形式が変わると、
それまでの控えが読めなくなって書きかけが消えてしまう）。

    {
      "version": 1,
      "active": 0,                  # 選択中のタブの位置
      "tabs": [
        {
          "text": "書きかけの内容",
          "path": "C:/.../memo.txt",   # 保存先。未保存なら null
          "saved": false,              # 保存済みの内容と一致しているか
          "cursor": "3.5",             # カーソル位置
          "scroll": 0.0                # スクロール位置
        }
      ]
    }
"""

import json
import os
import file_format as file_formats

SESSION_VERSION = 1


TEXT_STYLE_KEYS = ('bold', 'italic', 'underline', 'overstrike')


def clean_text_styles(value):
    """書式の控え {書式: [[行, 桁, 行, 桁], ...]}。壊れた値は捨てる。"""
    result = {}
    if not isinstance(value, dict):
        return result
    for key in TEXT_STYLE_KEYS:
        ranges = []
        items = value.get(key)
        for item in items if isinstance(items, (list, tuple)) else ():
            if (isinstance(item, (list, tuple)) and len(item) == 4
                    and all(type(n) is int and n >= 0 for n in item)
                    and item[0] >= 1 and item[2] >= 1
                    and (item[0], item[1]) < (item[2], item[3])):
                ranges.append([item[0], item[1], item[2], item[3]])
        if ranges:
            result[key] = ranges[:10000]
    return result


def clean_ruler_rows(rows):
    if not isinstance(rows,(list,tuple,set,frozenset)):return []
    return sorted({row for row in rows if type(row) is int and row>=1})


def new_tab(text='', path=None, saved=True, cursor='1.0', scroll=0.0,
            title=None, bookmarks=None, top=None, file_format=None, calculations=None,ruler_rows=None,
            text_styles=None, backup_id=None, doc_title=None):
    """タブ1つぶんの控えを作る。

    top: 画面のいちばん上に見えていた**行番号**（1始まり）。
        scroll（割合）は折り返しや解析後の描き直しで意味がずれる
        ので、復元はこちらを優先する（2026-08-16・実機の報告
        「タブ移動して戻ってくると、スクロール位置が変わって
        しまう」）。古い控えには無いので None を許す。
    """
    tab = {
        'text': text,
        'path': path,
        'saved': saved,
        'cursor': cursor,
        'scroll': scroll,
        'top': top,
        'title': title,
        'bookmarks': sorted(bookmarks) if bookmarks else [],
        'ruler_rows': clean_ruler_rows(ruler_rows),
        'file_format': file_formats.clean(file_format, text),
    }
    from quote_calculator import clean_calculations
    records = clean_calculations(text, calculations)
    if records:tab['calculations'] = records
    styles = clean_text_styles(text_styles)
    if styles:tab['text_styles'] = styles
    # タブのバックアップの名札（tab_backup・2026-10-23）。まだファイルの無いタブを、閉じるまで見分ける
    if isinstance(backup_id, str) and backup_id:tab['backup_id'] = backup_id
    # 本文の上のタイトル（title_toc・2026-11-15 うにさん「タイトルと目次を実装します」）。タブの見出しの 'title' とは別。
    # 保存する .txt の本文には書かない（このタブの控えにだけ持つ）
    if isinstance(doc_title, str) and doc_title:tab['doc_title'] = doc_title.split(chr(10), 1)[0]
    return tab


# 新しく作るタブに最初から付ける印。2026-10-16 うにさん「新規タブ作成時に、
# 1行目をブックマークしておくのをやめる。」で空にした（項目48-RA の取り消し）。
FRESH_TAB_BOOKMARKS = ()


def fresh_tab(**kw):
    """
    **新しく作る**タブの控え（項目48-RA・2026-09-05・うにさんの指定
    「新規タブができた際、1行目を自動でブックマークオンにする」）。
    2026-10-16 うにさん「新規タブ作成時に、1行目をブックマークしておくのを
    やめる。」で、付ける印は無しにした（`FRESH_TAB_BOOKMARKS`）。決め所は
    ここ1か所のまま（新規タブ・起動して作り直す1枚・最後の1つを閉じた補充）。

    ★★ **`new_tab` の既定値にしてはいけない。** `new_tab` は
    **控えからの復元**（`load`）と**1.5秒ごとの自動保存**
    （`update_active`）も通る工場なので、そこに既定を置くと
    **本人が外した1行目の印が、打つたびに戻ってくる**。

    「1行目に印を付ける」と書くのは**この1か所だけ**（48-GN——
    決めているのは最初の行）。ほかの道は `fresh_tab()` を呼ぶ。
    呼び手が `bookmarks=` を渡したときは**そちらが勝つ**
    （`setdefault`）ので、控えから戻す道を塞がない。
    """
    kw.setdefault('bookmarks', FRESH_TAB_BOOKMARKS)
    return new_tab(**kw)


def tab_title(tab):
    """タブに表示する名前。未保存なら「無題」。"""
    if tab.get('title'):
        return tab['title']
    path = tab.get('path')
    if path:
        return os.path.basename(path)
    return '無題'


def is_blank(tab):
    """中身が実質から（空行だけ）かどうか。"""
    return not (tab.get('text') or '').strip()


# 自動反映を戻した行の字の置き場（app._autofix_decline）。2つ目は 2026-11-20 から（掛けた時の字を混ぜない）
DECLINED_KEYS = ('autofix_declined', 'autofix_declined2')

class SessionStore:
    """
    編集中の内容の控え。

    書くたびに保存すると重いので、呼び出し側が一定間隔で
    save() を呼ぶ想定（app.py が入力の落ち着きを見て呼ぶ）。
    """

    def __init__(self, path=None):
        self.path = path
        self.tabs = []
        self.active = 0

    # ------------------------------------------------------------
    def set_single(self, text, path=None, saved=True, cursor='1.0',
                   scroll=0.0, bookmarks=None):
        """タブ1つだけの状態にする（タブ機能が入るまでの使い方）。"""
        self.tabs = [new_tab(text, path, saved, cursor, scroll,
                            bookmarks=bookmarks)]
        self.active = 0

    def reset_fresh(self, text='', path=None, saved=True):
        """
        **新しく作り直して1枚にする**（項目48-RA）。起動して控えが
        読めなかったときの道。`fresh_tab` を通すので、
        「1行目に印を付ける」は**あちらの1か所のまま**（48-GN）。
        """
        self.tabs = [fresh_tab(text=text, path=path, saved=saved)]
        self.active = 0

    def current(self):
        if not self.tabs:
            return None
        i = max(0, min(self.active, len(self.tabs) - 1))
        return self.tabs[i]

    # --- タブ操作（タブ管理UI・2026-08-09） ---
    def update_active(self, tab):
        """選択中のタブの控えを差し替える。タブが無ければ作る。"""
        if not self.tabs:
            self.tabs = [tab]
            self.active = 0
            return
        i = max(0, min(self.active, len(self.tabs) - 1))
        # Saving the same tab must not replace its live document identity.
        current = self.tabs[i]
        if current is not tab:
            backup_id = current.get('backup_id')
            declined = {k: current.get(k) for k in DECLINED_KEYS}
            current.clear()
            current.update(tab)
            if backup_id and not current.get('backup_id'):
                current['backup_id'] = backup_id     # the tab's backups stay with it
            for k, v in declined.items():
                if v and k not in current:
                    current[k] = v   # 自動反映を戻した行（app._autofix_decline・2026-11-18・置き場2つ）も

    def add_tab(self, tab=None, activate=True):
        """タブを1つ足す。戻り値はその位置。"""
        # **新しく作る**ので `fresh_tab`（項目48-RA）。控えから戻す
        # ときは呼び手が `tab` を渡すので、そちらはそのまま
        self.tabs.append(tab if tab is not None else fresh_tab())
        i = len(self.tabs) - 1
        if activate:
            self.active = i
        return i

    def remove_tab(self, index):
        """
        タブを1つ閉じる。最後の1つを閉じたら空のタブを作る。

        戻り値: 閉じたあとに表示すべきタブが**変わった**か
        （選択中のタブを閉じた・最後の1つを閉じた場合に True）。
        """
        if not (0 <= index < len(self.tabs)):
            return False
        old_active = max(0, min(self.active, len(self.tabs) - 1))
        del self.tabs[index]
        if not self.tabs:
            # 最後の1つを閉じた補充も「新しく作る」（項目48-RA）
            self.tabs = [fresh_tab()]
            self.active = 0
            return True
        if index == old_active:
            self.active = min(index, len(self.tabs) - 1)
            return True
        self.active = old_active - 1 if index < old_active else old_active
        return False

    def has_content(self):
        """復元する意味のある内容があるか。"""
        return any(not is_blank(t) or t.get('path') for t in self.tabs)

    # ------------------------------------------------------------
    def save(self, path=None):
        """
        控えを書き出す。

        書き込みは一時ファイル経由にする。書いている途中で
        アプリが落ちると、中途半端な内容で上書きされて
        書きかけが丸ごと消えるため。
        """
        path = path or self.path
        if not path:
            return False
        data = {
            'version': SESSION_VERSION,
            'active': self.active,
            'tabs': self.tabs,
        }
        try:
            text = json.dumps(data, ensure_ascii=False)
            # Same as what was last written there: do not write it again (2026-10-20). The time
            # of saving is no longer kept (nothing read it; times are not recorded).
            if getattr(self, '_last_written', None) == (path, text) and os.path.exists(path):
                return True
            import file_same
            if file_same.same(path, text):
                self._last_written = (path, text)
                return True
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(text)
            os.replace(tmp, path)
            self._last_written = (path, text)
            return True
        except Exception:
            return False

    def load(self, path=None):
        """
        控えを読み込む。

        読めなければ何もしない（起動は止めない）。
        壊れた控えのせいでアプリが開かなくなるのが一番困るため。
        """
        path = path or self.path
        if not path or not os.path.exists(path):
            return False
        try:
            # 壊れていたら元のファイルを別名で残す（次の保存で書きかけが消えないように）・BOM 付きも読む
            # （json_keep・CN_KEEP_BROKEN_JSON・CN_READ_JSON_BOM・2026-11-25）
            import json_keep
            data, _state = json_keep.read(path, want=dict)
        except Exception:
            return False
        if not isinstance(data, dict):
            return False
        if data.get('version') != SESSION_VERSION:
            return False
        tabs = data.get('tabs')
        if not isinstance(tabs, list) or not tabs:
            return False
        clean = []
        for t in tabs:
            if not isinstance(t, dict):
                continue
            metadata = t.get('file_format')
            if metadata is None and isinstance(t.get('path'), str):
                # 旧セッションの書きかけは維持し、保存先から形式だけ引き継ぐ。
                try:
                    with open(t['path'], 'rb') as source:
                        original, metadata = file_formats.decode(source.read())
                    metadata = file_formats.rebase(metadata, original, t.get('text', ''))
                except (OSError, UnicodeError, ValueError, TypeError):
                    metadata = None
            clean.append(new_tab(
                text=t.get('text', ''),
                path=t.get('path'),
                saved=bool(t.get('saved', True)),
                cursor=t.get('cursor', '1.0'),
                scroll=t.get('scroll', 0.0) or 0.0,
                title=t.get('title'),
                bookmarks=t.get('bookmarks'),
                top=t.get('top'),  # 48-VI: 保存した表示行番号も復元する
                file_format=metadata,
                calculations=t.get('calculations'),
                ruler_rows=t.get('ruler_rows'),
                text_styles=t.get('text_styles'),
                backup_id=t.get('backup_id'),
                doc_title=t.get('doc_title'),
            ))
            for key in DECLINED_KEYS:
                declined = t.get(key)
                if isinstance(declined, list) and declined:
                    # 自動反映を戻した行（app._autofix_decline・2026-11-18）。字の並びだけ・今の本文にある行だけ
                    body = set(str(clean[-1].get('text') or '').split('\n'))
                    kept = [x for x in declined if isinstance(x, str) and x in body]
                    if kept:
                        clean[-1][key] = kept
        if not clean:
            return False
        self.tabs = clean
        self.active = max(0, min(int(data.get('active', 0) or 0),
                                 len(clean) - 1))
        return True
