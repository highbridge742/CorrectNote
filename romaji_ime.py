# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""ローマ字の読み方（nn など）を IME に合わせる設定（2026-11-27 うにさん「nn を IME に合わせる設定を作るか → 作ります。
対応してください。」・資料 2-8 案 C・AI分析 第4章 #12）。

・設定 romaji_ime: 'auto'（既定）・'ms_ime'・'google'・'atok'。auto は今使っている IME を見て決め、分からない時は ms_ime
  （今までの読み方）にする
・環境変数 CN_ROMAJI_PROFILE（隠しの値・11-26）がある時は、そちらを先に採る
・IME は POLL_MS（2秒）ごとに見直すので、切り替えても追いつく。Windows の文字入力の仕組み（TSF）に「今の文字入力の型
  （キーボードの区分）」を尋ね、その名前（Microsoft IME・Google 日本語入力・ATOK）で決める。尋ねるのは1回 1ms ほどの
  問い合わせだけ（本体の糸を止めない。TSF の今の型は窓の糸でないと切り替えが見えない）
・決めた型は romaji_table.profile_table（打鍵の読み・再入力変換の読み）がそのまま使う
・nn の読み方は型ごと（romaji_table.NN_MODE）。'single' は nn をいつも ん（Microsoft IME の初期設定・Google 日本語入力の
  公開の表で確かめた）。'carry' は nn の後に母音・y が来たら n を1つ次へ回す（konnichiha→こんにちは）。ATOK は公開の表を
  確かめられないので、今は Microsoft IME と同じ（違いが分かったら NN_MODE の1行を変える）
