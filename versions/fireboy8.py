#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Game & Watch: MANHOLE (1981) 復刻版 - 火柴人過兩座小橋
使用 Python 內建 tkinter 開發（Windows / macOS 標準安裝即內建；Linux 可安裝 python3-tk）。

操作方式：
- [← Left]：橋板向左軌跡移動
- [→ Right]：橋板向右軌跡移動
- [↑ Up]：橋板向上軌跡移動
- [↓ Down]：橋板向下軌跡移動
- 滑鼠點擊四個紅色按鈕：直接定位到對應缺口
- [空白鍵 Space]：暫停 / 繼續 / 結束後重新開始
- 升級提示畫面：按任意鍵或點擊繼續
"""

import io
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple

try:
    import tkinter as tk
except ImportError:
    tk = None

try:
    import winsound
except ImportError:
    winsound = None


# ─── 遊戲常數與配色（還原 1981 Game & Watch 質感） ───────────────────────────
CASING_OUTER = "#4A2C1D"       # 深棕外框
CASING_FACE = "#E6DEC8"        # 米白金拉絲面板
CASING_INNER_BEZEL = "#C7BEA4" # 螢幕內凹邊框
LCD_BG = "#9FA88F"             # 經典灰綠 LCD 底色
LCD_GHOST = "#8E977F"          # 未點亮 LCD 暗影段
LCD_INK = "#1D2219"            # 點亮 LCD 深黑墨色
BTN_RED = "#C82824"            # 經典紅色圓形按鍵
BTN_RED_ACTIVE = "#E6453F"
BTN_SILVER = "#A8A598"         # GAME A / B 功能鍵

# 畫面更新間隔（毫秒），用於換算秒數與 ticks
FRAME_MS = 45
TICKS_PER_SEC = 1000.0 / FRAME_MS

# 橋樑與缺口座標（相對於 LCD 畫布 520x290）
LCD_W = 520
LCD_H = 290

# 上橋與下橋的 Y 基準線（火柴人腳底踩踏線）
UPPER_BRIDGE_Y = 122
LOWER_BRIDGE_Y = 228

# 每條橋有兩個缺口（左缺口、右缺口），X 範圍
GAP_LEFT_X = (145, 205)   # 寬度 60
GAP_RIGHT_X = (315, 375)  # 寬度 60

# 判定「位於缺口旁」的緩衝寬度（避免兩個火柴人一前一後太接近缺口）
GAP_NEAR_MARGIN = 18

# 四個缺口位置代碼
POS_UL = "UL"  # 上橋左缺口
POS_LL = "LL"  # 下橋左缺口
POS_UR = "UR"  # 上橋右缺口
POS_LR = "LR"  # 下橋右缺口

GAP_COORDS = {
    POS_UL: (GAP_LEFT_X[0], UPPER_BRIDGE_Y, GAP_LEFT_X[1]),
    POS_LL: (GAP_LEFT_X[0], LOWER_BRIDGE_Y, GAP_LEFT_X[1]),
    POS_UR: (GAP_RIGHT_X[0], UPPER_BRIDGE_Y, GAP_RIGHT_X[1]),
    POS_LR: (GAP_RIGHT_X[0], LOWER_BRIDGE_Y, GAP_RIGHT_X[1]),
}

# 四個方向鍵對應的橋板移動軌跡（current_pos -> next_pos）
TRAJECTORY_MAP: Dict[str, Dict[str, str]] = {
    "Left": {
        POS_UR: POS_UL,
        POS_LR: POS_LL,
        POS_UL: POS_UL,
        POS_LL: POS_LL,
    },
    "Right": {
        POS_UL: POS_UR,
        POS_LL: POS_LR,
        POS_UR: POS_UR,
        POS_LR: POS_LR,
    },
    "Up": {
        POS_LL: POS_UL,
        POS_LR: POS_UR,
        POS_UL: POS_UL,
        POS_UR: POS_UR,
    },
    "Down": {
        POS_UL: POS_LL,
        POS_UR: POS_LR,
        POS_LL: POS_LL,
        POS_LR: POS_LR,
    },
}

MODIFIER_KEYS = {
    "Shift_L", "Shift_R", "Control_L", "Control_R",
    "Alt_L", "Alt_R", "Meta_L", "Meta_R", "Caps_Lock", "Num_Lock", "Scroll_Lock"
}


def _gap_center(pos: str) -> Tuple[float, float]:
    gx1, gy, gx2 = GAP_COORDS[pos]
    return ((gx1 + gx2) / 2.0, float(gy))


class SoundEngine:
    """純標準庫合成音效引擎：1=行走節奏, 2=觸碰橋板, 3=跌落, 4=過關, 5=結束"""

    def __init__(self, root: Optional["tk.Tk"] = None, enabled: bool = True):
        self.root = root
        self.enabled = enabled
        self._sample_rate = 22050
        self._temp_dir = tempfile.mkdtemp(prefix="manhole_sfx_")
        self._wav_paths: Dict[int, str] = {}
        self._last_step_play = 0.0
        self._player_cmd = self._detect_player()
        self._build_sounds()

    def _detect_player(self) -> Optional[List[str]]:
        if winsound is not None:
            return ["winsound"]
        for cmd in ("afplay", "aplay", "paplay", "ffplay"):
            path = shutil.which(cmd)
            if path:
                if cmd == "ffplay":
                    return [path, "-nodisp", "-autoexit", "-loglevel", "quiet"]
                return [path]
        return None

    def _synth_tone_bytes(self, notes: List[Tuple[float, float, float]]) -> bytes:
        """notes: [(freq_hz, duration_sec, volume), ...]"""
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self._sample_rate)

            frames = bytearray()
            for freq, dur, vol in notes:
                n_samples = max(1, int(self._sample_rate * dur))
                for i in range(n_samples):
                    t = i / self._sample_rate
                    env = min(1.0, i / max(1, n_samples * 0.12), (n_samples - i) / max(1, n_samples * 0.2))
                    wave_val = 1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0
                    sample = int(max(-32767, min(32767, wave_val * vol * env * 32767)))
                    frames.extend(sample.to_bytes(2, byteorder="little", signed=True))
            wf.writeframes(bytes(frames))
        return buf.getvalue()

    def _build_sounds(self):
        specs = {
            1: [(520.0, 0.025, 0.14)],                                              # 音效1：行走節奏
            2: [(880.0, 0.045, 0.24), (1174.0, 0.06, 0.24)],                        # 音效2：觸碰橋板/得分
            3: [(340.0, 0.08, 0.28), (220.0, 0.14, 0.28)],                          # 音效3：跌落
            4: [(659.0, 0.08, 0.25), (880.0, 0.08, 0.25), (1318.0, 0.18, 0.28)],    # 音效4：遊戲過關/升級
            5: [(440.0, 0.11, 0.26), (330.0, 0.11, 0.26), (220.0, 0.24, 0.28)],    # 音效5：遊戲結束
        }
        for sfx_id, notes in specs.items():
            wav_path = os.path.join(self._temp_dir, f"sfx_{sfx_id}.wav")
            with open(wav_path, "wb") as f:
                f.write(self._synth_tone_bytes(notes))
            self._wav_paths[sfx_id] = wav_path

    def play(self, sfx_id: int):
        if not self.enabled or sfx_id not in self._wav_paths:
            return

        if sfx_id == 1:
            now = time.monotonic()
            if now - self._last_step_play < 0.09:
                return
            self._last_step_play = now

        wav_path = self._wav_paths[sfx_id]
        if self._player_cmd == ["winsound"]:
            flags = winsound.SND_FILENAME | winsound.SND_ASYNC
            if sfx_id == 1:
                flags |= winsound.SND_NOSTOP
            try:
                winsound.PlaySound(wav_path, flags)
                return
            except Exception:
                pass
        elif self._player_cmd is not None:
            def _run():
                try:
                    subprocess.Popen(
                        self._player_cmd + [wav_path],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except Exception:
                    pass
            threading.Thread(target=_run, daemon=True).start()
            return

        if self.root is not None and sfx_id != 1:
            try:
                self.root.bell()
            except Exception:
                pass

    def cleanup(self):
        for path in self._wav_paths.values():
            try:
                os.remove(path)
            except OSError:
                pass
        try:
            os.rmdir(self._temp_dir)
        except OSError:
            pass


@dataclass
class Walker:
    """代表橋上移動中的火柴人"""
    bridge: int              # 0 = 上橋 (左->右), 1 = 下橋 (右->左)
    x: float                 # 當前 X 座標
    y: float                 # 當前 Y 座標（腳底）
    direction: int           # +1 向右, -1 向左
    step_phase: int = 0      # 跑步姿勢幀 (0 or 1)
    scored_gaps: Tuple[bool, bool] = (False, False)  # 是否已安全通過左/右缺口
    falling: bool = False
    fall_vy: float = 0.0
    fall_timer: int = 0


class ManholeGameLogic:
    """純邏輯核心（與介面分離，便於測試與控制遊戲狀態）"""

    def __init__(self, mode: str = "A"):
        self.mode = mode  # "A" = 標準, "B" = 進階加速
        self.reset(mode)

    def reset(self, mode: Optional[str] = None):
        if mode is not None:
            self.mode = mode
        self.plank_pos: str = POS_UL
        self.target_plank_pos: str = POS_UL
        cx, cy = _gap_center(POS_UL)
        self.plank_x: float = cx
        self.plank_y: float = cy
        self.traj_start: Tuple[float, float] = (cx, cy)
        self.traj_end: Tuple[float, float] = (cx, cy)
        self.plank_anim_total: int = 0
        self.plank_anim_remain: int = 0

        self.walkers: List[Walker] = []
        self.pending_group_queue: Deque[int] = deque()  # 待出發的同組火柴人（存 bridge 編號）
        self.group_release_cooldown: int = 0
        self.score: int = 0
        self.misses: int = 0
        self.max_misses: int = 3
        self.level: int = 1
        self.game_over: bool = False
        self.paused: bool = False
        self.level_up_prompt: bool = False
        self.tick_count: int = 0
        self.spawn_cooldown: int = 8
        self.fall_freeze_ticks: int = 0
        self.last_fall_pos: Optional[str] = None
        self.just_scored_flash: int = 0

    def set_plank(self, pos: str):
        """直接設定橋板位置（供滑鼠點擊紅色按鈕使用）"""
        if not self.game_over and not self.paused and not self.level_up_prompt and pos in GAP_COORDS:
            self.plank_pos = pos
            self.target_plank_pos = pos
            cx, cy = _gap_center(pos)
            self.plank_x, self.plank_y = cx, cy
            self.traj_start = (cx, cy)
            self.traj_end = (cx, cy)
            self.plank_anim_total = 0
            self.plank_anim_remain = 0

    def move_plank_trajectory(self, direction: str) -> str:
        """以四個方向鍵控制橋板下一次的移動軌跡方向"""
        if self.game_over or self.paused or self.level_up_prompt:
            return self.target_plank_pos
        mapping = TRAJECTORY_MAP.get(direction)
        if not mapping:
            return self.target_plank_pos

        base_pos = self.target_plank_pos
        next_pos = mapping.get(base_pos, base_pos)

        self.traj_start = (self.plank_x, self.plank_y)
        self.traj_end = _gap_center(next_pos)
        self.target_plank_pos = next_pos
        self.plank_anim_total = 4
        self.plank_anim_remain = 4
        return next_pos

    def _update_plank_trajectory(self):
        if self.plank_anim_remain > 0 and self.plank_anim_total > 0:
            self.plank_anim_remain -= 1
            progress = 1.0 - (self.plank_anim_remain / self.plank_anim_total)
            sx, sy = self.traj_start
            ex, ey = self.traj_end
            self.plank_x = sx + (ex - sx) * progress
            self.plank_y = sy + (ey - sy) * progress
            if self.plank_anim_remain == 0:
                self.plank_pos = self.target_plank_pos
        else:
            cx, cy = _gap_center(self.target_plank_pos)
            self.plank_x, self.plank_y = cx, cy
            self.plank_pos = self.target_plank_pos

    def _active_coverage_pos(self) -> str:
        """依目前橋板座標判斷最接近哪個缺口（用於軌跡移動中的碰撞判定）"""
        best_pos = self.plank_pos
        best_dist = float("inf")
        for pos in GAP_COORDS:
            gx, gy = _gap_center(pos)
            d = (self.plank_x - gx) ** 2 + (self.plank_y - gy) ** 2
            if d < best_dist:
                best_dist = d
                best_pos = pos
        return best_pos

    def dismiss_level_up(self):
        self.level_up_prompt = False

    def _get_base_level(self) -> int:
        return self.level + (2 if self.mode == "B" else 0)

    def _get_group_size(self) -> int:
        """每組火柴人數量（1～3 人隨機，不隨難度遞增）"""
        return random.randint(1, 3)

    def get_level_params(self) -> Tuple[int, float, float]:
        """
        根據關數與模式回傳：
        (最大同時火柴人數, 缺口出現間隔秒數 [0.2 ~ 2.0], 每次移動像素)
        """
        base_lv = self._get_base_level()
        max_walkers = min(3 + (base_lv - 1) // 2, 7)
        gap_interval_sec = max(0.2, min(2.0, 2.0 - (base_lv - 1) * 0.22))
        speed = min(3.8 + (base_lv - 1) * 0.38, 7.2)
        return max_walkers, gap_interval_sec, speed

    def _is_near_any_gap(self, w: Walker) -> bool:
        """判斷火柴人當前是否處於任何缺口旁（含緩衝區）"""
        left_near = (GAP_LEFT_X[0] - GAP_NEAR_MARGIN) <= w.x <= (GAP_LEFT_X[1] + GAP_NEAR_MARGIN)
        right_near = (GAP_RIGHT_X[0] - GAP_NEAR_MARGIN) <= w.x <= (GAP_RIGHT_X[1] + GAP_NEAR_MARGIN)
        if w.bridge == 0:
            return (left_near and not w.scored_gaps[0]) or (right_near and not w.scored_gaps[1])
        else:
            return (right_near and not w.scored_gaps[1]) or (left_near and not w.scored_gaps[0])

    def _count_walkers_near_gap(self) -> int:
        """計算目前缺口旁有多少個火柴人"""
        return sum(1 for w in self.walkers if not w.falling and self._is_near_any_gap(w))

    def _get_future_gap_ticks(self, w: Walker, speed: float) -> List[float]:
        """計算該火柴人未來抵達尚未通過之缺口中心的預計 ticks 數"""
        ticks = []
        left_center = (GAP_LEFT_X[0] + GAP_LEFT_X[1]) / 2.0
        right_center = (GAP_RIGHT_X[0] + GAP_RIGHT_X[1]) / 2.0

        if not w.scored_gaps[0]:
            dist = (left_center - w.x) * w.direction
            if dist >= -GAP_NEAR_MARGIN:
                ticks.append(max(0.0, dist / speed))
        if not w.scored_gaps[1]:
            dist = (right_center - w.x) * w.direction
            if dist >= -GAP_NEAR_MARGIN:
                ticks.append(max(0.0, dist / speed))
        return ticks

    def _can_spawn_walker(self, bridge: int, speed: float, min_gap_interval_ticks: float) -> bool:
        if bridge == 0:
            candidate = Walker(bridge=0, x=24.0, y=UPPER_BRIDGE_Y, direction=1)
        else:
            candidate = Walker(bridge=1, x=LCD_W - 24.0, y=LOWER_BRIDGE_Y, direction=-1)

        candidate_times = self._get_future_gap_ticks(candidate, speed)

        for other in self.walkers:
            if other.falling:
                continue
            if other.bridge == candidate.bridge and abs(other.x - candidate.x) < 68:
                return False
            other_times = self._get_future_gap_ticks(other, speed)
            for ct in candidate_times:
                for ot in other_times:
                    if abs(ct - ot) < min_gap_interval_ticks:
                        return False
        return True

    def _queue_new_group(self):
        """建立新的一組火柴人（1～3 人隨機）"""
        group_size = self._get_group_size()
        bridge = random.choice([0, 1])
        for _ in range(group_size):
            self.pending_group_queue.append(bridge)
        self.group_release_cooldown = 0

    def _try_release_next_in_group(self, speed: float, gap_interval_sec: float) -> bool:
        if not self.pending_group_queue:
            return False
        if self.group_release_cooldown > 0:
            self.group_release_cooldown -= 1
            return False
        if self._count_walkers_near_gap() > 0:
            return False

        bridge = self.pending_group_queue[0]
        min_gap_interval_ticks = gap_interval_sec * TICKS_PER_SEC

        if self._can_spawn_walker(bridge, speed, min_gap_interval_ticks):
            self.pending_group_queue.popleft()
            if bridge == 0:
                w = Walker(bridge=0, x=24.0, y=UPPER_BRIDGE_Y, direction=1)
            else:
                w = Walker(bridge=1, x=LCD_W - 24.0, y=LOWER_BRIDGE_Y, direction=-1)
            self.walkers.append(w)
            self.group_release_cooldown = max(3, int(round(gap_interval_sec * TICKS_PER_SEC * 0.6)))
            return True
        return False

    def step(self) -> dict:
        """推進一個遊戲幀，回傳事件字典"""
        events = {
            "step": False,
            "scored": False,
            "missed": False,
            "level_up": False,
            "game_over": False,
        }
        if self.game_over or self.paused or self.level_up_prompt:
            return events

        self._update_plank_trajectory()
        active_pos = self._active_coverage_pos()

        if self.just_scored_flash > 0:
            self.just_scored_flash -= 1

        if self.fall_freeze_ticks > 0:
            self.fall_freeze_ticks -= 1
            for w in self.walkers:
                if w.falling:
                    w.fall_vy += 1.8
                    w.y += w.fall_vy
                    w.fall_timer += 1
            if self.fall_freeze_ticks == 0:
                self.walkers = [w for w in self.walkers if not w.falling]
                self.last_fall_pos = None
                if self.misses >= self.max_misses:
                    self.game_over = True
                    events["game_over"] = True
            return events

        self.tick_count += 1
        max_walkers, gap_interval_sec, speed = self.get_level_params()
        interval_ticks = max(1, int(round(gap_interval_sec * TICKS_PER_SEC)))

        self.spawn_cooldown -= 1
        if not self.pending_group_queue:
            if len(self.walkers) == 0:
                self._queue_new_group()
                self.spawn_cooldown = interval_ticks
            elif self.spawn_cooldown <= 0 and len(self.walkers) < max_walkers:
                self._queue_new_group()
                self.spawn_cooldown = interval_ticks

        if self.pending_group_queue and len(self.walkers) < max_walkers:
            self._try_release_next_in_group(speed, gap_interval_sec)

        step_triggered = False
        survivors: List[Walker] = []
        for w in self.walkers:
            w.x += w.direction * speed
            if self.tick_count % 3 == 0:
                w.step_phase = 1 - w.step_phase
                if not w.falling:
                    step_triggered = True

            in_left_gap = (GAP_LEFT_X[0] + 10) <= w.x <= (GAP_LEFT_X[1] - 10)
            in_right_gap = (GAP_RIGHT_X[0] + 10) <= w.x <= (GAP_RIGHT_X[1] - 10)

            fell = False
            if w.bridge == 0:
                if in_left_gap and not w.scored_gaps[0]:
                    if active_pos == POS_UL:
                        w.scored_gaps = (True, w.scored_gaps[1])
                        self._add_score(events)
                    else:
                        fell = True
                        self.last_fall_pos = POS_UL
                elif in_right_gap and not w.scored_gaps[1]:
                    if active_pos == POS_UR:
                        w.scored_gaps = (w.scored_gaps[0], True)
                        self._add_score(events)
                    else:
                        fell = True
                        self.last_fall_pos = POS_UR
            else:
                if in_right_gap and not w.scored_gaps[1]:
                    if active_pos == POS_LR:
                        w.scored_gaps = (w.scored_gaps[0], True)
                        self._add_score(events)
                    else:
                        fell = True
                        self.last_fall_pos = POS_LR
                elif in_left_gap and not w.scored_gaps[0]:
                    if active_pos == POS_LL:
                        w.scored_gaps = (True, w.scored_gaps[1])
                        self._add_score(events)
                    else:
                        fell = True
                        self.last_fall_pos = POS_LL

            if fell:
                w.falling = True
                w.fall_vy = 2.0
                self.misses += 1
                self.fall_freeze_ticks = 18
                events["missed"] = True
                survivors.append(w)
                continue

            if 10 <= w.x <= LCD_W - 10:
                survivors.append(w)

        events["step"] = step_triggered
        self.walkers = survivors
        return events

    def _add_score(self, events: dict):
        self.score += 1
        self.just_scored_flash = 4
        events["scored"] = True
        new_level = 1 + self.score // 10
        if new_level > self.level:
            self.level = new_level
            self.level_up_prompt = True
            events["level_up"] = True


class ManholeApp:
    """Game & Watch 風格圖形介面"""

    def __init__(self, root):
        self.root = root
        self.root.title("GAME & WATCH - MANHOLE (火柴人過兩座小橋)")
        self.root.resizable(False, False)
        self.root.configure(bg="#2B2623")

        self.logic = ManholeGameLogic(mode="A")
        self.high_score = 0
        try:
            self.sound = SoundEngine(root=root, enabled=True)
        except Exception as e:
            print(f"[WARN] 音效初始化失敗，改為靜音模式：{e}", file=sys.stderr)
            self.sound = None
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.shell_w = 820
        self.shell_h = 470
        self.canvas = tk.Canvas(
            root, width=self.shell_w, height=self.shell_h,
            bg="#2B2623", highlightthickness=0
        )
        self.canvas.pack(padx=12, pady=12)

        self._draw_handheld_casing()

        self.lcd = tk.Canvas(
            self.canvas, width=LCD_W, height=LCD_H,
            bg=LCD_BG, highlightthickness=3, highlightbackground="#3B3A32"
        )
        self.canvas.create_window(
            self.shell_w // 2, 210, window=self.lcd
        )

        self._bind_controls()
        self._render_lcd()
        self._game_loop()

    def _on_close(self):
        if self.sound is not None:
            self.sound.cleanup()
        self.root.destroy()

    def _draw_handheld_casing(self):
        c = self.canvas
        c.create_rectangle(
            10, 10, self.shell_w - 10, self.shell_h - 10,
            fill=CASING_OUTER, outline="#1F120C", width=4
        )
        c.create_rectangle(
            26, 24, self.shell_w - 26, self.shell_h - 24,
            fill=CASING_FACE, outline="#B5AC92", width=3
        )
        c.create_rectangle(
            132, 46, self.shell_w - 132, 376,
            fill=CASING_INNER_BEZEL, outline="#7A735E", width=3
        )

        c.create_rectangle(42, 42, 118, 92, fill=CASING_FACE, outline=LCD_INK, width=2)
        c.create_text(
            80, 67, text="GAME\n&\nWATCH",
            font=("Helvetica", 10, "bold"), fill=LCD_INK, justify="center"
        )
        c.create_text(
            self.shell_w - 80, 62, text="MANHOLE",
            font=("Helvetica", 13, "bold"), fill=LCD_INK
        )

        self.btn_ids = {}
        buttons = [
            (POS_UL, 78, 225, "↑", "Up"),
            (POS_LL, 78, 325, "↓", "Down"),
            (POS_UR, self.shell_w - 78, 225, "→", "Right"),
            (POS_LR, self.shell_w - 78, 325, "←", "Left"),
        ]
        for pos, bx, by, arrow, key_hint in buttons:
            c.create_text(
                bx, by - 36, text=f"{arrow} [{key_hint}]",
                font=("Helvetica", 11, "bold"), fill=LCD_INK
            )
            c.create_oval(
                bx - 24, by - 22, bx + 26, by + 28,
                fill="#5A5344", outline=""
            )
            bid = c.create_oval(
                bx - 24, by - 24, bx + 24, by + 24,
                fill=BTN_RED, outline="#7A1815", width=2
            )
            self.btn_ids[pos] = bid
            c.tag_bind(bid, "<Button-1>", lambda e, p=pos: self._press_plank(p))

        func_btns = [
            ("GAME A", 310, 415, lambda: self._restart("A")),
            ("GAME B", 410, 415, lambda: self._restart("B")),
            ("PAUSE", 510, 415, self._toggle_pause),
        ]
        for label, fx, fy, cmd in func_btns:
            c.create_text(fx, fy - 20, text=label, font=("Helvetica", 9, "bold"), fill=LCD_INK)
            fb = c.create_oval(fx - 18, fy - 10, fx + 18, fy + 10, fill=BTN_SILVER, outline="#59564D", width=2)
            c.tag_bind(fb, "<Button-1>", lambda e, fn=cmd: fn())

        c.create_text(
            self.shell_w // 2, self.shell_h - 38,
            text="箭頭軌跡：←左移 →右移 ↑上移 ↓下移 | 空白鍵：暫停/重來 | 紅鍵：直接定位",
            font=("Helvetica", 9), fill="#4E493E"
        )

    def _bind_controls(self):
        self.root.bind("<KeyPress>", self._on_key_press)
        self.lcd.bind("<Button-1>", lambda e: self._dismiss_level_up_if_active())

    def _dismiss_level_up_if_active(self) -> bool:
        if self.logic.level_up_prompt:
            self.logic.dismiss_level_up()
            self._render_lcd()
            return True
        return False

    def _on_key_press(self, event):
        if event.keysym in MODIFIER_KEYS:
            return
        if self._dismiss_level_up_if_active():
            return

        if event.keysym == "space":
            self._handle_space()
        elif event.keysym in TRAJECTORY_MAP:
            next_pos = self.logic.move_plank_trajectory(event.keysym)
            for p, bid in self.btn_ids.items():
                self.canvas.itemconfig(bid, fill=BTN_RED_ACTIVE if p == next_pos else BTN_RED)
            self._render_lcd()

    def _press_plank(self, pos: str):
        if self._dismiss_level_up_if_active():
            return
        self.logic.set_plank(pos)
        for p, bid in self.btn_ids.items():
            self.canvas.itemconfig(bid, fill=BTN_RED_ACTIVE if p == pos else BTN_RED)
        self._render_lcd()

    def _handle_space(self):
        if self.logic.game_over:
            self._restart(self.logic.mode)
        else:
            self._toggle_pause()

    def _restart(self, mode: str):
        self.logic.reset(mode)
        self._render_lcd()

    def _toggle_pause(self):
        if not self.logic.game_over and not self.logic.level_up_prompt:
            self.logic.paused = not self.logic.paused
            self._render_lcd()

    def _draw_bridge_segments(self):
        l = self.lcd
        for by in (UPPER_BRIDGE_Y, LOWER_BRIDGE_Y):
            segments = [
                (0, GAP_LEFT_X[0]),
                (GAP_LEFT_X[1], GAP_RIGHT_X[0]),
                (GAP_RIGHT_X[1], LCD_W),
            ]
            for x1, x2 in segments:
                l.create_rectangle(x1, by, x2, by + 26, fill=LCD_INK, outline=LCD_BG, width=1)
                for bx in range(x1 + 14, x2 - 4, 20):
                    l.create_line(bx, by, bx, by + 13, fill=LCD_BG, width=1)
                for bx in range(x1 + 24, x2 - 4, 20):
                    l.create_line(bx, by + 13, bx, by + 26, fill=LCD_BG, width=1)
                l.create_line(x1, by + 13, x2, by + 13, fill=LCD_BG, width=1)

    def _draw_plank(self):
        l = self.lcd
        for pos, (gx1, gy, gx2) in GAP_COORDS.items():
            color = LCD_INK if pos == self.logic.target_plank_pos else LCD_GHOST
            l.create_rectangle(gx1 + 2, gy, gx2 - 2, gy + 11, fill=color, outline="")

        if self.logic.plank_anim_remain > 0:
            sx, sy = self.logic.traj_start
            ex, ey = self.logic.traj_end
            l.create_line(sx, sy + 6, ex, ey + 6, fill=LCD_INK, width=2, dash=(5, 4))
            l.create_oval(ex - 5, ey + 1, ex + 5, ey + 11, outline=LCD_INK, width=2)

        px, py = self.logic.plank_x, self.logic.plank_y
        l.create_rectangle(px - 28, py, px + 28, py + 11, fill=LCD_INK, outline="")
        l.create_rectangle(px - 22, py + 11, px + 22, py + 16, fill=LCD_INK, outline="")

    def _draw_walker(self, w: Walker):
        l = self.lcd
        x, y = w.x, w.y
        d = w.direction
        c = LCD_INK

        if w.falling:
            l.create_oval(x - 6, y - 28, x + 6, y - 16, fill=c, outline="")
            l.create_line(x, y - 16, x, y - 4, fill=c, width=4)
            l.create_line(x - 10, y - 20, x + 10, y - 12, fill=c, width=3)
            l.create_line(x, y - 4, x - 8, y + 6, fill=c, width=3)
            l.create_line(x, y - 4, x + 8, y + 6, fill=c, width=3)
            return

        l.create_oval(x - 6, y - 34, x + 6, y - 22, fill=c, outline="")
        l.create_line(x, y - 31, x + d * 9, y - 31, fill=c, width=2)
        l.create_line(x, y - 22, x, y - 10, fill=c, width=4)
        if w.step_phase == 0:
            l.create_line(x - 8, y - 18, x + 8, y - 14, fill=c, width=3)
            l.create_line(x, y - 10, x - 8, y, fill=c, width=3)
            l.create_line(x, y - 10, x + 8, y, fill=c, width=3)
        else:
            l.create_line(x - 6, y - 13, x + 7, y - 21, fill=c, width=3)
            l.create_line(x, y - 10, x - 3, y, fill=c, width=3)
            l.create_line(x, y - 10, x + 4, y - 2, fill=c, width=3)

    def _draw_hud(self):
        l = self.lcd
        l.create_text(
            18, 22, anchor="w",
            text=f"GAME {self.logic.mode} LV {self.logic.level}",
            font=("Courier", 14, "bold"), fill=LCD_INK
        )
        l.create_text(
            LCD_W // 2, 22, anchor="center",
            text=f"{self.logic.score:04d}",
            font=("Courier", 24, "bold"), fill=LCD_INK
        )
        l.create_text(
            LCD_W // 2, 42, anchor="center",
            text=f"HI {max(self.high_score, self.logic.score):04d}",
            font=("Courier", 9, "bold"), fill=LCD_GHOST
        )

        l.create_text(LCD_W - 22, 42, anchor="e", text="MISS", font=("Helvetica", 9, "bold"), fill=LCD_INK)
        for i in range(self.logic.max_misses):
            mx = LCD_W - 95 + i * 28
            my = 22
            lit = i < self.logic.misses
            col = LCD_INK if lit else LCD_GHOST
            l.create_oval(mx - 5, my - 9, mx + 5, my + 1, fill=col, outline="")
            l.create_line(mx - 7, my + 7, mx + 7, my + 3, fill=col, width=2)

        l.create_text(
            70, LCD_H - 12,
            text="GAME A" if self.logic.mode == "A" else "",
            font=("Helvetica", 9, "bold"), fill=LCD_INK
        )
        l.create_text(
            LCD_W - 70, LCD_H - 12,
            text="GAME B" if self.logic.mode == "B" else "",
            font=("Helvetica", 9, "bold"), fill=LCD_INK
        )

    def _render_lcd(self):
        l = self.lcd
        l.delete("all")

        self._draw_hud()
        self._draw_bridge_segments()
        self._draw_plank()

        for w in self.logic.walkers:
            self._draw_walker(w)

        if self.logic.game_over:
            l.create_rectangle(115, 95, 405, 195, fill=LCD_BG, outline=LCD_INK, width=3)
            l.create_text(
                LCD_W // 2, 145,
                text=f"GAME OVER\n得分: {self.logic.score} 關數: LV {self.logic.level}\n按 SPACE 或點 GAME A/B 重玩",
                font=("Helvetica", 13, "bold"), fill=LCD_INK, justify="center"
            )
        elif self.logic.level_up_prompt:
            l.create_rectangle(125, 100, 395, 190, fill=LCD_BG, outline=LCD_INK, width=3)
            l.create_text(
                LCD_W // 2, 145,
                text=f"LEVEL UP!\n進入 LV {self.logic.level}\n按任意鍵繼續",
                font=("Helvetica", 13, "bold"), fill=LCD_INK, justify="center"
            )
        elif self.logic.paused:
            l.create_rectangle(155, 115, 365, 175, fill=LCD_BG, outline=LCD_INK, width=2)
            l.create_text(
                LCD_W // 2, 145, text="PAUSED\n按 SPACE 繼續",
                font=("Helvetica", 13, "bold"), fill=LCD_INK, justify="center"
            )

    def _game_loop(self):
        events = self.logic.step()
        if self.logic.score > self.high_score:
            self.high_score = self.logic.score

        if self.sound is not None:
            if events.get("game_over"):
                self.sound.play(5)
            elif events.get("missed"):
                self.sound.play(3)
            elif events.get("level_up"):
                self.sound.play(4)
            elif events.get("scored"):
                self.sound.play(2)
            elif events.get("step"):
                self.sound.play(1)

        self._render_lcd()
        self.root.after(FRAME_MS, self._game_loop)


def main():
    if tk is None:
        print("找不到 tkinter 模組。請先安裝 python3-tk（Windows 與 macOS 官方 Python 皆已內建）。", file=sys.stderr)
        sys.exit(1)
    root = tk.Tk()
    ManholeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()