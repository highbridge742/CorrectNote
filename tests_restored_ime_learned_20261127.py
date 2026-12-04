# -*- coding: utf-8 -*-
"""控えから戻した行は、IME の確定で読みを1つ覚えただけでは全部を解き直さない（2026-11-27・CN_RESTORED_IME_SURFACES）。

うにさん 11-27 16:01 JST「不自然な解析をしている」・17:28 JST「1行書いて確定×2 → 6行消す → 1行書いた」: 4140行のタブで
全行の解き直しが走った（解析中… 2332/4140）。起動の時に控え（analysis_cache）から戻した行は、どの語の読みを使ったか
（_ime_evidence）を控えに残していないので、IME の確定で読みが1つ増える（ime_readings の版が動く）だけで、
result_compatible が全部の行を「合わない」と答え、手が止まった時に全部を解き直していた（写しで 355行中 352行）。
決まり A11「1字打っただけで全行補正し直さない」。覚えた（変わった）読みの表記を数えておき、その表記を含まない戻した行は
今の答えのままにする。表記を含む行・数え切れない変わり方（覚える以外で版が動いた）は今までどおり解き直す。
作り物の本体と作り物の読みだけ。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_worker as W
import ime_learned


class Readings:
    def __init__(self):
        self._revision = 0
        self.pairs = {}

    def remember(self, surface, reading):
        if self.pairs.get(surface) == reading:
            return False
        self.pairs[surface] = reading
        self._revision += 1
        return True

    def remember_mixed(self, surface, reading):
        return False

    def forget(self, surface):
        self.pairs.pop(surface, None)
        self._revision += 1

    def revision(self):
        return self._revision

    def readings_for(self, surface):
        return (self.pairs[surface],) if surface in self.pairs else ()


def key(ime, rev):
    return (1, 2, (3, 4), 5, 6, True, 7, ('kana', 'jis'), (), (id(ime), rev))


def restored(text):
    return dict(original=text, corrected=text, _from_file=True)


class RestoredRows(unittest.TestCase):
    def setUp(self):
        self.ime = Readings()
        self.app = NS(ime_readings=self.ime)
        ime_learned.install(self.app)

    def env(self, value=''):
        return mock.patch.dict(os.environ, {'CN_RESTORED_IME_SURFACES': value})

    def test_rows_without_the_learned_word_keep_their_answers(self):
        before = key(self.ime, self.ime.revision())
        self.assertTrue(self.ime.remember('作業台', 'さぎょうだい'))      # IME の確定で読みを1つ覚えた
        after = key(self.ime, self.ime.revision())
        with self.env():
            self.assertTrue(W.result_compatible(self.app, restored('会議の資料を確認する。'), before, after))
            self.assertFalse(W.result_compatible(self.app, restored('作業台を片付ける。'), before, after))

    def test_rows_made_in_this_session_are_as_before(self):
        before = key(self.ime, self.ime.revision())
        self.ime.remember('作業台', 'さぎょうだい')
        after = key(self.ime, self.ime.revision())
        with self.env():
            self.assertFalse(W.result_compatible(self.app, dict(original='会議の資料。', corrected='会議の資料。'),
                                                 before, after))

    def test_unknown_change_is_redone_as_before(self):
        before = key(self.ime, self.ime.revision())
        self.ime.forget('どこか')                                        # 覚える以外で版が動いた（数え切れない）
        after = key(self.ime, self.ime.revision())
        with self.env():
            self.assertFalse(W.result_compatible(self.app, restored('会議の資料を確認する。'), before, after))

    def test_other_changes_are_as_before(self):
        before = key(self.ime, self.ime.revision())
        self.ime.remember('作業台', 'さぎょうだい')
        after = list(key(self.ime, self.ime.revision()))
        after[2] = (9, 4)                                                # 選び直しの記憶も動いた
        with self.env():
            self.assertFalse(W.result_compatible(self.app, restored('会議の資料を確認する。'), before, tuple(after)))

    def test_switch_off_is_the_old_form(self):
        before = key(self.ime, self.ime.revision())
        self.ime.remember('作業台', 'さぎょうだい')
        after = key(self.ime, self.ime.revision())
        with self.env('0'):
            self.assertFalse(W.result_compatible(self.app, restored('会議の資料を確認する。'), before, after))

    def test_app_installs_it(self):
        import inspect
        import app
        self.assertIn('ime_learned.install(self)', inspect.getsource(app.CorrectNoteApp.__init__))


if __name__ == '__main__':
    unittest.main()
