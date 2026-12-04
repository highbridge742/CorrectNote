# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""「ひらがなのまま通す語」の一覧（kana_keep_list・指紋のファイル）を、形の違うファイルで止まらないようにする（2026-11-25
13:19Z うにさん「まとめて対応して」・CN_KANA_KEEP_GUARD）。

kana_keep_user.json の項目が形の違う値（words_removed が数・語の並びに数が混ざる など）だと、kana_keep_list.load・rule_on が
例外を出して解析が止まっていた。読み込み（kana_keep_list._read）を本体のプロセスで包み、おかしな項目だけを捨てて残りを使う
（全体は捨てない）。
・解析の子は包めない（指紋のファイルを読む子のプロセス）。そこで本体は、ユーザーの分のファイルにおかしな項目があれば、元の
  ファイルを別名で残してから（json_keep.keep_broken）、おかしな項目を除いた形に書き直す。子は更新時刻が変わったので読み直し、
  同じ形を読む。本体は子を起こす前（app.main の最初）に一度読む
・JSON として壊れている時は、今までどおり空として扱い、元のファイルを別名で残す（書き直さない）
・同梱の一覧（kana_keep_default.json）は書き直さない（形の違う項目を捨てて読むだけ）"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import functools
import json
import os

LIST_KEYS = ('rules_off', 'rules_on', 'words_added', 'words_off', 'words_removed')


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_KANA_KEEP_GUARD') != '0'


def clean_user(data):
    """(おかしな項目を捨てた dict, 捨てたか)。"""
    if not isinstance(data, dict):
        return {}, bool(data)
    out, changed = {}, False
    for key, value in data.items():
        if key in LIST_KEYS:
            if not isinstance(value, list):
                changed = True
                continue
            items = [v for v in value if isinstance(v, str)]
            changed = changed or len(items) != len(value)
            out[key] = items
        else:
            out[key] = value
    return out, changed


def clean_default(data):
    if not isinstance(data, dict):
        return {}, bool(data)
    out, changed = dict(data), False
    words = data.get('words')
    if words is not None:
        good = [w for w in words if isinstance(w, str)] if isinstance(words, list) else []
        changed = changed or not isinstance(words, list) or len(good) != len(words)
        out['words'] = good
    rules = data.get('rules')
    if rules is not None:
        good = []
        for r in rules if isinstance(rules, list) else ():
            if not isinstance(r, dict) or not isinstance(r.get('id'), str) or not r.get('id'):
                changed = True
                continue
            r = dict(r)
            if 'members' in r and not (isinstance(r['members'], list) and all(isinstance(m, str) for m in r['members'])):
                r['members'] = [m for m in r['members'] if isinstance(m, str)] if isinstance(r['members'], list) else []
                changed = True
            if 'targets_from' in r and not isinstance(r['targets_from'], list):
                r['targets_from'] = []
                changed = True
            good.append(r)
        changed = changed or not isinstance(rules, list)
        out['rules'] = good
    return out, changed


def _main_process():
    try:
        import multiprocessing
        return multiprocessing.parent_process() is None
    except Exception:
        return True


def _rewrite(path, data):
    tmp = '%s.%d.tmp' % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
        return True
    except Exception:
        try:
            os.remove(tmp)
        except Exception:
            _quiet('kana_keep_guard._rewrite#1')
        return False


def _wrap_read(original, module):
    def _read(p):
        if not enabled():
            return original(p)
        try:
            user = os.path.normcase(os.path.abspath(p)) == os.path.normcase(os.path.abspath(module._user_path()))
        except Exception:
            user = False
        if not user:
            return clean_default(original(p))[0]
        import json_keep
        data, state = json_keep.read(p, want=dict)      # 壊れていたら元を別名で残す
        if state != 'ok':
            return {}
        cleaned, changed = clean_user(data)
        if changed and _main_process():
            json_keep.keep_broken(p)
            _rewrite(p, cleaned)                        # 解析の子も同じ形を読むように
        return cleaned
    return functools.update_wrapper(_read, original)


_original = None


def install():
    """本体で一度だけ包み、すぐに一度読む（解析の子を起こす前に、ファイルを直しておく）。"""
    global _original
    if not enabled():
        return False
    import kana_keep_list
    if _original is None:
        _original = kana_keep_list._read
        kana_keep_list._read = _wrap_read(_original, kana_keep_list)
    try:
        kana_keep_list.load(force=True)
    except Exception:
        _quiet('kana_keep_guard.install#1')
    return True


def uninstall():
    global _original
    if _original is not None:
        import kana_keep_list
        kana_keep_list._read = _original
        _original = None
