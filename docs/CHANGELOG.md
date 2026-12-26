# 版本沿革 · Changelog

四個版本由同一支程式演化而來，檔名沿用了專案早期的 `fireboy` 命名（內容自 v7 起已改為 Game & Watch *MANHOLE* 復刻）。
All four files descend from the same program. The `fireboy` filename is a leftover from the project's earlier naming; from v7 the content is a Game & Watch *MANHOLE* remake.

| 檔案 · File | 行數 · Lines | 狀態 · Status |
| :--- | ---: | :--- |
| `fireboy7.py` | ~673 | 舊版 · legacy |
| `fireboy8.py` | ~764 | 舊版 · legacy |
| `fireboy9.py` | ~764 | 舊版 · legacy |
| `fireboy10.py` → `manhole.py` | ~732（邏輯行） | **最終定版 · final** |

---

## v7 — 四鍵直達、單橋出人 · direct 4-key, single-bridge spawn

**中文**
- 四個方向鍵 `↑ ↓ → ←` 各自「直接定位」到 `UL / LL / UR / LR` 四個缺口，沒有軌跡移動概念。
- 每組 1～3 人（`randint(1, 3)`，不隨難度增加），但整組只會從 `random.choice([0, 1])` 選出的**同一座橋**出發。
- 升級時進入 `level_up_prompt` 狀態：畫面彈出提示框，**必須按任意鍵或點擊**才能繼續；`set_plank()`、`step()`、`_toggle_pause()` 全部被這個狀態擋住。
- 音效引擎與 HUD（`GAME A LV n`、4 位分數、`MISS` 三顆標記）已定型。

> **English** — Arrow keys jumped *directly* to the four gaps (no trajectory concept). Waves were 1–3 walkers but always on a single randomly chosen bridge. Levelling entered a `level_up_prompt` state that blocked `set_plank()`, `step()` and pause until dismissed with a keypress or click. The audio engine and HUD were already in place.

## v8 — 方向鍵改成軌跡移動 · arrow keys become trajectory moves

**中文**
- 新增 `TRAJECTORY_MAP`：`Left/Right/Up/Down` 由「跳到缺口」改為「從當前缺口移動到相鄰缺口」，並加上 4 tick 的插值動畫（`traj_start` / `traj_end` / `plank_anim_*`）。
- 畫面上不再顯示軌跡線，純靠十字鍵的方向感操作，貼近 1981 年掌機的十字鍵手感。
- 升級彈窗（`level_up_prompt`）仍在，遊戲節奏仍會被中斷。

> **English** — Introduced `TRAJECTORY_MAP`: the arrows now move the cover to a *neighbouring* gap with a 4-tick interpolation (`traj_start` / `traj_end` / `plank_anim_*`). No guide line is drawn, matching the d-pad feel of the original. The level-up prompt still interrupted play.

## v9 — 四向過橋 + 雙套控制 · four-way spawning + dual control

**中文**
- 新增 `WALK_SPECS`：火柴人可從上橋左端、上橋右端、下橋右端、下橋左端四個方向出發（`(bridge, start_x, direction)`）。
- 新增 `DIRECT_KEY_MAP`：`Insert / Delete / Prior(PgUp) / Next(PgDn)` 對應 `UL / LL / UR / LR`，與 v8 的軌跡鍵並存 → 形成「相對移動 + 絕對定位」雙套控制。
- 排程器升級為按「四種走法」抽籤（`random.choice(WALK_SPECS)`），並以整組為單位放人。
- 升級彈窗仍未移除。

> **English** — Added `WALK_SPECS`, letting walkers enter from all four ends (upper/lower bridge × left/right). Added `DIRECT_KEY_MAP` mapping `Insert / Delete / PgUp / PgDn` to `UL / LL / UR / LR`, so the relative trajectory keys and absolute jump keys coexist. The spawner now draws from the four specs as a group. The level-up prompt was still present.

## v10 — 取消升級中斷，最終定版 · seamless levelling, final

**中文**
- **完全移除 `level_up_prompt`**：`level_up` 事件仍會發出（給音效 4 用），但不再有彈窗、不再擋輸入，升級瞬間遊戲繼續跑。這是四個版本裡最有感的一改。
- 邏輯核心在此版定稿為 `ManholeGameLogic` + `SoundEngine` + `ManholeApp` 三層，事件以字典 `{step, scored, missed, level_up, game_over}` 回傳，UI 只負責畫與播音。
- 排程約束補齊：缺口旁同時最多 1 人、抵達間隔依難度 0.2～1.0 秒、同橋 68 px 內不重疊、同組放人冷卻 `gap_interval × 0.6`。
- 跌落處理改成 18 ticks 定格 + 重力位移，結束判定延後到定格歸零，避免「畫面還在掉就跳 GAME OVER」。
- 檔頭 docstring 同步移除「升級提示畫面」說明。

> **English** — **The `level_up_prompt` state was removed entirely.** The `level_up` event is still emitted (so SFX 4 can fire) but no longer blocks input or pauses the loop — the single most noticeable change across the four versions. The logic settled into the three-layer `ManholeGameLogic` / `SoundEngine` / `ManholeApp` split, with a `{step, scored, missed, level_up, game_over}` event dict consumed by the UI. Scheduling constraints were completed: at most one walker near a gap, 0.2–1.0 s arrival spacing, 68 px anti-overlap on the same bridge, and a `gap_interval × 0.6` group release cooldown. Falling walkers now freeze the field for 18 ticks while gravity plays out, deferring the game-over check until the freeze ends. The header docstring dropped the level-up prompt description accordingly.

---

## 升級檢查清單（若要再改版）· Before the next revision

- 改 `get_level_params()` 之前，先跑一次無畫面模擬，確認 1→10 級的間隔不會低於 0.2 秒下限。
- 動 `WALK_SPECS` 或 `GAP_*` 座標時，記得 `GAP_NEAR_MARGIN`（18 px）與 68 px 不重疊門檻要一起調整，否則會出現「兩人同時卡在缺口」。
- 加新音效時，`sfx_id` 直接往後編（6、7…），`play()` 的分流邏輯不用改。
- 版本檔請保留原始檔名於 `versions/`，並在此文件補一節，避免 README 的表格與實際檔案不一致。
