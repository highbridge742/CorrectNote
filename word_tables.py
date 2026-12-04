# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""大きな語の表を、.py の中の文字の並びではなく、隣の圧縮データ（<モジュール名>.tables.gz）から読む
（2026-11-28 うにさん「語の表を圧縮データに移すのを対応する。進めて。」・CN_WORD_TABLES_DATA）。

読み込み口の .py（seed_english・ngram_yomi など）は今までと同じ名前を同じ型で出す。中身は load() が返す。
・データの形（字のファイルを gzip したもの・pickle は使わない）:
    1行目   頭: JSON {"format": "cn-word-tables", "version": 1, "module": ..., "tables": [{name, type, n, bytes, sha256}, ...]}
    その後  表ごとに bytes バイト。tuple・frozenset は1行1語、dict は語を n 行のあとに数を n 行、int・float は1行に repr
  表ごとに、その部分のバイト列の sha256 を頭に持つ。読む時に照らし合わせ、合わなければ使わない
・型: tuple（並びのまま）・frozenset（並べてある）・dict（入れた順のまま・値は int）・int・float
・CN_WORD_TABLES_DATA=0: データを読まず、main_before に残した前の .py（<名前>.py.20261128_tables）から読む
・データが読めない・sha が合わない時は、前の .py があればそちらを読み、無ければ ImportError（黙って空の表にしない）
作り方・語の足し方は tools_local\\word_tables_20261128\\README.md。
"""
import gzip
import hashlib
import json
import os
import sys

FORMAT = 'cn-word-tables'
VERSION = 1
SUFFIX = '.tables.gz'
BACKUP_SUFFIX = '.py.20261128_tables'
TYPES = ('tuple', 'frozenset', 'dict', 'int', 'float')


def data_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_WORD_TABLES_DATA') != '0'


def _dirs():
    out = []
    if getattr(sys, 'frozen', False):
        out.append(getattr(sys, '_MEIPASS', os.path.dirname(sys.executable)))
    out.append(os.path.dirname(os.path.abspath(__file__)))
    return out


def data_path(module):
    for d in _dirs():
        p = os.path.join(d, module + SUFFIX)
        if os.path.exists(p):
            return p
    return os.path.join(_dirs()[-1], module + SUFFIX)


def backup_path(module):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'main_before', module + BACKUP_SUFFIX)


# --- 書く（道具から）----------------------------------------------------------------------------------------------
def _lines_of(kind, value):
    if kind in ('tuple', 'frozenset'):
        items = list(value) if kind == 'tuple' else sorted(value)
        for x in items:
            if not isinstance(x, str) or '\n' in x or '\r' in x:
                raise ValueError('a word cannot be written on one line')
        return items
    if kind == 'dict':
        keys, counts = [], []
        for k, v in value.items():
            if not isinstance(k, str) or '\n' in k or '\r' in k or type(v) is not int:
                raise ValueError('a dict entry must be str -> int on one line')
            keys.append(k)
            counts.append('%d' % v)
        return keys + counts                 # 語を n 行、その後に数を n 行
    if kind in ('int', 'float'):
        return [repr(value)]
    raise ValueError(kind)


def kind_of(value):
    for kind, t in (('tuple', tuple), ('frozenset', frozenset), ('dict', dict), ('int', int), ('float', float)):
        if type(value) is t:
            return kind
    raise ValueError(type(value).__name__)


def encode(module, tables):
    """tables: [(名前, 値)] → gzip の前のバイト列（同じ中身なら同じバイト列）。"""
    head = []
    body = []
    for name, value in tables:
        kind = kind_of(value)
        lines = _lines_of(kind, value)
        part = ''.join(l + '\n' for l in lines).encode('utf-8')
        n = len(lines) // 2 if kind == 'dict' else len(lines)
        head.append(dict(name=name, type=kind, n=n, bytes=len(part), sha256=hashlib.sha256(part).hexdigest()))
        body.append(part)
    first = json.dumps(dict(format=FORMAT, version=VERSION, module=module, tables=head), ensure_ascii=False,
                       sort_keys=True).encode('utf-8') + b'\n'
    return first + b''.join(body)


def write(path, module, tables):
    raw = encode(module, tables)
    with open(path, 'wb') as f:
        with gzip.GzipFile(filename='', mode='wb', fileobj=f, compresslevel=9, mtime=0) as g:
            g.write(raw)
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


# --- 読む --------------------------------------------------------------------------------------------------------
def decode(raw):
    """バイト列 → {名前: 値}。形・sha が合わなければ ValueError。"""
    nl = raw.index(b'\n')
    head = json.loads(raw[:nl].decode('utf-8'))
    if head.get('format') != FORMAT or head.get('version') != VERSION:
        raise ValueError('unknown word table format')
    at = nl + 1
    out = {}
    for t in head['tables']:
        n, size, kind = t['n'], t['bytes'], t['type']
        part = raw[at:at + size]
        if len(part) != size or hashlib.sha256(part).hexdigest() != t['sha256']:
            raise ValueError('word table %s does not match its sha256' % t['name'])
        lines = part.decode('utf-8').split('\n')
        lines.pop()                                     # 最後の改行の後ろ
        if len(lines) != (2 * n if kind == 'dict' else n):
            raise ValueError('word table %s has a wrong number of lines' % t['name'])
        if kind == 'tuple':
            value = tuple(lines)
        elif kind == 'frozenset':
            value = frozenset(lines)
        elif kind == 'dict':
            value = dict(zip(lines[:n], map(int, lines[n:])))
        elif kind == 'int':
            value = int(lines[0])
        elif kind == 'float':
            value = float(lines[0])
        else:
            raise ValueError(kind)
        out[t['name']] = value
        at += size
    if at != len(raw):
        raise ValueError('word table has extra bytes')
    return out


def read(path):
    with gzip.open(path, 'rb') as f:
        return decode(f.read())


def _from_backup(module, names):
    path = backup_path(module)
    if not os.path.exists(path):
        raise ImportError('word tables of %s: no data and no previous .py' % module)
    scope = {'__name__': module + '_previous_tables', '__file__': path}
    exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), scope)
    return {n: scope[n] for n in names}


def load(module, names):
    """{名前: 値}（names の全部）。CN_WORD_TABLES_DATA=0 なら前の .py から。"""
    if not data_on():
        return _from_backup(module, names)
    try:
        got = read(data_path(module))
        missing = [n for n in names if n not in got]
        if missing:
            raise ValueError('word tables of %s lack %s' % (module, ','.join(missing)))
        return {n: got[n] for n in names}
    except Exception as error:
        try:
            from quiet_errors import note
            note('word_tables.load#' + module)
        except Exception:
            pass
        if os.path.exists(backup_path(module)):
            return _from_backup(module, names)
        raise ImportError('word tables of %s could not be read: %s' % (module, error))


def available(module=None):
    """同梱の名簿（bundle_manifest）から「読めているか」を聞く口。"""
    mods = [module] if module else ['seed_english', 'ngram_yomi', 'ngram_ja', 'seed_english_names', 'seed_katakana']
    try:
        for m in mods:
            read(data_path(m))
        return True
    except Exception:
        return False
