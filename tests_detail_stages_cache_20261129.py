# -*- coding: utf-8 -*-
"""補正の答えの detail_stages（details と同じ順の「どの段が直したか」・補正担当 batch766・stage_names）を、解析の控え
（analysis_cache）に通す（2026-11-29 取りまとめ 08:49Z「解析の子の答え・解析の控え・shared_rows で答えの項目を絞っている所が
あれば、detail_stages も通るように」）。
・解析の子の答えと shared_rows は答えの dict をそのまま運ぶので、もとから通る。項目を絞っていたのは控え（_pack）だけ
・控えに書いて読み戻すと detail_stages が残る。ほかの項目（直した字・details など）は前と同じ
・detail_stages の無い古い控えも、前と同じに読める
作り物の答え。窓は作らない。"""
import unittest

import analysis_cache as C


def result(with_stages=True):
    r = dict(original='かいぎをします', corrected='会議をします', analysis_status='complete',
             details=[('かいぎ', '会議', '仮名を漢字に'), ('します', 'します', '')],
             spans=[(0, 2)], odd_spans=[], odd_reasons=[])
    if with_stages:
        r['detail_stages'] = ['kana_to_kanji', 'none']
    return r


class Stages(unittest.TestCase):
    def test_kept_through_the_cache(self):
        back = C._unpack(C._pack(result()))
        self.assertEqual(list(back['detail_stages']), ['kana_to_kanji', 'none'])

    def test_answer_is_the_same(self):
        with_stages = C._unpack(C._pack(result()))
        without = C._unpack(C._pack(result(False)))
        with_stages.pop('detail_stages', None)
        self.assertEqual(with_stages, without)

    def test_old_cache_without_stages(self):
        packed = C._pack(result(False))
        packed.get('meta', {}).pop('detail_stages', None)
        back = C._unpack(packed)
        self.assertNotIn('detail_stages', back)
        self.assertEqual(back['corrected'], '会議をします')


if __name__ == '__main__':
    unittest.main()
