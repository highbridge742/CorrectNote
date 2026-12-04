# -*- coding: utf-8 -*-
"""控え（pickle）を「読んでよい種類だけ通す」形で読む（2026-11-27・10-31 の外部分析の残り）。

控え（reading_lattice・compact_tables._pickled・dict_index の詰めた控え・synonyms・mapped_tables の見出し）は
アプリが自分で書く物だが、データの場所のファイルが差し替えられると pickle.load は中の任意の関数（os.system など）を
呼んでしまう。ここでは find_class が返してよい (モジュール, 名前) を決めておき、それ以外は UnpicklingError にする。
呼ぶ側は今までどおり例外を「読めない控え」として扱い、作り直しの道に入る（落ちない）。

許可の一覧は、2026-11-27 に今ある控え（*.pickle・*.pickle.gz・*.mapped）を全部読んで find_class に来た物を
記録して決めた: compact_tables の詰めた形・array・builtins の list と tuple。それに、同じ形の控えで
ありうる組み込みの入れ物（dict・set・frozenset・bytearray など）を足した。eval・exec・getattr・__import__ などは入れない。
答え（読んだ中身）は同じ。CN_SAFE_PICKLE=0 で前の形（pickle.load そのまま）に戻る。
"""
import os
import pickle

SAFE_PICKLE_ENV = 'CN_SAFE_PICKLE'

_BUILTINS = ('dict', 'list', 'tuple', 'set', 'frozenset', 'str', 'bytes', 'bytearray', 'int', 'float',
             'complex', 'bool', 'slice', 'range')

_COMPACT = ('_Keys', 'CompactWords', 'CompactPairs', 'CompactCosts', 'CompactLists', 'CompactStrings',
            'CompactLattice', 'CompactTuples')

TABLES = frozenset(
    [('builtins', name) for name in _BUILTINS]
    + [('compact_tables', name) for name in _COMPACT]
    + [('array', 'array'), ('array', '_array_reconstructor'),
       ('_codecs', 'encode'),
       ('collections', 'OrderedDict'), ('collections', 'defaultdict'), ('collections', 'Counter'),
       ('collections', 'deque')])


def enabled():
    return os.environ.get(SAFE_PICKLE_ENV) != '0'


def allowed(module, name, allow=TABLES):
    """(module, name) を読んでよいか（前の形のスイッチが入っていれば常に True）。"""
    return not enabled() or (module, name) in allow


class Unpickler(pickle.Unpickler):
    """許可の一覧にある物だけを find_class で返す Unpickler。"""

    def __init__(self, file, allow=TABLES):
        super().__init__(file)
        self._allow = allow

    def find_class(self, module, name):
        if (module, name) in self._allow:
            return super().find_class(module, name)
        raise pickle.UnpicklingError('not allowed in a cache: %s.%s' % (module, name))


def load(file, allow=TABLES):
    """pickle.load と同じ答え。許可外の物が入っていれば UnpicklingError。"""
    if not enabled():
        return pickle.load(file)
    return Unpickler(file, allow).load()
