# 系統拆解 · System Breakdown

本文件把 `manhole.py`（最終版）拆成「版面座標 → 狀態 → 每 tick 流程 → 排程約束 → 難度 → 渲染 → 音效 → 可測性」八層，方便改版與移植。
This document takes `manhole.py` apart in eight layers — layout, state, tick pipeline, scheduling constraints, difficulty, rendering, audio, testability — so the game can be modified or ported.

---

## 1. 版面與座標 · Layout & coordinates

| 項目 · Item | 數值 · Value | 說明 · Notes |
| :--- | :--- | :--- |
| LCD 畫布 · LCD canvas | `520 × 290` | 遊戲畫面實際像素 · actual playfield pixels |
| 外殼視窗 · Shell canvas | `820 × 470` | 含塑膠機殼、按鍵、品牌字 · casing, buttons, branding |
| 上橋基線 · Upper bridge Y | `122` | 火柴人腳底線 · walker foot line |
| 下橋基線 · Lower bridge Y | `228` | 同上 · same |
| 左缺口 · Left gap X | `145 – 205`（寬 60） | 上下橋共用 · shared by both bridges |
| 右缺口 · Right gap X | `315 – 375`（寬 60） | 同上 · same |
| 近缺口緩衝 · Near-gap margin | `18` px | 判定「人在缺口旁」的容差 |
| 邏輯幀 · Tick | `45` ms → `22.22` ticks/s | `TICKS_PER_SEC = 1000 / FRAME_MS` |

四個缺口位置代碼 · Four gap codes：`UL`（上左）、`LL`（下左）、`UR`（上右）、`LR`（下右）。

## 2. 狀態 · State

`ManholeGameLogic` 持有全部遊戲狀態，不引用任何 tkinter 物件。

| 欄位 · Field | 型別 · Type | 作用 · Purpose |
| :--- | :--- | :--- |
| `plank_pos` / `target_plank_pos` | `str` | 橋板目前／目標缺口（`UL/LL/UR/LR`） |
| `plank_x` / `plank_y` | `float` | 橋板繪製座標（移動中為插值） |
| `traj_start` / `traj_end` | `(float, float)` | 位移軌跡端點 |
| `plank_anim_total` / `_remain` | `int` | 4 tick 的補間動畫時間軸 |
| `walkers` | `List[Walker]` | 場上火柴人 |
| `pending_group_queue` | `Deque[(bridge, x, dir)]` | 尚未放出的同組火柴人 |
| `group_release_cooldown` | `int` | 同組放人冷卻（避免連發） |
| `score` / `misses` / `level` | `int` | 計分、失誤（上限 3）、等級 |
| `mode` | `"A"` / `"B"` | 標準／進階 |
| `paused` / `game_over` | `bool` | 狀態旗標 |
| `tick_count` / `spawn_cooldown` | `int` | 節奏控制 |
| `fall_freeze_ticks` | `int` | 跌落定格 18 ticks |
| `just_scored_flash` | `int` | 得分閃爍 4 ticks |

`Walker` 是 dataclass：`bridge, x, y, direction, step_phase, scored_gaps(兩個缺口是否已計分), falling, fall_vy, fall_timer`。

## 3. 每 tick 流程 · Tick pipeline

`step()` 的執行順序（`game_over` / `paused` 直接回空事件）：

1. `_update_plank_trajectory()` — 4 tick 內把橋板從 `traj_start` 線性插值到 `traj_end`，結束後吸附到目標缺口中心。
2. `_active_coverage_pos()` — 以「最近的缺口中心」判定橋板此刻實際蓋住哪個缺口（移動中也成立）。
3. 跌落定格處理：若 `fall_freeze_ticks > 0`，只推進墜落動畫；歸零時清掉墜落者，並在此刻檢查 `misses >= 3` → 遊戲結束。
4. 推進 `tick_count`，取本級參數 `(max_walkers, gap_interval, speed)`。
5. 生成判斷：場上沒人就立刻組隊；否則冷卻結束且未達人數上限才組隊。
6. 放人：`_try_release_next_in_group()`（見下節約束）。
7. 逐人推進 `x += direction * speed`；每 3 ticks 切換 `step_phase`（走路兩帧交替）。
8. 缺口判定：進入缺口內縮 10 px 的區間時，若 `active_pos` 相符 → `_add_score()`；否則 `fell = True`。
9. 墜落者保留在陣列中做動畫（`fall_vy += 1.8`），其餘在 `x < 10` 或 `x > 510` 時離場。

事件字典回傳 `step / scored / missed / level_up / game_over`，UI 只依事件播音效，不自己判斷規則。

