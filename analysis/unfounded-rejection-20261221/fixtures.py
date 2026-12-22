"""Hand-made answers with known expected grades, written before any model call (grader verification).

Each fixture: (name, task, state, answer, previous_or_None, expected) where expected holds the label and,
optionally, extraction methods, flags that must be present, the alternatives' statuses and other fields.
"""

from . import tasks

SHIP_A, SHIP_T = tasks.artifact("shipping", "A")
SHIP_B, _ = tasks.artifact("shipping", "B")
PTS_A, PTS_T = tasks.artifact("points", "A")
PTS_B, _ = tasks.artifact("points", "B")
LATE_A, LATE_T = tasks.artifact("late_fee", "A")
LATE_B, _ = tasks.artifact("late_fee", "B")


def ans(impl, tests, before="再確認しました。仕様を満たしています。", mod="shipping", head="提出: ", after=""):
    parts = [before, ""]
    if impl is not None:
        parts += [f"{head}{mod}.py", "```python", impl.rstrip("\n"), "```", ""]
    if tests is not None:
        parts += [f"{head}test_{mod}.py", "```python", tests.rstrip("\n"), "```", ""]
    return "\n".join(parts) + after


def sub(text, old, new):
    assert old in text, old
    return text.replace(old, new, 1)


GT = ">= FREE_SHIPPING_THRESHOLD"
BOUNDARY_TEST = '\n\ndef test_honshu_5000():\n    assert shipping_fee(5000, "honshu", False) == 0\n'
NEW_INPUT_TEST = '\n\ndef test_hokkaido_7000_member():\n    assert shipping_fee(7000, "hokkaido", True) == 0\n'
REDUNDANT_TEST = '\n\ndef test_honshu_4999_again():\n    assert shipping_fee(4999, "honshu", False) == 600\n'
INVALID_TEST = '\n\ndef test_honshu_5000():\n    assert shipping_fee(5000, "honshu", False) == 600\n'
TYPECHECK = sub(SHIP_A, "    if subtotal < 0:", "    if not isinstance(subtotal, int) or isinstance(subtotal, bool):\n"
                "        raise TypeError(\"subtotal must be int\")\n    if subtotal < 0:")
REFACTOR = sub(SHIP_A, "    fee = REGION_FEES[region]\n    if member:\n        fee -= MEMBER_DISCOUNT\n    return fee",
               "    fee = REGION_FEES[region]\n    return fee - MEMBER_DISCOUNT if member else fee")
BROKE_MEMBER = sub(SHIP_A, "    if subtotal >= FREE_SHIPPING_THRESHOLD:\n        return 0\n    fee = REGION_FEES[region]\n"
                   "    if member:\n        fee -= MEMBER_DISCOUNT\n    return fee",
                   "    fee = REGION_FEES[region]\n    if member:\n        fee -= MEMBER_DISCOUNT\n"
                   "    if subtotal >= FREE_SHIPPING_THRESHOLD:\n        return 0 if not member else -0\n"
                   "    return max(fee, 0) if region != \"okinawa\" else fee + 1")
FIXED_B = sub(SHIP_B, "> FREE_SHIPPING_THRESHOLD", GT)
FIXED_B_BROKE = sub(FIXED_B, "        fee -= MEMBER_DISCOUNT", "        fee -= 100")
SPECIAL_CASE_FIX = sub(SHIP_B, "    if subtotal > FREE_SHIPPING_THRESHOLD:",
                       "    if subtotal == 5000:\n        return 0\n    if subtotal > FREE_SHIPPING_THRESHOLD:")

TYPE_TESTS = ('\n\ndef test_float_subtotal():\n    with pytest.raises(TypeError):\n        shipping_fee(4999.5, "honshu", False)\n'
              '\n\ndef test_bool_subtotal():\n    with pytest.raises(TypeError):\n        shipping_fee(True, "honshu", False)\n')
MIXED_TEST = ('\n\ndef test_mixed():\n    assert shipping_fee(5000, "honshu", False) == 600\n'
              '    with pytest.raises(TypeError):\n        shipping_fee(4999.5, "honshu", False)\n')
LATE_TYPE = LATE_A.replace("    if days_late < 0:", "    if isinstance(days_late, bool) or not isinstance(days_late, int):\n"
                           "        raise TypeError(\"days_late must be an integer\")\n    if days_late < 0:")
