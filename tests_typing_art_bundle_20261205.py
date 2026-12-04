# CorrectNote — Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""タイピング検査のキャラの絵を EXE にも入れる（2026-12-04 16:48Z うにさん「直す」・R-20261205-01）。
EXE は作らずに確かめる: 束ねの名簿に絵が typing_check_art へ入ること・EXE の展開先（sys._MEIPASS）から絵が見つかること・
EXE の隣にあればそちらを先に見ること・どちらにも無い時に落ちないこと・verify_built_exe が Windows の区切り（\\）の名前で照合できること。
CN_BUNDLE_TYPING_ART=0 / CN_TYPING_ART_BUNDLED=0 で前の形。"""
import contextlib
import importlib
import io
import marshal
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bundle_manifest
import typing_check

HERE = Path(__file__).resolve().parent
ART_NAMES = ['typing_check_art/chara_%s.png' % n for n in typing_check.CHARA_NAMES]


def _manifest(env):
    with mock.patch.dict(os.environ, env):
        return importlib.reload(bundle_manifest)


class BundleListTests(unittest.TestCase):
    def tearDown(self):
        _manifest({'CN_BUNDLE_TYPING_ART': '1'})

    def test_names_include_the_six_pictures(self):
        m = _manifest({'CN_BUNDLE_TYPING_ART': '1'})
        for name in ART_NAMES:
            self.assertIn(name, m.NAMES)

    def test_collect_puts_pictures_in_the_art_folder(self):
        m = _manifest({'CN_BUNDLE_TYPING_ART': '1'})
        datas, lines, missing = m.collect(str(HERE), 'test')
        dest = {os.path.basename(src): d for src, d in datas}
        for name in ART_NAMES:
            self.assertEqual(dest[os.path.basename(name)], 'typing_check_art', name)
        self.assertEqual(dest['typing_check_samples.txt'], '.')
        self.assertEqual(missing, [])

    def test_switch_off_is_the_old_list(self):
        m = _manifest({'CN_BUNDLE_TYPING_ART': '0'})
        self.assertFalse([n for n in m.NAMES if n.startswith('typing_check_art')])
        datas = m.collect(str(HERE), 'test')[0]
        self.assertEqual({d for _s, d in datas}, {'.'})

    def test_release_check_finds_the_pictures(self):
        m = _manifest({'CN_BUNDLE_TYPING_ART': '1'})
        for name in m.NAMES:
            self.assertTrue((HERE / name).is_file(), name)


class ArtDirTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cn-typing-art-')
        self.exe_dir = os.path.join(self.tmp, 'exe')
        self.mei = os.path.join(self.tmp, '_MEI1234')
        os.makedirs(self.exe_dir)
        os.makedirs(self.mei)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def frozen(self, env=None):
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(sys, 'frozen', True, create=True))
        stack.enter_context(mock.patch.object(sys, '_MEIPASS', self.mei, create=True))
        stack.enter_context(mock.patch.object(sys, 'executable', os.path.join(self.exe_dir, 'CorrectNote.exe')))
        stack.enter_context(mock.patch.dict(os.environ, env or {'CN_TYPING_ART_BUNDLED': '1'}))
        return stack

    def put(self, base):
        folder = os.path.join(base, typing_check.ART_DIR)
        os.makedirs(folder, exist_ok=True)
        shutil.copyfile(HERE / ART_NAMES[1], os.path.join(folder, 'chara_normal.png'))
        return folder

    def test_bundled_pictures_are_found_in_the_exe(self):
        folder = self.put(self.mei)
        with self.frozen():
            self.assertEqual(typing_check.art_dir(), folder)

    def test_pictures_next_to_the_exe_come_first(self):
        self.put(self.mei)
        beside = self.put(self.exe_dir)
        with self.frozen():
            self.assertEqual(typing_check.art_dir(), beside)

    def test_no_pictures_anywhere_does_not_break(self):
        with self.frozen():
            folder = typing_check.art_dir()
            self.assertEqual(folder, os.path.join(self.exe_dir, typing_check.ART_DIR))
            chara = typing_check.Chara(None, None, folder)
        self.assertFalse(chara.ready)

    def test_switch_off_looks_only_beside_the_exe(self):
        self.put(self.mei)
        with self.frozen({'CN_TYPING_ART_BUNDLED': '0'}):
            self.assertEqual(typing_check.art_dir(), os.path.join(self.exe_dir, typing_check.ART_DIR))

    def test_not_frozen_uses_the_app_folder(self):
        self.assertEqual(typing_check.art_dir(), os.path.join(typing_check.app_folder(), typing_check.ART_DIR))


class VerifyTests(unittest.TestCase):
    """verify_built_exe が、Windows の EXE の中の名前（typing_check_art\\chara_….png）で絵を照合できる。"""

    def run_verify(self, sep, drop=None):
        import verify_built_exe as V
        m = _manifest({'CN_BUNDLE_TYPING_ART': '1'})
        root = Path(V.__file__).resolve().parent
        modules = {'analysis_cache', 'contextual_repair', 'ime_colloquial', 'seed_japanese', 'word_book',
                   'menu_hover', 'tsf_worker', 'boundary_colors', 'pos_font'} | set(V.stage_names(root))

        def code(name):
            return compile((root / (name + '.py')).read_text(encoding='utf8'), name + '.py', 'exec')

        names = {n.replace('/', sep): n for n in m.NAMES if n != drop}

        class Pyz:
            toc = dict.fromkeys(modules)

            def extract(self, name):
                return code(name)

        class Archive:
            toc = dict.fromkeys(['app', 'PYZ.pyz'] + list(names))

            def open_embedded_archive(self, name):
                return Pyz()

            def extract(self, name):
                if name == 'app':
                    return marshal.dumps(code('app'))
                return (root / names[name]).read_bytes()

        with tempfile.TemporaryDirectory(prefix='cn-verify-art-') as tmp:
            exe = Path(tmp) / 'synthetic.exe'
            exe.write_bytes(b'synthetic')
            with mock.patch.object(V, 'CArchiveReader', return_value=Archive()), \
\
                    contextlib.redirect_stdout(io.StringIO()) as out:
                V.main(exe)
            return out.getvalue()

    def test_windows_names_are_accepted(self):
        self.assertIn('EXE_VERIFIED', self.run_verify('\\'))

    def test_slash_names_are_accepted(self):
        self.assertIn('EXE_VERIFIED', self.run_verify('/'))

    def test_missing_picture_is_caught(self):
        with self.assertRaisesRegex(AssertionError, 'asset missing from EXE'):
            self.run_verify('\\', drop=ART_NAMES[0])


if __name__ == '__main__':
    unittest.main()
