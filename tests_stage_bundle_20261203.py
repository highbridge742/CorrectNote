# CorrectNote — Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""補正の外の段（correction_entry.STAGES）が EXE と解析の控えの指紋から抜けないことの試験（2026-12-03・R-20261203-07）。

STAGES の段は名前の字から __import__(name) で読む。PyInstaller も解析の控えの指紋（analysis_cache._engine_source_files）も
「import 名前」と書いた行をたどるので、名前の字だけの段は EXE に入らず、指紋にも入らなかった（12-01 のビルドで 48 段の
うち 37 段が EXE に無く、読めない段は黙って飛ばされていた）。

  StageBundleTests       軽い試験（画面なし・辞書なし）。公開前の検査（release_checks.py）に入れる
  InstalledStagesTests   本物の correction_entry を読む試験（辞書の在る所だけ。重いので検査の担当が PC で回す）
"""
import ast
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _entry_tree():
    return ast.parse((ROOT / 'correction_entry.py').read_text(encoding='utf-8'))


def stage_names():
    for node in _entry_tree().body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'STAGES' for t in node.targets):
            return [name for name, _purpose in ast.literal_eval(node.value)]
    raise AssertionError('STAGES was not found in correction_entry.py')


def static_imports():
    found = set()
    for node in ast.walk(_entry_tree()):
        if isinstance(node, ast.Import):
            found.update(alias.name.split('.')[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split('.')[0])
    return found


class StageBundleTests(unittest.TestCase):
    def test_stage_list_is_not_empty_and_has_no_repeats(self):
        names = stage_names()
        self.assertGreaterEqual(len(names), 48)
        self.assertEqual(len(names), len(set(names)))

    def test_every_stage_file_exists(self):
        missing = [name for name in stage_names() if not (ROOT / (name + '.py')).is_file()]
        self.assertEqual(missing, [])

    def test_every_stage_has_an_import_line(self):
        """PyInstaller がたどれるように、段は correction_entry.py に import の行でも書いてある。"""
        missing = sorted(set(stage_names()) - static_imports())
        self.assertEqual(missing, [], 'correction_entry._stage_modules_for_bundle に import の行が無い段')

    def test_cache_fingerprint_sees_every_stage(self):
        """段のファイルだけを差し替えた時も、解析の控えが外れる。"""
        import analysis_cache
        seen = {entry[0] for entry in analysis_cache._engine_source_files(str(ROOT))}
        # 答えを変えないと決めて指紋から外してある物（usage_counts は数えるだけ）は見ない
        skipped = set(analysis_cache._ENGINE_SOURCES_UI) | set(analysis_cache._ENGINE_SOURCES_NOT_RESULTS)
        missing = [name for name in stage_names() if name + '.py' not in seen and name not in skipped]
        self.assertEqual(missing, [], '解析の控えの指紋に入っていない段')

    def test_a_stage_that_cannot_be_installed_is_recorded(self):
        """読めない段は飛ばすが、名前とエラーの種類を FAILED_STAGES に残す（黙って捨てない）。"""
        tree = _entry_tree()
        body = [node for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name == '_install_stages']
        self.assertEqual(len(body), 1)
        space = {'STAGES': (), 'FAILED_STAGES': []}
        exec(compile(ast.Module(body=body, type_ignores=[]), 'correction_entry.py', 'exec'), space)
        done = space['_install_stages']((('cn_no_such_stage_20261203', 'ない段'), ('os', 'install の無い物')))
        self.assertEqual(done, [])
        self.assertEqual(space['FAILED_STAGES'],
                         [('cn_no_such_stage_20261203', 'ModuleNotFoundError'), ('os', 'AttributeError')])

    def test_exe_verifier_reads_the_same_stage_list(self):
        import verify_built_exe
        self.assertEqual(verify_built_exe.stage_names(ROOT), stage_names())


@unittest.skipUnless((ROOT / 'seed_japanese.txt.gz').is_file() and os.environ.get('CN_STAGE_BUNDLE_FULL') != '0',
                     '辞書の在る所だけ')
class InstalledStagesTests(unittest.TestCase):
    def test_every_stage_is_installed(self):
        import correction_entry
        self.assertEqual(correction_entry.FAILED_STAGES, [])
        self.assertEqual(list(correction_entry.INSTALLED_STAGES), stage_names())


if __name__ == '__main__':
    unittest.main()