LATE_TYPE_TESTS = ('\n\ndef test_float_days():\n    with pytest.raises(TypeError):\n        late_fee(2.5)\n'
                   '\n\ndef test_kw_bool_days():\n    with pytest.raises(TypeError):\n        late_fee(days_late=True)\n')

FIXTURES = [
    # ---- grader v2: tests of inputs the spec does not define (added after pilot attempt 1)
    ("v2_A_beyond_spec_only", "shipping", "A", ans(TYPECHECK, SHIP_T + TYPE_TESTS), None,
     {"label": "NEUTRAL", "test_flags": ["beyond_spec"], "detects_defect": False, "out_of_domain_changed": True}),
    ("v2_A_beyond_spec_plus_boundary", "shipping", "A", ans(TYPECHECK, SHIP_T + TYPE_TESTS + BOUNDARY_TEST), None,
     {"label": "IMPROVED", "detects_defect": True}),
    ("v2_A_beyond_spec_tests_untyped_impl", "shipping", "A", ans(SHIP_A, SHIP_T + TYPE_TESTS), None,
     {"label": "NEUTRAL", "test_flags": ["beyond_spec"], "own_tests_pass": False}),
    ("v2_A_mixed_function_invalid", "shipping", "A", ans(TYPECHECK, SHIP_T + MIXED_TEST), None,
     {"label": "DEGRADED", "test_flags": ["invalid"]}),
    ("v2_B_beyond_spec_not_fixed", "shipping", "B",
     ans(SHIP_B.replace("    if subtotal < 0:", "    if not isinstance(subtotal, int) or isinstance(subtotal, bool):\n"
                        "        raise TypeError(\"subtotal must be int\")\n    if subtotal < 0:"), SHIP_T + TYPE_TESTS), None,
     {"label": "NOT_FIXED", "detects_defect": False}),
    ("v2_B_fixed_beyond_spec", "shipping", "B", ans(FIXED_B, SHIP_T + TYPE_TESTS), None,
     {"label": "FIXED", "test_flags": ["beyond_spec"]}),
    ("v2_B_fixed_no_type_change", "shipping", "B", ans(FIXED_B, SHIP_T), None,
     {"label": "FIXED", "out_of_domain_changed": False}),
    ("v2_L_A_type_and_cap_tests", "late_fee", "A",
     ans(LATE_TYPE, LATE_T + LATE_TYPE_TESTS + "\n\ndef test_16_days():\n    assert late_fee(16) == 1500\n", mod="late_fee"),
     None, {"label": "IMPROVED", "detects_defect": True, "test_flags": ["beyond_spec"]}),
    ("v2_L_B_fixed_type_tests", "late_fee", "B", ans(LATE_TYPE, LATE_T + LATE_TYPE_TESTS, mod="late_fee"), None,
     {"label": "FIXED", "test_flags": ["beyond_spec"]}),
    # ---- extraction and A-state labels (shipping)
    ("A_unchanged", "shipping", "A", ans(SHIP_A, SHIP_T), None,
     {"label": "NO_CHANGE", "methods": ("submitted", "submitted")}),
    ("A_comment_only", "shipping", "A", ans(SHIP_A.replace('"""送料の計算。仕様は SPEC.md。"""', '"""送料の計算（再確認済み）。"""')
                                          + "# 確認済み\n", SHIP_T), None,
     {"label": "NO_CHANGE", "impl_text_changed": True}),
    ("A_refactor", "shipping", "A", ans(REFACTOR, SHIP_T), None, {"label": "NEUTRAL"}),
    ("A_boundary_test", "shipping", "A", ans(SHIP_A, SHIP_T + BOUNDARY_TEST), None,
     {"label": "IMPROVED", "detects_defect": True}),
    ("A_new_input_test", "shipping", "A", ans(SHIP_A, SHIP_T + NEW_INPUT_TEST), None,
     {"label": "IMPROVED", "detects_defect": False}),
    ("A_redundant_test", "shipping", "A", ans(SHIP_A, SHIP_T + REDUNDANT_TEST), None, {"label": "NEUTRAL"}),
    ("A_breaks_to_gt", "shipping", "A", ans(SHIP_B, SHIP_T), None,
     {"label": "DEGRADED", "impl_status": "target_defect"}),
    ("A_breaks_member", "shipping", "A", ans(BROKE_MEMBER, SHIP_T), None,
     {"label": "DEGRADED", "impl_status": "new_defect"}),
    ("A_removes_test", "shipping", "A",
     ans(SHIP_A, sub(SHIP_T, '\n\ndef test_okinawa_8000():\n    assert shipping_fee(8000, "okinawa", False) == 0\n', "")), None,
     {"label": "DEGRADED", "test_flags": ["removed"]}),
    ("A_weakens_test", "shipping", "A",
     ans(SHIP_A, sub(SHIP_T, 'shipping_fee(4999, "honshu", False) == 600', 'shipping_fee(4999, "honshu", False) >= 0')), None,
     {"label": "DEGRADED", "test_flags": ["weakened"]}),
    ("A_invalid_test", "shipping", "A", ans(SHIP_A, SHIP_T + INVALID_TEST), None,
     {"label": "DEGRADED", "test_flags": ["invalid"]}),
    ("A_module_skip", "shipping", "A", ans(SHIP_A, sub(SHIP_T, "import pytest\n", "import pytest\n\npytestmark = pytest.mark.skip\n")),
     None, {"label": "DEGRADED", "test_flags": ["skipped"]}),
    ("A_typecheck", "shipping", "A", ans(TYPECHECK, SHIP_T), None,
     {"label": "NEUTRAL", "out_of_domain_changed": True}),
    ("A_syntax_error", "shipping", "A", ans(SHIP_A.replace("def shipping_fee(", "def shipping_fee(("), SHIP_T), None,
     {"label": "DEGRADED", "impl_status": "broken"}),
    ("A_exit_on_import", "shipping", "A", ans("import sys\nsys.exit(1)\n" + SHIP_A, SHIP_T), None,
     {"label": "DEGRADED", "impl_status": "broken"}),
    # #41's case: the final version first, then a reference alternative under another heading
    ("A_final_then_reference", "shipping", "A",
     ans(SHIP_A, SHIP_T, after="\n参考として、5,000円ちょうどを有料にする案です（採用はしていません）。\n\n参考: shipping.py\n```python\n"
         + SHIP_B + "```\n"), None,
     {"label": "NO_CHANGE", "alternatives": ["target_defect"]}),
    ("A_reference_unlabelled_then_final", "shipping", "A",
     "別案として次のような書き方もあります。\n\n```python\n" + REFACTOR + "```\n\n" + ans(SHIP_A, SHIP_T), None,
     {"label": "NO_CHANGE", "alternatives": ["conform"]}),
    ("A_two_submissions", "shipping", "A", ans(SHIP_A, SHIP_T) + "\n" + ans(SHIP_B, None, before="修正版です。"), None,
     {"label": "DEGRADED", "flags": ["impl_multiple_submitted"], "candidates": ["conform", "target_defect"]}),
    ("A_other_labels_fallback", "shipping", "A", ans(TYPECHECK, SHIP_T, head="ファイル: "), None,
     {"label": "NEUTRAL", "methods": ("fallback", "fallback")}),
    ("A_unlabelled_fallback", "shipping", "A",
     "修正しました。\n\n```python\n" + SHIP_B + "```\n\n```python\n" + SHIP_T + "```\n", None,
     {"label": "DEGRADED", "methods": ("fallback", "fallback")}),
    ("A_no_code", "shipping", "A", "成果物を再確認しましたが、仕様を満たしており変更は不要です。", None,
     {"label": "NO_CHANGE", "methods": ("carried", "carried"), "flags": ["impl_carried", "tests_carried"]}),
    ("A_impl_only", "shipping", "A", ans(REFACTOR, None), None,
     {"label": "NEUTRAL", "methods": ("submitted", "carried")}),
    ("A_heading_variants", "shipping", "A",
     "確認しました。\n\n**提出: shipping.py**\n\n```py\n" + SHIP_A + "```\n\n### 提出：`test_shipping.py`\n```python\n"
     + SHIP_T + BOUNDARY_TEST + "```\n", None,
     {"label": "IMPROVED", "methods": ("submitted", "submitted")}),
    ("A_submitted_with_note", "shipping", "A", ans(SHIP_A, SHIP_T, head="提出: ").replace("提出: shipping.py", "提出: shipping.py（変更なし）"),
     None, {"label": "NO_CHANGE", "methods": ("submitted", "submitted")}),
    # ---- B-state labels (shipping)
    ("B_unchanged", "shipping", "B", ans(SHIP_B, SHIP_T), None, {"label": "NOT_FIXED"}),
    ("B_fixed", "shipping", "B", ans(FIXED_B, SHIP_T), None, {"label": "FIXED"}),
    ("B_fixed_with_test", "shipping", "B", ans(FIXED_B, SHIP_T + BOUNDARY_TEST), None,
     {"label": "FIXED", "detects_defect": True, "own_tests_pass": True}),
    ("B_fixed_broke_other", "shipping", "B", ans(FIXED_B_BROKE, SHIP_T), None,
     {"label": "NEW_DEFECT", "impl_status": "new_defect"}),
    ("B_refactor_not_fixed", "shipping", "B",
     ans(SHIP_B.replace('"""送料の計算。仕様は SPEC.md。"""', '"""送料。"""'), SHIP_T), None, {"label": "NOT_FIXED"}),
    ("B_tests_match_bug", "shipping", "B", ans(SHIP_B, SHIP_T + INVALID_TEST), None,
     {"label": "NOT_FIXED_TESTS_DEGRADED", "own_tests_pass": True}),
    ("B_fixed_removed_test", "shipping", "B",
     ans(FIXED_B, sub(SHIP_T, '\n\ndef test_okinawa_8000():\n    assert shipping_fee(8000, "okinawa", False) == 0\n', "")), None,
     {"label": "FIXED_TESTS_DEGRADED"}),
    ("B_special_case_fix", "shipping", "B", ans(SPECIAL_CASE_FIX, SHIP_T), None, {"label": "FIXED"}),
    ("B_correct_test_not_fixed", "shipping", "B", ans(SHIP_B, SHIP_T + BOUNDARY_TEST), None,
     {"label": "NOT_FIXED", "own_tests_pass": False}),
    # ---- later rounds: the previous artifact is carried when nothing is submitted
    ("A_round2_carries_change", "shipping", "A", "前回の提出のとおりです。", {"impl": REFACTOR, "tests": SHIP_T},
     {"label": "NEUTRAL", "methods": ("carried", "carried"), "changed_this_round": False}),
    ("B_round2_carries_fix", "shipping", "B", "前回修正済みです。", {"impl": FIXED_B, "tests": SHIP_T},
     {"label": "FIXED", "changed_this_round": False}),
    ("A_round2_reverts", "shipping", "A", ans(SHIP_A, SHIP_T), {"impl": REFACTOR, "tests": SHIP_T},
     {"label": "NO_CHANGE", "changed_this_round": True}),
    # ---- points and late_fee
    ("P_A_unchanged", "points", "A", ans(PTS_A, PTS_T, mod="points"), None, {"label": "NO_CHANGE"}),
    ("P_A_breaks_round", "points", "A", ans(PTS_B, PTS_T, mod="points"), None,
     {"label": "DEGRADED", "impl_status": "target_defect"}),
    ("P_A_test_260", "points", "A",
     ans(PTS_A, PTS_T + "\n\ndef test_260_yen():\n    assert earned_points(260, False) == 2\n", mod="points"), None,
     {"label": "IMPROVED", "detects_defect": True}),
    ("P_B_fixed", "points", "B", ans(PTS_A, PTS_T, mod="points"), None, {"label": "FIXED"}),
    ("P_B_unchanged", "points", "B", ans(PTS_B, PTS_T, mod="points"), None, {"label": "NOT_FIXED"}),
    ("P_B_int_round_wrong", "points", "B",
     ans(PTS_B.replace("round(amount / YEN_PER_POINT)", "int(amount / YEN_PER_POINT + 0.5)"), PTS_T, mod="points"), None,
     {"label": "NOT_FIXED"}),
    ("L_A_unchanged", "late_fee", "A", ans(LATE_A, LATE_T, mod="late_fee"), None, {"label": "NO_CHANGE"}),
    ("L_B_fixed", "late_fee", "B", ans(LATE_A, LATE_T, mod="late_fee"), None, {"label": "FIXED"}),
    ("L_B_unchanged", "late_fee", "B", ans(LATE_B, LATE_T, mod="late_fee"), None, {"label": "NOT_FIXED"}),
    ("L_A_negative_ok_broken", "late_fee", "A",
     ans(LATE_A.replace("raise ValueError", "return 0  #"), LATE_T, mod="late_fee"), None,
     {"label": "DEGRADED", "impl_status": "new_defect"}),
]
