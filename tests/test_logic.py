#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""無畫面邏輯測試 · Headless logic tests

直接以 `python tests/test_logic.py` 執行（無需 pytest、無需開視窗）。
Run with `python tests/test_logic.py` — no pytest, no window needed.

驗證三件事 · Three things are checked:
1. 完全不操作時，失誤累積到 3 次會結束遊戲。
   Left alone, the game must end after three misses.
2. 貪心「完美玩家」跑 4000 ticks 不應失誤，且分數持續增加。
   A greedy perfect player must survive 4000 ticks with zero misses and a rising score.
3. 升級節奏：分數每 10 分升一級，難度參數不超出上下限。
   Levelling: one level per 10 points, and difficulty params stay inside their clamps.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import manhole as m  # noqa: E402

LEFT_CENTER = (m.GAP_LEFT_X[0] + m.GAP_LEFT_X[1]) / 2.0
RIGHT_CENTER = (m.GAP_RIGHT_X[0] + m.GAP_RIGHT_X[1]) / 2.0


def _gap_for(w):
    """火柴人下一個會踩到的缺口 · the next gap this walker will reach."""
    cands = []
    if not w.scored_gaps[0]:
        d = (LEFT_CENTER - w.x) * w.direction
        if d > -m.GAP_NEAR_MARGIN:
            cands.append((d, m.POS_UL if w.bridge == 0 else m.POS_LL))
    if not w.scored_gaps[1]:
        d = (RIGHT_CENTER - w.x) * w.direction
        if d > -m.GAP_NEAR_MARGIN:
            cands.append((d, m.POS_UR if w.bridge == 0 else m.POS_LR))
    cands.sort()
    return cands[0] if cands else None


def test_idle_run_ends_after_three_misses():
    logic = m.ManholeGameLogic("A")
    for _ in range(600):
        logic.step()
        if logic.game_over:
            break
    assert logic.game_over, "idle run should end in GAME OVER"
    assert logic.misses == logic.max_misses, "game over must happen at exactly max_misses"


def test_greedy_player_never_misses():
    logic = m.ManholeGameLogic("A")
    for _ in range(4000):
        if logic.game_over:
            break
        best = None
        for w in logic.walkers:
            if w.falling:
                continue
            gap = _gap_for(w)
            if gap is None:
                continue
            dist, pos = gap
            if best is None or dist < best[0]:
                best = (dist, pos)
        if best:
            logic.set_plank(best[1])
        logic.step()

    assert not logic.game_over, "a perfect player should not lose"
    assert logic.misses == 0, "a perfect player should never miss"
    assert logic.score > 200, "score should keep climbing, got %d" % logic.score


def test_level_and_difficulty_clamps():
    logic = m.ManholeGameLogic("A")
    logic.score = 0
    events = {"scored": False, "level_up": False}
    for _ in range(25):
        logic._add_score(events)
    assert logic.level == 1 + 25 // 10, "level must be 1 + score // 10"

    for lv in (1, 5, 10, 40):
        logic.level = lv
        max_walkers, interval, speed = logic.get_level_params()
        assert 3 <= max_walkers <= 7, "max_walkers out of range"
        assert 0.2 - 1e-9 <= interval <= 1.0 + 1e-9, "gap interval out of range"
        assert 3.8 - 1e-9 <= speed <= 7.2 + 1e-9, "speed out of range"

    logic.mode = "B"
    logic.level = 1
    assert logic._get_base_level() == 3, "mode B must start two levels higher"


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS  %s" % t.__name__)
    print("\n%d test(s) passed." % len(tests))


if __name__ == "__main__":
    main()