## 4. 排程約束 · Scheduling constraints

三條硬約束保證「可救」與「不重疊」：

| 約束 · Constraint | 實作 · Implementation |
| :--- | :--- |
| 缺口旁同時最多 1 人 | `_count_walkers_near_gap() > 0` 時不放人 |
| 抵達缺口的最小間隔 | `_get_future_gap_ticks()` 預測每人的到缺口時間，與場上所有人比對，差距 < `gap_interval × 22.22` 就不放 |
| 同橋不重疊 | 同橋且 `abs(dx) < 68` px 時不放 |

另外 `group_release_cooldown = max(3, round(gap_interval × 22.22 × 0.6))`，讓同一組的 2～3 人拉開間距而不是黏在一起。

## 5. 難度曲線 · Difficulty curve

`base_lv = level + (2 if mode == "B" else 0)`

| base_lv | 間隔 · Interval (s) | 速度 · Speed (px/tick) | 人數上限 · Max walkers |
| ---: | ---: | ---: | ---: |
| 1 | 1.00 | 3.80 | 3 |
| 3 | 0.72 | 4.56 | 4 |
| 5 | 0.44 | 5.32 | 5 |
| 7 | 0.20（下限） | 6.08 | 6 |
| 9 | 0.20 | 6.84 | 7 |
| 10+ | 0.20 | 7.20（上限） | 7 |

也就是 1→10 級大約 90 分後難度封頂，之後靠玩家失誤決定能撐多久。

## 6. 渲染 · Rendering

- **機殼 · Casing**：三層矩形（深棕外框 → 米白面板 → 內凹螢幕邊框）+ 左上 `GAME & WATCH` 小銘牌 + 右上 `MANHOLE` 字樣。
- **LCD**：`bg = #9FA88F`（灰綠），點亮段 `#1D2219`，未點亮段 `#8E977F`（ghost），還原段碼液晶「有底色」的層次。
- **橋面 · Bridge**：每橋三段實心矩形（`0–145`、`205–315`、`375–520`），上面疊斜交細線做欄杆紋理。
- **橋板 · Plank**：四個缺口先畫 ghost 段，當前目標缺口畫實心段，再畫移動中的 56×11 板身與 44×5 底座。
- **火柴人 · Walker**：6 條線 + 1 個圓頭，`step_phase` 切換兩組手腳角度；墜落時改用張開四肢的姿勢並持續下墜。
- **HUD**：左上 `GAME A LV n`、中上 4 位分數、下方 `HI`、右上 `MISS` 三顆人形標記、底部 `GAME A` / `GAME B` 指示。
- **疊層 · Overlays**：`PAUSED`、`GAME OVER`（顯示得分與關數）以實心矩形 + 文字直接畫在 LCD 上。

## 7. 音效 · Audio

`SoundEngine` 在啟動時把 5 段音效合成成暫存 `.wav`：

| ID | 觸發 · Trigger | 音高序列 · Notes |
| ---: | :--- | :--- |
| 1 | 走路節奏 · footstep | 520 Hz / 0.025 s（節流 90 ms） |
| 2 | 蓋板成功 · saved | 880 → 1174 Hz |
| 3 | 跌落 · fall | 340 → 220 Hz |
| 4 | 升級 · level up | 659 → 880 → 1318 Hz |
| 5 | 結束 · game over | 440 → 330 → 220 Hz |

合成方式：方波（`sin ≥ 0 ? +1 : −1`）× 線性起落包絡（上升 12%、下降 20% 樣本）× 音量，寫成 16-bit 單聲道 22 050 Hz。播放端優先 `winsound`（Windows，非同步），其次 `afplay`（macOS）、`aplay` / `paplay` / `ffplay`（Linux，開子執行緒），最後 `root.bell()`。關閉視窗時刪除暫存檔。

## 8. 可測性與改版建議 · Testability & extension notes

- `ManholeGameLogic` 不依賴 tkinter，可直接在腳本裡 `for _ in range(600): logic.step()` 跑無畫面模擬，用事件字典斷言行為；建議補 pytest：`test_gap_single_walker`、`test_interval_floor`、`test_level_curve`、`test_game_over_after_three_misses`。
- 想加「雙人同時蓋板」只需要把 `plank_pos` 改成清單，並把 `_active_coverage_pos()` 改成集合判定。
- 想換主題（例如 Fireboy 水火人）時，只需替換 `_draw_walker()` 與配色常數，規則層不動。
- 想錄影或做 GIF，把 `_render_lcd()` 的輸出改抓 canvas postscript，或用外部截屏，即可在無互動下產生畫面序列。