CN_ROMAJI_IME_SETTING=0 で前の形（設定を見ない・CN_ROMAJI_PROFILE か Microsoft IME）。
"""
import os

KEY = 'romaji_ime'
CHOICES = ('auto', 'ms_ime', 'google', 'atok')
LABELS = {'auto': '自動', 'ms_ime': 'Microsoft IME', 'google': 'Google 日本語入力', 'atok': 'ATOK'}
MENU_LABEL = 'ローマ字の読み方（nn など）'
DEFAULT = 'auto'
FALLBACK = 'ms_ime'

_setting = DEFAULT
_detected = None
# 解析の子（別のプロセス・糸の Worker）が頼み（task）で受け取った型（2026-11-27・CN_ROMAJI_IME_TO_CHILD）。糸ごとに持つ
# （同じプロセスで糸の Worker が動いても、本体の糸の読み方は動かない）。子は IME に尋ねない
import threading as _threading
_child = _threading.local()


def on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROMAJI_IME_SETTING') != '0'


def set_setting(value):
    """設定の値を受け取る（読めない値は auto）。"""
    global _setting
    _setting = value if value in CHOICES else DEFAULT


def setting():
    return _setting


def profile_from_name(name):
    """IME の名前（TSF の型の説明）→ 型。分からなければ None。"""
    low = (name or '').lower()
    if not low:
        return None
    if 'google' in low or 'mozc' in low:
        return 'google'
    if 'atok' in low:
        return 'atok'
    if 'microsoft' in low or 'ms-ime' in low or 'ms ime' in low:
        return 'ms_ime'
    return None


def detected():
    return _detected


def resolve(environ=None, value=None, found=None):
    """今使う型。CN_ROMAJI_PROFILE → 設定（auto なら見分けた IME → 分からなければ ms_ime）。"""
    environ = os.environ if environ is None else environ
    import romaji_table
    env = environ.get('CN_ROMAJI_PROFILE')
    if env in romaji_table.PROFILE_OVERRIDES:
        return env
    given = getattr(_child, 'profile', None)
    if given in romaji_table.PROFILE_OVERRIDES and to_child_on(environ):
        return given                    # 解析の子: 本体が頼みに載せた型
    if not on(environ):
        return romaji_table.DEFAULT_PROFILE
    value = _setting if value is None else value
    if value in romaji_table.PROFILE_OVERRIDES:
        return value
    found = _detected if found is None else found
    return found if found in romaji_table.PROFILE_OVERRIDES else FALLBACK


def to_child_on(environ=None):
    """解析の子へ型の名前を頼みに載せて届けるか（2026-11-27・CN_ROMAJI_IME_TO_CHILD=0 で前の形＝子はいつも既定の型）。"""
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROMAJI_IME_TO_CHILD') != '0'


def task_profile(environ=None):
    """本体: 子への頼みに載せる今の型の名前（自動の見分けの結果も含めて決めた後の名前）。届けない時は None。"""
    environ = os.environ if environ is None else environ
    if not to_child_on(environ):
        return None
    try:
        return resolve(environ)
    except Exception:
        return None


def use_child_profile(name):
    """子: 頼みに載っていた型をこの糸で使う（None・読めない名前なら、本体の設定を知らない前の形＝既定の型）。"""
    _child.profile = name


# --- 今の IME を尋ねる（Windows の TSF・裏の糸で） -----------------------------------------------------------------------
_GUID = None


def _guid(text):
    global _GUID
    import ctypes
    import uuid
    if _GUID is None:
        class GUID(ctypes.Structure):
            _fields_ = [('Data1', ctypes.c_ulong), ('Data2', ctypes.c_ushort), ('Data3', ctypes.c_ushort),
                        ('Data4', ctypes.c_ubyte * 8)]
        _GUID = GUID
    u = uuid.UUID(text)
    return _GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:])), _GUID


CLSID_TF_InputProcessorProfiles = '33C53A50-F456-4884-B049-85FD643ECFED'
IID_ITfInputProcessorProfileMgr = '71C6E74C-0F28-11D8-A82A-00065B84435C'
IID_ITfInputProcessorProfiles = '1F02B6C5-7842-4EE6-8A0B-9A24183A95CA'
GUID_TFCAT_TIP_KEYBOARD = '34745C63-B2F0-4784-8B67-5E12C8701A31'
TF_PROFILETYPE_INPUTPROCESSOR = 1


def _name_cache_on():
    """型の説明の字を、型ごとに一度だけ尋ねるか（2026-11-29・CN_IME_NAME_CACHE=0 で前の形）。

    11-29 04:38 に本体がこの問い合わせで 6.6秒止まった（CPU 0＝Windows の返事待ち）。1段ずつ測ると、遅くなるのはいつも
    型の説明（GetLanguageProfileDescription・レジストリを読む）だけ（ふだん 1.6ms・時々 120〜318ms）。今の型
    （GetActiveProfile）は 0.1ms 以下。同じ型の説明は動かないので、覚えたものを使う。試験: tests_ime_name_cache_20261129"""
    return os.environ.get('CN_IME_NAME_CACHE') != '0'


_NAME_CACHE = {}        # {(clsid, 言語, profile): 型の説明の字}


# PROFILE の型は1回だけ作る（2026-12-01・呼ぶたびに作ると、構造体・ポインタ・関数の型が ctypes の内の控えに残り、本体の私用メモリが
# 打つたびに増えた）。CN_TSF_PARTS_ONCE=0 で前の形。試験: tests_tsf_parts_once_20261201
_PROFILE = None


def _tsf_parts():
    global _PROFILE
    import ctypes
    import os
    from ctypes import wintypes as wt
    clsid, GUID = _guid(CLSID_TF_InputProcessorProfiles)

    def make_profile():
        class PROFILE(ctypes.Structure):
            _fields_ = [('dwProfileType', wt.DWORD), ('langid', wt.WORD), ('clsid', GUID), ('guidProfile', GUID),
                        ('catid', GUID), ('hklSubstitute', ctypes.c_void_p), ('dwCaps', wt.DWORD), ('hkl', ctypes.c_void_p),
                        ('dwFlags', wt.DWORD)]
        return PROFILE
    if os.environ.get('CN_TSF_PARTS_ONCE') == '0':
        PROFILE = make_profile()
    else:
        if _PROFILE is None:
            _PROFILE = make_profile()
        PROFILE = _PROFILE
    HRESULT = ctypes.c_long

    def method(obj, index, *argtypes):
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, *argtypes)(vtbl[index])

    def release(obj):
        if obj:
            method(obj, 2)(obj)
    return ctypes, wt, clsid, GUID, PROFILE, method, release


def _active_profile_key():
    """今の文字入力の型（clsid の16バイト, 言語, profile の16バイト）。IME でない・尋ねられないなら None。★ Tk を呼ばない。"""
    ctypes, wt, clsid, GUID, PROFILE, method, release = _tsf_parts()
    ole32 = ctypes.windll.ole32
    iid_mgr, _ = _guid(IID_ITfInputProcessorProfileMgr)
    cat, _ = _guid(GUID_TFCAT_TIP_KEYBOARD)
    mgr = ctypes.c_void_p()
    if ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid_mgr), ctypes.byref(mgr)) != 0:
        return None
    try:
        got = PROFILE()
        hr = method(mgr, 10, ctypes.POINTER(GUID), ctypes.POINTER(PROFILE))(mgr, ctypes.byref(cat), ctypes.byref(got))
        if hr != 0 or got.dwProfileType != TF_PROFILETYPE_INPUTPROCESSOR:
            return None
        return (bytes(got.clsid), int(got.langid), bytes(got.guidProfile))
    finally:
        release(mgr)


def _profile_description(key):
    """その型の説明の字（例 'Microsoft IME'）。尋ねられなければ None。★ Tk を呼ばない。"""
    ctypes, wt, clsid, GUID, PROFILE, method, release = _tsf_parts()
    ole32 = ctypes.windll.ole32
    oleaut32 = ctypes.windll.oleaut32
    iid_prof, _ = _guid(IID_ITfInputProcessorProfiles)
    tip = GUID.from_buffer_copy(key[0])
    profile = GUID.from_buffer_copy(key[2])
    prof = ctypes.c_void_p()
    if ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid_prof), ctypes.byref(prof)) != 0:
        return None
    try:
        bstr = ctypes.c_void_p()
        hr = method(prof, 12, ctypes.POINTER(GUID), wt.WORD, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
            prof, ctypes.byref(tip), key[1], ctypes.byref(profile), ctypes.byref(bstr))
        if hr != 0 or not bstr.value:
            return None
        try:
            return ctypes.wstring_at(bstr.value)
        finally:
            oleaut32.SysFreeString(bstr)
    finally:
        release(prof)


def active_ime_name():
    """今の文字入力の型の名前（例 'Microsoft IME'）。尋ねられない・IME でない（キーボードの配列だけ）なら None。
    ★ Tk を呼ばない。今の型は毎回尋ね、型の説明の字は型ごとに一度だけ尋ねる（_name_cache_on）。"""
    import sys
    if sys.platform != 'win32':
        return None
    key = _active_profile_key()
    if key is None:
        return None
    cache = _name_cache_on()
    if cache and key in _NAME_CACHE:
        return _NAME_CACHE[key]
    name = _profile_description(key)
    if cache and name is not None:
        _NAME_CACHE[key] = name
    return name


POLL_MS = 2000
_job = None
_com_ready = False


def tick(ask=None):
    """今の IME を1回尋ねて、見分けた型を覚える（1回 1ms ほど・本体の糸で呼ぶ）。"""
    global _detected, _com_ready
    import sys
    if sys.platform == 'win32' and not _com_ready:
        import ctypes
        ctypes.windll.ole32.CoInitializeEx(None, 2)     # 本体の糸の COM（既に初期化済みなら何もしない）
        _com_ready = True
    try:
        _detected = profile_from_name((ask or active_ime_name)())
    except Exception:
        _detected = None
    return _detected


def start(root, ask=None):
    """POLL_MS ごとに今の IME を見直す（IME を切り替えても追いつく）。TSF の「今の型」は、その窓の糸に尋ねないと
    切り替えが見えない（裏の糸からは既定の型しか見えない）ので、本体の糸で 1ms ほどの問い合わせを2秒に1回だけする。"""
    global _job
    if not on():
        return False

    def again():
        global _job
        _job = None
        tick(ask)
        try:
            _job = root.after(POLL_MS, again)
        except Exception:
            _job = None
    if _job is None:
        try:
            _job = root.after(1, again)
        except Exception:
            return False
    return True


def stop(root):
    global _job
    job, _job = _job, None
    if job is not None:
        try:
            root.after_cancel(job)
        except Exception:
            pass
