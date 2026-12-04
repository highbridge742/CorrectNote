# -*- coding: utf-8 -*-
"""解析の控えの「エンジンの指紋」から、補正の答えに関わらないファイルを外す（2026-11-29 16:06Z うにさん「挙動は、処理を軽くできる
ところがないか検討して」・CN_ENGINE_STAMP_TRIM）。
指紋は補正の原型ファイル（とそれが import するファイル）と同梱の表の中身から作り、1字でも変わると全部のタブの控えを捨てて全行を
解き直す（裏の子が 19タブで数分 CPU を使う）。11-29 は、補正に関わらない挙動側の直し（ime_burst・確定の受付・控えの書き出し）と、
タイピング検査の例文（typing_check_samples.txt）を書き換えるたびに、うにさんのアプリが起動のたびに全部を解き直していた。
・外す: 子の窓のメッセージの受け渡し（tsf_worker）・IME の確定の知らせの見張り（ime_burst）・確定の受付の決め方（ime_intake_core）・入力中のマウスの矢印（typing_pointer）・
  黙って捨てたエラーの数え（quiet_errors）・ファイルの同じかの比べ（file_same）・タイピング検査の例文と読みの表
・外したファイルの先（それが import するファイル）はたどらない（どれも補正の原型を import しない）
CN_ENGINE_STAMP_TRIM=0 で前の形（全部入れる）。作り物のフォルダ。"""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import analysis_cache as C


class Trim(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-stamp-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        files = {
            'correction_entry.py': 'import corrector\nimport ime_burst\nfrom quiet_errors import note\n',
            'corrector.py': 'import word_table\n',
            'analysis_worker.py': 'import typing_pointer\nimport file_same\nimport ime_intake_core\nimport tsf_worker\n',
            'tsf_worker.py': 'import queue\n',
            'word_table.py': 'X = 1\n',
            'ime_burst.py': 'import time\n',
            'ime_intake_core.py': 'import os\n',
            'typing_pointer.py': 'import os\n',
            'quiet_errors.py': 'import os\n',
            'file_same.py': 'import os\n',
            'typing_check_samples.txt': '例文\n',
            'typing_check_readings.json': '{}',
            'seed_japanese.txt.gz': 'x' * 16,
        }
        for name, text in files.items():
            with open(os.path.join(self.dir, name), 'w', encoding='utf-8') as f:
                f.write(text)
        p = mock.patch.object(C, '_ENGINE_SOURCES_LISTED', ())
        p.start()
        self.addCleanup(p.stop)
        import bundle_manifest
        q = mock.patch.object(bundle_manifest, 'NAMES',
                              ('typing_check_samples.txt', 'typing_check_readings.json', 'seed_japanese.txt.gz'))
        q.start()
        self.addCleanup(q.stop)

    def names(self, switch):
        with mock.patch.dict(os.environ, {'CN_ENGINE_STAMP_TRIM': switch}):
            return {row[0] for row in C._engine_source_files(self.dir)}

    def test_behaviour_files_are_left_out(self):
        got = self.names('')
        for name in ('correction_entry.py', 'corrector.py', 'analysis_worker.py', 'word_table.py', 'seed_japanese.txt.gz'):
            self.assertIn(name, got)
        for name in ('ime_burst.py', 'ime_intake_core.py', 'typing_pointer.py', 'quiet_errors.py', 'file_same.py', 'tsf_worker.py',
                     'typing_check_samples.txt', 'typing_check_readings.json'):
            self.assertNotIn(name, got)

    def test_switch_off_keeps_everything(self):
        got = self.names('0')
        for name in ('ime_burst.py', 'typing_pointer.py', 'typing_check_samples.txt'):
            self.assertIn(name, got)


if __name__ == '__main__':
    unittest.main()
