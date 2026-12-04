# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""設定・セッション・単語帳の JSON を読む（2026-11-25 09:49Z うにさん「そうしてください」）。

前は、ファイルが壊れていて読めないと空のまま起動し、次の保存で上書きして中身が消えていた。
・壊れている・読めない（JSON でない・字の並びが UTF-8 でない・空・形が違う）時は、上書きする前に元のファイルを同じフォルダに
  別名で残す: <名前>.broken-YYYYMMDD-HHMMSS<拡張子>（在れば -2・-3… を足す。決して上書きしない）。1回の起動で1つのファイルに
  つき1回だけ（CN_KEEP_BROKEN_JSON=0 で前の形＝残さない）
・BOM 付きの UTF-8（メモ帳で保存したもの）も読む（CN_READ_JSON_BOM=0 で前の形）。書くのは今まで通り BOM 無し
読むだけ・残すだけで、元のファイルは消さない・変えない。"""
import json
import os
import time

_kept = set()       # この起動で残したファイル（1回だけ）


def keep_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_KEEP_BROKEN_JSON') != '0'


def bom_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_READ_JSON_BOM') != '0'


def broken_name(path, moment=None):
    """残す名前（まだ無いもの）。"""
    folder, name = os.path.split(path)
    stem, ext = os.path.splitext(name)
    stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(moment))
    base = os.path.join(folder, '%s.broken-%s' % (stem, stamp))
    candidate = base + ext
    n = 2
    while os.path.exists(candidate):
        candidate = '%s-%d%s' % (base, n, ext)
        n += 1
    return candidate


def keep_broken(path, moment=None):
    """読めなかった元のファイルを別名で残す。残した名前（残さなかった・残せなかった時は None）。"""
    if not keep_on() or not path:
        return None
    key = os.path.normcase(os.path.abspath(path))
    if key in _kept:
        return None
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return None
    # 同じ中身を既に残してあれば作らない（解析の子など、別のプロセスが同じファイルを読んだ時も1つだけ）
    folder, name = os.path.split(path)
    stem = os.path.splitext(name)[0] + '.broken-'
    try:
        for other in os.listdir(folder or '.'):
            full = os.path.join(folder, other)
            if other.startswith(stem) and os.path.getsize(full) == len(data):
                with open(full, 'rb') as f:
                    if f.read() == data:
                        _kept.add(key)
                        return None
    except OSError:
        pass
    for _attempt in range(20):
        target = broken_name(path, moment)
        try:
            with open(target, 'xb') as f:        # 在れば作らない（決して上書きしない）
                f.write(data)
            _kept.add(key)
            return target
        except FileExistsError:
            continue
        except OSError:
            return None
    return None


def decode(raw):
    if isinstance(raw, str):        # 文字で渡された時（試験の作り物の open など）
        return raw[1:] if bom_on() and raw[:1] == '﻿' else raw
    if bom_on() and raw[:3] == b'\xef\xbb\xbf':
        return raw.decode('utf-8-sig')
    return raw.decode('utf-8')


def read(path, want=dict):
    """(値, 'ok')・(None, 'missing')・(None, 'broken')。壊れていたら、元のファイルを別名で残してから返す。
    want: 期待する一番外の型（違えば壊れているとみなす）。None なら型を見ない。"""
    if not path or not os.path.exists(path):
        return None, 'missing'
    try:
        with open(path, 'rb') as f:
            raw = f.read()
        value = json.loads(decode(raw))
        if want is not None and not isinstance(value, want):
            raise ValueError('not a %s' % want.__name__)
    except (OSError, ValueError, UnicodeDecodeError, RecursionError):
        keep_broken(path)
        return None, 'broken'
    return value, 'ok'
