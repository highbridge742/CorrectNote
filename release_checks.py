# CorrectNote — Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""Release gate for editor operations, startup and bundled resources on Windows.

Correction quality remains a separate, explicitly non-gating report. A successful
run of this script does not mean that ci_smoke_test.py passed.
"""
import os
import sys
import unittest
from pathlib import Path

# 試験の中では外の窓へキーもクリップボードの貼り付けも送らない（文変換・quick_return の門・2026-10-27）。
# 子のプロセスの試験にも引き継がれる
os.environ['CORRECTNOTE_NO_EXTERNAL_PASTE'] = '1'


def main():
    if sys.platform != 'win32':
        raise SystemExit('Release checks require Windows; no GUI tests were run.')
    import morphology
    import public_nominal_cache
    from bundle_manifest import NAMES
    root = Path(__file__).resolve().parent
    assert morphology.HAS_JANOME, 'The bundled native dictionary is required'
    assert public_nominal_cache.available(), 'Public nominal cache is stale'
    for name in NAMES:
        assert (root/name).is_file(), ('Missing bundled resource', name)
    names = [
        'tests_mixed_nominal_argument',
        'tests_mixed_nominal_independent',
        'tests_mixed_choice_scope',
        'tests_native_pronoun_written',
        'tests_native_pronoun_case_frame',
        'tests_ime_first_case_contracts',
        'tests_ime_pair_prefix',
        'tests_boundary_colors',
        'tests_gui_fonts',
        'tests_pos_font',
        'tests_text_navigation',
        'tests_boundary_colors_gui',
        'tests_memory_usage',
        'tests_memory_usage_runtime',
        'tests_gui_dropdown_height',
        'tests_long_literal_rows',
        'tests_text_unwrapped_gui',
        'tests_text_elided_gui',
        'tests_gui_quick_long',
        'tests_gui_encoded_paste',
        'tests_equal_text_positions',
        'tests_data_uri_literals',
        'tests_bulk_preview_positions',
        'tests_ruler_rows',
        'tests_ruler_rows_app',
        'tests_gui_link_native_states',
        'tests_wheel_glide',
        'tests_gui_literal_cancel',
        'tests_literal_lines',
        'tests_selection_clipboard',
        'tests_gui_ui_polish',
        'tests_toolbar_preferences',
        'tests_text_format',
        'tests_editor_guides',
        'tests_pending_rows',
        'tests_gui_pending_rows',
        'tests_text_links',
        'tests_text_links_gui',
        'tests_recent_files',
        'tests_undo_feedback',
        'tests_gui_undo_feedback',
        'tests_scroll_inertia',
        'tests_gui_wheel_options',
        'tests_quick_selection',
        'tests_gui_quick_selection',
        'tests_selection_native',
        'tests_selection_dispatch',
        'tests_quick_input_pause.QuickInputPauseTests',
        'tests_quick_idle_prewarm',
        'tests_gui_quick_idle',
        'tests_source_alignment_cancellation',
        'tests_source_alignment_containment',
        'tests_source_alignment_bound',
        'tests_source_alignment_independent_review',
        'tests_native_cancellation',
        'tests_request_polling',
        'tests_quick_row_reuse',
        'tests_gui_quick_rows',
        'tests_background_cancellation',
        'tests_headless_entry',
        'tests_gui_background_cancellation',
        'tests_ci_runner',
        'tests_exe_verification',
        # 補正の外の段が EXE と解析の控えの指紋から抜けない（2026-12-03・R-20261203-07）
        'tests_stage_bundle_20261203.StageBundleTests',
        'tests_toolbar_wordbook',
        'tests_word_book_native',
        'tests_word_book_caption',
        'tests_word_book_insert',
        'tests_quick_input_layout',
        'tests_ime_emoji',
        'tests_emoji_color',
        'tests_emoji_room_20261017',
        # ローマ字の基本の入力（xtu・ltsu・n'・vu・BackSpace・IME と同じ決まり）を公開に必須の検査に（2026-11-26・AI分析 11-25 版 第3章の5）
        'tests_romaji_table_20261126',
        'tests_input_record_20261125',
        'tests_navigation_margins',
        'tests_quick_return',
        'tests_bulk_insert',
        'tests_gui_bookmarks',
        'tests_gui_operation_followups',
        'tests_context_prepare',
        'tests_input_priority',
        'tests_startup_preparation',
        'tests_initial_worker_reuse',
        'tests_input_pending',
        'tests_input_pause',
        'tests_gui_input_pause',
        'tests_quick_navigation_scope',
        'tests_word_loading_cancel',
        'tests_dictionary_reader',
        'tests_ime_poll_sharing',
        'tests_ime_language',
        'tests_ime_session',
        'tests_ime_lazy_search',
        'tests_tsf_worker_connection',
        'tests_tsf_connection_failures',
        'tests_worker_scopes',
        'tests_worker_prewarm',
        'tests_idle_prewarm',
        'tests_worker_reading_state',
        'tests_candidate_cache_state',
        'tests_quick_ime',
        'tests_gui_progress_quick',
        'tests_gui_footer_completion',
        'tests_editor_operations',
        'tests_bracket_composition',
        'tests_gui_startup',
        'tests_unicode_undo',
        'tests_gui_features',
        'tests_gui_shortcuts_menu',
        'tests_gui_editing.EditingTkTests',
        'tests_gui_editing.HalfwidthAutofixTkTests',
        'tests_gui_editing.CrossTabQuoteTests',
        'tests_gui_quote_continuation',
    ]
    # Subclasses add contracts but also inherit tests already selected above.
    import tests_gui_editing
    for case in (tests_gui_editing.QuickSentEnterTests, tests_gui_editing.QuoteEnterCommandTests):
        names.extend('tests_gui_editing.'+case.__name__+'.'+name for name in vars(case)
                     if name.startswith('test_'))
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    from ci_runner import Checks
    result = Checks().run_suite(suite)
    if not result.wasSuccessful():
        return 1
    print('RELEASE_OPERATIONS_OK: correction-quality suite is a separate report.', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
